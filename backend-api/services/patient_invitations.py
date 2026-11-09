"""Patient portal invitations. No existing identity is adopted by email matching."""
import hmac
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode
from firebase_admin import auth
from google.cloud.firestore_v1.base_query import FieldFilter
from services import invitation_mail
from services.clinical_contract import ClinicalError, object_payload, document_id, read, atomic
from services.secretary_invitations import fingerprint, now, reference, view
from services.clinic_registration import require_patient_clinic

STAFF = ('Doctor', 'Secretary', 'Administrator')


def staff(db, actor, tx=None):
    profile = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
    if profile.get('role') not in STAFF or profile.get('role') != actor.get('role') or profile.get('isActive', True) is not True or profile.get('pendingInvitationId'):
        raise ClinicalError('Staff access changed. Sign in again.', 403)
    return profile


def patient_record(db, patient_id, tx=None):
    ref = db.collection('patients').document(document_id(patient_id, 'Patient'))
    snap = read(ref, tx)
    row = snap.to_dict() if snap.exists else {}
    if not row or row.get('mergedInto') or row.get('isDeleted') or str(row.get('status', 'Active')).lower() in ('inactive', 'archived'):
        raise ClinicalError('Patient record is unavailable for invitations', 409)
    return ref, row


def unlinked_identity(db, patient_id, reserved_uid, tx):
    linked = db.collection('users').where(filter=FieldFilter('patientId', '==', patient_id)).limit(2).stream(transaction=tx)
    if any(snapshot.id != reserved_uid for snapshot in linked):
        raise ClinicalError('This patient record already has an account link. Administrative review is required.', 409)


def audit(tx, db, actor, key, action):
    from services.audit_events import event
    tx.create(db.collection('auditLogs').document(), event(actor, 'PATIENT_INVITATION_'+action, ['patient_invitations/'+key], action.lower()))


def get(db, actor, patient_id):
    staff(db, actor)
    _, patient = patient_record(db, patient_id)
    require_patient_clinic(db, actor, patient)
    key = fingerprint(['patient-portal', patient_id])
    snap = db.collection('patient_invitations').document(key).get()
    return {'invitation': view(snap.to_dict(), key) if snap.exists else None, 'linked': bool(patient.get('uid'))}


