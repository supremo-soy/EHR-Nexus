import logging
import re
from hashlib import sha256
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
import datetime
from utils.auth import requires_auth, requires_role, patient_access_error, STAFF_ROLES
from services.clinical_contract import clinical_errors, patient_input, patient_view, ClinicalError
from services.dashboard_metrics import visible_patient
from services.operations import indexed_directory, bounded_rows, directory_fields
from services.clinic_registration import clinic_patient_id, patient_clinics, patient_in_clinics
import os
from utils.audit import log_action
from utils.validators import validate_schema, whitelist_fields

patients_bp = Blueprint('patients', __name__)
PRIVACY_NOTICE_VERSION = 'clinic-privacy-notice-v1'
db = firestore.client()

@patients_bp.route('/<patient_id>/portal-invitation', methods=['GET', 'POST', 'PUT'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def portal_invitation(patient_id):
    from services import patient_invitations, invitation_mail
    denied = patient_access_error(patient_id, clinical=False)
    if denied: return denied
    if request.method == 'GET':
        try: invitation_mail.configuration(); configured = True
        except ClinicalError: configured = False
        return jsonify(**patient_invitations.get(db, request.user, patient_id), emailConfigured=configured)
    if request.method == 'POST':
        from services.clinical_contract import object_payload
        object_payload(request.get_json(silent=True), set())
        return jsonify(invitation=patient_invitations.create(db, request.user, patient_id)), 201
    return jsonify(invitation=patient_invitations.manage(db, request.user, patient_id, request.get_json(silent=True)))


@patients_bp.post('/portal-invitations/activate')
@clinical_errors
def activate_patient_invitation():
    from firebase_config import verify_token
    from services.patient_invitations import activate
    header = request.headers.get('Authorization', '')
    token = header[7:].strip() if header.startswith('Bearer ') else ''
    decoded = verify_token(token) if token else None
    if not isinstance(decoded, dict): return jsonify(status='error', message='Sign in with your new password.'), 401
    request.user = {'uid': decoded.get('uid') or decoded.get('user_id'), 'role': 'Patient'}
    return jsonify(status='success', data=activate(db, decoded, request.get_json(silent=True)))

@patients_bp.post('/portal-invitations/check-setup')
@clinical_errors
def check_patient_invitation_setup():
    from services.patient_invitations import check_setup
    return jsonify(status='success', data=check_setup(db, request.get_json(silent=True)))

@patients_bp.route('/', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def get_patients():
    """Retrieve all patients, optionally filtered by search term or status, with cursor-based pagination."""
    try:
        if set(request.args) - {'search', 'status', 'gender', 'pageSize', 'startAfter', 'paginate', 'includeArchived', 'directoryMode'}:
            raise ClinicalError('Unsupported directory filter')
        directory_mode=request.args.get('directoryMode')
        if directory_mode not in (None,'indexed'):raise ClinicalError('Unsupported directory mode')
        search_query = request.args.get('search', '').lower()
        status_filter = request.args.get('status')
        gender_filter = request.args.get('gender', '').lower()
        page_size_arg = request.args.get('pageSize')
        start_after_id = request.args.get('startAfter')
        paginate_flag = request.args.get('paginate')
        clinics = patient_clinics(db, request.user)
        
        is_paginated = (paginate_flag == 'true') or bool(start_after_id) or (page_size_arg is not None)
        if directory_mode=='indexed' and not is_paginated:raise ClinicalError('Indexed directory mode requires pagination')
        if is_paginated and (directory_mode=='indexed' or os.getenv('DIRECTORY_INDEXED', 'false').lower() == 'true'):
            marker = db.collection('operations').document('directory').get()
            if not marker.exists or marker.to_dict().get('version') != 3:
                raise ClinicalError('The indexed directory requires a reviewed complete backfill.', 503)
            page = indexed_directory(db, request.args, clinics=clinics)
            log_action(request.user['uid'], None, request.user['role'], 'READ_ALL_PATIENTS', 'patients')
            return jsonify(page), 200
        
        try:
            page_size = int(page_size_arg) if page_size_arg else 50
        except ValueError:
            raise ClinicalError('pageSize must be an integer')
            
        page_size = min(max(1, page_size), 100)
        
        # Filter before taking a page; legacy rows have no isDeleted field.
        # Phase 5 replaces this compatibility scan with migrated indexed queries.
        include_archived = request.args.get('includeArchived') == 'true' or (status_filter or '').lower() in ('inactive', 'archived')
        patients = []
        for doc in bounded_rows(db.collection('patients')):
            raw = doc.to_dict()
            if clinics is not None and not patient_in_clinics(raw, clinics):
                continue
            if raw.get('mergedInto') or (not include_archived and not visible_patient(raw)):
                continue
            if raw.get('isDeleted') and request.args.get('includeArchived') != 'true':
                continue
            if gender_filter and str(raw.get('gender', 'unknown')).lower() != gender_filter:
                continue
            if status_filter and str(raw.get('status', 'Active')).lower() != status_filter.lower():
                continue
            name = str(raw.get('name_lowercase') or raw.get('name', '')).lower()
            if search_query and not name.startswith(search_query):
                continue
            patients.append(patient_view(raw, doc.id))
        patients.sort(key=lambda row: (str(row.get('name', '')).casefold(), row['id']))
        if start_after_id:
            cursor = next((i for i, row in enumerate(patients) if row['id'] == start_after_id), None)
            if cursor is None:
                return jsonify(status='error', message='The directory changed. Refresh before requesting the next page.'), 409
            patients = patients[cursor + 1:]
        has_more = is_paginated and len(patients) > page_size
        if is_paginated:
            patients = patients[:page_size]

        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'READ_ALL_PATIENTS', 'patients')
            
        if is_paginated:
            next_cursor = patients[-1]['id'] if (patients and has_more) else None
            return jsonify({
                "patients": patients,
                "hasMore": has_more,
                "nextCursor": next_cursor,
                "pageSize": page_size
            }), 200
            
        return jsonify(patients), 200
    except ClinicalError:
        raise
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@patients_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def create_patient():
    data = request.get_json(silent=True)
    # RA 10173: the registration form records that the patient was informed of the clinic's
    # privacy notice and consented. Older app versions that do not send it still register;
    # their records simply have no consent entry.
    consent = data.pop('privacyConsent', None) if isinstance(data, dict) else None
    if consent is not None and consent is not True:
        raise ClinicalError('privacyConsent must be true when recorded')
    row = patient_input(data, create=True)
    row.update(created_at=firestore.SERVER_TIMESTAMP, updated_at=firestore.SERVER_TIMESTAMP, lastVisit=None)
    if consent:
        row['privacyConsent'] = {'recordedBy': request.user['uid'], 'recordedByRole': request.user.get('role'),
                                 'recordedAt': firestore.SERVER_TIMESTAMP, 'notice': PRIVACY_NOTICE_VERSION}
    from services.clinical_contract import document_id
    supplied_id = document_id(data['id'], 'patient ID') if 'id' in data else None
    ref = db.collection('patients').document(supplied_id)
    staff_email_check(row.get('email'))
    from google.api_core.exceptions import AlreadyExists
    try:
        from services.clinical_contract import atomic, read
        def create(tx):
            clinics = patient_clinics(db, request.user, tx)
            if clinics is not None:
                if not clinics:
                    raise ClinicalError('An active clinic affiliation is required', 403)
                row['clinic'] = clinics[0]
                if request.user['role'] == 'Secretary':
                    profile = read(db.collection('users').document(request.user['uid']), tx).to_dict() or {}
                    clinic_id = profile.get('clinicId')
                    if clinic_id and clinic_id in clinics:
                        row['clinicId'] = clinic_id
            if clinics is not None:
                from services.subscriptions import patient_clinic_id, require_writable
                require_writable(db, patient_clinic_id(row), tx)
            if read(ref, tx).exists:
                raise ClinicalError('Patient ID already exists', 409)
            name = ' '.join(row['name'].casefold().split())
            dob = row.get('dob')
            email = str(row.get('email') or '').strip().casefold()
            phone = re.sub(r'\D', '', str(row.get('contactNumber') or ''))
            guard = db.collection('patient_registration_guards').document(sha256(name.encode()).hexdigest())
            read(guard, tx)
            filters = [('name_lowercase', row['name'].lower()), ('name', row['name'])]
            if dob:
                filters.extend([('dob', dob), ('birthdate', dob)])
            target_clinics = (row['clinic'],) if row.get('clinic') else ('General Clinic',)
            if clinics is not None:
                profile = read(db.collection('users').document(request.user['uid']), tx).to_dict() or {}
                clinic_ids = [item.get('id') for item in profile.get('affiliations', [])
                              if isinstance(item, dict) and item.get('name') == row['clinic']]
                if request.user['role'] == 'Secretary':
                    clinic_ids.append(profile.get('clinicId'))
                target_clinics += tuple(value for value in clinic_ids if value and value in clinics)
                if row.get('clinic') == 'General Clinic' and None in clinics:
                    target_clinics += (None,)
            for field, value in filters:
                matches = db.collection('patients').where(filter=FieldFilter(field, '==', value))
                for snapshot in matches.stream(transaction=tx):
                    existing = snapshot.to_dict()
                    if existing.get('mergedInto') or not patient_in_clinics(existing, target_clinics):
                        continue
                    if ' '.join(str(existing.get('name') or '').casefold().split()) != name:
                        continue
                    existing_dob = existing.get('dob') or existing.get('birthdate')
                    same_email = email and email == str(existing.get('email') or '').strip().casefold()
                    existing_phone = existing.get('contactNumber') or existing.get('phone') or existing.get('mobileNumber')
                    same_phone = phone and phone == re.sub(r'\D', '', str(existing_phone or ''))
                    if (dob and dob == existing_dob) or (not (dob and existing_dob) and (same_email or same_phone)):
                        error = ClinicalError('A matching patient record already exists in your clinic. Search the directory, including archived records.', 409)
                        error.code = 'DUPLICATE_PATIENT'
                        raise error
            if email:
                refuse_duplicate_email(tx, row['email'], lambda existing: patient_in_clinics(existing, target_clinics))
                row['emailKey'] = email
            tx.set(guard, {'updatedAt': firestore.SERVER_TIMESTAMP})
            tx.create(ref, row)
        atomic(db, create)
    except AlreadyExists:
        raise ClinicalError('Patient ID already exists', 409)
    response = {k: v for k, v in row.items() if k not in ('created_at', 'updated_at', 'privacyConsent')}
    invitation_status = 'no-email'
    if row.get('email'):
        from services import patient_invitations
        try:
            invitation = patient_invitations.create(db, request.user, ref.id)
            invitation_status = 'sent' if invitation.get('deliveryState') == 'sent' else 'unconfirmed'
            if invitation_status == 'sent' and invitation.get('clinicLink'):
                invitation_status = 'clinic-link-sent'
        except ClinicalError:
            invitation_status = 'needs-review'
        except Exception as exc:
            logging.warning('Automatic patient invitation could not be confirmed: %s', type(exc).__name__)
            invitation_status = 'unconfirmed'
    return jsonify(status='success', patient=patient_view(response, ref.id), invitationStatus=invitation_status), 201

def refuse_duplicate_email(tx, email, same_clinic, exclude=None):
    """One email per patient at a clinic: the portal invitation and password reset go to it.
    Matches regardless of capitals through emailKey. Records saved before emailKey existed are matched only by
    exact and lowercase text until scripts/backfill_email_keys.py --apply adds their key."""
    key = str(email or '').strip().casefold()
    if not key:
        return
    patients = db.collection('patients')
    for field, value in dict.fromkeys((('emailKey', key), ('email', str(email).strip()), ('email', key))):
        for snapshot in patients.where(filter=FieldFilter(field, '==', value)).limit(20).stream(transaction=tx):
            existing = snapshot.to_dict() or {}
            if snapshot.id != exclude and not existing.get('mergedInto') and same_clinic(existing):
                error = ClinicalError("Another patient at your clinic already uses this email. Use the patient's own email, or leave it blank.", 409)
                error.code = 'DUPLICATE_EMAIL'
                raise error


def staff_email_check(email):
    """A patient cannot be registered with a staff member's sign-in email."""
    if not email:
        return
    from firebase_admin import auth as firebase_auth
    try:
        record = firebase_auth.get_user_by_email(str(email).strip())
    except firebase_auth.UserNotFoundError:
        return
    except Exception:
        return  # the invitation step checks again; registration is not blocked by a lookup failure
    role = (db.collection('users').document(record.uid).get().to_dict() or {}).get('role')
    if role and role != 'Patient':
        error = ClinicalError("This email belongs to a staff account. Use the patient's own email, or leave it blank.", 409)
        error.code = 'DUPLICATE_EMAIL'
        raise error


@patients_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
@clinical_errors
def get_patient(patient_id):
    """Get a specific patient by ID."""
    try:
        user = request.user
        role = user.get('role')
        uid = user.get('uid', user.get('user_id', 'unknown'))
        
        denied = patient_access_error(patient_id, clinical=False)
        if denied:
            return denied

        if role == 'Patient' and patient_id == uid:
            if user.get('patientId'):
                patient_id = user['patientId']
            elif not db.collection('patients').document(patient_id).get().exists:
                linked = list(db.collection('patients').where('uid', '==', uid).limit(1).stream())
                if linked:
                    patient_id = linked[0].id
        patient_id, row = clinic_patient_id(db, user, patient_id)
        log_action(uid, user.get('email'), role, 'READ_PATIENT', f'patients/{patient_id}')
        return jsonify(patient_view(row, patient_id)), 200
    except ClinicalError:
        raise
    except Exception as e:
        from services import daily_limit
        if daily_limit.exhausted(e):
            return daily_limit.response()
        # Log the failure type (never patient data) so a failed profile view can be traced.
        import logging
        logging.getLogger('operations').error('patient_read_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@patients_bp.route('/<patient_id>', methods=['PUT'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def update_patient(patient_id):
    from services.clinical_contract import atomic, read, patient_version, object_payload, PATIENT_FIELDS, ALIASES
    data = object_payload(request.get_json(silent=True), PATIENT_FIELDS | set(ALIASES) | {'expectedVersion'})
    expected = data.pop('expectedVersion', None)
    # Validate the supplied fields before comparing revisions; malformed payloads
    # remain validation errors instead of being hidden behind a version conflict.
    # Personal-detail rules need the stored record (unchanged older values stay
    # editable), so they run in the transaction below; this checks shape and types.
    patient_input(data, data)
    def update(tx):
        pid, old = clinic_patient_id(db, request.user, patient_id, tx)
        if not isinstance(expected, str) or expected != patient_version(old):
            raise ClinicalError('Patient information changed. Reload the patient before saving.', 409)
        changes = patient_input(data, old)
        new_email = str(changes.get('email') or '').strip()
        if 'email' in changes and new_email.casefold() != str(old.get('email') or '').strip().casefold():
            # The same email rules as registration: not a staff sign-in, not another patient's at this clinic.
            staff_email_check(new_email)
            # The same clinic scope as registration: the clinic's name and registry id, as patient_in_clinics expects.
            from services import clinic_registration as registration
            places = {value for value in (old.get('clinic'), old.get('clinicName'), old.get('clinicId')) if value}
            for value in list(places):
                if isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value):  # the same rule as clinic_ref
                    clinic = read(registration.clinic_ref(db, value), tx).to_dict() or {}
                    if clinic.get('name'): places.add(clinic['name'])
                elif isinstance(value, str):
                    places.add(registration.clinic_key({'name': value}))
            scope = places or {None, 'General Clinic'}
            refuse_duplicate_email(tx, new_email, lambda existing: patient_in_clinics(existing, scope), exclude=pid)
        if 'email' in changes:
            changes['emailKey'] = new_email.casefold() or None
        from services.clinical_permissions import enforce_patient_changes
        enforce_patient_changes(request.user['role'], old, changes)
        tx.update(db.collection('patients').document(pid), {**changes, 'updated_at': firestore.SERVER_TIMESTAMP})
        return pid
    pid = atomic(db, update)
    return jsonify(status='success', patientId=pid), 200

@patients_bp.route('/<patient_id>', methods=['DELETE'])
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def delete_patient(patient_id):
    """Soft delete a patient to preserve clinical records and HIPAA retention rules."""
    try:
        doc_ref = db.collection('patients').document(patient_id)
        if not doc_ref.get().exists:
            return jsonify({"status": "error", "message": "Patient not found"}), 404

        from services.clinical_contract import atomic
        changes = {
            "isDeleted": True,
            "status": "Archived",
            "deleted_at": firestore.SERVER_TIMESTAMP
        }
        from services.clinical_contract import read
        from services.audit_events import event
        user = request.user
        def archive(tx):
            current = read(doc_ref, tx)
            if not current.exists: raise ClinicalError('Patient not found', 404)
            tx.update(doc_ref, {**changes, **directory_fields({**current.to_dict(), **changes})})
            # Archiving is recorded in the same step, so it is always traceable.
            tx.create(db.collection('auditLogs').document(), event(user, 'PATIENT_ARCHIVE', ['patients/' + patient_id]))
        atomic(db, archive)
        return jsonify({"status": "success", "message": "Patient archived successfully"}), 200
    except ClinicalError:
        raise
    except Exception as e:

        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@patients_bp.route('/<patient_id>/identity-link', methods=['POST'])
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def identity_link(patient_id):
    from services.patient_identity import link_account
    from services.clinical_contract import object_payload
    data = object_payload(request.get_json(silent=True), {'accountId'})
    pid = link_account(db, patient_id, data.get('accountId'), request.user['uid'])
    return jsonify(status='success', patientId=pid), 200

@patients_bp.route('/<source_id>/merge/<target_id>', methods=['POST'])
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def merge_patient(source_id, target_id):
    from services.patient_identity import merge_patients
    pid = merge_patients(db, source_id, target_id, request.get_json(silent=True), request.user['uid'])
    return jsonify(status='success', patientId=pid), 200
