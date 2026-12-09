"""Clinics, their clinic administrator and doctor affiliations."""
import hashlib
import re
from datetime import datetime, timezone
from flask import has_request_context

from services.account_settings import bounded_text
from services.audit_events import event
from services.clinical_contract import ClinicalError, atomic, object_payload, read
from services.operations import bounded_rows


def require_admin(db, actor, tx=None):
    if tx is not None and has_request_context() and actor.get('auth_time') is not None:
        from services.access_security import assert_current_sensitive_actor
        assert_current_sensitive_actor(db, actor, tx)
    row = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
    if actor.get('role') != 'Administrator' or row.get('role') != 'Administrator' or row.get('isActive', True) is not True:
        raise ClinicalError('Administrator access changed. Sign in again.', 403)


def admin_clinic(db, actor, tx=None):
    """(clinic key, clinic row) of the signed-in clinic administrator. Both sides of the link must agree."""
    profile = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
    key = profile.get('clinicAdminOf')
    if (actor.get('role') != 'ClinicAdmin' or profile.get('role') != 'ClinicAdmin' or profile.get('isActive', True) is not True
            or profile.get('pendingInvitationId') or not key):
        raise ClinicalError('Clinic administrator access changed. Sign in again.', 403)
    row = read(clinic_ref(db, key), tx).to_dict() or {}
    if row.get('clinicAdminId') != actor['uid'] or row.get('pendingDoctorInvitation'):
        raise ClinicalError('Clinic administrator access changed. Sign in again.', 403)
    return key, row


def has_clinic_admin(db, clinic_name, tx=None):
    """True once the clinic's own administrator is in place; only then do doctors stop inviting staff."""
    row = read(db.collection('clinics').document(clinic_key({'name': clinic_name})), tx).to_dict() or {}
    return bool(row.get('clinicAdminId'))


def clinic_input(payload):
    data = object_payload(payload, {'name', 'address', 'contact', 'phone', 'email'})
    name = ' '.join(bounded_text(data.get('name'), 'Clinic name', 150, True).split())
    row = {'name': name, 'address': bounded_text(data.get('address'), 'Clinic address', 250, True)}
    if 'phone' in data or 'email' in data:
        # Separate phone and email (current forms); 'contact' keeps the combined text for older readers.
        phone = bounded_text(data.get('phone'), 'Clinic phone', 60, False) or ''
        email = clinic_email(data.get('email'))
        if not phone and not email:
            raise ClinicalError('Enter the clinic phone or email')
        return {**row, 'contact': ' / '.join(value for value in (phone, email) if value), 'phone': phone, 'email': email}
    return {**row, 'contact': bounded_text(data.get('contact'), 'Clinic contact', 100, True)}


def clinic_key(row):
    return hashlib.sha256(row['name'].casefold().encode()).hexdigest()


def clinic_ref(db, key):
    if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{64}', key):
        raise ClinicalError('Select a registered clinic')
    return db.collection('clinics').document(key)


def clinic_view(snap, invitation_id=None):
    if not snap.exists:
        raise ClinicalError('Registered clinic was not found', 404)
    row = snap.to_dict()
    if row.get('pendingDoctorInvitation') and row['pendingDoctorInvitation'] != invitation_id:
        raise ClinicalError('This practice is waiting for doctor approval', 409)
    return {'id': snap.id, **{field: row[field] for field in ('name', 'address', 'contact')}}


def create_clinic(db, actor, payload):
    row = clinic_input(payload)
    key = clinic_key(row)
    ref = clinic_ref(db, key)
    def create(tx):
        require_admin(db, actor, tx)
        previous = read(ref, tx)
        if previous.exists:
            if clinic_view(previous) != {'id': key, **row}:
                raise ClinicalError('A clinic with this name already exists. Select it from the clinic list.', 409)
            return
        tx.create(ref, {**row, 'subscriptionEligible': True, 'registeredAt': datetime.now(timezone.utc)})
        tx.create(db.collection('auditLogs').document(), event(actor, 'CLINIC_REGISTER', ['clinics/'+key], 'success'))
    atomic(db, create)
    return {'id': key, **row}


