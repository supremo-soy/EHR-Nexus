from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

requests_bp = Blueprint('requests', __name__)
db = firestore.client()

@requests_bp.route('/', methods=['GET'])
@requires_auth
def get_requests():
    """Retrieve record requests."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        requests_ref = db.collection('requests')
        if role == 'Patient':
            docs = requests_ref.where('patientId', '==', uid).stream()
        else:
            docs = requests_ref.stream()
            
        requests_list = []
        for doc in docs:
            req_data = doc.to_dict()
            req_data['id'] = doc.id
            requests_list.append(req_data)
        
        # Sort by timestamp if exists
        requests_list.sort(key=lambda x: x.get('created_at', 0).timestamp() if hasattr(x.get('created_at'), 'timestamp') else 0, reverse=True)
            
        return jsonify(requests_list), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@requests_bp.route('/', methods=['POST'])
@requires_auth
def create_request():
    """Create a new record request."""
    try:
        data = request.json
        required_fields = ['patient', 'type', 'date']
        if not all(k in data for k in required_fields):
            return jsonify({"status": "error", "message": "Missing required fields"}), 400
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')
        
        # Determine patient ID link
        patient_id = uid if role == 'Patient' else data.get('patientId', uid)

        new_request = {
            "patient": data['patient'],
            "patientId": patient_id,
            "type": data['type'],
            "reason": data.get('reason', ''),
            "date": data['date'],
            "status": data.get('status', 'Pending Review'),
            "fileUrl": data.get('fileUrl', ''),
            "fileName": data.get('fileName', ''),
            "fileType": data.get('fileType', ''),
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = db.collection('requests').add(new_request)
        new_request['id'] = doc_ref.id
        
        # If this is a Lab Report with an uploaded file, forward to Laboratory Management
        if data.get('type') == 'Lab Report' and data.get('fileUrl'):
            current_date = datetime.datetime.now().strftime("%b %d, %Y")
            file_name = data.get('fileName') or 'Patient_Lab_Report'
            clean_test = f"Lab Report: {file_name.rsplit('.', 1)[0].replace('_', ' ').replace('-', ' ')}"
            lab_type = 'pdf' if file_name.lower().endswith('.pdf') else 'image'
            
            new_lab = {
                "patient": data['patient'],
                "patientId": patient_id,
                "test": clean_test,
                "type": lab_type,
                "status": "Pending OCR",
                "approvalStatus": "Pending Approval",
                "date": current_date,
                "fileUrl": data.get('fileUrl', ''),
                "fileName": file_name,
                "biomarkers": [],
                "impression": "",
                "rawText": "",
                "source": "patient_upload",
                "requestId": doc_ref.id,
                "created_at": firestore.SERVER_TIMESTAMP
            }
            _, lab_ref = db.collection('laboratory').add(new_lab)
            new_request['labId'] = lab_ref.id
            doc_ref.update({"labId": lab_ref.id})
        
        response_data = new_request.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_REQUEST', f"requests/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "request": response_data
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@requests_bp.route('/<request_id>', methods=['PUT'])
@requires_auth
@requires_role(['Secretary', 'Administrator', 'Doctor'])
def update_request(request_id):
    """Update record request status."""
    try:
        data = request.json
        doc_ref = db.collection('requests').document(request_id)
        if doc_ref.get().exists:
            doc_ref.update(data)
            
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            log_action(uid, user.get('email'), user.get('role'), 'UPDATE_REQUEST', f"requests/{request_id}")
            
            return jsonify({"status": "success", "message": "Request updated"}), 200
        else:
            return jsonify({"status": "error", "message": "Request not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
