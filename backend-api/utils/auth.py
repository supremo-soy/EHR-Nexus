from functools import wraps
from flask import request, jsonify
from firebase_admin import firestore
from firebase_config import verify_token

db = firestore.client()

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return jsonify({"status": "error", "message": "Missing or invalid Authorization header. Expected 'Bearer <token>'"}), 401
            
        token = auth_header.split(" ")[1].strip()
        if not token:
            return jsonify({"status": "error", "message": "Missing token in Authorization header"}), 401
        decoded_token = verify_token(token)
        
        if not decoded_token or isinstance(decoded_token, str):
            return jsonify({"status": "error", "message": "Invalid or expired token"}), 401
            
        uid = decoded_token.get('uid', decoded_token.get('user_id'))
        
        # Check if role is in custom claims, else fetch from Firestore
        role = decoded_token.get('role')
        
        if not role:
            user_doc = db.collection('users').document(uid).get()
            if user_doc.exists:
                role = user_doc.to_dict().get('role', 'Patient')
            else:
                role = 'Patient' # Default
        
        decoded_token['role'] = role
        # Attach the decoded token to the request context
        request.user = decoded_token
        return f(*args, **kwargs)
    return decorated

def requires_role(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_role = getattr(request, 'user', {}).get('role')
            if not user_role or user_role not in allowed_roles:
                return jsonify({"status": "error", "message": "Access denied. Insufficient permissions."}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator
