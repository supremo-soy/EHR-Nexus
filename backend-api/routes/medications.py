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
        docs = [doc for pid in patient_ids for doc in bounded_rows(meds_ref.where('patientId', '==', pid))]
            
        meds_list = []
        for doc in docs:
            med_data = doc.to_dict()
            med_data['id'] = doc.id
            meds_list.append(med_data)
        
        # Sort by timestamp descending
        meds_list.sort(key=lambda x: x.get('created_at', 0).timestamp() if hasattr(x.get('created_at'), 'timestamp') else 0, reverse=True)
            
        log_action(uid, user.get('email'), role, 'READ_MEDICATIONS', f"medications/patient/{patient_id}")
        return jsonify(meds_list), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@medications_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def create_medication():
    """Prescribe a new medication."""
    return jsonify(status='error', message='Issue prescriptions through reviewed signed encounter completion'), 409

@medications_bp.route('/<med_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
@clinical_errors
def update_medication(med_id):
    """Reconcile the active ledger without rewriting a signed prescription."""
    data = object_payload(request.get_json(silent=True), {'status', 'reason'})
    if data.get('status') not in ('Completed', 'Discontinued'):
        raise ClinicalError('Only completion or discontinuation is supported; issue changes through a reviewed encounter')
    reason = text(data.get('reason'), 'Reconciliation reason', True)
    ref = db.collection('medications').document(med_id)
    def reconcile(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Medication not found', 404)
        pid, _ = canonical_patient_id(db, snap.to_dict().get('patientId'), tx)
        lock = db.collection('medication_revisions').document(pid)
        lock_snap = read(lock, tx)
        tx.update(ref, {'status': data['status'], 'reconciliationReason': reason, 'reconciledBy': request.user['uid'], 'updated_at': firestore.SERVER_TIMESTAMP})
        tx.set(lock, {'revision': (lock_snap.to_dict() or {}).get('revision', 0) + 1, 'updated_at': firestore.SERVER_TIMESTAMP})
        tx.create(db.collection('auditLogs').document(), {'action': 'RECONCILE_MEDICATION', 'userId': request.user['uid'], 'resource': ref.path, 'reason': reason, 'timestamp': firestore.SERVER_TIMESTAMP})
    atomic(db, reconcile)
    return jsonify(status='success'), 200
