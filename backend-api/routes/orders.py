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
            docs = orders_ref.where('patientId', '==', uid).stream()
        elif role == 'Doctor':
            docs = orders_ref.where('doctorId', '==', uid).stream()
        else:
            docs = orders_ref.stream()
        
        orders = []
        for doc in docs:
            order_data = doc.to_dict()
            order_data['id'] = doc.id
            orders.append(order_data)
            
        log_action(uid, user.get('email'), role, 'READ_ORDERS', 'orders')
            
        return jsonify(orders), 200
    except Exception as e:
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
            if not doctor_info.get('name'):
                doctor_info['name'] = new_order['doctorName']
                
            # Fetch patient info for PDF
            patient_doc = db.collection('patients').document(new_order['patientId']).get()
            patient_info = patient_doc.to_dict() if patient_doc.exists else {}
            if not patient_info.get('name'):
                patient_info['name'] = new_order['patient']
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
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def update_order(order_id):
    """Update an order's status (e.g. to completed)"""
    try:
        data = request.json
        db = firestore.client()
        order_ref = db.collection('orders').document(order_id)
        
        if not order_ref.get().exists:
            return jsonify({"status": "error", "message": "Order not found"}), 404
            
        update_data = {
            "status": data.get('status', 'completed'),
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        order_ref.update(update_data)
        
        user = request.user
        log_action(user.get('uid', 'unknown'), user.get('email'), user.get('role'), 'UPDATE_ORDER', f"orders/{order_id}")
        
        return jsonify({
            "status": "success",
            "message": f"Order {order_id} updated successfully"
        }), 200
        
    except Exception as e:
        import traceback
        with open('update_order_error.log', 'w') as f:
            f.write(traceback.format_exc())
        return jsonify({"status": "error", "message": str(e)}), 500
