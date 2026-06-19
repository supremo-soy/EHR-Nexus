from flask import Blueprint, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth

doctors_bp = Blueprint('doctors', __name__)
db = firestore.client()

@doctors_bp.route('/', methods=['GET'])
@requires_auth
def get_doctors():
    """Retrieve all active doctors for patient selection."""
    try:
        users_ref = db.collection('users')
        docs = users_ref.where('role', '==', 'Doctor').where('isActive', '==', True).stream()
        
        doctors = []
        for doc in docs:
            doc_data = doc.to_dict()
            doctors.append({
                "id": doc.id,
                "name": doc_data.get('name', 'Unnamed Doctor'),
                "email": doc_data.get('email', '')
            })
            
        return jsonify({
            "status": "success",
            "data": doctors
        }), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500
