"""Administrator account management and bounded audit reads."""
import logging
import re
from uuid import uuid4
from services import account_recovery
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from firebase_admin import auth as firebase_auth, firestore
from google.api_core.exceptions import FailedPrecondition
from services.clinical_contract import atomic, read, ClinicalError, clinical_errors, object_payload
from services.operations import bounded_rows
from utils.auth import requires_auth, requires_role, KNOWN_ROLES, CLINIC_ADMIN

admin_bp = Blueprint('admin', __name__)
db = firestore.client()

@admin_bp.route('/clinics', methods=['GET', 'POST'])
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def clinics():
    from services.clinic_registration import create_clinic, list_clinics
    if request.method == 'GET':
        return jsonify(data=list_clinics(db, request.user))
    return jsonify(data=create_clinic(db, request.user, request.get_json(silent=True))), 201

@admin_bp.get('/clinics/<key>')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def clinic_detail(key):
    from services.admin_clinics import detail
    return jsonify(data=detail(db, request.user, key))

@admin_bp.get('/subscription-payments/<payment_id>/receipt')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def subscription_receipt(payment_id):
    from services.clinic_registration import require_admin
    from services.subscription_payments import receipt_response
    require_admin(db, request.user)
    return receipt_response(db, payment_id)

@admin_bp.get('/clinic-registrations')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def clinic_registrations():
    from services.clinic_applications import list_applications
    return jsonify(data=list_applications(db, request.user))

@admin_bp.post('/clinic-registrations/<key>/review')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def review_clinic_registration(key):
    from services.clinic_applications import review
    return jsonify(data=review(db, request.user, key, request.get_json(silent=True)))

@admin_bp.post('/clinics/<key>/administrator')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def invite_clinic_admin(key):
    from services.secretary_invitations import create_invitation
    data = object_payload(request.get_json(silent=True), {'f_name', 'm_name', 'l_name', 'suffix', 'email', 'idempotencyKey'})
    return jsonify(data=create_invitation(db, request.user, {**data, 'clinicId': key}, role=CLINIC_ADMIN)), 201

@admin_bp.post('/clinic-admin-invitations/<key>/actions')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def manage_clinic_admin_invitation(key):
    from services.secretary_invitations import manage
    return jsonify(data=manage(db, request.user, key, request.get_json(silent=True), role=CLINIC_ADMIN))

@admin_bp.get('/subscriptions')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def subscriptions():
    from services.subscriptions import admin_list
    return jsonify(data=admin_list(db, request.user))

@admin_bp.post('/subscriptions/<clinic_id>/actions')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def change_subscription(clinic_id):
    from services.subscriptions import admin_action
    return jsonify(data=admin_action(db, request.user, clinic_id, request.get_json(silent=True)))

@admin_bp.post('/doctors/<uid>/clinics')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def assign_doctor_clinic(uid):
    from services.clinic_registration import add_affiliation
    add_affiliation(db, request.user, uid, request.get_json(silent=True))
    return jsonify(status='success')

@admin_bp.route('/doctor-invitations', methods=['GET', 'POST'])
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def doctor_invitations():
    from services.secretary_invitations import create_invitation, list_invitations
    if request.method == 'GET':
        return jsonify(data=list_invitations(db, request.user, role='Doctor'))
    return jsonify(data=create_invitation(db, request.user, request.get_json(silent=True), role='Doctor')), 201

@admin_bp.post('/doctor-invitations/<key>/actions')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def manage_doctor_invitation(key):
    from services.secretary_invitations import manage
    return jsonify(data=manage(db, request.user, key, request.get_json(silent=True), role='Doctor'))

def user_view(row, uid):
    # Account directories must never return session tokens, signatures or private settings.
    keys = ('name', 'f_name', 'm_name', 'l_name', 'suffix', 'email')
    result = {key: row[key] for key in keys if isinstance(row.get(key), str)}
    result['isActive'] = row.get('isActive', True) is True
    result['role'] = row.get('role', 'Patient')
    stamp = row.get('createdAt')
    result.update(id=uid, createdAt=stamp.isoformat() if hasattr(stamp, 'isoformat') else stamp,
                  accessRevision=row.get('accessRevision', 0), invitationPending=bool(row.get('pendingInvitationId')))
    return result

@admin_bp.get('/users')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def get_users():
    try:
        selected = request.args.get('role')
        if selected and selected not in KNOWN_ROLES and selected != 'retired':
            raise ClinicalError('Choose a supported account role')
        query = db.collection('users')
        if selected and selected != 'retired':
            query = query.where('role', '==', selected)
        docs = bounded_rows(query)
        users = [user_view(doc.to_dict(), doc.id) for doc in docs]
        if selected == 'retired':
            users = [row for row in users if row['role'] not in KNOWN_ROLES]
        users.sort(key=lambda row: (str(row.get('name') or '').casefold(), row['id']))
        return jsonify(status='success', data=users)
    except ClinicalError:
        raise
    except Exception:
        return jsonify(status='error', message='User accounts could not be loaded. Please retry.'), 503

