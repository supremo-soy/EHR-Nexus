"""Public clinic registrations, verified by an EHR Nexus administrator.

Anyone may submit one, so a submission creates no account, sends no email and never says whether a
clinic or an email is already known. Only an administrator's approval creates the clinic and invites
its clinic administrator, who proves the email address by opening the invitation.
"""
import re
from datetime import datetime, timezone
from services import clinic_registration as registration
from services import invitation_mail
from services.account_settings import bounded_text
from services.audit_events import event
from services.clinical_contract import ClinicalError, atomic, object_payload, read
from services.operations import bounded_rows
from services.secretary_invitations import create_invitation, fingerprint, phone_input

COLLECTION = 'clinic_registrations'
MAX_WAITING = 200
NAMES = ('f_name', 'm_name', 'l_name')
PERMITS = ('businessPermitNumber', 'dohLicenseNumber')


def email_input(value):
    value = value.strip().lower() if isinstance(value, str) else ''
    if len(value) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value):
        raise ClinicalError('Enter a valid email address for the clinic administrator')
    return value


def permit_input(value, label):
    value = ' '.join(bounded_text(value or '', label, 60).split())
    if value and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ./#-]{2,59}', value):
        raise ClinicalError(f'Enter the {label} as printed on the permit')
    return value


def application_input(payload):
    data = object_payload(payload, {'clinicName', 'address', 'phone', 'email', 'adminEmail', 'adminPhone', 'confirmed', 'idempotencyKey', *NAMES, *PERMITS, 'suffix'})
    clinic = registration.clinic_input({'name': data.get('clinicName'), 'address': data.get('address'),
                                        'phone': data.get('phone', ''), 'email': data.get('email', '')})
    person = {field: ' '.join(bounded_text(data.get(field) or '', label, 150, field != 'm_name').split())
              for field, label in zip(NAMES, ('First name', 'Middle name', 'Last name'))}
    suffix = bounded_text(data.get('suffix', ''), 'Suffix', 25).strip()
    if suffix:
        person['suffix'] = suffix
    permits = {'businessPermitNumber': permit_input(data.get('businessPermitNumber'), 'business permit number'),
               'dohLicenseNumber': permit_input(data.get('dohLicenseNumber'), 'DOH license number')}
    if not any(permits.values()):
        raise ClinicalError('Enter the business permit number or the DOH license number')
    if data.get('confirmed') is not True:
        raise ClinicalError('Confirm that the details are true and that you may register this clinic')
    key = data.get('idempotencyKey')
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', key):
        raise ClinicalError('A registration request key is required')
    admin_email = email_input(data.get('adminEmail'))
    if clinic.get('email') and admin_email and clinic['email'].strip().casefold() == admin_email.strip().casefold():
        # The administrator signs in with their own email; a shared clinic inbox cannot become the account.
        raise ClinicalError("Use a different email for the clinic administrator. It cannot be the same as the clinic's email.")
    return {'clinic': clinic, **person, **permits, 'adminEmail': admin_email,
            'adminPhone': phone_input(data.get('adminPhone'))}, key


def reference(key):
    return key[:10].upper()


def submit(db, payload, address):
    from services.cost_limits import consume
    row, request_key = application_input(payload)
    consume(db, 'address:' + str(address), 'clinic-registration')
    if len(list(db.collection(COLLECTION).where('state', '==', 'pending-review').limit(MAX_WAITING).stream())) >= MAX_WAITING:
        raise ClinicalError('Clinic registration is busy. Please try again later.', 429)
    key = fingerprint(['clinic-registration', request_key])
    ref = db.collection(COLLECTION).document(key)

    def create(tx):
        previous = read(ref, tx)
        if previous.exists:
            if previous.to_dict().get('requestHash') != fingerprint(row):
                raise ClinicalError('This registration was already submitted. Reload the page to register another clinic.', 409)
            return
        tx.create(ref, {**row, 'state': 'pending-review', 'revision': 0, 'requestHash': fingerprint(row), 'submittedAt': datetime.now(timezone.utc)})
    atomic(db, create)
    return {'reference': reference(key)}


