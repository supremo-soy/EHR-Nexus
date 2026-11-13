from services.operations import bounded_rows
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role, patient_access_error, patient_ids_for
from utils.audit import log_action
from services.clinical_contract import ClinicalError, clinical_errors, object_payload, atomic, read, canonical_patient_id, text

medications_bp = Blueprint('medications', __name__)
db = firestore.client()

@medications_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_medications(patient_id):
    """Retrieve active/completed medications for a patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        # Enforce that patient can only see their own medications
        denied = patient_access_error(patient_id)
        if denied:
            return denied

        meds_ref = db.collection('medications')
        from services.patient_identity import record_ids
        patient_ids = patient_ids_for(user) if role == 'Patient' else record_ids(db, patient_id)
        if role in ('Doctor', 'Secretary'):
            from services.clinic_registration import patient_clinics, patient_reference_visible
            clinics = patient_clinics(db, user)
            patient_ids = [pid for pid in patient_ids if patient_reference_visible(db, pid, clinics)]
        from services.worklist_pages import paged, worklist
        if paged(request.args):
            result = worklist(db, user, 'medications', request.args, patient_id)
            log_action(uid, user.get('email'), role, 'READ_MEDICATIONS', f"medications/patient/{patient_id}")
            return jsonify(result), 200
        docs = [doc for pid in patient_ids for doc in bounded_rows(meds_ref.where('patientId', '==', pid))]
            
        meds_list = []
        for doc in docs:
            med_data = doc.to_dict()
            med_data['id'] = doc.id
            med_data['revision'] = med_data.get('revision') or 0
            meds_list.append(med_data)
        
        # Sort by timestamp descending
        meds_list.sort(key=lambda x: x.get('created_at', 0).timestamp() if hasattr(x.get('created_at'), 'timestamp') else 0, reverse=True)
            
        log_action(uid, user.get('email'), role, 'READ_MEDICATIONS', f"medications/patient/{patient_id}")
        from services.clinician_names import fill_missing_clinician_names
        return jsonify(fill_missing_clinician_names(db, meds_list)), 200
    except ClinicalError as exc:
        from services.public_errors import expected_error
        return expected_error(exc)
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@medications_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
def create_medication():
    """Prescribe a new medication."""
    return jsonify(status='error', message='Issue prescriptions through reviewed signed encounter completion'), 409

@medications_bp.route('/<med_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def update_medication(med_id):
    """Reconcile the active ledger without rewriting a signed prescription."""
    data = object_payload(request.get_json(silent=True), {'status', 'reason', 'expectedRevision'})
    if data.get('status') not in ('Completed', 'Discontinued'):
        raise ClinicalError('Only completion or discontinuation is supported; issue changes through a reviewed encounter')
    reason = text(data.get('reason'), 'Reconciliation reason', True)
    expected = data.get('expectedRevision')
    if type(expected) is not int or expected < 0:
        raise ClinicalError('Refresh medications and supply expectedRevision as a non-negative integer')
    ref = db.collection('medications').document(med_id)
    def reconcile(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Medication not found', 404)
        old = snap.to_dict()
        revision = old.get('revision') or 0
        if revision != expected:
            raise ClinicalError('Medication changed. Refresh before reconciling it.', 409)
        pid, patient = canonical_patient_id(db, old.get('patientId'), tx)
        from services.clinic_registration import require_patient_clinic
        require_patient_clinic(db, request.user, patient, tx)
        lock = db.collection('medication_revisions').document(pid)
        lock_snap = read(lock, tx)
        changes = {'status': data['status'], 'revision': revision + 1, 'reconciliationReason': reason, 'reconciledBy': request.user['uid'], 'updated_at': firestore.SERVER_TIMESTAMP}
        tx.update(ref, changes)
        tx.set(lock, {'revision': (lock_snap.to_dict() or {}).get('revision', 0) + 1, 'updated_at': firestore.SERVER_TIMESTAMP})
        tx.create(db.collection('auditLogs').document(), {'action': 'RECONCILE_MEDICATION', 'userId': request.user['uid'], 'resource': ref.path, 'reason': reason, 'previousRevision': revision, 'revision': revision + 1, 'timestamp': firestore.SERVER_TIMESTAMP})
        return {key:value for key,value in {**old,**changes,'id':med_id}.items() if key not in ('created_at','updated_at')}
    saved = atomic(db, reconcile)
    return jsonify(status='success', medication=saved), 200