def list_clinics(db, actor):
    require_admin(db, actor)
    rows = []
    for snap in bounded_rows(db.collection('clinics')):
        data = snap.to_dict()
        if data.get('pendingDoctorInvitation'):
            continue
        rows.append({**clinic_view(snap), 'clinicAdmin': clinic_admin_view(db, data),
                     'businessPermitNumber': data.get('businessPermitNumber') or '', 'dohLicenseNumber': data.get('dohLicenseNumber') or ''})
    return sorted(rows, key=lambda row: row['name'].casefold())


def clinic_admin_view(db, clinic):
    """Who administers the clinic: an active account, a pending invitation, or nobody yet."""
    key, invitation = clinic.get('pendingClinicAdminInvitation'), None
    if key:
        from services.secretary_invitations import view
        snap = db.collection('clinic_admin_invitations').document(key).get()
        invitation = view(snap.to_dict(), snap.id) if snap.exists else None
    if clinic.get('clinicAdminId'):
        user = db.collection('users').document(clinic['clinicAdminId']).get().to_dict() or {}
        active = user.get('isActive') is True and user.get('role') == 'ClinicAdmin'
        return {'state': 'active' if active else 'inactive', 'name': user.get('name') or '', 'email': user.get('email') or '', 'invitation': invitation}
    return {'state': 'invited' if invitation and invitation['state'] not in ('revoked', 'blocked') else 'none',
            'name': (invitation or {}).get('name') or '', 'email': (invitation or {}).get('email') or '', 'invitation': invitation}

def split_contact(row):
    """Phone and email for a clinic; older rows kept both in one 'contact' field."""
    phone, email = row.get('phone') or '', row.get('email') or ''
    if not phone and not email and row.get('contact'):
        for part in str(row['contact']).replace(';', '/').split('/'):
            part = part.strip()
            if not part: continue
            if '@' in part and not email: email = part
            elif not phone: phone = part
    return phone, email

def clinic_email(value):
    value = bounded_text(value, 'Clinic email', 120, False) or ''
    import re
    if value and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value):
        raise ClinicalError('Enter a valid clinic email address.')
    return value

def doctor_clinic_details(db, actor):
    profile = read(db.collection('users').document(actor['uid'])).to_dict() or {}
    if actor.get('role') != 'Doctor' or profile.get('role') != 'Doctor' or profile.get('isActive', True) is not True or profile.get('pendingInvitationId'):
        raise ClinicalError('Doctor access changed. Sign in again.', 403)
    result = []
    for key in profile.get('managedClinicIds') or []:
        snap = read(clinic_ref(db, key))
        if not snap.exists: continue
        row = snap.to_dict() or {}
        if row.get('pendingDoctorInvitation'): continue
        phone, email = split_contact(row)
        result.append({'id': key, 'name': row.get('name', ''), 'address': row.get('address', ''),
                       'contact': row.get('contact', ''), 'phone': phone, 'email': email, 'canEdit': row.get('administratorDoctorId') == actor['uid'] and not row.get('clinicAdminId'),
                       # The clinic administrator looks after this clinic, and the doctor works nowhere else.
                       'managedByClinic': bool(row.get('clinicAdminId')) and len([item for item in profile.get('affiliations') or [] if isinstance(item, dict)]) <= 1,
                       'revision': row.get('detailsRevision', 0)})
    return result

def hours_input(data):
    """Clinic opening hours: both times, or neither."""
    import re
    start, end = data.get('startTime') or '', data.get('endTime') or ''
    if not start and not end:
        return {'startTime': '', 'endTime': ''}
    if not all(isinstance(value, str) and re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value) for value in (start, end)) or start >= end:
        raise ClinicalError('Enter a start time before the end time, or leave both empty.')
    return {'startTime': start, 'endTime': end}


def details_input(payload, with_hours=False):
    """Validated (address, contact, phone, email, expectedRevision) of a clinic details form."""
    data = object_payload(payload, {'address', 'contact', 'phone', 'email', 'expectedRevision'} | ({'startTime', 'endTime'} if with_hours else set()))
    address = bounded_text(data.get('address'), 'Clinic address', 250, True)
    if 'phone' in data or 'email' in data:
        phone = bounded_text(data.get('phone'), 'Clinic phone', 60, False) or ''
        email = clinic_email(data.get('email'))
        if not phone and not email: raise ClinicalError('Enter a clinic phone number or email address.')
    else:  # older clients send one combined field
        phone, email = split_contact({'contact': bounded_text(data.get('contact'), 'Clinic contact', 100, True)})
    contact = ' / '.join(part for part in (phone, email) if part)
    if type(data.get('expectedRevision')) is not int: raise ClinicalError('Reload clinic details before saving.', 409)
    hours = hours_input(data) if 'startTime' in data or 'endTime' in data else {}
    return {'address': address, 'contact': contact, 'phone': phone, 'email': email, **hours}, data['expectedRevision']


