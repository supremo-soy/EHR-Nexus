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

def clinic_identity(patient):
    return [patient.get(field) for field in ('clinic', 'clinicName', 'clinicId')]


def identity_review_key(patient):
    return fingerprint([clinic_identity(patient), patient.get('name'),
                        patient.get('dob') or patient.get('birthdate'), patient.get('email')])


def patient_invitation_view(row, key):
    return {**view(row, key), 'clinicLink': row.get('clinicLink') is True,
            'identityVerified': bool(row.get('identityReview')),
            'birthDateLocked': row.get('birthDateFailures', 0) >= 5,
            'canVerifyIdentity': row.get('clinicLink') is True and row.get('state') == 'pending'
                                 and row['expiresAt'] > now()}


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
    return {'invitation': patient_invitation_view(snap.to_dict(), key) if snap.exists else None, 'linked': bool(patient.get('uid'))}


def create(db, actor, patient_id):
    config = invitation_mail.configuration()  # Check mail before reserving identity.
    key = fingerprint(['patient-portal', patient_id])
    ref = db.collection('patient_invitations').document(key)
    staff(db, actor)
    _, initial = patient_record(db, patient_id)
    require_patient_clinic(db, actor, initial)
    if initial.get('uid'):
        raise ClinicalError('Patient already has portal access. No identity was changed.', 409)
    initial_email = str(initial.get('email') or '').strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', initial_email) or len(initial_email) > 254:
        raise ClinicalError('Save a valid patient email address first')
    new_uid = 'patient-invite-'+key[:40]
    try:
        account = auth.get_user_by_email(initial_email)
    except auth.UserNotFoundError:
        account = None
    clinic_link = account is not None and account.uid != new_uid
    uid = account.uid if clinic_link else new_uid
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
        if email != initial_email:
            raise ClinicalError('Patient email changed. Refresh before inviting.', 409)
        email_ref = db.collection('patient_invitation_emails').document(fingerprint(email))
        reservation = read(email_ref, tx)
        limit_ref = db.collection('patient_invitation_limits').document(fingerprint([actor['uid'], int(at.timestamp())//3600]))
        limit = read(limit_ref, tx).to_dict() or {}
        if existing.exists:
            row = existing.to_dict()
            if row['email'] != email: raise ClinicalError('Invited email changed. Administrative review is required.', 409)
            return row, False
        if clinic_link:
            profile = read(db.collection('users').document(uid), tx).to_dict() or {}
            if account.disabled or profile.get('role') != 'Patient' or profile.get('isActive', True) is not True or profile.get('pendingInvitationId'):
                raise ClinicalError('This email cannot be linked yet. Confirm the existing patient account is active or contact the administrator.', 409)
        elif reservation.exists:
            raise ClinicalError('This email is reserved for another patient invitation. Complete that invitation first.', 409)
        if limit.get('count', 0) >= 10: raise ClinicalError('Invitation limit reached. Try again next hour.', 429)
        row = {'uid': uid, 'patientId': patient_id, 'email': email, 'name': patient.get('name') or 'Patient',
               'inviterId': actor['uid'], 'state': 'preparing', 'deliveryState': 'not-sent', 'revision': 0,
               'deliveryCount': 0, 'createdAt': at, 'expiresAt': at+timedelta(hours=48)}
        if clinic_link:
            row.update(clinicLink=True, clinic=patient.get('clinicName') or patient.get('clinic') or 'General Clinic',
                       clinicIdentity=clinic_identity(patient))
        tx.create(ref, row)
        if not clinic_link:
            tx.create(email_ref, {'invitationId': key})
        tx.set(limit_ref, {'count': limit.get('count', 0)+1, 'expiresAt': at+timedelta(days=2)})
        audit(tx, db, actor, key, 'CREATE')
        return row, True
    row, fresh = atomic(db, reserve)
    if not fresh: return patient_invitation_view(row, key)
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
        if row.get('clinicLink'):
            raise ClinicalError('The existing patient account is unavailable.', 409) from None
        try: record = auth.create_user(uid=row['uid'], email=row['email'], display_name=row['name'], disabled=False)
        except auth.EmailAlreadyExistsError:
            try:
                record = auth.get_user_by_email(row['email'])
            except auth.UserNotFoundError:
                raise ClinicalError('The existing account could not be confirmed. Refresh and retry.', 409) from None
            row = convert_unsent_invitation(db, actor, ref, key, expected, record)
            expected = row['revision']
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
        if current.get('clinicLink'):
            profile = user.to_dict() or {}
            if profile.get('role') != 'Patient' or profile.get('isActive', True) is not True or profile.get('pendingInvitationId') or current.get('clinicIdentity') != clinic_identity(patient):
                raise ClinicalError('Patient account or clinic changed. Review the invitation.', 409)
        elif user.exists:
            profile = user.to_dict()
            if profile.get('role') != 'Patient' or profile.get('patientId') != current['patientId'] or profile.get('isActive') is not False or profile.get('pendingInvitationId') != key:
                raise ClinicalError('Reserved profile needs administrative review', 409)
        changes = {'state': 'pending', 'deliveryState': 'sending', 'revision': expected+1,
                   'deliverySponsorId': actor['uid'],
                   'deliveryCount': current['deliveryCount']+1, 'lastDeliveryAt': at, 'expiresAt': at+timedelta(hours=48),
                   'tokenHash': fingerprint(token), 'tokenIssuedAt': int(at.timestamp()), 'deliveryLease': lease, 'deliveryLeaseUntil': at+timedelta(minutes=2),
                   'birthDateFailures': 0}  # a new link gets fresh birth-date attempts
        if not user.exists and not current.get('clinicLink'):
            tx.create(user_ref, {'uid': current['uid'], 'email': current['email'], 'name': current['name'], 'role': 'Patient',
                       'patientId': current['patientId'], 'pendingInvitationId': key, 'isActive': False, 'accessRevision': 0})
        tx.update(ref, changes); audit(tx, db, actor, key, 'DELIVERY_CLAIM')
        return {**current, **changes}
    row = atomic(db, claim)
    outcome = 'unconfirmed'
    try:
        proof = {'invitation': key, 'token': token}
        if row.get('clinicLink'):
            proof['clinicLink'] = 'true'
        continuation = config['origin']+'/patient/activate#'+urlencode(proof)
        if row.get('clinicLink'):
            invitation_mail.send_patient_clinic_link(row['email'], continuation, row['clinic'], config)
        else:
            link = auth.generate_password_reset_link(row['email'], auth.ActionCodeSettings(url=continuation))
            direct = invitation_mail.direct_setup_url(link, continuation)
            invitation_mail.send_invitation(row['email'], link, direct, account_kind='patient')
        outcome = 'sent'
    except Exception:
        pass  # Never replay ambiguous SMTP delivery or store the raw proof.
    def finish(tx):
        current = read(ref, tx).to_dict() or {}
        if current.get('deliveryLease') != lease or current.get('state') != 'pending': return current
        changes = {'deliveryState': outcome, 'deliveryLeaseUntil': None, 'revision': current['revision']+1}
        tx.update(ref, changes); audit(tx, db, actor, key, 'DELIVERY_RESULT')
        return {**current, **changes}
    return patient_invitation_view(atomic(db, finish), key)

MAX_BIRTH_DATE_ATTEMPTS = 5


def verify_birth_date(db, key, token, supplied):
    """Before a new portal account is set up, the person must give the birth date on the clinic record.

    Skipped for clinic-link invitations (staff verify identity in person) and for records with no exact
    birth date. Each wrong date is counted; after five the invitation is locked until the clinic resends it.
    """
    ref = db.collection('patient_invitations').document(key)
    def step(tx):
        row = read(ref, tx).to_dict() or {}
        if (row.get('clinicLink') or row.get('state') != 'pending'
                or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token))):
            return 'skip'  # the normal invitation checks decide these cases
        _, patient = patient_record(db, row.get('patientId'), tx)
        expected = str(patient.get('dob') or patient.get('birthdate') or '')[:10]
        if not expected:
            return 'skip'
        failures = row.get('birthDateFailures', 0)
        if failures >= MAX_BIRTH_DATE_ATTEMPTS:
            return 'locked'
        if isinstance(supplied, str) and supplied.strip() == expected:
            return 'ok'
        tx.update(ref, {'birthDateFailures': failures + 1})
        audit(tx, db, {'uid': row.get('uid'), 'role': 'Patient'}, key, 'BIRTH_DATE_MISMATCH')
        return 'locked' if failures + 1 >= MAX_BIRTH_DATE_ATTEMPTS else 'wrong'
    result = atomic(db, step)
    if result == 'locked':
        raise ClinicalError('Too many incorrect birth dates. Ask the clinic to send you a new invitation.', 429)
    if result == 'wrong':
        # 400, not 403: the invitation is still valid, so the page keeps it and the person can correct the date.
        raise ClinicalError('The date of birth does not match the clinic record. Check it and try again.', 400)


def check_setup(db, payload):
    data = object_payload(payload, {'invitationId', 'token', 'birthDate'})
    key = reference(data.get('invitationId'))
    token = data.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        raise ClinicalError('Invitation is expired, changed or unavailable.', 403)
    snap = db.collection('patient_invitations').document(key).get()
    row = snap.to_dict() if snap.exists else {}
    if (row.get('clinicLink') or row.get('state') != 'pending' or row.get('expiresAt', now()) <= now()
            or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token))):
        raise ClinicalError('Invitation is expired, changed or unavailable.', 403)
    verify_birth_date(db, key, token, data.get('birthDate'))
    return {'valid': True}


