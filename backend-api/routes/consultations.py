from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role
from utils.audit import log_action
from utils.validators import validate_schema

consultations_bp = Blueprint('consultations', __name__)
db = firestore.client()

@consultations_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_consultations(patient_id):
    """Retrieve consultation history for a specific patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        if role == 'Patient' and patient_id != uid:
            return jsonify({"status": "error", "message": "Unauthorized: Cannot access other patients' data"}), 403

        # Resolve all possible patient IDs for this user:
        # Orders and consultations may be stored with the Firestore patients doc ID,
        # which may differ from the Firebase auth UID.
        patient_ids = set([patient_id, uid])

        email = user.get('email', '')
        if email:
            by_email = db.collection('patients').where('email', '==', email).stream()
            for pdoc in by_email:
                patient_ids.add(pdoc.id)

        by_uid_field = db.collection('patients').where('uid', '==', uid).stream()
        for pdoc in by_uid_field:
            patient_ids.add(pdoc.id)

        direct_doc = db.collection('patients').document(uid).get()
        if direct_doc.exists:
            patient_ids.add(direct_doc.id)

        # Fetch consultations matching any of the resolved patient IDs
        consultations = []
        seen_ids = set()
        for pid in patient_ids:
            pid_docs = db.collection('consultations').where('patientId', '==', pid).stream()
            for doc in pid_docs:
                if doc.id not in seen_ids:
                    seen_ids.add(doc.id)
                    cons_data = doc.to_dict()
                    cons_data['id'] = doc.id
                    consultations.append(cons_data)

        # Sort descending by date
        consultations.sort(
            key=lambda x: x.get('date', 0).timestamp() if hasattr(x.get('date'), 'timestamp') else 0,
            reverse=True
        )

        log_action(uid, user.get('email'), role, 'READ_CONSULTATIONS', f"consultations?patientId={patient_id}")

        return jsonify(consultations), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@consultations_bp.route('/history', methods=['GET'])
@requires_auth
@requires_role(['Doctor'])
def get_doctor_consultations():
    """Retrieve all completed consultations for the logged-in doctor."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        # Optional date filters
        start_date = request.args.get('startDate')
        end_date = request.args.get('endDate')

        # Include doctor's consultations plus unassigned/clinic consultations
        docs_assigned = list(db.collection('consultations').where('doctorId', '==', uid).stream())
        docs_all = list(db.collection('consultations').stream())
        docs_unassigned = [d for d in docs_all if not d.to_dict().get('doctorId') or d.to_dict().get('doctorId') in ['unknown', 'None', '']]
        
        seen_ids = set()
        docs = []
        for doc in docs_assigned + docs_unassigned:
            if doc.id not in seen_ids:
                seen_ids.add(doc.id)
                docs.append(doc)
            
        consultations = []
        for doc in docs:
            cons_data = doc.to_dict()
            cons_data['id'] = doc.id
            
            # Fetch patient details to enrich the response
            patient_id = cons_data.get('patientId')
            if patient_id:
                patient_doc = db.collection('patients').document(patient_id).get()
                if patient_doc.exists:
                    p_data = patient_doc.to_dict()
                    cons_data['patient'] = {
                        'name': p_data.get('name', 'Unknown Patient'),
                        'gender': p_data.get('gender', 'Unknown'),
                        'age': p_data.get('age', 'Unknown')
                    }
            
            # Filter by date if provided (assuming string date in ISO format or timestamp)
            # A more robust date filtering could be added here
            
            consultations.append(cons_data)
            
        # Sort in memory descending by date
        consultations.sort(key=lambda x: x.get('date', 0).timestamp() if hasattr(x.get('date'), 'timestamp') else 0, reverse=True)
            
        log_action(uid, user.get('email'), role, 'READ_DOCTOR_CONSULTATIONS', f"consultations/history")
            
        return jsonify(consultations), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@consultations_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def create_consultation():
    """Create a new consultation SOAP note."""
    try:
        data = request.json
        
        is_valid, error_msg = validate_schema(
            data=data,
            required_fields=['patientId', 'soap'],
            type_map={
                'patientId': str,
                'soap': {
                    'subjective': str,
                    'objective': str,
                    'assessment': str,
                    'plan': str
                }
            }
        )
        if not is_valid:
            return jsonify({"status": "error", "message": error_msg}), 400
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
            
        new_consultation = {
            "patientId": data['patientId'],
            "doctorId": data.get('doctorId', uid),
            "date": data.get('date', firestore.SERVER_TIMESTAMP),
            "status": data.get('status', 'Draft'),
            "finalDiagnosis": data.get('finalDiagnosis', ''),
            "aiData": data.get('aiData', {}),
            "soap": data.get('soap', {
                "subjective": "",
                "objective": "",
                "assessment": "",
                "plan": ""
            }),
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = db.collection('consultations').add(new_consultation)
        new_consultation['id'] = doc_ref.id
        
        response_data = new_consultation.copy()
        response_data.pop('created_at', None)
        if 'date' in response_data and type(response_data['date']).__name__ == 'Sentinel':
            response_data.pop('date', None)
            
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_CONSULTATION', f"consultations/{doc_ref.id}")
            
        # Targeted appointment completion: complete only the specific encounter appointment or today's appointment with this physician
        try:
            target_app_id = data.get('appointmentId')
            if target_app_id:
                app_doc = db.collection('appointments').document(target_app_id).get()
                if app_doc.exists and app_doc.to_dict().get('status') in ['pending', 'confirmed']:
                    app_doc.reference.update({"status": "completed"})
            else:
                from datetime import datetime
                today_str = datetime.now().strftime("%Y-%m-%d")
                appointments_ref = db.collection('appointments')\
                    .where('patientId', '==', data['patientId'])\
                    .where('doctorId', '==', uid)\
                    .where('date', '==', today_str).stream()
                for app_doc in appointments_ref:
                    app_data = app_doc.to_dict()
                    if app_data.get('status') in ['pending', 'confirmed']:
                        app_doc.reference.update({"status": "completed"})
        except Exception as e:
            print(f"Failed to targeted-complete appointment: {e}")
            
        # Automatically update the patient's last visit
        try:
            from datetime import datetime
            db.collection('patients').document(data['patientId']).update({
                "lastVisit": datetime.now().strftime("%Y-%m-%d")
            })
        except Exception as e:
            print(f"Failed to update patient lastVisit: {e}")

        return jsonify({
            "status": "success",
            "consultation": response_data
        }), 201
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@consultations_bp.route('/<consultation_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor'])
def update_consultation(consultation_id):
    """Update an existing consultation SOAP note."""
    try:
        data = request.json
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))

        doc_ref = db.collection('consultations').document(consultation_id)
        doc = doc_ref.get()

        if not doc.exists:
            return jsonify({"status": "error", "message": "Consultation not found"}), 404

        cons_data = doc.to_dict()
        if cons_data.get('doctorId') != uid:
            return jsonify({"status": "error", "message": "Unauthorized to edit this consultation"}), 403

        # HIPAA Immutability: If consultation is already finalized, prevent overwriting SOAP notes
        if cons_data.get('status') == 'Finalized':
            if 'addendum' in data and data['addendum'].strip():
                new_addendum = {
                    "text": data['addendum'].strip(),
                    "authorId": uid,
                    "authorName": user.get('name', 'Doctor'),
                    "timestamp": datetime.datetime.utcnow().isoformat()
                }
                existing_addenda = cons_data.get('addenda', [])
                existing_addenda.append(new_addendum)
                doc_ref.update({
                    "addenda": existing_addenda,
                    "updated_at": firestore.SERVER_TIMESTAMP
                })
                log_action(uid, user.get('email'), user.get('role'), 'ADDENDUM_CONSULTATION', f"consultations/{consultation_id}")
                return jsonify({
                    "status": "success",
                    "message": "Clinical addendum recorded successfully"
                }), 200
            
            return jsonify({
                "status": "error",
                "message": "Finalized legal medical records cannot be overwritten. Please append a signed addendum."
            }), 400

        update_data = {
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        if 'soap' in data:
            update_data['soap'] = data['soap']
        if 'status' in data:
            update_data['status'] = data['status']
        if 'finalDiagnosis' in data:
            update_data['finalDiagnosis'] = data['finalDiagnosis']
        if 'aiData' in data:
            update_data['aiData'] = data['aiData']
            
        doc_ref.update(update_data)
        
        log_action(uid, user.get('email'), user.get('role'), 'UPDATE_CONSULTATION', f"consultations/{consultation_id}")

        return jsonify({
            "status": "success",
            "message": "Consultation updated successfully"
        }), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@consultations_bp.route('/<consultation_id>/finalize', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def finalize_consultation(consultation_id):
    """Finalize a consultation."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))

        doc_ref = db.collection('consultations').document(consultation_id)
        doc = doc_ref.get()

        if not doc.exists:
            return jsonify({"status": "error", "message": "Consultation not found"}), 404

        cons_data = doc.to_dict()
        if cons_data.get('doctorId') != uid:
            return jsonify({"status": "error", "message": "Unauthorized to finalize this consultation"}), 403
            
        if cons_data.get('status') == 'Finalized':
            return jsonify({"status": "error", "message": "Consultation is already finalized"}), 400

        # Validate required fields
        soap = cons_data.get('soap', {})
        if not soap.get('subjective') or not soap.get('objective') or not soap.get('assessment') or not soap.get('plan'):
            return jsonify({"status": "error", "message": "All SOAP fields must be completed before finalizing"}), 400
            
        if not cons_data.get('finalDiagnosis'):
            return jsonify({"status": "error", "message": "Final Diagnosis is required before finalizing"}), 400

        update_data = {
            "status": "Finalized",
            "finalizedBy": uid,
            "finalizedAt": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        doc_ref.update(update_data)
        
        log_action(uid, user.get('email'), user.get('role'), 'FINALIZE_CONSULTATION', f"consultations/{consultation_id}")

        return jsonify({
            "status": "success",
            "message": "Consultation finalized successfully"
        }), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500
