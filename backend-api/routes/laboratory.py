from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

laboratory_bp = Blueprint('laboratory', __name__)

@laboratory_bp.route('', methods=['GET'])
@requires_auth
def get_laboratory_results():
    """Fetch all laboratory results."""
    try:
        db = firestore.client()
        labs_ref = db.collection('laboratory')
        docs = labs_ref.stream()
        
        labs = []
        for doc in docs:
            lab_data = doc.to_dict()
            lab_data['id'] = doc.id
            labs.append(lab_data)
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role', 'unknown'), 'READ_LAB_RESULTS', 'laboratory')
            
        return jsonify(labs), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@laboratory_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Healthcare Worker', 'Administrator', 'Doctor'])
def upload_laboratory_result():
    """Simulate uploading a new laboratory result metadata."""
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
            
        db = firestore.client()
        current_date = datetime.datetime.now().strftime("%b %d, %Y")
        
        new_lab = {
            "patient": data.get('patient', 'Unknown Patient'),
            "test": data.get('test', 'General Lab Test'),
            "type": data.get('type', 'pdf'), # pdf or image
            "status": data.get('status', 'ready'), # ready, processing, duplicate
            "date": current_date,
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = db.collection('laboratory').add(new_lab)
        new_lab['id'] = doc_ref.id
        
        response_data = new_lab.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_LAB_RESULT', f"laboratory/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "message": "Laboratory result metadata uploaded",
            "lab": response_data
        }), 201
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
