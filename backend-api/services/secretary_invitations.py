"""Durable clinic invitations (clinic administrators, doctors, secretaries). Raw setup links/tokens never enter storage."""
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from firebase_admin import auth
from services.clinical_contract import ClinicalError, object_payload, text, read, atomic
from services import invitation_mail
from services import clinic_registration as registration

def now(): return datetime.now(timezone.utc)

# A label for what the secretary account holder does at the clinic. It never changes permissions.
POSITIONS = ('secretary', 'receptionist', 'nurse', 'medical-assistant', 'other')

def position_input(value):
    value = value or 'secretary'
    if value not in POSITIONS: raise ClinicalError('Choose a listed position')
    return value

def phone_input(value):
    """A reachable mobile or landline number: 7-15 digits; +, spaces, dashes and brackets allowed."""
    text_value = value.strip() if isinstance(value, str) else ''
    # Same format as the website accepts: optional +, digits and separators, and a short extension.
    number = re.fullmatch(r'(\+?[\d\s().-]+?)(?:\s*(?:ext\.?|x|#)\s*\d{1,6})?', text_value, re.I)
    digits = len(re.sub(r'\D', '', number.group(1))) if number else 0
    if len(text_value) > 40 or not number or not 7 <= digits <= 15:
        raise ClinicalError('Enter your mobile number (7-15 digits).')
    return text_value

def national_digits(phone):
    """One standard form per number: Philippine numbers as 0XXXXXXXXXX, whether typed +63, 63 or 0."""
    digits = re.sub(r'\D', '', str(phone or ''))
    if digits.startswith('63') and len(digits) == 12:
        digits = '0' + digits[2:]
    return digits


def phone_forms(phone):
    """The standard digits and the ways that number is commonly written (for records saved before phoneDigits)."""
    digits = national_digits(phone)
    forms = {str(phone).strip(), digits}
    if digits.startswith('0') and len(digits) == 11:
        local, intl = digits[1:], '63' + digits[1:]
        forms |= {f'{digits[:4]} {digits[4:7]} {digits[7:]}', f'{digits[:4]}-{digits[4:7]}-{digits[7:]}',
                  intl, '+' + intl, f'+63 {local[:3]} {local[3:6]} {local[6:]}', f'+63-{local[:3]}-{local[3:6]}-{local[6:]}',
                  f'+63{local}', f'63 {local[:3]} {local[3:6]} {local[6:]}'}
    return digits, sorted(forms)


def require_unused_phone(db, tx, phone, uid):
    """A mobile number belongs to one person: refuse one already used by another account."""
    digits, forms = phone_forms(phone)
    users = db.collection('users')
    for query in (users.where('phoneDigits', '==', digits), users.where('phone', 'in', forms[:30])):
        for snap in query.limit(10).stream(transaction=tx):
            # Staff numbers are one per person; a patient (perhaps family) may share the number.
            if snap.id != uid and (snap.to_dict() or {}).get('role') != 'Patient':
                raise ClinicalError('This mobile number is already used by another account. Enter your own mobile number.', 409)
    # Doctors waiting for approval keep their number on the invitation until approved.
    invitations = db.collection('doctor_invitations')
    for query in (invitations.where('phoneDigits', '==', digits), invitations.where('phone', 'in', forms[:30])):
        for snap in query.limit(10).stream(transaction=tx):
            waiting = snap.to_dict() or {}
            if waiting.get('state') == 'awaiting-approval' and waiting.get('uid') != uid:
                raise ClinicalError('This mobile number is already used by another account. Enter your own mobile number.', 409)
    return digits

def prc_key(value):
    """A PRC number without spaces, dashes or leading zeros, so the same license compares equal."""
    return re.sub(r'[\s./-]', '', value).upper().lstrip('0') if isinstance(value, str) else ''

def checked_prc(data):
    """The PRC number the clinic administrator checked before inviting, or None. It must be confirmed as checked."""
    if 'prcNumber' not in data and 'prcChecked' not in data:
        return None
    value = data.get('prcNumber').strip() if isinstance(data.get('prcNumber'), str) else ''
    if not re.fullmatch(r'\d{4,10}', prc_key(value)) or len(value) > 20:
        raise ClinicalError('Enter the PRC number as printed on the license (4-10 digits).')
    if data.get('prcChecked') is not True:
        raise ClinicalError('Confirm that you checked the PRC number, or leave it empty and approve the doctor later.')
    return value

def prc_matches(row):
    """True when the doctor entered the number that the inviting clinic administrator checked."""
    return bool(row.get('checkedPrcNumber') and row.get('prcCheckedBy') == row.get('inviterId')
                and prc_key(row['checkedPrcNumber']) == prc_key(row.get('prcNumber')))

def notify_clinic_admin(tx, db, uid, key, revision, title, message):
    from firebase_admin import firestore
    tx.set(db.collection('notifications').document(fingerprint(['doctor-invitation', key, revision])), {
        'recipientId': uid, 'kind': 'doctor-invitation', 'category': 'system', 'title': title, 'message': message,
        'href': '/clinic/doctors', 'read': False, 'timestamp': firestore.SERVER_TIMESTAMP})

