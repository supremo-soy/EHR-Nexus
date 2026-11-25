from services.operations import bounded_rows
import logging
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, patient_access_error, patient_ids_for, CLINICAL_ROLES
from utils.audit import log_action
from utils.validators import validate_schema
from services.clinical_contract import ClinicalError, clinical_errors

consultations_bp = Blueprint('consultations', __name__)
db = firestore.client()

@consultations_bp.route('/patient-record/<consultation_id>',methods=['GET'])
@requires_auth
@requires_role(['Patient'])
@clinical_errors
def patient_signed_record(consultation_id):
    from services.clinical_contract import document_id
    document_id(consultation_id,'consultationId')
    snap=db.collection('consultations').document(consultation_id).get()
    if not snap.exists:raise ClinicalError('Consultation not found',404)
    row=snap.to_dict()
    if row.get('patientId') not in patient_ids_for(request.user):raise ClinicalError('Access denied',403)
    if row.get('status')!='Finalized':raise ClinicalError('This encounter is not finalized',409)
    from services.clinician_names import fill_missing_clinician_names
    fill_missing_clinician_names(db, [row])
    allowed=('date','encounterDate','doctorName','doctorNameSource','status','finalizedAt','revision','soap','finalDiagnosis','clinicalSnapshot','encounterAge','ageProvenance','vitalSnapshotSource')
    from services.clinical_context import signed_addenda
    from routes.orders import order_view
    record={key:row[key] for key in allowed if key in row}
    record.update(id=consultation_id,addenda=signed_addenda(db,consultation_id))
    orders=[order_view(doc.to_dict(),doc.id) for doc in bounded_rows(db.collection('orders').where('consultationId','==',consultation_id)) if doc.to_dict().get('patientId')==row['patientId'] and str(doc.to_dict().get('status','')).strip().lower() not in ('draft','unsigned')]
    log_action(request.user['uid'],None,'Patient','READ_SIGNED_PATIENT_VISIT','consultations/'+consultation_id)
    return jsonify(status='success',consultation=record,orders=orders),200