def create(db, actor, patient_id):
    config = invitation_mail.configuration()  # Check mail before reserving identity.
    key = fingerprint(['patient-portal', patient_id])
    ref = db.collection('patient_invitations').document(key)
    uid = 'patient-invite-'+key[:40]
    at = now()
    def reserve(tx):
        staff(db, actor, tx)
        _, patient = patient_record(db, patient_id, tx)
        require_patient_clinic(db, actor, patient, tx)
        unlinked_identity(db, patient_id, uid, tx)
        existing = read(ref, tx)
        if patient.get('uid'): raise ClinicalError('Patient already has portal access. No identity was changed.', 409)
        email = patient.get('email')
        if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email.strip()):
            raise ClinicalError('Save a valid patient email address first')
        email = email.strip().lower()
        email_ref = db.collection('patient_invitation_emails').document(fingerprint(email))
        reservation = read(email_ref, tx)
        limit_ref = db.collection('patient_invitation_limits').document(fingerprint([actor['uid'], int(at.timestamp())//3600]))
        limit = read(limit_ref, tx).to_dict() or {}
        if existing.exists:
            row = existing.to_dict()
            if row['email'] != email: raise ClinicalError('Invited email changed. Administrative review is required.', 409)
            return row, False
        if reservation.exists: raise ClinicalError('This email is reserved for another patient invitation. Administrative review is required.', 409)
        if limit.get('count', 0) >= 10: raise ClinicalError('Invitation limit reached. Try again next hour.', 429)
        row = {'uid': uid, 'patientId': patient_id, 'email': email, 'name': patient.get('name') or 'Patient',
               'inviterId': actor['uid'], 'state': 'preparing', 'deliveryState': 'not-sent', 'revision': 0,
               'deliveryCount': 0, 'createdAt': at, 'expiresAt': at+timedelta(hours=48)}
        tx.create(ref, row); tx.create(email_ref, {'invitationId': key})
        tx.set(limit_ref, {'count': limit.get('count', 0)+1, 'expiresAt': at+timedelta(days=2)})
        audit(tx, db, actor, key, 'CREATE')
        return row, True
    row, fresh = atomic(db, reserve)
    if not fresh: return view(row, key)
    return send(db, actor, key, row['revision'], config)


def send(db, actor, key, expected, config=None):
    config = config or invitation_mail.configuration()
    ref = db.collection('patient_invitations').document(reference(key))
    row = ref.get().to_dict() or {}
    staff(db, actor)
    if row.get('state') not in ('preparing', 'pending'): raise ClinicalError('Invitation cannot be resent', 409)
    _, patient = patient_record(db, row['patientId'])
    require_patient_clinic(db, actor, patient)
    try: record = auth.get_user(row['uid'])
    except auth.UserNotFoundError:
        try: record = auth.create_user(uid=row['uid'], email=row['email'], display_name=row['name'], disabled=False)
        except auth.EmailAlreadyExistsError:
            raise ClinicalError('An account already uses this email. No existing account was changed; contact the administrator.', 409) from None
    if record.disabled or str(record.email).lower() != row['email']: raise ClinicalError('Reserved account needs administrative review', 409)
    token, lease, at = secrets.token_urlsafe(32), secrets.token_hex(16), now()
    user_ref = db.collection('users').document(row['uid'])
    def claim(tx):
        staff(db, actor, tx)
        current = read(ref, tx).to_dict() or {}
        user = read(user_ref, tx)
        _, patient = patient_record(db, current['patientId'], tx)
        require_patient_clinic(db, actor, patient, tx)
        unlinked_identity(db, current['patientId'], current['uid'], tx)
        if patient.get('uid') or str(patient.get('email', '')).strip().lower() != current['email']: raise ClinicalError('Patient identity changed. Reload before proceeding.', 409)
        if current.get('revision') != expected or current.get('state') not in ('preparing', 'pending'):
            raise ClinicalError('Invitation changed. Refresh before retrying.', 409)
        if current.get('deliveryCount', 0) >= 5: raise ClinicalError('Invitation delivery limit reached', 429)
        if current.get('lastDeliveryAt') and (at-current['lastDeliveryAt']).total_seconds() < 60: raise ClinicalError('Wait one minute before resending.', 429)
        if current.get('deliveryLeaseUntil') and current['deliveryLeaseUntil'] > at: raise ClinicalError('Delivery is still being reconciled. Refresh later.', 409)
        if user.exists:
            profile = user.to_dict()
            if profile.get('role') != 'Patient' or profile.get('patientId') != current['patientId'] or profile.get('isActive') is not False or profile.get('pendingInvitationId') != key:
                raise ClinicalError('Reserved profile needs administrative review', 409)
        changes = {'state': 'pending', 'deliveryState': 'sending', 'revision': expected+1,
                   'deliverySponsorId': actor['uid'],
                   'deliveryCount': current['deliveryCount']+1, 'lastDeliveryAt': at, 'expiresAt': at+timedelta(hours=48),
                   'tokenHash': fingerprint(token), 'tokenIssuedAt': int(at.timestamp()), 'deliveryLease': lease, 'deliveryLeaseUntil': at+timedelta(minutes=2)}
        if not user.exists:
            tx.create(user_ref, {'uid': current['uid'], 'email': current['email'], 'name': current['name'], 'role': 'Patient',
                       'patientId': current['patientId'], 'pendingInvitationId': key, 'isActive': False, 'accessRevision': 0})
        tx.update(ref, changes); audit(tx, db, actor, key, 'DELIVERY_CLAIM')
        return {**current, **changes}
    row = atomic(db, claim)
    outcome = 'unconfirmed'
    try:
        continuation = config['origin']+'/patient/activate#'+urlencode({'invitation': key, 'token': token})
        link = auth.generate_password_reset_link(row['email'], auth.ActionCodeSettings(url=continuation))
        invitation_mail.send_invitation(row['email'], link, continuation, account_kind='patient')
        outcome = 'sent'
    except Exception:
        pass  # Never replay ambiguous SMTP delivery or store the raw proof.
    def finish(tx):
        current = read(ref, tx).to_dict() or {}
        if current.get('deliveryLease') != lease or current.get('state') != 'pending': return current
        changes = {'deliveryState': outcome, 'deliveryLeaseUntil': None, 'revision': current['revision']+1}
        tx.update(ref, changes); audit(tx, db, actor, key, 'DELIVERY_RESULT')
        return {**current, **changes}
    return view(atomic(db, finish), key)


def manage(db, actor, patient_id, payload):
    data = object_payload(payload, {'action', 'expectedRevision'})
    if type(data.get('expectedRevision')) is not int: raise ClinicalError('Refresh the invitation before changing it')
    key = fingerprint(['patient-portal', patient_id]); ref = db.collection('patient_invitations').document(key)
    if data.get('action') == 'resend': return send(db, actor, key, data['expectedRevision'])
    if data.get('action') != 'revoke': raise ClinicalError('Choose resend or revoke')
    def cancel(tx):
        staff(db, actor, tx)
        _, patient = patient_record(db, patient_id, tx)
        require_patient_clinic(db, actor, patient, tx)
        row = read(ref, tx).to_dict() or {}
        if row.get('revision') != data['expectedRevision'] or row.get('state') not in ('preparing', 'pending'): raise ClinicalError('Invitation is changed or already closed', 409)
        changes = {'state': 'revoked', 'tokenHash': None, 'deliveryLease': None, 'revision': row['revision']+1}
        tx.update(ref, changes); audit(tx, db, actor, key, 'REVOKE')
        return {**row, **changes}
    return view(atomic(db, cancel), key)


def activate(db, decoded, payload):
    data = object_payload(payload, {'invitationId', 'token'})
    key = reference(data.get('invitationId')); token = data.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token): raise ClinicalError('Invalid invitation', 403)
    at = now(); stamp = decoded.get('auth_time'); uid = decoded.get('uid') or decoded.get('user_id')
    document_id(uid, 'Account')
    if type(stamp) is not int or not -10 <= at.timestamp()-stamp <= 300 or decoded.get('firebase', {}).get('sign_in_provider') != 'password':
        raise ClinicalError('Sign in with your newly set password.', 401)
    record = auth.get_user(uid)
    if record.disabled: raise ClinicalError('Account is disabled', 403)
    ref = db.collection('patient_invitations').document(key); user_ref = db.collection('users').document(uid)
    def commit(tx):
        row = read(ref, tx).to_dict() or {}; user = read(user_ref, tx).to_dict() or {}
        patient_ref, patient = patient_record(db, row.get('patientId'), tx)
        unlinked_identity(db, row['patientId'], uid, tx)
        inviter = read(db.collection('users').document(row.get('deliverySponsorId') or row.get('inviterId') or 'missing'), tx).to_dict() or {}
        identity_matches = (row.get('uid') == uid and row.get('email') == str(decoded.get('email', '')).lower()
                            and row.get('email') == str(record.email).lower() and user.get('role') == 'Patient'
                            and user.get('patientId') == row.get('patientId'))
        if identity_matches and row.get('state') == 'active' and user.get('isActive') is True and user.get('activatedInvitationId') == key and patient.get('uid') == uid and hmac.compare_digest(row.get('activationProofHash') or '', fingerprint(token)):
            return
        if (not identity_matches or row.get('state') != 'pending' or row.get('expiresAt', at) <= at
            or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token)) or stamp < row.get('tokenIssuedAt', stamp+20)-10
            or user.get('isActive') is not False or user.get('pendingInvitationId') != key
            or patient.get('uid') or str(patient.get('email', '')).strip().lower() != row.get('email')
            or inviter.get('role') not in STAFF or inviter.get('isActive', True) is not True or inviter.get('pendingInvitationId')):
            raise ClinicalError('Invitation is expired, cancelled or changed. Contact the clinic.', 403)
        tx.update(ref, {'state': 'active', 'activationProofHash': row['tokenHash'], 'tokenHash': None, 'revision': row['revision']+1, 'activatedAt': at, 'deliveryLease': None})
        tx.update(user_ref, {'isActive': True, 'pendingInvitationId': None, 'activatedInvitationId': key, 'accessRevision': user.get('accessRevision', 0)+1})
        tx.update(patient_ref, {'uid': uid}); audit(tx, db, {'uid': uid, 'role': 'Patient'}, key, 'ACTIVATE')
    atomic(db, commit)
    return {'state': 'active'}
