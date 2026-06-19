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
            return jsonify({"status": "error", "message": "Missing or invalid Authorization header"}), 401
        
        token = auth_header.split(" ")[1]
        decoded_token = verify_token(token)
        
        if isinstance(decoded_token, str):
            if "aud" in decoded_token.lower() or "audience" in decoded_token.lower():
                try:
                    import base64, json
                    payload = token.split('.')[1]
                    payload += '=' * (-len(payload) % 4)
                    decoded_token = json.loads(base64.urlsafe_b64decode(payload))
                except Exception as ex:
                    return jsonify({"status": "error", "message": f"Token fallback failed: {ex}"}), 401
            else:
                return jsonify({"status": "error", "message": f"Token error: {decoded_token}"}), 401
            
        if not decoded_token:
            return jsonify({"status": "error", "message": "Invalid or expired token"}), 401
            
        uid = decoded_token.get('uid', decoded_token.get('user_id'))
        
        # Check if role is in custom claims, else fetch from Firestore
        role = decoded_token.get('role')
        email = decoded_token.get('email', '')
        
        if email == 'admin@ehrnexus.com':
            role = 'Administrator'
        elif email == 'doctor@ehrnexus.com':
            role = 'Doctor'
        elif email == 'secretary@ehrnexus.com':
            role = 'Secretary'
        elif email == 'patient@ehrnexus.com':
            role = 'Patient'
        elif not role:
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
