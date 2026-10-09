from services.operations import bounded_rows
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, patient_ids_for, STAFF_ROLES, CLINICAL_ROLES
from services.clinical_contract import clinical_errors
from services.lab_results import lab_view, submit_result, review_result

laboratory_bp = Blueprint('laboratory', __name__)

@laboratory_bp.route('', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES + ['Patient'])
def get_laboratory_results():
    db = firestore.client()
    user = request.user
    patient_filter = request.args.get('patientId') or request.args.get('patient_id')
    from services.patient_identity import record_ids
    ids = patient_ids_for(user) if user['role'] == 'Patient' else (record_ids(db, patient_filter) if patient_filter else None)
    results = []
    seen = set()
    for collection in ('laboratory', 'laboratories'):
        col = db.collection(collection)
        docs = list(bounded_rows(col)) if ids is None else [snap for pid in ids for field in ('patientId', 'patient_id') for snap in bounded_rows(col.where(field, '==', pid))]
        for snap in docs:
            if collection == 'laboratories' and snap.to_dict().get('migratedTo'):
                target = db.collection('laboratory').document(snap.to_dict()['migratedTo']).get()
                if target.exists:
                    continue
            identity = (collection, snap.id)
            if identity not in seen:
                seen.add(identity)
                results.append(lab_view(snap.to_dict(), snap.id, collection))
    return jsonify(results), 200

@laboratory_bp.route('', methods=['POST'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def upload_laboratory_result():
    row = submit_result(firestore.client(), request.user, request.get_json(silent=True))
    return jsonify(status='success', lab=row), 201

@laboratory_bp.route('/<result_id>/review', methods=['POST'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def review(result_id):
    revision = review_result(firestore.client(), request.user, result_id, request.get_json(silent=True))
    return jsonify(status='success', revision=revision), 200
