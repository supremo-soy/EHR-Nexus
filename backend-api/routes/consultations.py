from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

consultations_bp = Blueprint('consultations', __name__)
db = firestore.client()

@consultations_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_consultations(patient_id):
    """Retrieve consultation history for a specific patient."""
    try:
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
        if not data or 'patientId' not in data:
            return jsonify({"status": "error", "message": "patientId is required"}), 400
            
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
        if 'date' in response_data and response_data['date'] == firestore.SERVER_TIMESTAMP:
            response_data.pop('date', None)
            
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'CREATE_CONSULTATION', f"consultations/{doc_ref.id}")
            
        # Automatically mark active appointments for this patient as completed
        try:
            appointments_ref = db.collection('appointments').where('patientId', '==', data['patientId']).where('status', 'in', ['pending', 'confirmed']).stream()
            for app_doc in appointments_ref:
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
        return jsonify({"status": "error", "message": str(e)}), 500