def write_details(db, tx, actor, ref, row, changes, expected):
    revision = row.get('detailsRevision', 0)
    if revision != expected: raise ClinicalError('Clinic details changed. Reload before saving.', 409)
    tx.update(ref, {**changes, 'detailsRevision': revision + 1})
    tx.create(db.collection('auditLogs').document(), event(actor, 'CLINIC_DETAILS_UPDATE', [ref.path], 'success'))


def update_doctor_clinic(db, actor, key, payload):
    changes, expected = details_input(payload)
    ref = clinic_ref(db, key)
    def update(tx):
        profile = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
        snap = read(ref, tx); row = snap.to_dict() if snap.exists else {}
        if actor.get('role') != 'Doctor' or profile.get('role') != 'Doctor' or profile.get('isActive', True) is not True or profile.get('pendingInvitationId') or key not in (profile.get('managedClinicIds') or []) or row.get('administratorDoctorId') != actor['uid'] or row.get('pendingDoctorInvitation'):
            raise ClinicalError('Only the assigned clinic administrator can edit clinic details.', 403)
        if row.get('clinicAdminId'): raise ClinicalError('The clinic administrator edits these details.', 403)
        write_details(db, tx, actor, ref, row, changes, expected)
    atomic(db, update)


def affiliation(clinic):
    return {'id': clinic['id'], 'name': clinic['name'], 'type': 'Clinic',
            'startTime': '', 'endTime': ''}


def patient_in_clinics(patient, clinics):
    locations = [value for value in (patient.get('clinic'), patient.get('clinicName'), patient.get('clinicId')) if value]
    return all(value in clinics for value in locations) if locations else None in clinics


def check_clinic_record(patient, clinics):
    if clinics is not None and not patient_in_clinics(patient, clinics):
        raise ClinicalError('Access denied to this patient resource', 403)


def require_patient_clinic(db, actor, patient, tx=None):
    clinics = patient_clinics(db, actor, tx)
    check_clinic_record(patient, clinics)


def clinic_patient_id(db, actor, patient_id, tx=None):
    from services.clinical_contract import canonical_patient_id
    clinics = patient_clinics(db, actor, tx)
    return canonical_patient_id(db, patient_id, tx,
                                check_record=lambda row: check_clinic_record(row, clinics))


def patient_clinics(db, actor, tx=None):
    if actor.get('role') == 'ClinicAdmin':
        return ()  # no patient records at all; endpoints already refuse this role
    if actor.get('role') not in ('Doctor', 'Secretary'):
        return None
    from services.scheduling import secretary_clinic
    profile = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
    legacy_id = (profile['clinicId'],) if isinstance(profile.get('clinicId'), str) and profile['clinicId'] else ()
    if actor['role'] == 'Secretary':
        name = secretary_clinic(profile)
        if legacy_id:
            registered = read(db.collection('clinics').document(legacy_id[0]), tx).to_dict() or {}
            if registered.get('name') != name or registered.get('pendingDoctorInvitation'):
                raise ClinicalError('Secretary clinic assignment needs review', 403)
            return (name,) + legacy_id
        # Only the original unpartitioned installation can treat untagged rows
        # as General Clinic. A clinic registry makes ownership explicit.
        if name == 'General Clinic' and not any(db.collection('clinics').limit(1).stream(transaction=tx)):
            return (name, None)
        if not profile.get('clinic'):
            raise ClinicalError('Secretary clinic assignment is required', 403)
        return (name,)
    managed = profile.get('managedClinicIds')
    if not managed:
        clinic = profile.get('clinic') or 'General Clinic'
        # Untagged records are safe only in the original single-clinic setup.
        legacy_unassigned = (clinic == 'General Clinic' and not legacy_id
                             and not any(db.collection('clinics').limit(1).stream(transaction=tx)))
        return (clinic,) + legacy_id + ((None,) if legacy_unassigned else ())
    if profile.get('role') != 'Doctor' or profile.get('isActive', True) is not True or profile.get('pendingInvitationId'):
        raise ClinicalError('Doctor access changed. Sign in again.', 403)
    names = {aff['name'] for aff in profile.get('affiliations', []) if aff.get('id') in managed and aff.get('name')}
    return (*sorted(names), *sorted(managed)) if names else ()


