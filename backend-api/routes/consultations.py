from services.operations import bounded_rows
import logging
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, patient_access_error, patient_ids_for, CLINICAL_ROLES
from utils.audit import log_action
from utils.validators import validate_schema

consultations_bp = Blueprint('consultations', __name__)
db = firestore.client()

@consultations_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_consultations(patient_id):
    """Retrieve consultation history for a specific patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        denied = patient_access_error(patient_id)
        if denied:
            return denied
        from services.patient_identity import record_ids
        patient_ids = patient_ids_for(user) if role == 'Patient' else record_ids(db, patient_id)

        # Fetch consultations matching any of the resolved patient IDs
        consultations = []
        seen_ids = set()
        for pid in patient_ids:
            pid_docs = bounded_rows(db.collection('consultations').where('patientId', '==', pid))
            for doc in pid_docs:
                if doc.id not in seen_ids:
                    seen_ids.add(doc.id)
                    cons_data = doc.to_dict()
                    cons_data['id'] = doc.id
                    cons_data['addenda'] = [dict(a.to_dict(), id=a.id) for a in bounded_rows(db.collection('consultations').document(doc.id).collection('addenda'), 100)]
                    consultations.append(cons_data)

        # Sort descending by date
        consultations.sort(
            key=lambda x: x.get('date', 0).timestamp() if hasattr(x.get('date'), 'timestamp') else 0,
            reverse=True
        )

        log_action(uid, user.get('email'), role, 'READ_CONSULTATIONS', f"consultations?patientId={patient_id}")

        return jsonify(consultations), 200
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

@consultations_bp.route('/history', methods=['GET'])
@requires_auth
@requires_role(CLINICAL_ROLES)
def get_doctor_consultations():
    """Retrieve all completed consultations for the logged-in doctor."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        # Optional date filters
        start_date = request.args.get('startDate')
        end_date = request.args.get('endDate')

        # Include doctor's consultations plus unassigned/clinic consultations
        docs_assigned = list(bounded_rows(db.collection('consultations').where('doctorId', '==', uid)))
        docs_all = list(bounded_rows(db.collection('consultations')))
        docs_unassigned = [d for d in docs_all if not d.to_dict().get('doctorId') or d.to_dict().get('doctorId') in ['unknown', 'None', '']]
        
        seen_ids = set()
        docs = []
        for doc in docs_assigned + docs_unassigned:
            if doc.id not in seen_ids:
                seen_ids.add(doc.id)
                docs.append(doc)
            
        consultations = []
        for doc in docs:
            cons_data = doc.to_dict()
            cons_data['id'] = doc.id
            cons_data['addenda'] = [dict(a.to_dict(), id=a.id) for a in bounded_rows(db.collection('consultations').document(doc.id).collection('addenda'), 100)]
            
            # Fetch patient details to enrich the response
            patient_id = cons_data.get('patientId')
            if patient_id:
                patient_doc = db.collection('patients').document(patient_id).get()
                if patient_doc.exists:
                    p_data = patient_doc.to_dict()
                    cons_data['patient'] = patient_view(p_data, patient_id)
            
            # Filter by date if provided (assuming string date in ISO format or timestamp)
            # A more robust date filtering could be added here
            
            consultations.append(cons_data)
            
        # Sort in memory descending by date
        consultations.sort(key=lambda x: x.get('date', 0).timestamp() if hasattr(x.get('date'), 'timestamp') else 0, reverse=True)
            
        log_action(uid, user.get('email'), role, 'READ_DOCTOR_CONSULTATIONS', f"consultations/history")
            
        return jsonify(consultations), 200
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

from services.clinical_contract import (ClinicalError, clinical_errors, atomic, read,
    canonical_patient_id, object_payload, soap_input, text, patient_view)
from services.encounters import complete_encounter, digest

DRAFT_FIELDS = {'patientId', 'soap', 'status', 'finalDiagnosis', 'aiData', 'appointmentId', 'expectedRevision', 'doctorId', 'date'}

@consultations_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def create_consultation():
    data = object_payload(request.get_json(silent=True), DRAFT_FIELDS)
    if data.get('status', 'Draft') != 'Draft':
        raise ClinicalError('Use the dedicated completion endpoint to finalize')
    if data.get('doctorId', request.user['uid']) != request.user['uid']:
        raise ClinicalError('Encounter doctor is the authenticated doctor', 403)
    pid, _ = canonical_patient_id(db, data.get('patientId'))
    ref = db.collection('consultations').document()
    row = {'patientId': pid, 'doctorId': request.user['uid'], 'status': 'Draft', 'schemaVersion': 2,
           'soap': soap_input(data.get('soap', {})), 'finalDiagnosis': text(data.get('finalDiagnosis', ''), 'finalDiagnosis'),
           'aiData': data.get('aiData', {}), 'appointmentId': data.get('appointmentId'), 'revision': 1,
           'date': firestore.SERVER_TIMESTAMP, 'created_at': firestore.SERVER_TIMESTAMP}
    if row['appointmentId']:
        appt = db.collection('appointments').document(row['appointmentId']).get()
        a = appt.to_dict() if appt.exists else {}
        if a.get('patientId') != pid or a.get('doctorId') != request.user['uid']:
            raise ClinicalError('Appointment must belong to this patient and doctor', 409)
    atomic(db, lambda tx: tx.create(ref, row))
    return jsonify(status='success', consultation={**{k: v for k, v in row.items() if k not in ('date', 'created_at')}, 'id': ref.id}), 201