def activate_doctor(tx, db, actor, key, row, ref, clinic_ref, clinic_snap, user_ref, user, action, **invitation_changes):
    """Open a doctor account whose license was checked. Every read happened before this."""
    clinic = registration.clinic_view(clinic_snap, key)
    changes = {**invitation_changes, 'state': 'active', 'revision': row['revision']+1, 'activatedAt': now()}
    tx.update(ref, changes)
    clinic_changes = {}
    if clinic_snap.to_dict().get('pendingDoctorInvitation') == key:
        clinic_changes['pendingDoctorInvitation'] = None
    if (clinic_snap.to_dict().get('firstDoctorInvitationId') == key and not clinic_snap.to_dict().get('administratorDoctorId')
            and not clinic_snap.to_dict().get('clinicAdminId')):
        clinic_changes.update(administratorDoctorId=row['uid'], administratorAssignmentEligible=False)
    if clinic_changes: tx.update(clinic_ref, clinic_changes)
    tx.update(user_ref, {'isActive': True, 'pendingInvitationId': None, 'activatedInvitationId': key,
              'accessRevision': user.get('accessRevision', 0)+1, 'specialty': row['specialty'],
              'prcNumber': row['prcNumber'], 'doctorRegistrationReviewed': True,
              **{field: row[field] for field in ('ptrNumber', 'phone', 'signatureUrl') if row.get(field)},
              **({'phoneDigits': national_digits(row['phone'])} if row.get('phone') else {}), 'affiliations': [registration.affiliation(clinic)],
              'managedClinicIds': [clinic['id']]})
    audit(tx, db, actor, key, action, 'active', 'Doctor')
    return {**row, **changes}

def fingerprint(value): return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

COLLECTIONS = {'Doctor': 'doctor_invitations', 'ClinicAdmin': 'clinic_admin_invitations'}

def collection(role):
    return COLLECTIONS.get(role, 'secretary_invitations')

def audit(tx, db, actor, key, action, outcome, role='Secretary'):
    from services.audit_events import event
    tx.create(db.collection('auditLogs').document(), event(actor, role.upper()+'_INVITATION_'+action,
              [collection(role)+'/'+key], outcome))
def reference(value):
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value):
        raise ClinicalError('Invalid invitation reference')
    return value

def clinics(profile):
    values = [a.get('name') for a in profile.get('affiliations', []) if isinstance(a, dict) and isinstance(a.get('name'), str)]
    return values or [profile.get('clinic') or 'General Clinic']

def actor_profile(db, actor, tx=None):
    row = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
    if row.get('role') not in ('Doctor', 'Administrator', 'ClinicAdmin') or row.get('role') != actor.get('role') or row.get('isActive', True) is not True:
        raise ClinicalError('Staff invitation access changed. Sign in again.', 403)
    return row

def owned(db, actor, row, tx=None, role='Secretary'):
    profile = actor_profile(db, actor, tx)
    if actor['role'] == 'ClinicAdmin' and role != 'ClinicAdmin':
        key, clinic = registration.admin_clinic(db, actor, tx)
        if row.get('clinicId') != key if role == 'Doctor' else row.get('clinic') != clinic['name']:
            raise ClinicalError('Invitation is unavailable to this account', 403)
        return profile
    if role in ('Doctor', 'ClinicAdmin'):
        registration.require_admin(db, actor, tx)
    if role == 'Doctor' and row.get('invitedByClinic'):
        raise ClinicalError('The clinic administrator manages this invitation.', 403)
    if profile['role'] != 'Administrator' and row.get('inviterId') != actor['uid']:
        raise ClinicalError('Invitation is unavailable to this account', 403)
    return profile

def view(row, key):
    status = row.get('state', 'needs-review')
    if status == 'pending' and row['expiresAt'] <= now(): status = 'expired'
    return {**{k: row.get(k) for k in ('name', 'email', 'clinic', 'revision', 'deliveryState')},
            **({'position': row.get('position') or 'secretary'} if not row.get('clinicId') and not row.get('soloPractice') else {}),
            'id': key, 'state': status, 'expiresAt': row['expiresAt'].isoformat(),
            'canResend': status in ('pending', 'expired', 'preparing', 'needs-review') and row.get('deliveryCount', 0) < 5,
            'canRevoke': status not in ('active', 'revoked', 'blocked'),
            **({'clinicId': row.get('clinicId'), 'phone': row.get('phone')} if row.get('accountKind') == 'ClinicAdmin' else {}),
            **({'specialty': row.get('specialty'), 'prcNumber': row.get('prcNumber'), 'ptrNumber': row.get('ptrNumber'),
                'phone': row.get('phone'), 'signatureProvided': bool(row.get('signatureUrl')),
                'checkedPrcNumber': row.get('checkedPrcNumber'),
                'practiceAddress': row.get('practiceAddress'), 'practiceContact': row.get('practiceContact')}
               if row.get('clinicId') and row.get('accountKind') != 'ClinicAdmin' else {})}

