import logging
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role, patient_access_error, STAFF_ROLES
from services.clinical_contract import clinical_errors, patient_input, patient_view, canonical_patient_id, ClinicalError
from services.dashboard_metrics import visible_patient
from services.operations import indexed_directory, bounded_rows, directory_fields
import os
from utils.audit import log_action
from utils.validators import validate_schema, whitelist_fields

patients_bp = Blueprint('patients', __name__)
db = firestore.client()

@patients_bp.route('/', methods=['GET'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def get_patients():
    """Retrieve all patients, optionally filtered by search term or status, with cursor-based pagination."""
    try:
        search_query = request.args.get('search', '').lower()
        status_filter = request.args.get('status')
        gender_filter = request.args.get('gender', '').lower()
        page_size_arg = request.args.get('pageSize')
        start_after_id = request.args.get('startAfter')
        paginate_flag = request.args.get('paginate')
        
        is_paginated = (paginate_flag == 'true') or bool(start_after_id) or (page_size_arg is not None)
        if is_paginated and os.getenv('DIRECTORY_INDEXED', 'false').lower() == 'true':
            marker = db.collection('operations').document('directory').get()
            if not marker.exists or marker.to_dict().get('version') != 3:
                raise ClinicalError('The indexed directory requires a reviewed complete backfill.', 503)
            page = indexed_directory(db, request.args)
            log_action(request.user['uid'], None, request.user['role'], 'READ_ALL_PATIENTS', 'patients')
            return jsonify(page), 200
        
        try:
            page_size = int(page_size_arg) if page_size_arg else 50
        except ValueError:
            page_size = 50
            
        page_size = min(max(1, page_size), 100)
        
        # Filter before taking a page; legacy rows have no isDeleted field.
        # Phase 5 replaces this compatibility scan with migrated indexed queries.
        include_archived = request.args.get('includeArchived') == 'true' or (status_filter or '').lower() in ('inactive', 'archived')
        patients = []
        for doc in bounded_rows(db.collection('patients')):
            raw = doc.to_dict()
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
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def create_patient():
    data = request.get_json(silent=True)
    row = patient_input(data, create=True)
    row.update(created_at=firestore.SERVER_TIMESTAMP, updated_at=firestore.SERVER_TIMESTAMP, lastVisit=None)
    ref = db.collection('patients').document(data.get('id') or None)
    if '/' in ref.id:
        raise ClinicalError('Invalid patient ID')
    from google.api_core.exceptions import AlreadyExists
    try:
        from services.clinical_contract import atomic
        atomic(db, lambda tx: tx.create(ref, row))
    except AlreadyExists:
        raise ClinicalError('Patient ID already exists', 409)
    response = {k: v for k, v in row.items() if k not in ('created_at', 'updated_at')}
    return jsonify(status='success', patient=patient_view(response, ref.id)), 201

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
        patient_id, _ = canonical_patient_id(db, patient_id)
        doc_ref = db.collection('patients').document(patient_id)
        doc = doc_ref.get()
        if doc.exists:
            patient_data = patient_view(doc.to_dict(), doc.id)
            patient_data['id'] = doc.id
            
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            log_action(uid, user.get('email'), user.get('role'), 'READ_PATIENT', f"patients/{patient_id}")
            
            return jsonify(patient_data), 200
        else:
            return jsonify({'status': 'error', 'message': 'Patient not found; registration or an authorized identity link is required'}), 404
    except ClinicalError:
        raise
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['PUT'])
@requires_auth
@requires_role(STAFF_ROLES)
@clinical_errors
def update_patient(patient_id):
    from services.clinical_contract import atomic, read
    data = request.get_json(silent=True)
    def update(tx):
        pid, old = canonical_patient_id(db, patient_id, tx)
        changes = patient_input(data, old)
        tx.update(db.collection('patients').document(pid), {**changes, 'updated_at': firestore.SERVER_TIMESTAMP})
        return pid
    pid = atomic(db, update)
    return jsonify(status='success', patientId=pid), 200

@patients_bp.route('/<patient_id>', methods=['DELETE'])
@requires_auth
@requires_role(['Administrator'])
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
        def archive(tx):
            current = read(doc_ref, tx)
            if not current.exists: raise ClinicalError('Patient not found', 404)
            tx.update(doc_ref, {**changes, **directory_fields({**current.to_dict(), **changes})})
        atomic(db, archive)
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        return jsonify({"status": "success", "message": "Patient archived successfully"}), 200
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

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