@admin_bp.post('/users')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def create_user():
    data = object_payload(request.get_json(silent=True), {'email', 'password', 'role', 'f_name', 'm_name', 'l_name', 'suffix', 'name', 'clinic', 'idempotencyKey'})
    role = data.get('role')
    if role not in KNOWN_ROLES:
        raise ClinicalError('Select a supported account role')
    if role == 'Doctor':
        raise ClinicalError('Clinic administrators invite the doctors of their clinic.')
    if role == CLINIC_ADMIN:
        raise ClinicalError('Invite a clinic administrator from the clinic list.')
    if role == 'Patient':
        raise ClinicalError('Administrators cannot create patient accounts. Patients register through the patient portal or a clinic invitation.')
    if role == 'Secretary':
        raise ClinicalError('The clinic registers its medical secretaries from its Staff page.')
    email, password = data.get('email'), data.get('password')
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email.strip()):
        raise ClinicalError('Enter a valid email address')
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise ClinicalError('Temporary password must contain 8 to 128 characters')
    names = {}
    for key in ('f_name', 'm_name', 'l_name'):
        value = data.get(key, '')
        if not isinstance(value, str) or len(value.strip()) > 150:
            raise ClinicalError('Name fields must be text of up to 150 characters')
        names[key] = value.strip()
    if not names['f_name'] or not names['l_name']:
        raise ClinicalError('First name and last name are required')
    from services.account_settings import bounded_text
    suffix = bounded_text(data.get('suffix', ''), 'Suffix', 25).strip()
    if suffix:
        names['suffix'] = suffix
    name = ' '.join(value for value in names.values() if value)
    uid = uuid4().hex
    op_id = account_recovery.begin(db, uid, request.user['uid'], 'create')
    try:
        firebase_auth.create_user(uid=uid, email=email.strip(), password=password, display_name=name, disabled=True)
        firebase_auth.set_custom_user_claims(uid, {'role': role})
        row = {**names, 'uid': uid, 'name': name, 'email': email.strip(), 'role': role,
               'creationOperationId': op_id,
               'createdAt': firestore.SERVER_TIMESTAMP, 'isActive': True, 'accessRevision': 0}
        patient = None
        if role == 'Patient':
            from services.clinical_contract import patient_input
            patient = {**patient_input({**names, 'email': email.strip()}, create=True), 'uid': uid,
                       'status': 'Active', 'created_at': firestore.SERVER_TIMESTAMP, 'updated_at': firestore.SERVER_TIMESTAMP}
            row['patientId'] = uid
        def persist(tx):
            account_recovery.assert_primary(db, tx, op_id)
            actor = read(db.collection('users').document(request.user['uid']), tx).to_dict() or {}
            if actor.get('role') != 'Administrator' or actor.get('isActive', True) is not True:
                raise ClinicalError('Administrator access changed. Sign in again.', 403)
            tx.create(db.collection('users').document(uid), row)
            if patient is not None:
                tx.create(db.collection('patients').document(uid), patient)
        atomic(db, persist)
        firebase_auth.update_user(uid, disabled=False)
        account_recovery.complete(db, op_id, 'complete')
        return jsonify(status='success', message='Account created.', data=user_view({**row, 'createdAt': None}, uid)), 201
    except Exception as error:
        try:
            if isinstance(error, (firebase_auth.EmailAlreadyExistsError, firebase_auth.UidAlreadyExistsError)):
                account_recovery.complete(db, op_id, 'compensated')
            else:
                account_recovery.recover(db, op_id)
        except Exception: logging.getLogger('operations').error('admin_account_creation_recovery_pending operation_id=%s', op_id)
        if isinstance(error, ClinicalError): raise
        if isinstance(error, firebase_auth.EmailAlreadyExistsError):
            raise ClinicalError('An account already uses this email address', 409)
        logging.getLogger('operations').error('admin_account_creation_failed exception_type=%s', type(error).__name__)
        return jsonify(status='error', recoveryId=op_id, message='Account creation could not be confirmed. Refresh users and check account recovery before retrying.'), 503