def convert_unsent_invitation(db, actor, ref, key, expected, account):
    """Recover invitations reserved before existing patient accounts could be linked."""
    def convert(tx):
        staff(db, actor, tx)
        row = read(ref, tx).to_dict() or {}
        if (row.get('revision') != expected or row.get('state') != 'preparing'
                or row.get('clinicLink') or row.get('deliveryCount') != 0 or row.get('tokenHash')):
            raise ClinicalError('Refresh the invitation before retrying.', 409)
        _, patient = patient_record(db, row['patientId'], tx)
        require_patient_clinic(db, actor, patient, tx)
        profile = read(db.collection('users').document(account.uid), tx).to_dict() or {}
        old_profile = read(db.collection('users').document(row['uid']), tx)
        if (account.disabled or account.uid == row['uid'] or old_profile.exists
                or str(account.email or '').lower() != row['email']
                or str(patient.get('email') or '').strip().lower() != row['email'] or patient.get('uid')
                or profile.get('role') != 'Patient' or profile.get('isActive', True) is not True
                or profile.get('pendingInvitationId')):
            raise ClinicalError('An account already uses this email. Ask the administrator to review it.', 409)
        unlinked_identity(db, row['patientId'], account.uid, tx)
        email_ref = db.collection('patient_invitation_emails').document(fingerprint(row['email']))
        reservation = read(email_ref, tx).to_dict() or {}
        changes = {'uid': account.uid, 'clinicLink': True, 'clinicIdentity': clinic_identity(patient),
                   'clinic': patient.get('clinicName') or patient.get('clinic') or 'General Clinic',
                   'revision': expected+1}
        tx.update(ref, changes)
        if reservation.get('invitationId') == key:
            tx.delete(email_ref)
        audit(tx, db, actor, key, 'CONVERT_CLINIC_LINK')
        return {**row, **changes}
    return atomic(db, convert)


