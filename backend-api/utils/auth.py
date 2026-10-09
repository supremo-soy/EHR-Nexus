from functools import wraps
from flask import request, jsonify
from firebase_admin import firestore
from firebase_config import verify_token

db = firestore.client()

# Staff access remains clinic-wide in the existing single-clinic deployment.
# Patient identity links are server-managed; email matching does not grant access.
CLINICAL_ROLES = ['Doctor', 'Healthcare Worker', 'Administrator']
STAFF_ROLES = CLINICAL_ROLES + ['Secretary']
KNOWN_ROLES = STAFF_ROLES + ['Patient']

def patient_ids_for(user):
    uid = user.get('uid', user.get('user_id'))
    ids = {uid} if isinstance(uid, str) and uid else set()
    if user.get('role') == 'Patient':
        linked_id = user.get('patientId')
        if isinstance(linked_id, str) and linked_id:
            ids.add(linked_id)
        for doc in db.collection('patients').where('uid', '==', uid).stream():
            ids.add(doc.id)
        from services.patient_identity import record_ids
        from services.clinical_contract import ClinicalError
        for pid in tuple(ids):
            try:
                ids.update(record_ids(db, pid))
            except ClinicalError:
                # UID-only accounts may legitimately await clinical registration.
                continue
    return ids

def can_access_patient(user, patient_id, clinical=True):
    if not isinstance(patient_id, str) or not patient_id.strip():
        return False
    role = user.get('role')
    if role in (CLINICAL_ROLES if clinical else STAFF_ROLES):
        return True
    return role == 'Patient' and patient_id in patient_ids_for(user)

def patient_access_error(patient_id, clinical=True):
    if not can_access_patient(request.user, patient_id, clinical):
        return jsonify({'status': 'error', 'message': 'Access denied to this patient resource'}), 403
    return None

def can_access_task(user, task):
    # Historical ownerless tasks are deliberately inaccessible.
    return user.get('role') in CLINICAL_ROLES and bool(task.get('ownerId')) and (
        task['ownerId'] == user.get('uid') or user.get('role') == 'Administrator'
    )

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return jsonify({"status": "error", "message": "Missing or invalid Authorization header. Expected 'Bearer <token>'"}), 401
            
        token = auth_header[len('Bearer '):].strip()
        if not token:
            return jsonify({"status": "error", "message": "Missing token in Authorization header"}), 401
        decoded_token = verify_token(token)
        
        if not decoded_token or isinstance(decoded_token, str):
            return jsonify({"status": "error", "message": "Invalid or expired token"}), 401
            
        uid = decoded_token.get('uid', decoded_token.get('user_id'))
        
        if not isinstance(uid, str) or not uid:
            return jsonify({'status': 'error', 'message': 'Invalid identity'}), 401
        # Re-read permissions so an old JWT cannot preserve a changed role.
        try:
            user_doc = db.collection('users').document(uid).get()
            profile = user_doc.to_dict() if user_doc.exists else {}
        except Exception:
            return jsonify({'status': 'error', 'message': 'Unable to verify account permissions'}), 503
        if profile.get('isActive', True) is not True:
            return jsonify({'status': 'error', 'message': 'Account is disabled'}), 403
        role = profile.get('role', 'Patient')
        if role not in KNOWN_ROLES:
            return jsonify({'status': 'error', 'message': 'Account role is not authorized'}), 403
        decoded_token['uid'] = uid
        decoded_token['role'] = role
        decoded_token.pop('patientId', None)
        if role == 'Patient' and isinstance(profile.get('patientId'), str):
            decoded_token['patientId'] = profile['patientId']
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
