"""What a clinic administrator can see and change: their clinic's details, doctors and secretaries. Never patient records."""
from datetime import datetime, timezone
from firebase_admin import firestore
from services import clinic_registration as registration
from services.audit_events import event
from services.clinical_contract import CLINIC_TZ, ClinicalError, atomic, object_payload, read
from services.operations import bounded_rows
from services.secretary_invitations import fingerprint, reference

REQUESTS = 'clinic_doctor_requests'


def affiliation_names(doctor):
    return [row.get('name') for row in doctor.get('affiliations') or [] if isinstance(row, dict) and row.get('name')]


def works_here(user, key, clinic):
    """A doctor or secretary of this clinic. Older doctor accounts name the clinic without its registry link."""
    if user.get('role') == 'Secretary':
        return user.get('clinic') == clinic['name']
    if user.get('role') != 'Doctor':
        return False
    managed = user.get('managedClinicIds') or []
    if managed:
        return key in managed
    return clinic['name'] in (affiliation_names(user) or [user.get('clinic')])


def other_clinics(user, key, clinic):
    if user.get('role') != 'Doctor':
        return False
    return bool(set(user.get('managedClinicIds') or []) - {key}) or any(name != clinic['name'] for name in affiliation_names(user))


def member_view(uid, user, key, clinic):
    return {'id': uid, 'role': user['role'], 'name': user.get('name') or '', 'email': user.get('email') or '', 'phone': user.get('phone') or '',
            'isActive': user.get('isActive', True) is True, 'invitationPending': bool(user.get('pendingInvitationId')),
            'accessRevision': user.get('accessRevision', 0), 'otherClinics': other_clinics(user, key, clinic),
            'canReactivate': user.get('accessDisabledByClinic') == key,
            **({'specialty': user.get('specialty') or '', 'prcNumber': user.get('prcNumber') or ''} if user['role'] == 'Doctor'
               else {'position': user.get('position') or 'secretary'})}


def team(db, actor):
    key, clinic = registration.admin_clinic(db, actor)
    rows = []
    for role in ('Doctor', 'Secretary'):
        for snap in bounded_rows(db.collection('users').where('role', '==', role)):
            user = snap.to_dict()
            if works_here(user, key, clinic):
                rows.append(member_view(snap.id, user, key, clinic))
    return sorted(rows, key=lambda row: (row['role'], row['name'].casefold()))


def _clinic_patients(db, key, clinic):
    """Patient accounts linked to this clinic's records: {uid: patient record}."""
    clinic_scope = {key, clinic['name']}
    linked = {}
    fields = ['uid', 'name', 'mergedInto', 'clinic', 'clinicId', 'clinicName']
    for field, value in (('clinicId', key), ('clinic', clinic['name']), ('clinicName', clinic['name'])):
        for snap in bounded_rows(db.collection('patients').where(field, '==', value).select(fields)):
            patient = snap.to_dict()
            uid = patient.get('uid')
            if (isinstance(uid, str) and uid and '/' not in uid and not patient.get('mergedInto')
                    and registration.patient_in_clinics(patient, clinic_scope)):
                linked.setdefault(uid, patient)
    return linked


def patient_accounts(db, actor):
    """The clinic's patient accounts: name, email and access only. No record or clinical information."""
    key, clinic = registration.admin_clinic(db, actor)
    linked = _clinic_patients(db, key, clinic)
    # Accounts with a record at another clinic too: switching them off here is refused, so the list says so.
    scope, elsewhere = {key, clinic['name']}, set()
    uids = sorted(linked)
    for start in range(0, len(uids), 30):
        query = db.collection('patients').where('uid', 'in', uids[start:start + 30]).select(['uid', 'mergedInto', 'clinic', 'clinicId', 'clinicName'])
        for snap in bounded_rows(query):
            record = snap.to_dict() or {}
            if not record.get('mergedInto') and not registration.patient_in_clinics(record, scope):
                elsewhere.add(record.get('uid'))
    users = db.collection('users')
    profiles = db.get_all([users.document(uid) for uid in linked]) if linked else []
    rows = []
    for snap in profiles:
        user = snap.to_dict() or {}
        if not snap.exists or user.get('role') != 'Patient':
            continue
        rows.append({'id': snap.id, 'name': (linked[snap.id].get('name') or user.get('name') or '').strip(),
                     'email': user.get('email') or '', 'isActive': user.get('isActive', True) is True,
                     'invitationPending': bool(user.get('pendingInvitationId')), 'accessRevision': user.get('accessRevision', 0),
                     'canReactivate': user.get('accessDisabledByClinic') == key, 'otherClinics': snap.id in elsewhere})
    rows.sort(key=lambda row: (row['name'].casefold(), row['id']))
    return {'accounts': rows}