def view(key, row, clinic_names=(), emails=()):
    stamp = row.get('submittedAt')
    return {'id': key, 'reference': reference(key), 'state': row['state'], 'revision': row['revision'], 'reason': row.get('reason') or '',
            'clinic': {field: row['clinic'].get(field) or '' for field in ('name', 'address', 'phone', 'email')},
            **{field: row.get(field) or '' for field in (*NAMES, *PERMITS, 'suffix', 'adminEmail', 'adminPhone')},
            'submittedAt': stamp.isoformat() if hasattr(stamp, 'isoformat') else None,
            # For the reviewer only: a clinic of this name exists, or the same email applied more than once.
            'sameClinicName': row['state'] == 'pending-review' and registration.clinic_key(row['clinic']) in clinic_names,
            'repeatedEmail': list(emails).count(row.get('adminEmail')) > 1}


def list_applications(db, actor):
    registration.require_admin(db, actor)
    rows = [(snap.id, snap.to_dict()) for snap in bounded_rows(db.collection(COLLECTION))]
    known = {snap.id for snap in bounded_rows(db.collection('clinics'))}
    emails = [row.get('adminEmail') for _, row in rows if row['state'] == 'pending-review']
    rows.sort(key=lambda item: (item[1]['state'] != 'pending-review', -item[1]['submittedAt'].timestamp()))
    return [view(key, row, known, emails) for key, row in rows]


def review(db, actor, key, payload):
    """Approve (creates the clinic and invites its administrator) or refuse with a reason."""
    data = object_payload(payload, {'action', 'expectedRevision', 'reason'})
    if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{64}', key):
        raise ClinicalError('Registration not found', 404)
    if type(data.get('expectedRevision')) is not int:
        raise ClinicalError('Refresh the registrations before reviewing', 409)
    action = data.get('action')
    if action not in ('approve', 'reject'):
        raise ClinicalError('Choose approve or reject')
    reason = bounded_text(data.get('reason') or '', 'Reason', 500, action == 'reject')
    registration.require_admin(db, actor)
    config = invitation_mail.configuration()  # refuse before any change when email cannot be sent
    ref = db.collection(COLLECTION).document(key)

    def decide(tx):
        registration.require_admin(db, actor, tx)
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Registration not found', 404)
        row = snap.to_dict()
        if row['state'] != 'pending-review' or row['revision'] != data['expectedRevision']:
            raise ClinicalError('This registration was already reviewed. Refresh the list.', 409)
        clinic_id = registration.clinic_key(row['clinic'])
        clinic_ref = registration.clinic_ref(db, clinic_id)
        changes = {'revision': row['revision'] + 1, 'reviewedBy': actor['uid'], 'reviewedAt': datetime.now(timezone.utc)}
        if action == 'reject':
            changes.update(state='rejected', reason=reason)
        else:
            if read(clinic_ref, tx).exists:
                raise ClinicalError('A clinic with this name is already registered. Refuse this registration, or invite an administrator for the existing clinic.', 409)
            changes.update(state='approved', clinicId=clinic_id)
            tx.create(clinic_ref, {**row['clinic'], **{field: row.get(field) or '' for field in PERMITS}, 'registrationId': key, 'subscriptionEligible': True,
                                   'verifiedBy': actor['uid'], 'verifiedAt': changes['reviewedAt']})
        tx.update(ref, changes)
        tx.create(db.collection('auditLogs').document(), event(actor, 'CLINIC_REGISTRATION_' + action.upper(), [ref.path], changes['state']))
        return {**row, **changes}
    row = atomic(db, decide)
    result = view(key, row)
    if action == 'reject':
        try:
            invitation_mail.send_registration_refusal(row['adminEmail'], row['clinic']['name'], reason, config)
            return {**result, 'emailSent': True}
        except Exception:
            return {**result, 'emailSent': False}
    try:
        invitation = create_invitation(db, actor, {**{field: row[field] for field in (*NAMES, 'suffix') if field in row}, 'email': row['adminEmail'], 'clinicId': row['clinicId'],
                                                   'idempotencyKey': 'clinic-registration-' + key[:40]}, role='ClinicAdmin')
        return {**result, 'invitation': invitation}
    except ClinicalError as error:
        # The clinic stays approved; the administrator invites again from the clinic list.
        return {**result, 'invitation': None, 'invitationProblem': str(error)}
