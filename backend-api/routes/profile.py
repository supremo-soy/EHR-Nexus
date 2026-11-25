from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, patient_ids_for

profile_bp = Blueprint('profile', __name__)

@profile_bp.route('', methods=['GET'])
@profile_bp.route('/', methods=['GET'])
@requires_auth
def get_profile():
    """Fetch the authenticated user's profile."""
    try:
        user = request.user
        uid = user.get('uid')
            
        db = firestore.client()
        user_ref = db.collection('users').document(uid)
        doc = user_ref.get()
        
        profile = None
        if doc.exists:
            profile = doc.to_dict()
            profile['id'] = doc.id
            
        if not profile:
            # Return template based on decoded token if document not found
            profile = {
                "id": uid,
                "email": user.get('email'),
                "role": user.get('role', 'Patient'),
                "name": "Unknown User"
            }
            
        if user['role'] == 'Patient':
            profile['patientIds'] = sorted(patient_ids_for(user))
            profile.pop('lastClinicLinkAt', None)
            # Every patient gets the clinic(s) where they are registered; bookings use it.
            from services.clinical_contract import canonical_patient_id
            records = {}
            for pid in profile['patientIds']:
                try:
                    canonical, patient = canonical_patient_id(db, pid, allow_archived=True)
                except ClinicalError:
                    # A missing or unreadable record must not stop the whole portal from loading.
                    continue
                if (not patient.get('isDeleted') and str(patient.get('status') or '').lower() not in ('archived', 'inactive')
                        and (patient.get('uid') == uid or profile.get('patientId') in (canonical, pid))):
                    records[canonical] = {'id': canonical, 'clinic': patient.get('clinicName') or patient.get('clinic') or 'General Clinic'}
            profile['clinicRecords'] = list(records.values())
        for field in ('activeWebSessions', 'revokedWebAuthTimes','applicationSessionVersion','sessionAuthAfter'): profile.pop(field, None)
        return jsonify(profile), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

from services.clinical_contract import clinical_errors, atomic, read, patient_input, canonical_patient_id, ClinicalError

@profile_bp.route('/clinic-details', methods=['GET'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def get_clinic_details():
    from services.clinic_registration import doctor_clinic_details
    return jsonify(data=doctor_clinic_details(firestore.client(), request.user))

@profile_bp.route('/clinic-details/<key>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def save_clinic_details(key):
    from services.clinic_registration import doctor_clinic_details, update_doctor_clinic
    db = firestore.client()
    update_doctor_clinic(db, request.user, key, request.get_json(silent=True))
    return jsonify(data=doctor_clinic_details(db, request.user))

@profile_bp.route('/clinic-subscriptions', methods=['GET'])
@requires_auth
@requires_role(['Doctor', 'Secretary'])
@clinical_errors
def get_clinic_subscriptions():
    from services.subscriptions import staff_notices
    return jsonify(data=staff_notices(firestore.client(), request.user))

@profile_bp.route('', methods=['POST'])
@profile_bp.route('/', methods=['POST'])
@requires_auth
@clinical_errors
def update_profile():
    """Retired compatibility writes must not bypass versioned settings contracts."""
    if not isinstance(request.get_json(silent=True), dict):
        raise ClinicalError('Payload must be an object')
    raise ClinicalError('This profile endpoint is read-only. Use account, patient or professional settings to save changes.', 409)


def own_patient_record(db, tx):
    """Resolve the signed-in patient's canonical record; never accept a client ID."""
    from google.cloud.firestore_v1.base_query import FieldFilter
    uid = request.user['uid']
    user_ref = db.collection('users').document(uid)
    snapshot = read(user_ref, tx)
    if not snapshot.exists:
        raise ClinicalError('Account profile unavailable. Contact the clinic.', 404)
    account = snapshot.to_dict()
    pid = account.get('patientId')
    if not pid:
        links = list(db.collection('patients').where(filter=FieldFilter('uid', '==', uid)).limit(2).stream(transaction=tx))
        if len(links) > 1:
            raise ClinicalError('Patient record linkage needs administrative review.', 409)
        pid = links[0].id if links else uid
    pid, patient = canonical_patient_id(db, pid, tx)
    return user_ref, db.collection('patients').document(pid), patient


@profile_bp.route('/doctor-details', methods=['GET'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def get_doctor_details():
    from services.doctor_settings import doctor_view
    snapshot = firestore.client().collection('users').document(request.user['uid']).get()
    if not snapshot.exists: raise ClinicalError('Doctor profile unavailable. Contact the clinic.', 404)
    return jsonify(doctor_view(snapshot.to_dict())), 200


@profile_bp.route('/doctor-details', methods=['PUT'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def save_doctor_details():
    from services.doctor_settings import changes, doctor_view
    db = firestore.client(); ref = db.collection('users').document(request.user['uid'])
    data = request.get_json(silent=True)
    def update(tx):
        snapshot = read(ref, tx)
        if not snapshot.exists: raise ClinicalError('Doctor profile unavailable. Contact the clinic.', 404)
        row = snapshot.to_dict(); patch = changes(data, row)
        tx.update(ref, {**patch, 'updated_at': firestore.SERVER_TIMESTAMP})
        return doctor_view({**row, **patch})
    return jsonify(details=atomic(db, update)), 200


@profile_bp.route('/patient-details', methods=['GET'])
@requires_auth
@requires_role(['Patient'])
@clinical_errors
def get_patient_details():
    from services.patient_settings import settings_view
    db = firestore.client()
    return jsonify(atomic(db, lambda tx: settings_view(own_patient_record(db, tx)[2]))), 200


@profile_bp.route('/patient-details', methods=['PUT'])
@requires_auth
@requires_role(['Patient'])
@clinical_errors
def save_patient_details():
    from services.patient_settings import settings_changes, settings_view
    data = request.get_json(silent=True)
    db = firestore.client()
    def update(tx):
        user_ref, patient_ref, patient = own_patient_record(db, tx)
        changes = settings_changes(data, patient)
        updated = {**changes, 'updated_at': firestore.SERVER_TIMESTAMP}
        tx.update(patient_ref, updated)
        # Keep account demographic aliases consistent without changing display
        # name, preferences, contact number, or photo.
        user_changes = {key: changes[key] for key in ('dob', 'sexAtBirth', 'address', 'emergencyContact') if key in changes}
        if 'dob' in user_changes:
            user_changes['birthdate'] = user_changes['dob']
        tx.update(user_ref, {**user_changes, 'updated_at': firestore.SERVER_TIMESTAMP})
    atomic(db, update)
    # Re-read resolved timestamps so the returned version matches the next edit.
    result = atomic(db, lambda tx: settings_view(own_patient_record(db, tx)[2]))
    return jsonify(details=result), 200