def patient_access_authorization(db, actor, uid, activating):
    """Checks repeated inside each transaction: still this clinic's administrator, and a patient of this clinic only."""
    def authorize(tx):
        key, clinic = registration.admin_clinic(db, actor, tx)
        user = read(db.collection('users').document(uid), tx).to_dict() or {}
        if user.get('role') != 'Patient':
            raise ClinicalError('This account is not a patient of your clinic', 403)
        if user.get('pendingInvitationId'):
            raise ClinicalError('This patient has not finished setting up the account yet.', 409)
        records = [snap.to_dict() or {} for snap in bounded_rows(db.collection('patients').where('uid', '==', uid), 50)]
        records = [row for row in records if not row.get('mergedInto')]
        scope = {key, clinic['name']}
        if not records or not any(registration.patient_in_clinics(row, scope) for row in records):
            raise ClinicalError('This account is not a patient of your clinic', 403)
        if not all(registration.patient_in_clinics(row, scope) for row in records):
            # One account, several clinics: switching it off here would lock the patient out everywhere.
            raise ClinicalError('This patient is also registered at another clinic. Ask the EHR Nexus administrator.', 409)
        if not activating and user.get('isActive', True) is not True:
            # Already off (perhaps by the EHR Nexus administrator): marking it as this clinic's would let the clinic restore it.
            raise ClinicalError('This account is already switched off.', 409)
        if activating and user.get('accessDisabledByClinic') != key:
            raise ClinicalError('Only the EHR Nexus administrator can restore this account.', 403)
        return key
    return authorize

def overview(db, actor):
    key, clinic = registration.admin_clinic(db, actor)
    phone, email = registration.split_contact(clinic)
    return {'id': key, 'name': clinic['name'], 'address': clinic.get('address') or '', 'phone': phone, 'email': email,
            'businessPermitNumber': clinic.get('businessPermitNumber') or '', 'dohLicenseNumber': clinic.get('dohLicenseNumber') or '',
            'startTime': clinic.get('startTime') or '', 'endTime': clinic.get('endTime') or '', 'revision': clinic.get('detailsRevision', 0)}


def update_details(db, actor, payload):
    changes, expected = registration.details_input(payload, with_hours=True)
    def update(tx):
        key, clinic = registration.admin_clinic(db, actor, tx)
        registration.write_details(db, tx, actor, registration.clinic_ref(db, key), clinic, changes, expected)
    atomic(db, update)
    return overview(db, actor)


def access_authorization(db, actor, uid, activating):
    """Checks repeated inside each transaction: still this clinic's administrator, and still this clinic's member."""
    def authorize(tx):
        key, clinic = registration.admin_clinic(db, actor, tx)
        user = read(db.collection('users').document(uid), tx).to_dict() or {}
        if user.get('role') not in ('Doctor', 'Secretary') or not works_here(user, key, clinic):
            raise ClinicalError('This account is not part of your clinic', 403)
        if user.get('pendingInvitationId'):
            raise ClinicalError('Use the invitation to manage an account that is still being set up.', 409)
        if other_clinics(user, key, clinic):
            raise ClinicalError('This doctor also works at another clinic. Remove the doctor from your clinic instead.', 409)
        if not activating and user.get('isActive', True) is not True:
            # Already off (perhaps by the EHR Nexus administrator): marking it as this clinic's would let the clinic restore it.
            raise ClinicalError('This account is already switched off.', 409)
        if activating and user.get('accessDisabledByClinic') != key:
            raise ClinicalError('Only the EHR Nexus administrator can restore this account.', 403)
        return key
    return authorize


