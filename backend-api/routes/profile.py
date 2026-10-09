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
        return jsonify(profile), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

from services.clinical_contract import clinical_errors, atomic, read, patient_input, canonical_patient_id, ClinicalError

@profile_bp.route('', methods=['POST'])
@profile_bp.route('/', methods=['POST'])
@requires_auth
@clinical_errors
def update_profile():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ClinicalError('Payload must be an object')
    user = request.user
    uid = user['uid']
    db = firestore.client()
    user_ref = db.collection('users').document(uid)
    patient_fields = {'name', 'firstName', 'middleName', 'lastName', 'suffixName', 'birthdate', 'dob',
        'civilStatus', 'gender', 'mobileNumber', 'contactNumber', 'bloodType', 'allergies', 'allergyStatus', 'allergyDetails', 'sexAtBirth',
        'chronicDiseases', 'chronicConditions', 'occupation', 'guardianName', 'isPregnant', 'email',
        'address', 'insuranceProvider', 'policyNumber'}
    doctor_fields = {'name', 'specialty', 'license', 'extension', 'phone', 'availability', 'affiliations', 'prcNumber', 'ptrNumber', 'signatureUrl'}
    allowed = patient_fields if user['role'] == 'Patient' else doctor_fields
    # Protected account fields remain ignored for compatibility with profile forms.
    changes = {k: v for k, v in data.items() if k in allowed}
    if user['role'] == 'Patient':
        patient_input(changes)  # Validate before either collection is written.
    def update(tx):
        profile = read(user_ref, tx)
        old = profile.to_dict() if profile.exists else {}
        patient_ref = None
        clinical = None
        if user['role'] == 'Patient':
            pid = old.get('patientId')
            if not pid:
                links = list(db.collection('patients').where('uid', '==', uid).stream(transaction=tx))
                if len(links) > 1:
                    raise ClinicalError('Multiple clinical records require an administrative identity link', 409)
                pid = links[0].id if links else uid
            existing = read(db.collection('patients').document(pid), tx)
            if existing.exists:
                pid, patient = canonical_patient_id(db, pid, tx)
                patient_ref = db.collection('patients').document(pid)
                clinical = patient_input(changes, patient)
        row = {**changes, 'email': user.get('email'), 'updated_at': firestore.SERVER_TIMESTAMP}
        if not profile.exists:
            row.update(role='Patient', created_at=firestore.SERVER_TIMESTAMP)
        tx.set(user_ref, {**old, **row})
        if patient_ref:
            tx.update(patient_ref, {**clinical, 'updated_at': firestore.SERVER_TIMESTAMP})
        return {k: v for k, v in {**old, **row, 'id': uid, 'role': user['role']}.items() if k not in ('created_at', 'updated_at')}
    row = atomic(db, update)
    return jsonify(status='success', profile=row), 200
