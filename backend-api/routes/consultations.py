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

        # Query by patientId only to avoid needing a composite index in Firestore
        docs = db.collection('consultations').where('patientId', '==', patient_id).stream()
            
        consultations = []
        for doc in docs:
            cons_data = doc.to_dict()
            cons_data['id'] = doc.id
            consultations.append(cons_data)
            
        # Sort in memory descending by date
        # Note: if date is a Timestamp object, we can sort by its seconds
        # If it's missing, default to 0
        consultations.sort(key=lambda x: x.get('date', 0).timestamp() if hasattr(x.get('date'), 'timestamp') else 0, reverse=True)
            
        log_action(uid, user.get('email'), role, 'READ_CONSULTATIONS', f"consultations?patientId={patient_id}")
            
        return jsonify(consultations), 200
    except Exception as e:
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
            
        new_consultation = {
            "patientId": data['patientId'],
            "doctorId": data.get('doctorId', 'unknown'),
            "date": data.get('date', firestore.SERVER_TIMESTAMP),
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
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_CONSULTATION', f"consultations/{doc_ref.id}")
            
        # Automatically mark active appointments for this patient as completed
        try:
            appointments_ref = db.collection('appointments').where('patientId', '==', data['patientId']).stream()
            for app_doc in appointments_ref:
                app_data = app_doc.to_dict()
                if app_data.get('status') in ['pending', 'confirmed']:
                    app_doc.reference.update({"status": "completed"})
        except Exception as e:
            print(f"Failed to auto-complete appointment: {e}")
            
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