@admin_bp.patch('/users/<uid>')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def update_user(uid):
    data = object_payload(request.get_json(silent=True), {'role', 'isActive', 'expectedRevision'})
    if not any(key in data for key in ('role', 'isActive')):
        raise ClinicalError('No account access change was supplied')
    if 'role' in data and data['role'] not in KNOWN_ROLES:
        raise ClinicalError('Select a supported account role')
    if 'isActive' in data and type(data['isActive']) is not bool:
        raise ClinicalError('isActive must be boolean')
    if 'expectedRevision' in data and (type(data['expectedRevision']) is not int or data['expectedRevision'] < 0):
        raise ClinicalError('Invalid account revision')
    ref = db.collection('users').document(uid)
    snap = ref.get()
    if not snap.exists: raise ClinicalError('User account was not found', 404)
    old = snap.to_dict()
    if old.get('pendingInvitationId'):
        raise ClinicalError('Use the invitation workflow for this pending account; direct activation or role changes are blocked.', 409)
    updates = {key: data[key] for key in ('role', 'isActive') if key in data}
    if updates.get('role') == 'Doctor' and old.get('role') != 'Doctor':
        raise ClinicalError('Doctor access requires clinic registration and professional review.', 409)
    if CLINIC_ADMIN in (updates.get('role'), old.get('role')) and updates.get('role', old.get('role')) != old.get('role'):
        raise ClinicalError('Clinic administrator access follows the clinic invitation and cannot be assigned here.', 409)
    if uid == request.user['uid'] and (updates.get('isActive') is False or updates.get('role', old.get('role')) != old.get('role')):
        raise ClinicalError('You cannot disable or change the role of your own administrator account', 409)
    if updates.get('isActive') is True and updates.get('role', old.get('role')) not in KNOWN_ROLES:
        raise ClinicalError('Assign a supported role before activating this retired account', 409)
    if 'expectedRevision' not in data:
        raise ClinicalError('Refresh users and provide the reviewed account revision before changing access.', 409)
    expected = data['expectedRevision']
    if old.get('accessRevision', 0) != expected:
        raise ClinicalError('This account changed. Refresh users before retrying.', 409)
    return apply_access_change(uid, {**updates, **({'accessDisabledByClinic': None} if old.get('accessDisabledByClinic') else {})}, expected)


def apply_access_change(uid, updates, expected, authorize=None):
    """Change an account's access in Firebase and the database together. `authorize(tx)` replaces the administrator check."""
    ref = db.collection('users').document(uid)
    op_id = account_recovery.begin(db, uid, request.user['uid'], 'update', expected, authorize)
    committed = False
    try:
        firebase_auth.update_user(uid, disabled=True)
        if 'role' in updates:
            record = firebase_auth.get_user(uid)
            claims = record.custom_claims if isinstance(record.custom_claims, dict) else {}
            firebase_auth.set_custom_user_claims(uid, {**claims, 'role': updates['role']})
        def persist(tx):
            account_recovery.assert_primary(db, tx, op_id)
            actor = read(db.collection('users').document(request.user['uid']), tx).to_dict() or {}
            current = read(ref, tx).to_dict() or {}
            if authorize is not None:
                authorize(tx)
            elif actor.get('role') != 'Administrator' or actor.get('isActive', True) is not True:
                raise ClinicalError('Administrator access changed. Sign in again.', 403)
            if not current or current.get('accessRevision', 0) != expected:
                raise ClinicalError('This account changed. Refresh users before retrying.', 409)
            import time
            changed = {**updates, 'accessRevision': expected + 1,'sessionAuthAfter':int(time.time())}
            tx.update(ref, changed)
            return {**current, **changed}
        saved = atomic(db, persist)
        committed = True
        firebase_auth.revoke_refresh_tokens(uid)
        firebase_auth.update_user(uid, disabled=saved.get('isActive', True) is not True)
        account_recovery.complete(db, op_id, 'complete')
        return jsonify(status='success', message='Account access updated.', data=user_view(saved, uid))
    except Exception as error:
        try: account_recovery.recover(db, op_id)
        except Exception: logging.getLogger('operations').error('admin_account_access_recovery_pending operation_id=%s', op_id)
        if isinstance(error, ClinicalError): raise
        logging.getLogger('operations').error('admin_account_update_failed exception_type=%s', type(error).__name__)
        message = 'Access change was saved, but session sign-out could not be confirmed. Refresh users.' if committed else 'Account access could not be updated. Refresh users before retrying.'
        return jsonify(status='error', recoveryId=op_id, message=message), 503


@admin_bp.get('/account-recovery')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def account_recovery_list():
    if request.args: raise ClinicalError('Unsupported recovery filter')
    try: return jsonify(status='success', data=account_recovery.pending(db))
    except ClinicalError: raise
    except Exception:
        return jsonify(status='error', message='Account recovery is unavailable. Check its Firestore index and retry.'), 503


