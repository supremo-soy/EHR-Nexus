from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role

profile_bp = Blueprint('profile', __name__)

@profile_bp.route('', methods=['GET'])
@profile_bp.route('/', methods=['GET'])
@requires_auth
def get_profile():
    """Fetch the authenticated user's profile."""
    try:
        user = request.user
        uid = user.get('uid')
            
        db = firestore.client()
        user_ref = db.collection('users').document(uid)
        doc = user_ref.get()
        
        profile = None
        if doc.exists:
            profile = doc.to_dict()
            profile['id'] = doc.id
            
        email = user.get('email', '')
        if email == 'admin@ehrnexus.com':
            profile = {"id": uid, "email": email, "role": "Administrator", "name": "System Admin"}
        elif email == 'doctor@ehrnexus.com':
            profile = {"id": uid, "email": email, "role": "Doctor", "name": "Dr. Smith"}
        elif email == 'secretary@ehrnexus.com':
            profile = {"id": uid, "email": email, "role": "Secretary", "name": "Desk Secretary"}
        elif email == 'patient@ehrnexus.com':
            profile = {"id": uid, "email": email, "role": "Patient", "name": "Test Patient"}
            
        if not profile:
            # Return template based on decoded token if document not found
            profile = {
                "id": uid,
                "email": user.get('email'),
                "role": user.get('role', 'Patient'),
                "name": "Unknown User"
            }
            
        return jsonify(profile), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@profile_bp.route('', methods=['POST'])
@profile_bp.route('/', methods=['POST'])
@requires_auth
def update_profile():
    """Update or create the user's profile."""
    try:
        data = request.json
        user = request.user
        uid = user.get('uid')
            
        db = firestore.client()
        user_ref = db.collection('users').document(uid)
        doc = user_ref.get()
        
        profile_data = {
            "email": user.get('email'),
            "role": user.get('role', 'Doctor'),
            "name": data.get('name', 'Unknown User'),
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        # Add other optional fields
        for field in ['specialty', 'license', 'extension', 'phone']:
            if field in data:
                profile_data[field] = data[field]
        
        if doc.exists:
            # Update existing
            user_ref.update(profile_data)
            profile_data['id'] = uid
        else:
            # Create new
            profile_data['created_at'] = firestore.SERVER_TIMESTAMP
            user_ref.set(profile_data)
            profile_data['id'] = uid
            
        response_data = profile_data.copy()
        response_data.pop('created_at', None)
        response_data.pop('updated_at', None)
            
        return jsonify({
            "status": "success",
            "message": "Profile updated successfully",
            "profile": response_data
        }), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