def remove_doctor(db, actor, uid, payload):
    """End a doctor's affiliation when the doctor also works elsewhere; the account itself stays active."""
    data = object_payload(payload, {'expectedRevision'})
    ref = db.collection('users').document(uid)
    def remove(tx):
        key, clinic = registration.admin_clinic(db, actor, tx)
        snap = read(ref, tx)
        user = snap.to_dict() or {}
        managed = user.get('managedClinicIds') or []
        if user.get('role') != 'Doctor' or key not in managed:
            raise ClinicalError('This doctor is not part of your clinic', 403)
        if len(managed) < 2:
            raise ClinicalError('Your clinic is this doctor\'s only clinic. Deactivate the account instead.', 409)
        if user.get('accessRevision', 0) != data.get('expectedRevision'):
            raise ClinicalError('This account changed. Refresh the team list.', 409)
        today = datetime.now(CLINIC_TZ).date().isoformat()
        for appointment in bounded_rows(db.collection('appointments').where('doctorId', '==', uid)):
            row = appointment.to_dict()
            if (row.get('clinicName') == clinic['name'] and str(row.get('date') or '') >= today
                    and row.get('status') in ('pending', 'awaiting_payment', 'confirmed', 'approved', 'payment_review')):
                raise ClinicalError('This doctor has upcoming appointments at your clinic. Cancel or move them first.', 409)
        rows = [row for row in user.get('affiliations') or [] if row.get('id') != key and row.get('name') != clinic['name']]
        changes = {'managedClinicIds': [value for value in managed if value != key], 'affiliations': rows,
                   'accessRevision': user.get('accessRevision', 0) + 1}
        if user.get('clinic') == clinic['name'] and rows:
            changes['clinic'] = rows[0]['name']
        tx.update(ref, changes)
        tx.create(db.collection('auditLogs').document(), event(actor, 'DOCTOR_CLINIC_REMOVE', [ref.path, 'clinics/' + key], 'success'))
    atomic(db, remove)


# ---- doctors who already have an account at another clinic ----------------------------------------------------

def request_view(snap):
    row = snap.to_dict()
    return {'id': snap.id, 'clinicName': row['clinicName'], 'doctorName': row.get('doctorName') or '', 'email': row['email'],
            'state': row['state'], 'revision': row['revision']}


def ask_doctor(db, actor, payload):
    """Ask a doctor with an existing account to join. Nothing changes until the doctor accepts."""
    data = object_payload(payload, {'email'})
    email = data.get('email').strip().lower() if isinstance(data.get('email'), str) else ''
    if not email or len(email) > 254:
        raise ClinicalError('Enter the email address of the doctor')
    key, _ = registration.admin_clinic(db, actor)
    found = [snap for snap in bounded_rows(db.collection('users').where('email', '==', email), 5) if snap.to_dict().get('role') == 'Doctor']
    if len(found) != 1 or found[0].to_dict().get('isActive', True) is not True or found[0].to_dict().get('pendingInvitationId'):
        raise ClinicalError('No active doctor account uses this email. Send an invitation instead.', 404)
    uid = found[0].id
    ref = db.collection(REQUESTS).document(fingerprint(['clinic-doctor', key, uid]))
    user_ref = db.collection('users').document(uid)
    def ask(tx):
        own, clinic = registration.admin_clinic(db, actor, tx)
        doctor = read(user_ref, tx).to_dict() or {}
        previous = read(ref, tx)
        old = previous.to_dict() or {} if previous.exists else {}
        if own != key or doctor.get('role') != 'Doctor' or doctor.get('isActive', True) is not True:
            raise ClinicalError('Refresh before asking this doctor', 409)
        if works_here(doctor, key, clinic):
            raise ClinicalError('This doctor is already part of your clinic.', 409)
        if old.get('state') == 'pending':
            return
        if old and (datetime.now(timezone.utc) - old['askedAt']).days < 1:
            raise ClinicalError('This doctor was already asked today. Try again tomorrow.', 429)
        revision = old.get('revision', -1) + 1
        tx.set(ref, {'clinicId': key, 'clinicName': clinic['name'], 'doctorId': uid, 'doctorName': doctor.get('name') or '', 'email': email,
                     'state': 'pending', 'revision': revision, 'askedBy': actor['uid'], 'askedAt': datetime.now(timezone.utc)})
        tx.set(db.collection('notifications').document(fingerprint([ref.id, revision])), {
            'recipientId': uid, 'kind': 'clinic-request', 'category': 'system', 'title': 'A clinic asked you to join',
            'message': f"{clinic['name']} asked you to join as a doctor. Accept or decline on your dashboard.", 'href': '/dashboard',
            'read': False, 'timestamp': firestore.SERVER_TIMESTAMP})
        tx.create(db.collection('auditLogs').document(), event(actor, 'DOCTOR_CLINIC_ASK', [ref.path], 'pending'))
    atomic(db, ask)
    return request_view(ref.get())