def manage(db, actor, patient_id, payload):
    data = object_payload(payload, {'action', 'expectedRevision'})
    if type(data.get('expectedRevision')) is not int: raise ClinicalError('Refresh the invitation before changing it')
    key = fingerprint(['patient-portal', patient_id]); ref = db.collection('patient_invitations').document(key)
    if data.get('action') == 'resend': return send(db, actor, key, data['expectedRevision'])
    if data.get('action') == 'verify-identity':
        def verify(tx):
            staff(db, actor, tx)
            _, patient = patient_record(db, patient_id, tx)
            require_patient_clinic(db, actor, patient, tx)
            row = read(ref, tx).to_dict() or {}
            if (row.get('clinicLink') is not True or row.get('state') != 'pending'
                    or row.get('revision') != data['expectedRevision'] or row['expiresAt'] <= now()
                    or patient.get('uid') or row.get('clinicIdentity') != clinic_identity(patient)
                    or row.get('email') != str(patient.get('email') or '').strip().lower()):
                raise ClinicalError('The invitation changed. Refresh before verifying identity.', 409)
            changes = {'identityReview': identity_review_key(patient), 'identityReviewedBy': actor['uid'],
                       'revision': row['revision']+1}
            tx.update(ref, changes)
            audit(tx, db, actor, key, 'VERIFY_IDENTITY')
            return {**row, **changes}
        return patient_invitation_view(atomic(db, verify), key)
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
    return patient_invitation_view(atomic(db, cancel), key)