@consultations_bp.route('/<consultation_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def update_consultation(consultation_id):
    data = object_payload(request.get_json(silent=True), DRAFT_FIELDS)
    if data.get('status', 'Draft') != 'Draft':
        raise ClinicalError('Use the dedicated completion endpoint to finalize')
    ref = db.collection('consultations').document(consultation_id)
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Consultation not found', 404)
        old = snap.to_dict()
        if old.get('doctorId') != request.user['uid']:
            raise ClinicalError('Only the encounter doctor may edit', 403)
        if old.get('status') == 'Finalized':
            raise ClinicalError('Signed content is immutable; append an addendum', 409)
        if data.get('expectedRevision') != old.get('revision', 0):
            raise ClinicalError('Consultation changed; reload before editing', 409)
        if data.get('patientId', old['patientId']) != old['patientId'] or data.get('doctorId', old['doctorId']) != old['doctorId']:
            raise ClinicalError('Encounter relationships cannot be changed')
        if 'appointmentId' in data and data['appointmentId'] != old.get('appointmentId'):
            raise ClinicalError('Encounter appointment cannot be changed')
        changes = {'revision': old.get('revision', 0) + 1, 'updated_at': firestore.SERVER_TIMESTAMP}
        if 'soap' in data:
            changes['soap'] = soap_input(data['soap'])
        if 'finalDiagnosis' in data:
            changes['finalDiagnosis'] = text(data['finalDiagnosis'], 'finalDiagnosis')
        if 'aiData' in data:
            changes['aiData'] = data['aiData']
        tx.update(ref, changes)
        return {**old, **changes}
    row = atomic(db, update)
    return jsonify(status='success', consultation={**{k: v for k, v in row.items() if k not in ('date', 'created_at', 'updated_at')}, 'id': ref.id}), 200

@consultations_bp.route('/complete', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def complete():
    outcome = complete_encounter(db, request.user, request.get_json(silent=True))
    return jsonify(status='success', completion=outcome), 200

@consultations_bp.route('/<consultation_id>/finalize', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def finalize_consultation(consultation_id):
    payload = request.get_json(silent=True) or {}
    if not payload:
        snap = db.collection('consultations').document(consultation_id).get()
        if not snap.exists:
            raise ClinicalError('Consultation not found', 404)
        row = snap.to_dict()
        if row.get('doctorId') != request.user['uid']:
            raise ClinicalError('Only the encounter doctor may sign', 403)
        if row.get('status') == 'Finalized' and row.get('completion'):
            return jsonify(status='success', completion=row['completion']), 200
        payload = {'idempotencyKey': f'finalize:{consultation_id}', 'expectedRevision': row.get('revision', 0)}
    outcome = complete_encounter(db, request.user, payload, consultation_id)
    return jsonify(status='success', completion=outcome), 200

@consultations_bp.route('/<consultation_id>/addenda', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def append_addendum(consultation_id):
    payload = object_payload(request.get_json(silent=True), {'text', 'idempotencyKey'})
    body = text(payload.get('text'), 'Addendum text', True)
    key = text(payload.get('idempotencyKey'), 'idempotencyKey', True)
    ref = db.collection('consultations').document(consultation_id)
    add_ref = ref.collection('addenda').document(digest([request.user['uid'], key]))
    def append(tx):
        snap = read(ref, tx)
        previous = read(add_ref, tx)
        if not snap.exists:
            raise ClinicalError('Consultation not found', 404)
        if snap.to_dict().get('doctorId') != request.user['uid']:
            raise ClinicalError('Only the encounter doctor may append', 403)
        if snap.to_dict().get('status') != 'Finalized':
            raise ClinicalError('Addenda require a signed encounter', 409)
        if previous.exists:
            if previous.to_dict()['text'] != body:
                raise ClinicalError('Addendum key already used', 409)
            return
        tx.create(add_ref, {'text': body, 'authorId': request.user['uid'], 'signedAt': firestore.SERVER_TIMESTAMP})
    atomic(db, append)
    return jsonify(status='success', id=add_ref.id), 201
