from functools import wraps
from flask import request, jsonify
from firebase_admin import firestore
from firebase_config import verify_token
from services.access_security import deny, recent_sign_in

db = firestore.client()

# Patient identity links are server-managed; email matching does not grant access.
CLINICAL_READ_ROLES = ['Doctor', 'Administrator']
CLINICAL_ROLES = CLINICAL_READ_ROLES  # Compatibility alias for oversight reads only.
DOCTOR_ROLES = ['Doctor']
STAFF_ROLES = CLINICAL_READ_ROLES + ['Secretary']
# A clinic administrator manages one clinic's accounts and details, sees counts, and never sees patient records.
CLINIC_ADMIN = 'ClinicAdmin'
KNOWN_ROLES = STAFF_ROLES + ['Patient', CLINIC_ADMIN]
# Fail closed: many endpoints are open to every signed-in role, so this role is limited to a list.
CLINIC_ADMIN_BLUEPRINTS = ('clinic', 'account', 'notifications')
CLINIC_ADMIN_ENDPOINTS = ('profile.get_profile',)


def clinic_admin_allowed(endpoint):
    return endpoint in CLINIC_ADMIN_ENDPOINTS or str(endpoint or '').split('.')[0] in CLINIC_ADMIN_BLUEPRINTS

def patient_ids_for(user):
    uid = user.get('uid', user.get('user_id'))
    ids = {uid} if isinstance(uid, str) and uid else set()
    if user.get('role') == 'Patient':
        linked_id = user.get('patientId')
        if isinstance(linked_id, str) and linked_id:
            ids.add(linked_id)
        for doc in db.collection('patients').where('uid', '==', uid).limit(101).stream():
            ids.add(doc.id)
            if len(ids) > 100:
                from services.clinical_contract import ClinicalError
                raise ClinicalError('Patient identity links require administrative review', 409)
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
    if role == 'Doctor' or (role == 'Secretary' and not clinical):
        from services.clinic_registration import patient_clinics, patient_reference_visible
        return patient_reference_visible(db, patient_id, patient_clinics(db, user))
    if role in (CLINICAL_ROLES if clinical else STAFF_ROLES):
        return True
    return role == 'Patient' and patient_id in patient_ids_for(user)

def patient_access_error(patient_id, clinical=True):
    if not can_access_patient(request.user, patient_id, clinical):
        return jsonify({'status': 'error', 'message': 'Access denied to this patient resource'}), 403
    return None

def can_access_task(user, task):
    # Historical ownerless tasks are deliberately inaccessible.
    owned = user.get('role') in CLINICAL_ROLES and bool(task.get('ownerId')) and (
        task['ownerId'] == user.get('uid') or user.get('role') == 'Administrator'
    )
    return owned and (not task.get('patientId') or can_access_patient(user, task['patientId']))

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
        # Re-read permissions so an old JWT cannot preserve a changed role. Read-only page loads may
        # reuse a copy for a few seconds (services.auth_cache); every check below still runs.
        from services import auth_cache
        session_key = request.headers.get('X-Web-Session')
        reuse = auth_cache.cacheable(request.method, request.endpoint)
        cached = auth_cache.get(uid, session_key) if reuse else None
        if not reuse:
            # A change (for example an administrator deactivating someone) drops every copy in this process.
            auth_cache.clear()
        try:
            if cached:
                profile, cached_session = cached
            else:
                user_doc = db.collection('users').document(uid).get()
                profile = user_doc.to_dict() if user_doc.exists else {}
                cached_session = None
        except Exception as error:
            from services import daily_limit
            if daily_limit.exhausted(error):
                return daily_limit.response()
            return jsonify({'status': 'error', 'message': 'Unable to verify account permissions'}), 503
        if profile.get('pendingInvitationId'):
            return deny('Complete the private invitation setup before signing in.', 403, 'pending_invitation')
        if profile.get('isActive', True) is not True:
            return deny('Account is disabled', 403, 'disabled_account')
        request.account_profile = profile
        if decoded_token.get('auth_time') in profile.get('revokedWebAuthTimes', []):
            return deny('This sign-in session was signed out. Sign in again.', 401, 'revoked_session')
        role = profile.get('role', 'Patient')
        if role not in KNOWN_ROLES:
            return deny('Account role is not authorized', 403, 'unsupported_role')
        if role == CLINIC_ADMIN and not clinic_admin_allowed(request.endpoint):
            return deny('Clinic administrators manage clinic accounts only.', 403, 'clinic_admin_scope', role)
        decoded_token['uid'] = uid
        decoded_token['role'] = role
        decoded_token.pop('patientId', None)
        if role == 'Patient' and isinstance(profile.get('patientId'), str):
            decoded_token['patientId'] = profile['patientId']
        # Attach the decoded token to the request context
        request.user = decoded_token
        from services.application_sessions import validate,BOOTSTRAP_ENDPOINTS,SessionError
        if request.endpoint not in BOOTSTRAP_ENDPOINTS:
            try:
                _, session_row = validate(db,uid,decoded_token,profile,session_key,session=cached_session)
                if reuse and not cached:
                    auth_cache.put(uid, session_key, profile, session_row)
            except SessionError as error:
                response=jsonify(status='error',message=str(error),code=error.code)
                response.status_code=401;response.headers['X-Application-Session']=error.code
                return response
            except Exception as error:
                from services import daily_limit
                if daily_limit.exhausted(error):
                    return daily_limit.response()
                return jsonify(status='error',message='Session verification is unavailable. Please retry.'),503
        challenge = recent_sign_in(decoded_token)
        if challenge is not None:
            return challenge
        result = f(*args, **kwargs)
        from services.clinical_permissions import OVERSIGHT_READS
        if role == 'Administrator' and request.method == 'GET' and request.endpoint in OVERSIGHT_READS:
            from flask import current_app
            response = current_app.make_response(result)
            if response.status_code < 300:
                try:
                    from services.clinical_contract import atomic
                    from services.audit_events import event
                    atomic(db, lambda tx: tx.create(db.collection('auditLogs').document(), event(decoded_token, 'READ_CLINICAL_OVERSIGHT', [request.endpoint])))
                except Exception:
                    return jsonify(status='error', message='Oversight audit could not be recorded. Please retry.'), 503
            return response
        return result
    return decorated

def requires_role(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_role = getattr(request, 'user', {}).get('role')
            if not user_role or user_role not in allowed_roles:
                return deny('Access denied. Insufficient permissions.', 403, 'role_not_allowed', user_role)
            return f(*args, **kwargs)
        return decorated_function
    return decorator