def clinic_requests(db, actor):
    key, _ = registration.admin_clinic(db, actor)
    return [request_view(snap) for snap in bounded_rows(db.collection(REQUESTS).where('clinicId', '==', key))]


def cancel_request(db, actor, request_id):
    ref = db.collection(REQUESTS).document(reference(request_id))
    def cancel(tx):
        key, _ = registration.admin_clinic(db, actor, tx)
        row = read(ref, tx).to_dict() or {}
        if row.get('clinicId') != key or row.get('state') != 'pending':
            raise ClinicalError('This request is no longer open', 409)
        tx.update(ref, {'state': 'cancelled', 'revision': row['revision'] + 1})
    atomic(db, cancel)
    return request_view(ref.get())


def doctor_requests(db, actor):
    return [request_view(snap) for snap in bounded_rows(db.collection(REQUESTS).where('doctorId', '==', actor['uid']))
            if snap.to_dict()['state'] == 'pending']


def answer_request(db, actor, request_id, payload):
    data = object_payload(payload, {'action', 'expectedRevision'})
    if data.get('action') not in ('accept', 'decline'):
        raise ClinicalError('Choose accept or decline')
    ref = db.collection(REQUESTS).document(reference(request_id))
    user_ref = db.collection('users').document(actor['uid'])
    def answer(tx):
        row = read(ref, tx).to_dict() or {}
        doctor = read(user_ref, tx).to_dict() or {}
        if row.get('doctorId') != actor['uid'] or doctor.get('role') != 'Doctor' or doctor.get('isActive', True) is not True:
            raise ClinicalError('Request is unavailable to this account', 403)
        if row.get('state') != 'pending' or row.get('revision') != data.get('expectedRevision'):
            raise ClinicalError('This request is no longer open. Refresh the page.', 409)
        state = 'declined'
        if data['action'] == 'accept':
            clinic_snap = read(registration.clinic_ref(db, row['clinicId']), tx)
            clinic = registration.clinic_view(clinic_snap)
            from services.subscriptions import require_seat
            require_seat(db, clinic['id'], clinic['name'], 'Doctor')
            if not clinic_snap.to_dict().get('clinicAdminId'):
                raise ClinicalError('This clinic no longer has an administrator.', 409)
            tx.update(user_ref, registration.joined(db, doctor, clinic, tx))
            tx.create(db.collection('auditLogs').document(), event(actor, 'DOCTOR_CLINIC_ACCEPT', [user_ref.path, 'clinics/' + clinic['id']], 'success'))
            state = 'accepted'
        tx.update(ref, {'state': state, 'revision': row['revision'] + 1, 'answeredAt': datetime.now(timezone.utc)})
    atomic(db, answer)
    return request_view(ref.get())
