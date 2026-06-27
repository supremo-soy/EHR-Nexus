from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

medications_bp = Blueprint('medications', __name__)
db = firestore.client()

@medications_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_medications(patient_id):
    """Retrieve active/completed medications for a patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        # Enforce that patient can only see their own medications
        if role == 'Patient' and patient_id != uid:
            return jsonify({"status": "error", "message": "Unauthorized access to these records"}), 403

        meds_ref = db.collection('medications')
        docs = meds_ref.where('patientId', '==', patient_id).stream()
            
        meds_list = []
        for doc in docs:
            med_data = doc.to_dict()
            med_data['id'] = doc.id
            meds_list.append(med_data)
        
        # Sort by timestamp descending
        meds_list.sort(key=lambda x: x.get('created_at', 0).timestamp() if hasattr(x.get('created_at'), 'timestamp') else 0, reverse=True)
            
        log_action(uid, user.get('email'), role, 'READ_MEDICATIONS', f"medications/patient/{patient_id}")
        return jsonify(meds_list), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@medications_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def create_medication():
    """Prescribe a new medication."""
    try:
        data = request.json
        required_fields = ['patientId', 'patientName', 'name', 'dosage', 'frequency']
        if not all(k in data for k in required_fields):
            return jsonify({"status": "error", "message": "Missing required fields"}), 400
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        
        current_date = datetime.datetime.now().strftime("%b %d, %Y")

        new_med = {
            "patientId": data['patientId'],
            "patientName": data['patientName'],
            "name": data['name'],
            "dosage": data['dosage'],
            "frequency": data['frequency'],
            "startDate": data.get('startDate', current_date),
            "refillDate": data.get('refillDate', 'None'),
            "prescribedBy": user.get('name', user.get('email', 'Doctor')),
            "doctorId": uid,
            "status": data.get('status', 'Active'), # Active, Completed, Discontinued
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = db.collection('medications').add(new_med)
        new_med['id'] = doc_ref.id
        
        response_data = new_med.copy()
        response_data.pop('created_at', None)
        
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_MEDICATION', f"medications/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "medication": response_data
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@medications_bp.route('/<med_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def update_medication(med_id):
    """Update a medication prescription (e.g. discontinue or mark completed)."""
    try:
        data = request.json
        doc_ref = db.collection('medications').document(med_id)
        
        if doc_ref.get().exists:
            data['updated_at'] = firestore.SERVER_TIMESTAMP
            doc_ref.update(data)
            
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            log_action(uid, user.get('email'), user.get('role'), 'UPDATE_MEDICATION', f"medications/{med_id}")
            
            return jsonify({"status": "success", "message": "Medication updated successfully"}), 200
        else:
            return jsonify({"status": "error", "message": "Medication not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
