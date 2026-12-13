from services.public_errors import expected_error
import base64
from datetime import datetime, timezone
from functools import wraps
from io import BytesIO
import logging
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from services.clinical_contract import atomic, read, object_payload, ClinicalError, canonical_patient_id, patient_input
from services.account_settings import account_view, preferences, session_digest, bounded_text, client_label
from utils.auth import requires_auth, requires_role

account_bp = Blueprint('account', __name__)

def _local_trace(kind):
    # Code locations and exception type only (no message, which may hold clinical data);
    # on this machine only (logs/ is git-ignored) so failures can be diagnosed.
    import sys
    import traceback
    from pathlib import Path
    from flask import current_app, has_app_context
    if 'unittest' in sys.modules or (has_app_context() and current_app.testing):
        return  # test runs never write into the clinic's local log
    try:
        folder = Path(__file__).resolve().parent.parent / 'logs'
        folder.mkdir(exist_ok=True)
        with open(folder / 'account-errors.log', 'a', encoding='utf-8') as handle:
            handle.write('--- ' + datetime.now(timezone.utc).isoformat() + ' ' + kind + chr(10) + ''.join(traceback.format_tb(sys.exc_info()[2])) + chr(10))
    except OSError:
        pass


def errors(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        try: return func(*args, **kwargs)
        except ClinicalError as exc: return expected_error(exc)
        except Exception as exc:
            kind = type(exc).__name__
            logging.getLogger('operations').error('account_operation_failed exception_type=%s', kind)
            _local_trace(kind)
            if kind in ('ResourceExhausted', 'TooManyRequests'):
                return jsonify(status='error', code='DATABASE_QUOTA',
                               message='The clinic database has reached its usage limit for now. Try again later.'), 429
            return jsonify(status='error', message='Account service unavailable. Please reload before retrying.'), 503
    return wrapped

def revision(data, row):
    if type(data.get('expectedRevision')) is not int or data['expectedRevision'] != row.get('settingsRevision', 0):
        raise ClinicalError('Account settings changed. Reload before saving.', 409)

@account_bp.route('', methods=['GET'])
@requires_auth
@errors
def get_account():
    return jsonify(account_view(request.account_profile)), 200

@account_bp.route('', methods=['PUT'])
@requires_auth
@errors
def save_account():
    data = object_payload(request.get_json(silent=True), {'name', 'phone', 'preferences', 'expectedRevision', 'removePhoto'})
    changes = {}
    if 'removePhoto' in data:
        if data['removePhoto'] is not True: raise ClinicalError('Photo removal must be explicitly requested')
        changes['photoDataUrl'] = ''
    if 'name' in data: changes['name'] = bounded_text(data['name'], 'Name', 150, True)
    if 'phone' in data: changes['phone'] = bounded_text(data['phone'], 'Contact number', 40)
    if 'preferences' in data: changes['preferences'] = preferences(data['preferences'])
    db = firestore.client(); ref = db.collection('users').document(request.user['uid'])
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Account not found', 404)
        row = snap.to_dict(); revision(data, row)
        if row.get('isActive', True) is not True or row.get('pendingInvitationId'):
            raise ClinicalError('Account access changed. Sign in again.', 403)
        from services.application_sessions import validate
        validate(db, request.user['uid'], request.user, row, request.headers.get('X-Web-Session'), transaction=tx)
        if 'phone' in changes and changes['phone'] != (row.get('phone') or ''):
            from services.secretary_invitations import national_digits, require_unused_phone
            # Staff numbers stay one per person (patients may share a family phone); the saved digits follow the change.
            if row.get('role') in ('Doctor', 'Secretary', 'ClinicAdmin') and changes['phone']:
                changes['phoneDigits'] = require_unused_phone(db, tx, changes['phone'], request.user['uid'])
            else:
                changes['phoneDigits'] = national_digits(changes['phone']) or None
        patient_ref = None; patient_changes = {}
        if request.user['role'] == 'Patient' and 'phone' in changes:
            pid = row.get('patientId')
            if not pid:
                links = list(db.collection('patients').where(filter=FieldFilter('uid', '==', request.user['uid'])).limit(2).stream(transaction=tx))
                if len(links) > 1: raise ClinicalError('Patient record linkage needs administrative review.', 409)
                pid = links[0].id if links else None
            if pid:
                pid, patient = canonical_patient_id(db, pid, tx)
                patient_changes = patient_input({'contactNumber': changes['phone']}, patient)
                patient_ref = db.collection('patients').document(pid)
        updated = {**changes, 'settingsRevision': row.get('settingsRevision', 0) + 1, 'updated_at': firestore.SERVER_TIMESTAMP}
        if request.user['role'] == 'Patient' and 'phone' in changes: updated.update(contactNumber=changes['phone'], mobileNumber=changes['phone'])
        from services.application_sessions import prepare_timeout_change, session_policy
        session_writes = []
        if 'preferences' in changes:
            active, session_writes = prepare_timeout_change(db, tx, request.user['uid'], row, changes['preferences'])
            if active is not None: updated['activeWebSessions'] = active
        current_key = session_digest(request.user['uid'], request.headers.get('X-Web-Session'))
        current_session = read(db.collection('accountSessions').document(current_key), tx).to_dict() or {}
        for session_ref, fields in session_writes:
            if session_ref.id == current_key: current_session = {**current_session, **fields}
        for session_ref, fields in session_writes: tx.update(session_ref, fields)
        tx.update(ref, updated)
        if patient_ref: tx.update(patient_ref, {**patient_changes, 'updated_at': firestore.SERVER_TIMESTAMP})
        return {'account': account_view({**row, **updated}), 'sessionPolicy': session_policy(current_session, updated['settingsRevision'])}
    return jsonify(atomic(db, update)), 200

@account_bp.route('/photo', methods=['POST'])
@requires_auth
@errors
def upload_photo():
    from PIL import Image, ImageOps, UnidentifiedImageError
    file = request.files.get('file')
    if not file: raise ClinicalError('Choose a profile image')
    raw = file.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024: raise ClinicalError('Profile images must be 2 MB or smaller')
    from services.upload_clearance import scan_inline
    scan_inline(raw)
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ('JPEG', 'PNG', 'WEBP') or image.width * image.height > 16000000: raise ClinicalError('Choose a PNG, JPEG or WebP image under 16 megapixels')
            image = ImageOps.exif_transpose(image)
            image.thumbnail((320, 320)); image = image.convert('RGB')
            output = BytesIO(); image.save(output, format='JPEG', quality=85)
            if len(output.getvalue()) > 100000: raise ClinicalError('Choose a smaller profile image')
            photo = 'data:image/jpeg;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError): raise ClinicalError('The selected image could not be read')
    try: expected = int(request.form.get('expectedRevision', ''))
    except ValueError: raise ClinicalError('Reload account settings before changing the image', 409)
    db = firestore.client(); ref = db.collection('users').document(request.user['uid'])
    def save(tx):
        snap = read(ref, tx); row = snap.to_dict() if snap.exists else {}
        revision({'expectedRevision': expected}, row)
        updated = {'photoDataUrl': photo, 'settingsRevision': row.get('settingsRevision', 0) + 1, 'updated_at': firestore.SERVER_TIMESTAMP}
        tx.update(ref, updated); return account_view({**row, **updated})
    return jsonify(account=atomic(db, save)), 200

@account_bp.route('/sessions', methods=['POST'])
@requires_auth
@errors
def register_session():
    data = object_payload(request.get_json(silent=True), {'sessionKey'})
    from services.application_sessions import register
    return jsonify(register(firestore.client(),request.user,data.get('sessionKey'),client_label(request.headers.get('User-Agent')))),200

@account_bp.route('/sessions', methods=['GET'])
@requires_auth
@errors
def get_sessions():
    uid = request.user['uid']; now = datetime.now(timezone.utc).timestamp()
    current = session_digest(uid, request.headers.get('X-Web-Session')) if request.headers.get('X-Web-Session') else None
    from services.application_sessions import timeouts_disabled, active_lease, future, live_session_identity
    active = request.account_profile.get('activeWebSessions', {})
    disabled = timeouts_disabled(request.account_profile)
    keys = [key for key, expiry in active.items() if future(expiry, now) or disabled and expiry is None][:20]
    db = firestore.client()
    docs = db.get_all([db.collection('accountSessions').document(key) for key in keys]) if keys else []
    sessions = []
    for doc in docs:
        row = doc.to_dict() if doc.exists else {}
        if live_session_identity(uid, request.account_profile, row) and active_lease(row, active.get(doc.id), now, disabled):
            sessions.append({'id': doc.id, 'label': row.get('label', 'Browser'), 'current': doc.id == current, 'lastSeenAt': datetime.fromtimestamp(row['lastSeenAt'], timezone.utc).isoformat()})
    return jsonify(sessions=sorted(sessions, key=lambda item: (not item['current'], item['lastSeenAt']), reverse=False)), 200

@account_bp.route('/sessions/<key>', methods=['DELETE'])
@requires_auth
@errors
def end_session(key):
    if key == 'current': key = session_digest(request.user['uid'], request.headers.get('X-Web-Session'))
    uid = request.user['uid']; db = firestore.client(); user_ref = db.collection('users').document(uid); ref = db.collection('accountSessions').document(key)
    def revoke(tx):
        user = read(user_ref, tx).to_dict() or {}; session = read(ref, tx)
        row = session.to_dict() if session.exists else {}
        if row.get('ownerId') != uid: raise ClinicalError('Browser session not found', 404)
        current = session_digest(uid, request.headers.get('X-Web-Session')) if request.headers.get('X-Web-Session') else None
        times = list(dict.fromkeys([*user.get('revokedWebAuthTimes', []), row['authTime'], *([request.user['auth_time']] if current == key and type(request.user.get('auth_time')) is int else [])]))
        active = dict(user.get('activeWebSessions', {})); active.pop(key, None)
        tx.update(ref, {'revoked': True}); tx.update(user_ref, {'activeWebSessions': active, 'revokedWebAuthTimes': times})
    atomic(db, revoke); return jsonify(status='success'), 200

@account_bp.route('/issues', methods=['POST'])
@requires_auth
@errors
def report_issue():
    data = object_payload(request.get_json(silent=True), {'category', 'description', 'version'})
    if data.get('category') not in ('Interface', 'Loading', 'Account', 'Other'): raise ClinicalError('Choose a problem category')
    description = bounded_text(data.get('description'), 'Problem description', 2000, True)
    db = firestore.client(); ref = db.collection('supportIssues').document()
    atomic(db, lambda tx: tx.create(ref, {'ownerId': request.user['uid'], 'ownerRole': request.user['role'], 'category': data['category'], 'description': description, 'version': bounded_text(data.get('version', ''), 'Version', 40), 'status': 'Open', 'createdAt': datetime.now(timezone.utc).isoformat()}))
    return jsonify(status='success', message='Problem report submitted for administrator review.'), 201

@account_bp.route('/issues', methods=['GET'])
@requires_auth
@requires_role(['Administrator'])
@errors
def get_issues():
    docs = firestore.client().collection('supportIssues').order_by('createdAt', direction=firestore.Query.DESCENDING).limit(100).stream()
    rows = [{'id': doc.id, **{key: doc.to_dict().get(key) for key in ('category', 'description', 'version', 'status', 'createdAt')}} for doc in docs]
    return jsonify(issues=sorted(rows, key=lambda row: row.get('createdAt') or '', reverse=True)[:100]), 200

@account_bp.route('/issues/<key>', methods=['PUT'])
@requires_auth
@requires_role(['Administrator'])
@errors
def resolve_issue(key):
    data = object_payload(request.get_json(silent=True), {'status'})
    if data.get('status') not in ('Open', 'Resolved'): raise ClinicalError('Unsupported report status')
    db = firestore.client(); ref = db.collection('supportIssues').document(key)
    def update(tx):
        if not read(ref, tx).exists: raise ClinicalError('Report not found', 404)
        tx.update(ref, {'status': data['status'], 'reviewedBy': request.user['uid'], 'reviewedAt': firestore.SERVER_TIMESTAMP})
    atomic(db, update); return jsonify(status='success'), 200