@admin_bp.post('/account-recovery/<operation_id>/reconcile')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def reconcile_account(operation_id):
    from services.clinical_contract import text
    data = object_payload(request.get_json(silent=True), {'expectedRevision', 'reason'})
    if type(data.get('expectedRevision')) is not int or data['expectedRevision'] < 0:
        raise ClinicalError('Refresh recovery status and supply expectedRevision')
    reason = text(data.get('reason'), 'Recovery review reason', True)
    try: state = account_recovery.recover(db, operation_id, request.user['uid'], data['expectedRevision'], reason)
    except ClinicalError: raise
    except Exception:
        return jsonify(status='error', message='Reconciliation could not be confirmed. Refresh recovery status before retrying.'), 503
    return jsonify(status='success', data={'id': operation_id, 'state': state})

def audit_stamp(row):
    stamp = row.get('timestamp')
    try:
        if type(stamp) in (int, float):
            stamp = datetime.fromtimestamp(stamp / 1000 if stamp > 100000000000 else stamp, timezone.utc)
        elif isinstance(stamp, str):
            stamp = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        if isinstance(stamp, datetime):
            return (stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return ''

@admin_bp.post('/audit-exports')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def export_audit_logs():
    """Re-read selected records; never export client-supplied audit content."""
    import csv
    import io
    from services.audit_events import event
    data = object_payload(request.get_json(silent=True), {'ids'})
    ids = data.get('ids')
    if not isinstance(ids,list) or not 1 <= len(ids) <= 100 or any(not isinstance(key,str) or not key or '/' in key or len(key)>200 for key in ids):
        raise ClinicalError('Select between 1 and 100 loaded audit entries')
    ids=list(dict.fromkeys(ids))
    rows=[]
    for key in ids:
        snap=db.collection('auditLogs').document(key).get()
        if not snap.exists: raise ClinicalError('An audit entry is unavailable. Reload before exporting.',409)
        row=snap.to_dict()
        actor_id=row.get('userId') or row.get('actorId')
        actor=db.collection('users').document(actor_id).get() if isinstance(actor_id,str) and actor_id and '/' not in actor_id else None
        actor_row=actor.to_dict() if actor and actor.exists else {}
        labels={'patients':'Patient record','appointments':'Appointment','consultations':'Consultation','laboratory':'Lab report','laboratories':'Lab report','orders':'Clinical order','medications':'Medication','users':'User account','requests':'Document request','ai_feedback_logs':'AI feedback','auditLogs':'Audit record'}
        details=row.get('details') if isinstance(row.get('details'),dict) else {}
        summary=' · '.join(f'{label}: {details[field]}' for field,label in [('count','Records'),('revision','Revision'),('expectedRevision','Previous revision')] if type(details.get(field)) is int and details[field]>=0) or 'Activity recorded'
        rows.append([audit_stamp(row),actor_row.get('name') or 'Account name unavailable',row.get('role',''),row.get('action',''),labels.get(str(row.get('resource','')).split('/')[0],'System activity'),summary])
    def cell(value):
        value=str(value or '')
        return "'"+value if value.lstrip(' \t\r\n\v\f\ufeff\x00').startswith(('=','+','-','@')) else value
    output=io.StringIO(newline=''); writer=csv.writer(output,quoting=csv.QUOTE_ALL)
    writer.writerow(['Timestamp (UTC)','Account','Role','Action','Resource','Details'])
    writer.writerows([[cell(value) for value in row] for row in rows])
    atomic(db, lambda tx: tx.create(db.collection('auditLogs').document(), event(request.user,'AUDIT_EXPORT',['auditLogs'],reason='selected_metadata_export')))
    return jsonify(status='success',csv=output.getvalue(),count=len(rows))

@admin_bp.get('/audit-logs')
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def get_audit_logs():
    if set(request.args) - {'userId', 'action', 'limit'}: raise ClinicalError('Unsupported audit filter')
    try: limit = int(request.args.get('limit', 50))
    except (ValueError, TypeError): raise ClinicalError('Audit limit must be an integer')
    if not 1 <= limit <= 100: raise ClinicalError('Audit limit must be between 1 and 100')
    user_id, action = request.args.get('userId'), request.args.get('action')
    if any(value and len(value) > 200 for value in (user_id, action)):
        raise ClinicalError('Invalid audit filter')
    query = db.collection('auditLogs')
    if user_id: query = query.where('userId', '==', user_id)
    if action: query = query.where('action', '==', action)
    try:
        try: docs = list(query.order_by('timestamp', direction=firestore.Query.DESCENDING).limit(limit).stream())
        except FailedPrecondition as error:
            if 'index' not in str(error).lower(): raise
            docs = bounded_rows(query)
        rows = [{**doc.to_dict(), 'id': doc.id} for doc in docs]
        rows.sort(key=audit_stamp, reverse=True)
        for row in rows: row['timestamp'] = audit_stamp(row) or None
        return jsonify(status='success', data=rows[:limit])
    except ClinicalError: raise
    except Exception:
        return jsonify(status='error', message='Audit logs could not be loaded. Please retry.'), 503