@consultations_bp.route('/completion-status', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def completion_status():
    """Read an actor-scoped receipt without replaying a clinical command."""
    from services.clinical_contract import object_payload, text
    from services.encounters import digest
    data = object_payload(request.get_json(silent=True), {'command'})
    command = data.get('command')
    if not isinstance(command, dict): raise ClinicalError('The exact retained completion command is required')
    import json
    if len(json.dumps(command).encode()) > 256 * 1024: raise ClinicalError('Completion request exceeds 256 KB')
    key = text(command.get('idempotencyKey'), 'idempotencyKey', True)
    if len(key) > 128: raise ClinicalError('Invalid completion key')
    try: fingerprint = digest(command)
    except (TypeError, ValueError): raise ClinicalError('Invalid completion command') from None
    identity = digest([request.user['uid'], key])
    receipt = db.collection('encounter_commands').document(identity).get()
    if not receipt.exists: return jsonify(status='success', state='unconfirmed', completion=None), 200
    row = receipt.to_dict()
    if row.get('fingerprint') != fingerprint or not isinstance(row.get('consultationId'), str) or not row['consultationId'] or '/' in row['consultationId']:
        raise ClinicalError('The receipt does not match this exact signing request. Review the signed encounter.', 409)
    record = db.collection('consultations').document(row['consultationId']).get()
    signed = record.to_dict() if record.exists else {}
    if signed.get('doctorId') != request.user['uid'] or signed.get('status') != 'Finalized' or signed.get('completionKey') != identity or not isinstance(row.get('outcome'), dict) or row['outcome'].get('consultationId') != record.id or row['outcome'].get('status') != 'Finalized':
        raise ClinicalError('The saved receipt needs clinical review. Do not create a replacement signing request.', 409)
    log_action(request.user['uid'], None, 'Doctor', 'READ_COMPLETION_STATUS', 'encounter_commands/'+identity)
    return jsonify(status='success', state='confirmed', completion=row['outcome']), 200

@consultations_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
@clinical_errors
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
        if role in ('Doctor', 'Secretary'):
            from services.clinic_registration import patient_clinics, patient_reference_visible
            clinics = patient_clinics(db, user)
            patient_ids = [pid for pid in patient_ids if patient_reference_visible(db, pid, clinics)]

        from services.worklist_pages import paged, worklist
        if paged(request.args):
            result = worklist(db, user, 'consultations', request.args, patient_id)
            log_action(uid, user.get('email'), role, 'READ_CONSULTATIONS', f"consultations?patientId={patient_id}")
            return jsonify(result), 200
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
                    from services.clinical_context import signed_addenda
                    cons_data['addenda'] = signed_addenda(db, doc.id)
                    consultations.append(cons_data)

        # Sort descending by date
        consultations.sort(
            key=lambda x: x.get('date', 0).timestamp() if hasattr(x.get('date'), 'timestamp') else 0,
            reverse=True
        )

        log_action(uid, user.get('email'), role, 'READ_CONSULTATIONS', f"consultations?patientId={patient_id}")

        from services.clinician_names import fill_missing_clinician_names
        return jsonify(fill_missing_clinician_names(db, consultations)), 200
    except ClinicalError:
        raise
    except Exception:

        logging.getLogger('operations').error('operation_failed')
        return jsonify(status='error', message='Consultations could not be loaded. Please retry.'), 503

from services.clinical_contract import (ClinicalError, clinical_errors, atomic, read,
    canonical_patient_id, object_payload, soap_input, text, patient_view)
from services.encounters import complete_encounter, digest
from services.consultation_history import list_history, consultation_record


@consultations_bp.route('/queue', methods=['GET'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def get_consultation_queue():
    from services.consultation_queue import consultation_queue
    result = consultation_queue(db, request.user, params=request.args)
    log_action(request.user['uid'], None, request.user['role'], 'READ_CONSULTATION_QUEUE', 'consultations/queue')
    return jsonify(result), 200


@consultations_bp.route('/history', methods=['GET'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def get_doctor_consultations():
    """List history summaries; load notes/addenda/orders only when opened."""
    user = request.user
    result = list_history(db, user['uid'], request.args, oversight=user['role'] == 'Administrator', actor=user)
    log_action(user['uid'], user.get('email'), user['role'], 'READ_DOCTOR_CONSULTATIONS', 'consultations/history')
    return jsonify(result), 200


@consultations_bp.route('/record/<consultation_id>', methods=['GET'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def get_consultation_record(consultation_id):
    user = request.user
    from services.clinic_registration import require_patient_reference
    snap = db.collection('consultations').document(consultation_id).get()
    if snap.exists:
        require_patient_reference(db, user, snap.to_dict().get('patientId'))
    current_signature = None
    if user['role'] == 'Doctor' and request.args.get('signaturePreview') == 'current':
        current_signature = request.account_profile.get('signatureUrl')
    result = consultation_record(db, user['uid'], consultation_id, current_signature=current_signature)
    log_action(user['uid'], user.get('email'), user['role'], 'READ_CONSULTATION', f'consultations/{consultation_id}')
    return jsonify(result), 200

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
    ref = db.collection('consultations').document()
    row = {'doctorId': request.user['uid'], 'status': 'Draft', 'schemaVersion': 2,
           'soap': soap_input(data.get('soap', {})), 'finalDiagnosis': text(data.get('finalDiagnosis', ''), 'finalDiagnosis'),
           'aiData': data.get('aiData', {}), 'appointmentId': data.get('appointmentId'), 'revision': 1,
           'date': firestore.SERVER_TIMESTAMP, 'created_at': firestore.SERVER_TIMESTAMP}
    def create(tx):
        pid, patient = canonical_patient_id(db, data.get('patientId'), tx)
        from services.clinic_registration import require_patient_clinic
        require_patient_clinic(db, request.user, patient, tx)
        from services.subscriptions import patient_clinic_id, require_writable
        require_writable(db, patient_clinic_id(patient), tx)
        if row['appointmentId']:
            from services.clinical_contract import document_id
            document_id(row['appointmentId'], 'appointmentId')
            appt = read(db.collection('appointments').document(row['appointmentId']), tx)
            a = appt.to_dict() if appt.exists else {}
            if a.get('patientId') != pid or a.get('doctorId') != request.user['uid']:
                raise ClinicalError('Appointment must belong to this patient and doctor', 409)
            if a.get('consultationId') or a.get('status') in ('completed', 'cancelled', 'declined', 'expired'):
                raise ClinicalError('This appointment cannot start another encounter', 409)
            if a.get('paymentVersion') == 1 and (a.get('status') != 'confirmed' or a.get('paymentStatus') != 'paid'):
                raise ClinicalError('This appointment is awaiting verified payment', 409)
        tx.create(ref, {**row, 'patientId': pid})
        return pid
    row['patientId'] = atomic(db, create)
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

def _issue_prescription_pdfs(outcome):
    """Prepare the signed prescription PDF straight after signing; returns its state.

    The signature is already committed and the stored completion is never changed, so
    replays stay identical. A failure leaves the order 'pending' or 'failed' and the
    doctor can still use Generate/Retry PDF on the Orders page.
    """
    if not isinstance(outcome, dict) or outcome.get('documentStatus') != 'pending':
        return 'not-required'
    from services.documents import generate_document_job
    state = 'not-required'
    for order_id in outcome.get('orderIds') or []:
        if not str(order_id).endswith('-rx'):
            continue
        try:
            generate_document_job(db, request.user, order_id)
            state = 'ready'
        except Exception as exc:  # never undo a committed signature
            logging.getLogger(__name__).warning('Automatic prescription PDF not prepared: %s', type(exc).__name__)
            return 'pending'
    return state


@consultations_bp.route('/complete', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def complete():
    outcome = complete_encounter(db, request.user, request.get_json(silent=True))
    return jsonify(status='success', completion=outcome, prescriptionPdf=_issue_prescription_pdfs(outcome)), 200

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
    return jsonify(status='success', completion=outcome, prescriptionPdf=_issue_prescription_pdfs(outcome)), 200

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
        tx.create(add_ref, {'text': body, 'authorId': request.user['uid'], 'authorName': (getattr(request, 'account_profile', {}) or {}).get('name') or '', 'signedAt': firestore.SERVER_TIMESTAMP})
    atomic(db, append)
    return jsonify(status='success', id=add_ref.id), 201