def activate(db, decoded, payload):
    data = object_payload(payload, {'invitationId', 'token', 'birthDate'})
    key = reference(data.get('invitationId')); token = data.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token): raise ClinicalError('Invalid invitation', 403)
    verify_birth_date(db, key, token, data.get('birthDate'))
    at = now(); stamp = decoded.get('auth_time'); uid = decoded.get('uid') or decoded.get('user_id')
    document_id(uid, 'Account')
    if type(stamp) is not int or not -10 <= at.timestamp()-stamp <= 300 or decoded.get('firebase', {}).get('sign_in_provider') != 'password':
        raise ClinicalError('Sign in with your newly set password.', 401)
    record = auth.get_user(uid)
    if record.disabled: raise ClinicalError('Account is disabled', 403)
    ref = db.collection('patient_invitations').document(key); user_ref = db.collection('users').document(uid)
    def commit(tx):
        row = read(ref, tx).to_dict() or {}; user = read(user_ref, tx).to_dict() or {}
        if not row or row.get('uid') != uid:
            raise ClinicalError('Invitation is expired, cancelled or changed. Contact the clinic.', 403)
        patient_ref, patient = patient_record(db, row.get('patientId'), tx)
        unlinked_identity(db, row['patientId'], uid, tx)
        inviter = read(db.collection('users').document(row.get('deliverySponsorId') or row.get('inviterId') or 'missing'), tx).to_dict() or {}
        clinic_link = row.get('clinicLink') is True
        identity_matches = (row.get('uid') == uid and row.get('email') == str(decoded.get('email', '')).lower()
                            and row.get('email') == str(record.email).lower() and user.get('role') == 'Patient'
                            and (clinic_link or user.get('patientId') == row.get('patientId')))
        active_account = user.get('isActive', True) is True and not user.get('pendingInvitationId')
        if identity_matches and row.get('state') == 'active' and active_account and (clinic_link or user.get('activatedInvitationId') == key) and patient.get('uid') == uid and hmac.compare_digest(row.get('activationProofHash') or '', fingerprint(token)):
            return 'linked' if clinic_link else 'active'
        valid_profile = active_account if clinic_link else user.get('isActive') is False and user.get('pendingInvitationId') == key
        if (not identity_matches or row.get('state') != 'pending' or row.get('expiresAt', at) <= at
            or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token)) or stamp < row.get('tokenIssuedAt', stamp+20)-10
            or not valid_profile
            or patient.get('uid') or str(patient.get('email', '')).strip().lower() != row.get('email')
            or inviter.get('role') not in STAFF or inviter.get('isActive', True) is not True or inviter.get('pendingInvitationId')):
            raise ClinicalError('Invitation is expired, cancelled or changed. Contact the clinic.', 403)
        if clinic_link:
            reviewer = row.get('identityReviewedBy')
            if not reviewer or row.get('identityReview') != identity_review_key(patient) or row.get('clinicIdentity') != clinic_identity(patient):
                raise ClinicalError('Ask the clinic to verify your identity before connecting this record.', 409)
            reviewer_profile = read(db.collection('users').document(reviewer), tx).to_dict() or {}
            reviewer_actor = {'uid': reviewer, 'role': reviewer_profile.get('role')}
            staff(db, reviewer_actor, tx)
            require_patient_clinic(db, reviewer_actor, patient, tx)
            linked = list(db.collection('patients').where(filter=FieldFilter('uid', '==', uid)).limit(100).stream(transaction=tx))
            if len(linked) >= 99:
                raise ClinicalError('Patient identity links require administrative review.', 409)
            primary = user.get('patientId')
            if primary and all(snapshot.id != primary for snapshot in linked):
                linked.append(read(db.collection('patients').document(primary), tx))
            clinic = {value for value in clinic_identity(patient) if value} or {'General Clinic'}
            for snapshot in linked:
                previous = snapshot.to_dict() or {}
                if previous and not previous.get('mergedInto') and clinic.intersection(
                        {value for value in clinic_identity(previous) if value} or {'General Clinic'}):
                    raise ClinicalError('This account already has a record at this clinic. Ask the clinic to review it.', 409)
        tx.update(ref, {'state': 'active', 'activationProofHash': row['tokenHash'], 'tokenHash': None, 'revision': row['revision']+1, 'activatedAt': at, 'deliveryLease': None})
        if clinic_link:
            tx.update(user_ref, {'lastClinicLinkAt': at})
        else:
            tx.update(user_ref, {'isActive': True, 'pendingInvitationId': None, 'activatedInvitationId': key, 'accessRevision': user.get('accessRevision', 0)+1})
        tx.update(patient_ref, {'uid': uid}); audit(tx, db, {'uid': uid, 'role': 'Patient'}, key, 'LINK_CLINIC' if clinic_link else 'ACTIVATE')
        return 'linked' if clinic_link else 'active'
    return {'state': atomic(db, commit)}