def create_invitation(db, actor, payload, role='Secretary'):
    is_doctor, is_admin = role == 'Doctor', role == 'ClinicAdmin'
    by_clinic = actor.get('role') == 'ClinicAdmin'
    data = object_payload(payload, {'f_name', 'm_name', 'l_name', 'suffix', 'email', 'idempotencyKey'} |
                          ({'clinicId'} if is_admin else {'prcNumber', 'prcChecked'} if is_doctor else {'position'} if by_clinic else {'clinic', 'position'}))
    profile = actor_profile(db, actor)
    own_key = None
    if is_admin:
        registration.require_admin(db, actor)
        clinic_ref = registration.clinic_ref(db, data.get('clinicId'))
    elif by_clinic:
        own_key, own_clinic = registration.admin_clinic(db, actor)
        clinic_ref = registration.clinic_ref(db, own_key)
    elif is_doctor or actor['role'] != 'Doctor':
        raise ClinicalError('The clinic administrator registers the doctors and secretaries of the clinic.', 403)
    fields = {}
    for field in ('f_name', 'm_name', 'l_name'):
        fields[field] = text(data.get(field, ''), field, field != 'm_name')
        if len(fields[field]) > 150: raise ClinicalError('Names must contain at most 150 characters')
    from services.account_settings import bounded_text
    suffix = bounded_text(data.get('suffix', ''), 'Suffix', 25).strip()
    if suffix:
        fields['suffix'] = suffix
    email = data.get('email')
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email.strip()):
        raise ClinicalError('Enter a valid invitation email address')
    email = email.strip().lower()
    clinic = own_clinic['name'] if by_clinic else data.get('clinic') or clinics(profile)[0]
    if not by_clinic and not is_admin:
        if not isinstance(clinic, str) or clinic not in clinics(profile):
            raise ClinicalError('Choose one of your existing clinics')
        if registration.has_clinic_admin(db, clinic):
            raise ClinicalError('Your clinic administrator registers the secretaries of this clinic.', 403)
    prc = checked_prc(data) if is_doctor else None
    key = data.get('idempotencyKey')
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', key):
        raise ClinicalError('An invitation request key is required')
    if by_clinic and not is_admin:
        from services.subscriptions import require_seat
        # A repeated click is the same invitation and is not a second seat.
        require_seat(db, own_key, own_clinic['name'], role, exclude=fingerprint([actor['uid'], role, key] if is_doctor else [actor['uid'], key]))
    config = invitation_mail.configuration()  # Refuse before any account mutation.
    with_clinic_id = is_doctor or is_admin
    identity = fingerprint([actor['uid'], role, key] if with_clinic_id else [actor['uid'], key]); uid = 'invite-'+identity[:48]
    location = {'clinicId': clinic_ref.id} if with_clinic_id else {'clinic': clinic}
    content = {**fields, 'email': email, **location, **({} if with_clinic_id else {'position': position_input(data.get('position'))}),
               **({'checkedPrcNumber': prc} if prc else {})}
    request_hash = fingerprint(content)
    ref = db.collection(collection(role)).document(identity)
    email_ref = db.collection('secretary_invitation_emails').document(fingerprint(email))
    at = now()
    budget_ref = db.collection('secretary_invitation_limits').document(fingerprint([actor['uid'], int(at.timestamp())//3600]))
    def reserve(tx):
        current_actor = actor_profile(db, actor, tx)
        existing = read(ref, tx); reserved = read(email_ref, tx); budget = read(budget_ref, tx).to_dict() or {}
        if is_admin:
            registration.require_admin(db, actor, tx)
        elif by_clinic:
            if registration.admin_clinic(db, actor, tx)[0] != own_key: raise ClinicalError('Clinic access changed', 403)
        elif clinic not in clinics(current_actor) or registration.has_clinic_admin(db, clinic, tx):
            raise ClinicalError('Clinic access changed', 403)
        if existing.exists:
            old = existing.to_dict()
            if old.get('requestHash') != request_hash: raise ClinicalError('This request key was already used. Refresh before inviting different details.', 409)
            return old, False
        invite_uid = uid
        pending_profile = None
        if reserved.exists:
            if not with_clinic_id:
                raise ClinicalError('This email has an invitation. Refresh invitations or contact the administrator.', 409)
            previous_key = reserved.to_dict().get('invitationId')
            previous = read(db.collection(collection(role)).document(reference(previous_key)), tx).to_dict() or {}
            if previous.get('state') != 'revoked' or previous.get('email') != email:
                raise ClinicalError('This email has an invitation. Refresh invitations or contact the administrator.', 409)
            invite_uid = previous['uid']
            user_ref = db.collection('users').document(invite_uid)
            pending_profile = read(user_ref, tx)
            if pending_profile.exists:
                user = pending_profile.to_dict()
                if user.get('role') != role or user.get('isActive') is not False or user.get('pendingInvitationId') != previous_key:
                    raise ClinicalError('The previous account needs administrator review.', 409)
        if budget.get('count', 0) >= 10: raise ClinicalError('Invitation limit reached. Try again next hour.', 429)
        selected_clinic = clinic
        if with_clinic_id:
            clinic_snap = read(clinic_ref, tx)
            selected_clinic = registration.clinic_view(clinic_snap)['name']
        if is_admin:
            require_no_clinic_admin(db, clinic_snap.to_dict(), tx)
            open_key = clinic_snap.to_dict().get('pendingClinicAdminInvitation')
            opened = read(db.collection(collection(role)).document(open_key), tx).to_dict() or {} if open_key else {}
            if opened.get('state') in ('preparing', 'pending', 'needs-review'):
                raise ClinicalError('This clinic already has an open clinic administrator invitation. Resend or cancel it.', 409)
        row = {**content, 'clinic': selected_clinic, 'name': ' '.join(v for v in fields.values() if v), 'uid': invite_uid, 'inviterId': actor['uid'],
               'requestHash': request_hash, 'state': 'preparing', 'deliveryState': 'not-sent', 'revision': 0,
               'deliveryCount': 0, 'createdAt': at, 'expiresAt': at+timedelta(hours=48)}
        if is_admin: row['accountKind'] = 'ClinicAdmin'
        if by_clinic: row['invitedByClinic'] = True
        if prc: row['prcCheckedBy'] = actor['uid']
        tx.create(ref, row)
        if is_admin:
            tx.update(clinic_ref, {'pendingClinicAdminInvitation': identity})
        tx.set(email_ref, {'invitationId': identity})
        if pending_profile is not None and pending_profile.exists:
            tx.update(user_ref, {**fields, 'name': row['name'], 'clinic': selected_clinic, 'pendingInvitationId': identity,
                                 **({} if with_clinic_id else {'position': content['position']})})
        tx.set(budget_ref, {'count': budget.get('count', 0)+1, 'expiresAt': at+timedelta(days=2)})
        audit(tx, db, actor, identity, 'CREATE', 'preparing', role)
        return row, True
    row, fresh = atomic(db, reserve)
    if not fresh: return view(row, identity)
    try:
        prepare_account(db, actor, identity, role)
        return deliver(db, actor, identity, 0, config, role)
    except ClinicalError: raise
    except Exception:
        raise ClinicalError('Invitation preparation is unconfirmed. Refresh invitations before retrying; use resend for the reserved invitation.', 503) from None

def require_no_clinic_admin(db, clinic, tx):
    current = clinic.get('clinicAdminId')
    if current and (read(db.collection('users').document(current), tx).to_dict() or {}).get('isActive') is True:
        raise ClinicalError('This clinic already has an active clinic administrator.', 409)

def prepare_account(db, actor, key, role='Secretary'):
    ref = db.collection(collection(role)).document(key)
    row = ref.get().to_dict() or {}
    owned(db, actor, row, role=role)
    if row.get('state') not in ('preparing', 'pending', 'needs-review'):
        raise ClinicalError('This invitation cannot prepare an account', 409)
    try: record = auth.get_user(row['uid'])
    except auth.UserNotFoundError:
        try: record = auth.create_user(uid=row['uid'], email=row['email'], display_name=row['name'], disabled=False)
        except auth.EmailAlreadyExistsError:
            def blocked(tx):
                current = read(ref, tx).to_dict() or {}
                if current.get('state') != 'preparing':
                    return
                tx.update(ref, {'state': 'blocked', 'deliveryState': 'existing-account', 'revision': current['revision']+1})
            atomic(db, blocked)
            raise ClinicalError('An account already uses this email. No existing account was changed; contact the administrator.', 409) from None
    if record.email.lower() != row['email'] or record.disabled:
        raise ClinicalError('Reserved account needs administrator review', 409)
    user_ref = db.collection('users').document(row['uid'])
    def persist(tx):
        current = read(ref, tx).to_dict() or {}; user = read(user_ref, tx)
        owned(db, actor, current, tx, role)
        if current.get('state') not in ('preparing', 'pending', 'needs-review'):
            raise ClinicalError('Invitation changed before account preparation', 409)
        if user.exists:
            profile = user.to_dict()
            if profile.get('pendingInvitationId') != key or profile.get('isActive') is not False or profile.get('role') != role:
                raise ClinicalError('Reserved profile needs administrator review', 409)
        else:
            tx.create(user_ref, {k: row[k] for k in ('uid', 'email', 'name', 'f_name', 'm_name', 'l_name', 'clinic', 'suffix') if k in row} | (
                {'position': row.get('position') or 'secretary'} if role == 'Secretary' else {}) | {
                'role': role, 'isActive': False, 'pendingInvitationId': key, 'accessRevision': 0, 'createdAt': row['createdAt']})
    atomic(db, persist)

def deliver(db, actor, key, expected, config=None, role='Secretary'):
    config = config or invitation_mail.configuration()
    ref = db.collection(collection(role)).document(reference(key))
    token = secrets.token_urlsafe(32); lease = secrets.token_hex(16); at = now()
    def claim(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Invitation not found', 404)
        row = snap.to_dict(); owned(db, actor, row, tx, role)
        if row['revision'] != expected: raise ClinicalError('Invitation changed. Refresh before resending.', 409)
        if row['state'] not in ('preparing', 'pending', 'needs-review') or row['deliveryCount'] >= 5:
            raise ClinicalError('Invitation cannot be resent. Contact the administrator.', 409)
        if row.get('lastDeliveryAt') and (at-row['lastDeliveryAt']).total_seconds() < 60:
            raise ClinicalError('Wait one minute before resending this invitation.', 429)
        if row.get('deliveryLeaseUntil') and row['deliveryLeaseUntil'] > at:
            raise ClinicalError('Invitation delivery is still being reconciled. Refresh later.', 409)
        changes = {'state': 'pending', 'deliveryState': 'sending', 'deliveryCount': row['deliveryCount']+1,
                   'revision': expected+1, 'tokenHash': fingerprint(token), 'tokenIssuedAt': int(at.timestamp()),
                   'lastDeliveryAt': at, 'expiresAt': at+timedelta(hours=48), 'deliveryLease': lease,
                   'deliveryLeaseUntil': at+timedelta(minutes=2),
                   # After a change of clinic administrator, the one who resends is the inviter.
                   **({'inviterId': actor['uid']} if actor['role'] == 'ClinicAdmin' else {})}
        tx.update(ref, changes)
        audit(tx, db, actor, key, 'DELIVERY_CLAIM', 'sending', role)
        return {**row, **changes}
    row = atomic(db, claim)
    outcome = 'unconfirmed'
    try:
        path = {'Doctor': '/doctor/activate#', 'ClinicAdmin': '/clinic/activate#'}.get(role, '/staff/activate#')
        continuation = config['origin']+path+urlencode({'invitation': key, 'token': token,
                                                       **({'solo': '1'} if row.get('soloPractice') else {})})
        link = auth.generate_password_reset_link(row['email'], auth.ActionCodeSettings(url=continuation))
        direct = invitation_mail.direct_setup_url(link, continuation)
        if role == 'Doctor':
            invitation_mail.send_invitation(row['email'], link, direct, account_kind='doctor', solo=bool(row.get('soloPractice')))
        elif role == 'ClinicAdmin':
            invitation_mail.send_invitation(row['email'], link, direct, account_kind='clinic')
        else:
            invitation_mail.send_invitation(row['email'], link, direct)
        outcome = 'sent'
    except Exception:
        # SMTP may accept before a lost acknowledgement: never automatically
        # replay mail, persist its URL, or claim a confirmed delivery failure.
        pass
    def finish(tx):
        current = read(ref, tx).to_dict() or {}
        if current.get('deliveryLease') != lease or current.get('state') != 'pending': return current
        changes = {'deliveryState': outcome, 'deliveryLeaseUntil': None, 'revision': current['revision']+1}
        tx.update(ref, changes)
        audit(tx, db, actor, key, 'DELIVERY_RESULT', outcome, role)
        return {**current, **changes}
    try: saved = atomic(db, finish)
    except Exception:
        raise ClinicalError('Invitation delivery is unconfirmed. Refresh its status before resending.', 503) from None
    return view(saved, key)

def check_staff_setup(db, payload, role):
    data = object_payload(payload, {'invitationId', 'token'})
    key = reference(data.get('invitationId'))
    token = data.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        raise ClinicalError('Invitation is expired, changed or unavailable.', 403)
    snap = db.collection(collection(role)).document(key).get()
    row = snap.to_dict() if snap.exists else {}
    if (row.get('state') != 'pending' or row.get('expiresAt', now()) <= now()
            or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token))):
        raise ClinicalError('Invitation is expired, changed or unavailable.', 403)
    return {'valid': True}

def manage(db, actor, key, payload, role='Secretary'):
    data = object_payload(payload, {'action', 'expectedRevision', 'position'})
    if type(data.get('expectedRevision')) is not int or data['expectedRevision'] < 0:
        raise ClinicalError('Refresh invitations and supply expectedRevision')
    action = data.get('action'); ref = db.collection(collection(role)).document(reference(key))
    if action == 'resend':
        snapshot = ref.get()
        if not snapshot.exists: raise ClinicalError('Invitation not found', 404)
        row = snapshot.to_dict(); owned(db, actor, row, role=role)
        if row['revision'] != data['expectedRevision']:
            raise ClinicalError('Invitation changed. Refresh before resending.', 409)
        if actor['role'] == 'ClinicAdmin' and role != 'ClinicAdmin':
            from services.subscriptions import require_seat
            clinic_key, clinic = registration.admin_clinic(db, actor)
            require_seat(db, clinic_key, clinic['name'], role, exclude=key)
        # Preparation is idempotent; a prior lost account-create response does
        # not create a second account. Delivery claim rechecks all permissions.
        prepare_account(db, actor, key, role)
        return deliver(db, actor, key, data['expectedRevision'], role=role)
    if action == 'approve' and role == 'Doctor':
        def approve(tx):
            snap = read(ref, tx)
            if not snap.exists: raise ClinicalError('Invitation not found', 404)
            row = snap.to_dict()
            owned(db, actor, row, tx, role)
            if row.get('state') == 'active':
                return row
            if row['revision'] != data['expectedRevision'] or row.get('state') != 'awaiting-approval':
                raise ClinicalError('Refresh the invitation and review the submitted professional details.', 409)
            clinic_ref = registration.clinic_ref(db, row['clinicId'])
            clinic_snap = read(clinic_ref, tx)
            registration.clinic_view(clinic_snap, key)
            user_ref = db.collection('users').document(row['uid'])
            user = read(user_ref, tx).to_dict() or {}
            if user.get('role') != role or user.get('pendingInvitationId') != key or user.get('isActive') is not False:
                raise ClinicalError('Pending account needs administrator review', 409)
            return activate_doctor(tx, db, actor, key, row, ref, clinic_ref, clinic_snap, user_ref, user, 'APPROVE')
        return view(atomic(db, approve), key)
    if action == 'set-position' and role == 'Secretary':
        position = position_input(data.get('position'))
        def relabel(tx):
            snap = read(ref, tx)
            if not snap.exists: raise ClinicalError('Invitation not found', 404)
            row = snap.to_dict(); owned(db, actor, row, tx, role)
            if row['revision'] != data['expectedRevision']: raise ClinicalError('Invitation changed. Refresh before editing.', 409)
            if row['state'] in ('revoked', 'blocked'): raise ClinicalError('Invitation is closed', 409)
            user_ref = db.collection('users').document(row['uid'])
            user = read(user_ref, tx)
            changes = {'position': position, 'revision': row['revision']+1}
            tx.update(ref, changes)
            if user.exists and (user.to_dict() or {}).get('role') == 'Secretary':
                tx.update(user_ref, {'position': position})
            audit(tx, db, actor, key, 'SET_POSITION', row['state'], role)
            return {**row, **changes}
        return view(atomic(db, relabel), key)
    if action != 'revoke': raise ClinicalError('Choose resend or revoke')
    def cancel(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Invitation not found', 404)
        row = snap.to_dict(); owned(db, actor, row, tx, role)
        if row['revision'] != data['expectedRevision']: raise ClinicalError('Invitation changed. Refresh before cancelling.', 409)
        if row['state'] in ('active', 'revoked', 'blocked'): raise ClinicalError('Invitation is already closed', 409)
        if role == 'Doctor' and row.get('clinicId'):
            clinic_ref = registration.clinic_ref(db, row['clinicId'])
            clinic = read(clinic_ref, tx).to_dict() or {}
            if clinic.get('pendingDoctorInvitation') == key:
                tx.delete(clinic_ref)
        if role == 'ClinicAdmin':
            clinic_ref = registration.clinic_ref(db, row['clinicId'])
            if (read(clinic_ref, tx).to_dict() or {}).get('pendingClinicAdminInvitation') == key:
                tx.update(clinic_ref, {'pendingClinicAdminInvitation': None})
        changes = {'state': 'revoked', 'revision': row['revision']+1, 'tokenHash': None, 'activationProofHash': None, 'deliveryLease': None}
        tx.update(ref, changes)
        audit(tx, db, actor, key, 'REVOKE', 'revoked', role)
        return {**row, **changes}
    return view(atomic(db, cancel), key)

def activate(db, decoded, payload, role='Secretary'):
    is_doctor = role == 'Doctor'
    data = object_payload(payload, {'invitationId', 'token', 'phone'} | ({'specialty', 'prcNumber', 'ptrNumber', 'signatureUrl', 'newClinic'} if is_doctor else set()))
    phone = phone_input(data.get('phone'))
    professional = {}
    contact = {}
    new_clinic = None
    if is_doctor:
        from services.account_settings import bounded_text
        professional = {'specialty': bounded_text(data.get('specialty'), 'Specialty', 150, True),
                        'prcNumber': bounded_text(data.get('prcNumber'), 'PRC number', 60, True),
                        'ptrNumber': bounded_text(data.get('ptrNumber'), 'PTR number', 60, True)}
        # Reachable by the administrator; never printed on documents (they use the clinic's contact).
        contact = {'phone': phone, 'phoneDigits': national_digits(phone)}
        # The signature is needed to sign prescriptions and certificates, so setup collects it.
        from services.doctor_settings import signature
        drawn = signature(data['signatureUrl']) if isinstance(data.get('signatureUrl'), str) and data['signatureUrl'] else ''
        if not drawn:
            raise ClinicalError('Draw your signature. It is needed to sign prescriptions and certificates.')
        contact['signatureUrl'] = drawn
        if 'newClinic' in data:
            new_clinic = registration.clinic_input(data['newClinic'])
    key = reference(data.get('invitationId')); token = data.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token): raise ClinicalError('Invalid invitation', 403)
    at = now(); stamp = decoded.get('auth_time')
    provider = decoded.get('firebase', {})
    if type(stamp) is not int or not -10 <= at.timestamp()-stamp <= 300 or not isinstance(provider, dict) or provider.get('sign_in_provider') != 'password':
        raise ClinicalError('Sign in with your newly set password to activate the invitation.', 401)
    uid = decoded.get('uid') or decoded.get('user_id')
    if not isinstance(uid, str) or not uid or '/' in uid: raise ClinicalError('Invalid invitation identity', 401)
    record = auth.get_user(uid)
    if record.disabled: raise ClinicalError('Account is disabled', 403)
    ref = db.collection(collection(role)).document(key); user_ref = db.collection('users').document(uid)
    def commit(tx):
        snap = read(ref, tx); profile = read(user_ref, tx)
        row = snap.to_dict() if snap.exists else {}; user = profile.to_dict() if profile.exists else {}
        inviter = read(db.collection('users').document(row.get('inviterId') or 'missing'), tx).to_dict() or {}
        if (row.get('state') == 'active' and user.get('isActive') is True and user.get('activatedInvitationId') == key
            and row.get('uid') == uid and row.get('email') == str(decoded.get('email', '')).lower()
            and row.get('email') == str(record.email).lower() and hmac.compare_digest(row.get('activationProofHash') or '', fingerprint(token))):
            return 'active'  # Lost activation acknowledgement: confirm, never activate twice.
        if (is_doctor and row.get('state') == 'awaiting-approval' and user.get('pendingInvitationId') == key
            and row.get('uid') == uid and row.get('email') == str(decoded.get('email', '')).lower()
            and row.get('email') == str(record.email).lower() and hmac.compare_digest(row.get('activationProofHash') or '', fingerprint(token))):
            if any(row.get(field) != value for field, value in professional.items()) or row.get('practiceRequestHash') != (
                    fingerprint(new_clinic) if new_clinic else None):
                raise ClinicalError('Professional details were already submitted. Contact the administrator to correct them.', 409)
            return 'awaiting-approval'
        if (row.get('state') != 'pending' or row.get('expiresAt', at) <= at or row.get('uid') != uid
            or row.get('email') != str(decoded.get('email', '')).lower() or row.get('email') != str(record.email).lower()
            or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token))
            or stamp < row.get('tokenIssuedAt', stamp+20)-10
            or user.get('role') != role or user.get('isActive') is not False or user.get('pendingInvitationId') != key
            or inviter.get('role') not in ('Doctor', 'Administrator', 'ClinicAdmin') or inviter.get('isActive', True) is not True):
            raise ClinicalError('Invitation is expired, changed or unavailable. Ask the clinic for help.', 403)
        phone_digits = require_unused_phone(db, tx, phone, uid) if role in ('Secretary', 'Doctor') else national_digits(phone)
        by_clinic = inviter['role'] == 'ClinicAdmin'
        inviting_clinic = registration.admin_clinic(db, {'uid': row['inviterId'], 'role': 'ClinicAdmin'}, tx) if by_clinic else None
        if role == 'ClinicAdmin':
            registration.require_admin(db, {'uid': row['inviterId'], 'role': 'Administrator'}, tx)
            clinic_ref = registration.clinic_ref(db, row['clinicId'])
            clinic_snap = read(clinic_ref, tx)
            clinic = registration.clinic_view(clinic_snap)
            require_no_clinic_admin(db, clinic_snap.to_dict(), tx)
            # A clinic that registered itself named its administrator's mobile number; setup must use the same one.
            registered = [snap.to_dict() or {} for snap in db.collection('clinic_registrations').where('clinicId', '==', row['clinicId']).limit(5).stream(transaction=tx)]
            # Only the person named in the registration; a replacement administrator has their own number.
            expected = next((item.get('adminPhone') for item in registered if item.get('state') == 'approved' and item.get('adminPhone')
                             and str(item.get('adminEmail') or '').strip().casefold() == str(row.get('email') or '').casefold()), None)
            if expected and national_digits(expected) != national_digits(phone):
                raise ClinicalError('Enter the mobile number you gave when you registered the clinic.')
            from services.subscriptions import subscription_ref, trial_record
            plan_ref = subscription_ref(db, clinic['id'])
            # The free trial starts when the clinic can first use the system.
            starts_trial = clinic_snap.to_dict().get('subscriptionEligible') is True and not read(plan_ref, tx).exists
            if starts_trial: tx.create(plan_ref, trial_record(at))
            tx.update(ref, {'state': 'active', 'phone': phone, 'activationProofHash': row['tokenHash'], 'tokenHash': None,
                            'revision': row['revision']+1, 'activatedAt': at, 'deliveryLease': None})
            tx.update(user_ref, {'isActive': True, 'pendingInvitationId': None, 'activatedInvitationId': key, 'phone': phone, 'phoneDigits': phone_digits,
                                 'accessRevision': user.get('accessRevision', 0)+1, 'clinicAdminOf': clinic['id'], 'clinic': clinic['name']})
            tx.update(clinic_ref, {'clinicAdminId': uid, 'pendingClinicAdminInvitation': None, 'administratorAssignmentEligible': False})
            audit(tx, db, {'uid': uid, 'role': role}, key, 'ACTIVATE', 'active', role)
            return 'active'
        if is_doctor and row.get('checkedPrcNumber') and prc_key(row['checkedPrcNumber']) != prc_key(professional['prcNumber']):
            # The clinic already checked this doctor's PRC number; a different one is a typing mistake or the wrong person.
            # The message never repeats the clinic's number.
            raise ClinicalError('The PRC number does not match the one your clinic entered. Check your PRC ID and enter it again. '
                                'If your number is correct, ask your clinic to send a new invitation with the right PRC number.')
        if is_doctor:
            if by_clinic:
                if inviting_clinic[0] != row.get('clinicId'): raise ClinicalError('The inviting clinic changed. Contact the clinic.', 403)
            else:
                registration.require_admin(db, {'uid': row['inviterId'], 'role': 'Administrator'}, tx)
            clinic_changes = {}
            if bool(new_clinic) != bool(row.get('soloPractice')):
                raise ClinicalError('The clinic details must match the type of invitation.')
            if new_clinic:
                clinic_id = registration.clinic_key(new_clinic)
                clinic_ref = registration.clinic_ref(db, clinic_id)
                if read(clinic_ref, tx).exists:
                    raise ClinicalError('A clinic with this name already exists. Ask the administrator to use the registered clinic.', 409)
                tx.create(clinic_ref, {**new_clinic, 'pendingDoctorInvitation': key, 'firstDoctorInvitationId': key, 'administratorAssignmentEligible': True})
                clinic_changes = {'clinicId': clinic_id, 'clinic': new_clinic['name'],
                                  'practiceRequestHash': fingerprint(new_clinic),
                                  'practiceAddress': new_clinic['address'], 'practiceContact': new_clinic['contact']}
            else:
                clinic_ref = registration.clinic_ref(db, row['clinicId'])
                clinic_snap = read(clinic_ref, tx)
                registration.clinic_view(clinic_snap)
            submitted = {**row, **professional, **contact}
            if by_clinic and not new_clinic and prc_matches(submitted):
                # The license was checked before the invitation, and the doctor entered the same number.
                activate_doctor(tx, db, {'uid': uid, 'role': role}, key, submitted, ref, clinic_ref, clinic_snap, user_ref, user, 'ACTIVATE_CHECKED_PRC',
                                **professional, **contact, activationProofHash=row['tokenHash'], tokenHash=None, deliveryLease=None)
                notify_clinic_admin(tx, db, row['inviterId'], key, row['revision']+1, 'Doctor joined your clinic',
                                    f"{row['name']} finished setup with the PRC number you checked and can now sign in.")
                return 'active'
            tx.update(ref, {**professional, **contact, **clinic_changes, 'state': 'awaiting-approval', 'activationProofHash': row['tokenHash'],
                            'tokenHash': None, 'revision': row['revision']+1, 'deliveryLease': None})
            audit(tx, db, {'uid': uid, 'role': role}, key, 'SUBMIT_PROFILE', 'awaiting-approval', role)
            if by_clinic:
                # A checked PRC number that differs is refused above, so only unchecked numbers reach approval.
                notify_clinic_admin(tx, db, row['inviterId'], key, row['revision']+1, 'Doctor waiting for approval',
                                    f"{row['name']} finished setup. Check the PRC number, then approve.")
            return 'awaiting-approval'
        if row['clinic'] != inviting_clinic[1]['name'] if by_clinic else row['clinic'] not in clinics(inviter): raise ClinicalError('The inviting clinic changed. Contact the administrator.', 403)
        tx.update(ref, {'state': 'active', 'activationProofHash': row['tokenHash'], 'tokenHash': None, 'revision': row['revision']+1, 'activatedAt': at, 'deliveryLease': None})
        tx.update(user_ref, {'isActive': True, 'pendingInvitationId': None, 'activatedInvitationId': key,
                            'accessRevision': user.get('accessRevision', 0)+1, 'phone': phone, 'phoneDigits': phone_digits})
        audit(tx, db, {'uid': uid, 'role': 'Secretary'}, key, 'ACTIVATE', 'active')
        return 'active'
    state = atomic(db, commit)
    if is_doctor:
        return {'state': state, 'message': 'Profile submitted. The clinic administrator must approve access.'
                if state == 'awaiting-approval' else 'Your doctor account is ready. Sign in to continue.'}
    if role == 'ClinicAdmin':
        return {'state': 'active', 'message': 'Your clinic administrator account is ready. Sign in through the main login page.'}
    return {'state': 'active', 'message': 'Your secretary account is ready. Sign in through the main login page.'}

def list_invitations(db, actor, role='Secretary'):
    from services.operations import bounded_rows
    profile = actor_profile(db, actor)
    if actor['role'] == 'ClinicAdmin':
        key, clinic = registration.admin_clinic(db, actor)
        field, value = ('clinicId', key) if role == 'Doctor' else ('clinic', clinic['name'])
        return [view(s.to_dict(), s.id) for s in bounded_rows(db.collection(collection(role)).where(field, '==', value))]
    if role == 'Doctor':
        registration.require_admin(db, actor)
        # Invitations sent before clinics administered themselves. Newer ones belong to the clinic.
        return [view(s.to_dict(), s.id) for s in bounded_rows(db.collection(collection(role))) if not s.to_dict().get('invitedByClinic')]
    query = db.collection(collection(role))
    if profile['role'] != 'Administrator': query = query.where('inviterId', '==', actor['uid'])
    return [view(s.to_dict(), s.id) for s in bounded_rows(query)]
