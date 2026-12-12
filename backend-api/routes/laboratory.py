from services.operations import bounded_rows
from services.cost_limits import budget
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, patient_ids_for, STAFF_ROLES, CLINICAL_ROLES
from services.clinical_contract import clinical_errors
from services.clinic_registration import require_patient_reference, scoped_patient_rows
from services.lab_results import lab_view, patient_lab_view, administrative_lab_view, submit_result, review_result, submit_document, document_review, check_intake

def visible_lab(user, data, key, collection='laboratory'):
    view = patient_lab_view if user['role'] == 'Patient' else administrative_lab_view if user['role'] == 'Secretary' else lab_view
    return view(data, key, collection)

laboratory_bp = Blueprint('laboratory', __name__)

@laboratory_bp.route('', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
@clinical_errors
def get_laboratory_results():
    db = firestore.client()
    user = request.user
    patient_filter = request.args.get('patientId') or request.args.get('patient_id')
    if patient_filter:
        require_patient_reference(db, user, patient_filter)
    from services.patient_identity import record_ids
    ids = patient_ids_for(user) if user['role'] == 'Patient' else (record_ids(db, patient_filter) if patient_filter else None)
    from services.worklist_pages import paged, worklist
    if paged(request.args):
        return jsonify(worklist(db, user, 'laboratory', request.args, patient_filter)), 200
    results = []
    _, visible = scoped_patient_rows(db, user)
    seen = set()
    for collection in ('laboratory', 'laboratories'):
        col = db.collection(collection)
        docs = list(bounded_rows(col)) if ids is None else [snap for pid in ids for field in ('patientId', 'patient_id') for snap in bounded_rows(col.where(field, '==', pid))]
        for snap in docs:
            if not visible(snap.to_dict()):
                continue
            if collection == 'laboratories' and snap.to_dict().get('migratedTo'):
                target = db.collection('laboratory').document(snap.to_dict()['migratedTo']).get()
                if target.exists:
                    continue
            identity = (collection, snap.id)
            if identity not in seen:
                seen.add(identity)
                results.append(visible_lab(user, snap.to_dict(), snap.id, collection))
    return jsonify(results), 200

@laboratory_bp.route('/<result_id>', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
@clinical_errors
def get_laboratory_result(result_id):
    db = firestore.client()
    collection = 'laboratories' if result_id.startswith('legacy:') else 'laboratory'
    key = result_id.removeprefix('legacy:') if collection == 'laboratories' else result_id
    snap = db.collection(collection).document(key).get()
    if not snap.exists:
        from services.clinical_contract import ClinicalError
        raise ClinicalError('Result not found', 404)
    row = snap.to_dict()
    require_patient_reference(db, request.user, row.get('patientId') or row.get('patient_id'))
    if request.user['role'] == 'Patient' and (row.get('patientId') or row.get('patient_id')) not in patient_ids_for(request.user):
        from services.clinical_contract import ClinicalError
        raise ClinicalError('Access denied', 403)
    return jsonify(status='success', lab=visible_lab(request.user, row, key, collection)), 200


@laboratory_bp.route('/submissions', methods=['POST'])
@requires_auth
# Doctors and patients upload documents; the front desk reviews intake but does not upload.
@requires_role([role for role in STAFF_ROLES if role != 'Secretary'] + ['Patient'])
@clinical_errors
def submit_patient_document():
    row = submit_document(firestore.client(), request.user, request.get_json(silent=True))
    return jsonify(status='success', lab=visible_lab(request.user, row, row['id'])), 201


@laboratory_bp.route('/<result_id>/document-review', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator', 'Secretary'])
@clinical_errors
def review_document(result_id):
    row = document_review(firestore.client(), request.user, result_id, request.get_json(silent=True))
    return jsonify(status='success', lab=visible_lab(request.user, row, row['id'])), 200


@laboratory_bp.route('/<result_id>/intake', methods=['POST'])
@requires_auth
@requires_role(['Secretary', 'Administrator'])
@clinical_errors
def intake(result_id):
    row = check_intake(firestore.client(), request.user, result_id, request.get_json(silent=True))
    return jsonify(status='success', lab=row), 200


@laboratory_bp.route('/<result_id>/retry-reading', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
@clinical_errors
@budget('extract')
def retry_reading(result_id):
    from services.document_processing import retry_read
    row = retry_read(firestore.client(), request.user, result_id, request.get_json(silent=True))
    return jsonify(status='success', lab=visible_lab(request.user, row, row['id'])), 200

@laboratory_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def upload_laboratory_result():
    row = submit_result(firestore.client(), request.user, request.get_json(silent=True))
    return jsonify(status='success', lab=row), 201

@laboratory_bp.route('/<result_id>/review', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def review(result_id):
    revision = review_result(firestore.client(), request.user, result_id, request.get_json(silent=True))
    snap = firestore.client().collection('laboratory').document(result_id).get()
    return jsonify(status='success', revision=revision, lab=lab_view(snap.to_dict(), result_id)), 200


@laboratory_bp.route('/<result_id>/share-with-patient', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def share_with_patient(result_id):
    from services.lab_automatic import release_to_patient
    db = firestore.client()
    release_to_patient(db, request.user, result_id, request.get_json(silent=True))
    snap = db.collection('laboratory').document(result_id).get()
    return jsonify(status='success', lab=lab_view(snap.to_dict(), result_id)), 200


@laboratory_bp.route('/<result_id>/corrections', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def correct_lab_result(result_id):
    from services.lab_automatic import correct_result
    db = firestore.client()
    correct_result(db, request.user, result_id, request.get_json(silent=True))
    snap = db.collection('laboratory').document(result_id).get()
    return jsonify(status='success', lab=lab_view(snap.to_dict(), result_id)), 200