def patient_reference_visible(db, patient_id, clinics, tx=None):
    if clinics is None:
        return True
    if not patient_id:
        return None in clinics
    from services.clinical_contract import canonical_patient_id
    try:
        canonical_patient_id(db, patient_id, tx, allow_archived=True,
                             check_record=lambda row: check_clinic_record(row, clinics))
    except ClinicalError as error:
        if error.status not in (400, 403, 404, 409):
            raise
        return error.status == 404 and None in clinics
    return True


def require_patient_reference(db, actor, patient_id, tx=None):
    if not patient_reference_visible(db, patient_id, patient_clinics(db, actor, tx), tx):
        raise ClinicalError('Access denied to this patient resource', 403)


def scoped_patient_rows(db, actor):
    clinics = patient_clinics(db, actor)
    checked = {}
    def visible(row):
        if clinics is None:
            return True
        if any(row.get(field) and row[field] not in clinics for field in ('clinic', 'clinicName', 'clinicId')):
            return False
        patient_id = row.get('patientId') or row.get('patient_id')
        if patient_id is None:
            return None in clinics
        if not isinstance(patient_id, str):
            return False
        if patient_id not in checked:
            checked[patient_id] = patient_reference_visible(db, patient_id, clinics)
        return checked[patient_id]
    return clinics, visible


def joined(db, doctor, clinic, tx):
    """Profile changes that add the clinic to a doctor without losing the clinics the doctor already has."""
    rows = doctor.get('affiliations') or []
    managed = list(doctor.get('managedClinicIds') or [])
    if not managed:
        # Older accounts name their clinics only. Link those to the registry first: once any clinic is linked,
        # only linked clinics give access to patients.
        names = [row['name'] for row in rows if isinstance(row, dict) and row.get('name')] or ([doctor['clinic']] if doctor.get('clinic') else [])
        for name in names:
            snap = read(db.collection('clinics').document(clinic_key({'name': name})), tx)
            if not snap.exists or snap.to_dict().get('name') != name:
                raise ClinicalError('Your current clinic is not registered yet. Ask the EHR Nexus administrator to register it first.', 409)
            managed.append(snap.id)
            if not any(row.get('name') == name for row in rows):
                rows = [*rows, affiliation({'id': snap.id, 'name': name})]
            rows = [{**row, 'id': snap.id} if row.get('name') == name else row for row in rows]
    if clinic['id'] in managed:
        return {'affiliations': rows, 'managedClinicIds': managed}
    match = next((row for row in rows if row.get('name', '').casefold() == clinic['name'].casefold()), None)
    if not match and len(rows) >= 20:
        raise ClinicalError('Doctor already has 20 affiliations', 409)
    updated = {**affiliation(clinic), **{key: match[key] for key in ('startTime', 'endTime') if match and key in match}}
    return {'affiliations': [updated if row is match else row for row in rows] if match else [*rows, updated],
            'managedClinicIds': [*managed, clinic['id']]}


def add_affiliation(db, actor, uid, payload):
    data = object_payload(payload, {'clinicId'})
    ref = clinic_ref(db, data.get('clinicId'))
    doctor_ref = db.collection('users').document(uid)
    def add(tx):
        require_admin(db, actor, tx)
        clinic = clinic_view(read(ref, tx))
        doctor = read(doctor_ref, tx).to_dict() or {}
        if doctor.get('role') != 'Doctor' or doctor.get('isActive', True) is not True or doctor.get('pendingInvitationId'):
            raise ClinicalError('Select an active doctor account', 409)
        if clinic['id'] in (doctor.get('managedClinicIds') or []):
            return
        tx.update(doctor_ref, joined(db, doctor, clinic, tx))
        tx.create(db.collection('auditLogs').document(), event(actor, 'DOCTOR_CLINIC_ASSIGN', ['users/'+uid, 'clinics/'+clinic['id']], 'success'))
    atomic(db, add)
