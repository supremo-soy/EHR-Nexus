from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action
from utils.validators import validate_schema
from routes.pdf_generator import generate_prescription_pdf

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('', methods=['GET'])
@requires_auth
def get_orders():
    """Fetch all clinical orders."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        db = firestore.client()
        orders_ref = db.collection('orders')

        if role == 'Patient':
            # Collect all patient IDs that could be associated with this user:
            # 1. Their Firebase auth uid
            # 2. Their Firestore patients doc ID (if different from uid)
            patient_ids = set([uid])

            # Look up patient record by uid field or email
            email = user.get('email', '')
            patient_docs_by_uid = db.collection('patients').where('uid', '==', uid).stream()
            for pdoc in patient_docs_by_uid:
                patient_ids.add(pdoc.id)
                pdata = pdoc.to_dict()
                if pdata.get('id'):
                    patient_ids.add(pdata['id'])

            patient_docs_by_email = db.collection('patients').where('email', '==', email).stream() if email else []
            for pdoc in patient_docs_by_email:
                patient_ids.add(pdoc.id)
                pdata = pdoc.to_dict()
                if pdata.get('id'):
                    patient_ids.add(pdata['id'])

            # Also try fetching the patient doc directly with uid as doc ID
            direct_doc = db.collection('patients').document(uid).get()
            if direct_doc.exists:
                patient_ids.add(direct_doc.id)

            # Fetch orders for all known patient IDs
            orders = []
            seen_ids = set()
            for pid in patient_ids:
                pid_docs = orders_ref.where('patientId', '==', pid).stream()
                for doc in pid_docs:
                    if doc.id not in seen_ids:
                        seen_ids.add(doc.id)
                        order_data = doc.to_dict()
                        order_data['id'] = doc.id
                        orders.append(order_data)

        elif role == 'Doctor':
            docs = orders_ref.where('doctorId', '==', uid).stream()
            orders = []
            for doc in docs:
                order_data = doc.to_dict()
                order_data['id'] = doc.id
                orders.append(order_data)
        else:
            docs = orders_ref.stream()
            orders = []
            for doc in docs:
                order_data = doc.to_dict()
                order_data['id'] = doc.id
                orders.append(order_data)

        doctor_info_cache = {}
        def get_doctor_info(doc_id):
            if not doc_id: return {}
            if doc_id not in doctor_info_cache:
                doc_snap = db.collection('users').document(doc_id).get()
                doctor_info_cache[doc_id] = doc_snap.to_dict() if doc_snap.exists else {}
            return doctor_info_cache[doc_id]

        hospital_info = {
            "name": "EHR Nexus Hospital",
            "address": "123 Medical Center Blvd",
            "contact": "(555) 123-4567"
        }

        for order_item in orders:
            if order_item.get('type') == 'Prescription':
                doc_id = order_item.get('doctorId')
                doctor_info = get_doctor_info(doc_id)
                sig_url = doctor_info.get('signatureUrl', '')
                
                if sig_url:
                    order_item['signatureUrl'] = sig_url
                    # Regenerate PDF with doctor signature so downloaded PDF always contains signature
                    try:
                        pat_id = order_item.get('patientId')
                        patient_doc = db.collection('patients').document(pat_id).get() if pat_id else None
                        patient_info = patient_doc.to_dict() if (patient_doc and patient_doc.exists) else {}
                        if not patient_info.get('name'):
                            patient_info['name'] = order_item.get('patient', 'Patient')
                        if not patient_info.get('id'):
                            patient_info['id'] = pat_id or 'N/A'

                        prescription_data = {
                            "prescriptionId": order_item.get('prescriptionId', order_item.get('id', 'RX-123')),
                            "date": order_item.get('date', ''),
                            "medications": order_item.get('medications', []),
                            "details": order_item.get('details', '')
                        }
                        pdf_filename = generate_prescription_pdf(prescription_data, hospital_info, doctor_info, patient_info)
                        order_item['pdfUrl'] = f"/api/v1/upload/{pdf_filename}"
                    except Exception as pdf_err:
                        print("Error regenerating PDF for order:", pdf_err)

        log_action(uid, user.get('email'), role, 'READ_ORDERS', 'orders')

        return jsonify(orders), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@orders_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def create_order():
    """Create a new clinical order."""
    try:
        data = request.json
        
        is_valid, error_msg = validate_schema(
            data=data,
            required_fields=['patientId'],
            type_map={'patientId': str, 'type': str, 'details': str, 'priority': str}
        )
        if not is_valid:
            return jsonify({"status": "error", "message": error_msg}), 400
            
        user = request.user
        db = firestore.client()
        
        # Format the date nicely for the UI if not provided
        current_date = datetime.datetime.now().strftime("%b %d, %Y")
        
        new_order = {
            "patient": data.get('patient', 'Unknown Patient'),
            "patientId": data.get('patientId', ''),
            "consultationId": data.get('consultationId', ''),
            "doctorId": user.get('uid', 'unknown'),
            "doctorName": user.get('name', user.get('email', 'Unknown Doctor')),
            "type": data.get('type', 'General Request'),
            "details": data.get('details', ''),
            "priority": data.get('priority', 'Routine'),
            "status": "pending",
            "date": current_date,
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        # If this is a Prescription, generate a PDF
        if new_order['type'] == 'Prescription':
            # Create a prescription document
            import time
            prescription_id = f"RX-{int(time.time())}"
            
            # Fetch doctor info for PDF
            doctor_doc = db.collection('users').document(new_order['doctorId']).get()
            doctor_info = doctor_doc.to_dict() if doctor_doc.exists else {}
            if doctor_info.get('name'):
                new_order['doctorName'] = doctor_info['name']
            else:
                doctor_info['name'] = new_order['doctorName']
                
            # Fetch patient info for PDF — look in patients collection using stored patientId as doc ID
            patient_doc = db.collection('patients').document(new_order['patientId']).get()
            if patient_doc.exists:
                patient_info = patient_doc.to_dict()
                patient_info['id'] = patient_doc.id  # Always use the actual Firestore doc ID
            else:
                # Fallback: search by email or name
                patient_info = {}
                if data.get('patientEmail'):
                    pdocs = db.collection('patients').where('email', '==', data['patientEmail']).stream()
                    for pdoc in pdocs:
                        patient_info = pdoc.to_dict()
                        patient_info['id'] = pdoc.id
                        break

            if not patient_info.get('name'):
                patient_info['name'] = new_order['patient']
            if not patient_info.get('id'):
                patient_info['id'] = new_order['patientId']
                
            hospital_info = {
                "name": "EHR Nexus Hospital",
                "address": "123 Medical Center Blvd",
                "contact": "(555) 123-4567"
            }
            
            prescription_data = {
                "prescriptionId": prescription_id,
                "date": current_date,
                "medications": data.get('medications', []),
                "details": data.get('details', '')
            }
            
            pdf_filename = generate_prescription_pdf(prescription_data, hospital_info, doctor_info, patient_info)
            new_order['pdfUrl'] = f"/api/v1/upload/{pdf_filename}"
            new_order['prescriptionId'] = prescription_id
            new_order['medications'] = data.get('medications', [])
            new_order['signatureUrl'] = doctor_info.get('signatureUrl', '')
            
            # Also create active medications for the patient
            for med in data.get('medications', []):
                new_med = {
                    "patientId": new_order['patientId'],
                    "patientName": new_order['patient'],
                    "name": med.get('genericName', med.get('name', '')),
                    "genericName": med.get('genericName', ''),
                    "brandName": med.get('brandName', ''),
                    "strength": med.get('strength', ''),
                    "dosage": med.get('dosage', ''),
                    "route": med.get('route', ''),
                    "frequency": med.get('frequency', ''),
                    "duration": med.get('duration', ''),
                    "quantity": med.get('quantity', ''),
                    "sig": med.get('sig', ''),
                    "startDate": current_date,
                    "refillDate": 'None',
                    "prescribedBy": new_order['doctorName'],
                    "doctorId": new_order['doctorId'],
                    "status": "Active",
                    "prescriptionId": prescription_id,
                    "created_at": firestore.SERVER_TIMESTAMP
                }
                db.collection('medications').add(new_med)
        
        # Add to Firestore
        update_time, doc_ref = db.collection('orders').add(new_order)
        new_order['id'] = doc_ref.id
        
        response_data = new_order.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_ORDER', f"orders/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "message": "Order created successfully",
            "order": response_data
        }), 201
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@orders_bp.route('/<order_id>', methods=['PUT'])
@requires_auth
def update_order(order_id):
    """Update an order's status and/or attach uploaded laboratory results."""
    try:
        user = request.user
        role = user.get('role', 'Patient')
        uid = user.get('uid', user.get('user_id', 'unknown'))
        email = user.get('email', '')

        data = request.json or {}
        db = firestore.client()
        order_ref = db.collection('orders').document(order_id)
        order_doc = order_ref.get()
        
        if not order_doc.exists:
            return jsonify({"status": "error", "message": "Order not found"}), 404
            
        order_data = order_doc.to_dict()

        # Permission check: Doctors, Healthcare Workers, Admins can update any order.
        # Patients can only update orders that belong to them.
        if role == 'Patient':
            patient_ids = set([uid])
            patient_docs_by_uid = db.collection('patients').where('uid', '==', uid).stream()
            for pdoc in patient_docs_by_uid:
                patient_ids.add(pdoc.id)
                pdata = pdoc.to_dict()
                if pdata.get('id'):
                    patient_ids.add(pdata['id'])
            patient_docs_by_email = db.collection('patients').where('email', '==', email).stream() if email else []
            for pdoc in patient_docs_by_email:
                patient_ids.add(pdoc.id)
                pdata = pdoc.to_dict()
                if pdata.get('id'):
                    patient_ids.add(pdata['id'])
            
            order_patient_id = order_data.get('patientId')
            order_patient_name = order_data.get('patient')
            user_name = user.get('name', user.get('displayName', ''))
            
            is_owner = (
                order_patient_id in patient_ids or
                (order_patient_name and (order_patient_name == user_name or order_patient_name == email))
            )
            if not is_owner:
                return jsonify({"status": "error", "message": "Unauthorized to update this order"}), 403

        update_data = {
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        if 'status' in data:
            update_data["status"] = data['status']
        elif 'resultUrl' in data:
            update_data["status"] = 'completed'

        current_date = datetime.datetime.now().strftime("%b %d, %Y")

        if data.get('resultUrl'):
            update_data["resultUrl"] = data['resultUrl']
            update_data["resultFilename"] = data.get('resultFilename', 'lab_result')
            update_data["resultNotes"] = data.get('resultNotes', '')
            update_data["resultUploadedAt"] = current_date
            update_data["resultUploadedBy"] = user.get('name', user.get('email', role))

            # Sync with laboratory collection so clinic lab queue tracks this result
            try:
                fname = str(data.get('resultFilename', '')).lower()
                doc_type = 'pdf' if (fname.endswith('.pdf') or 'pdf' in str(data.get('resultUrl', ''))) else 'image'
                lab_entry = {
                    "patient": order_data.get('patient', 'Unknown Patient'),
                    "patientId": order_data.get('patientId', ''),
                    "test": order_data.get('details', order_data.get('type', 'Lab Test')),
                    "type": doc_type,
                    "status": "ready",
                    "date": current_date,
                    "fileUrl": data.get('resultUrl'),
                    "notes": data.get('resultNotes', ''),
                    "orderId": order_id,
                    "uploadedBy": user.get('name', user.get('email', role)),
                    "created_at": firestore.SERVER_TIMESTAMP
                }
                db.collection('laboratory').add(lab_entry)
            except Exception as lab_err:
                print(f"Error syncing with laboratory collection: {lab_err}")

        order_ref.update(update_data)
        
        log_action(uid, email, role, 'UPDATE_ORDER', f"orders/{order_id}")
        
        order_data.update(update_data)
        order_data['id'] = order_id
        order_data.pop('updated_at', None)
        order_data.pop('created_at', None)

        return jsonify({
            "status": "success",
            "message": f"Order {order_id} updated successfully",
            "order": order_data
        }), 200
        
    except Exception as e:
        import traceback
        with open('update_order_error.log', 'w') as f:
            f.write(traceback.format_exc())
        return jsonify({"status": "error", "message": str(e)}), 500
