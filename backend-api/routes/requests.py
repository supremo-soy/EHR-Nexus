from services.public_errors import expected_error
from services.operations import bounded_rows
import logging
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
import hashlib
import json
from utils.auth import requires_auth, requires_role, patient_ids_for
from services.clinical_contract import atomic, read, canonical_patient_id, ClinicalError, object_payload, text, CLINIC_TZ
from services.clinical_contract import clinical_errors

requests_bp = Blueprint('requests', __name__)
db = firestore.client()
DOCUMENT_TYPES = {'Medical Certificate', 'Lab Report', 'Referral Letter', 'Medical Records'}

@requests_bp.get('/<request_id>/doctor-review')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def doctor_request_review(request_id):
    from services.doctor_request_review import review
    return jsonify(review(db,request.user,request_id))

@requests_bp.get('/<request_id>/doctor-document')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def doctor_request_document(request_id):
    from io import BytesIO
    from flask import send_file
    from services.doctor_request_review import document
    from utils.audit import log_action
    raw,name=document(db,request.user,request_id,request.args.get('version'))
    log_action(request.user['uid'],None,'Doctor','READ_APPROVAL_DOCUMENT','requests/'+request_id)
    response=send_file(BytesIO(raw),download_name=name,as_attachment=True)
    response.headers['Cache-Control']='no-store';response.headers['Content-Security-Policy']="sandbox; default-src 'none'"
    return response

def request_view(row, key):
    def serial(value):
        if isinstance(value, datetime.datetime): return value.isoformat()
        if isinstance(value, list): return [serial(item) for item in value]
        if isinstance(value, dict): return {name: serial(item) for name, item in value.items()}
        return value
    result = {**serial({name: value for name, value in row.items() if name != 'submissionFingerprint'}), 'id': key}
    from services.request_tracking import tracking
    result['tracking'] = tracking(row)
    if request.user['role'] == 'Patient':
        for name in ('draftFileUrl', 'draftFileName', 'draftDigest', 'finalFileUrl', 'finalFileName', 'finalDigest'):
            result.pop(name, None)
        if result.get('status') != 'Released':
            result.pop('fileUrl', None); result.pop('fileName', None)
        if result.get('approval'):
            result['approval'] = {name: result['approval'].get(name) for name in ('doctorName', 'at')}
        result.pop('draftSource', None)
    return result

def requesting_patient(user, data):
    if user['role'] != 'Patient':
        from services.clinic_registration import clinic_patient_id
        return clinic_patient_id(db, user, text(data.get('patientId'), 'Select a patient', True))
    # The account profile and stored UID links are authoritative, never the body.
    if user.get('patientId'):
        return canonical_patient_id(db, user['patientId'])
    candidates = {}
    for candidate in patient_ids_for(user):
        try:
            pid, patient = canonical_patient_id(db, candidate)
            candidates[pid] = patient
        except ClinicalError as exc:
            if exc.status != 404:
                raise
    if len(candidates) != 1:
        raise ClinicalError('Your account needs a confirmed patient record link. Please contact the front desk.', 409)
    return next(iter(candidates.items()))

@requests_bp.get('/source-options')
@requires_auth
@requires_role(['Patient', 'Secretary', 'Administrator'])
@clinical_errors
def request_source_options():
    """Records a new request of this type can name, so the front desk does not have to guess."""
    from services.request_drafts import eligible_sources, patient_card
    document_type = request.args.get('type')
    if document_type not in DOCUMENT_TYPES:
        raise ClinicalError('Select a supported document type')
    patient_id, _ = requesting_patient(request.user, {'patientId': request.args.get('patientId')})
    cards = eligible_sources(db, {'type': document_type, 'patientId': patient_id})
    if request.user['role'] == 'Patient':
        cards = [patient_card(card) for card in cards]
    return jsonify(sources=cards), 200

@requests_bp.route('/<request_id>',methods=['GET'])
@requires_auth
@requires_role(['Patient'])
@clinical_errors
def patient_request_detail(request_id):
    row=_own_request(request_id)
    return jsonify(status='success',request=request_view(row,request_id)),200

def _own_request(request_id):
    from services.clinical_contract import document_id
    document_id(request_id,'requestId')
    snap=db.collection('requests').document(request_id).get()
    if not snap.exists:raise ClinicalError('Request not found',404)
    row=snap.to_dict()
    if row.get('patientId') not in patient_ids_for(request.user):raise ClinicalError('Access denied',403)
    return row

@requests_bp.route('/<request_id>/released-document',methods=['GET'])
@requires_auth
@requires_role(['Patient'])
@clinical_errors
def patient_released_document(request_id):
    from flask import send_file
    from io import BytesIO
    from services.record_request_workflow import needs_doctor
    from services.uploads import filename_from_url
    from services.upload_clearance import require_clean
    row=_own_request(request_id)
    if row.get('status')!='Released' or not row.get('fileUrl') or row.get('fileUrl')!=row.get('finalFileUrl'):raise ClinicalError('No released document is available',409)
    raw=require_clean(db,filename_from_url(row['fileUrl']))
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=row.get('finalDigest') or needs_doctor(row) and (row.get('approval') or {}).get('fileDigest')!=digest:raise ClinicalError('Released document changed. Contact the clinic for a reviewed replacement.',409)
    from utils.audit import log_action
    log_action(request.user['uid'],None,'Patient','READ_RELEASED_PATIENT_DOCUMENT','requests/'+request_id)
    response=send_file(BytesIO(raw),download_name=row.get('fileName') or 'released-document.pdf',as_attachment=True)
    response.headers['Cache-Control']='no-store';response.headers['Content-Security-Policy']="sandbox; default-src 'none'"
    return response

@requests_bp.route('/', methods=['GET'])
@requires_auth
def get_requests():
    """Retrieve record requests."""
    try:
        user = request.user
        role = user.get('role', 'Patient')
        from services.clinic_registration import scoped_patient_rows

        from services.worklist_pages import paged, worklist
        if paged(request.args):
            return jsonify(worklist(db, user, 'requests', request.args)), 200
        requests_ref = db.collection('requests')
        if role == 'Patient':
            docs = [doc for pid in patient_ids_for(user) for doc in bounded_rows(requests_ref.where('patientId', '==', pid))]
        elif role == 'Doctor':
            docs = bounded_rows(requests_ref.where('assignedDoctorId', '==', user['uid']))
        else:
            docs = bounded_rows(requests_ref)
            
        requests_list = []
        _, visible = scoped_patient_rows(db, user)
        for doc in docs:
            row = doc.to_dict()
            if visible(row):
                requests_list.append(request_view(row, doc.id))
        
        # Sort by timestamp if exists
        requests_list.sort(key=lambda x: (str(x.get('created_at') or x.get('date') or ''), x['id']), reverse=True)
            
        return jsonify(requests_list), 200
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        logging.getLogger('operations').error('operation_failed')
        return jsonify(status='error', message='Record requests are temporarily unavailable. Please retry.'), 503

@requests_bp.route('/', methods=['POST'])
@requires_auth
def create_request():
    """Create a new record request."""
    try:
        data = object_payload(request.get_json(silent=True), {'patient', 'patientId', 'type', 'date', 'status', 'reason', 'idempotencyKey', 'sourceId'})
        document_type = text(data.get('type'), 'Document type', True)
        if document_type not in DOCUMENT_TYPES:
            raise ClinicalError('Select a supported document type')
        reason = text(data.get('reason', ''), 'Reason for request')
        if len(reason) > 3000:
            raise ClinicalError('Reason must be 3,000 characters or fewer')
        user = request.user
        patient_id, patient = requesting_patient(user, data)
        requested_source = None
        if data.get('sourceId') not in (None, ''):
            # Optional: the exact record the patient wants. It must be one this document can be made from.
            from services.request_drafts import load_source, source_kind
            source_id = text(data['sourceId'], 'Selected record', True)
            kind = source_kind(document_type)
            chosen = load_source(db, {'type': document_type, 'patientId': patient_id}, kind, source_id)
            requested_source = {'type': kind, 'id': source_id, 'date': chosen['date']}
        identity = [patient_id, document_type, reason] + ([requested_source['id']] if requested_source else [])
        fingerprint = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
        token = data.get('idempotencyKey')
        if token is not None:
            token = text(token, 'Submission key', True)
            if len(token) > 128:
                raise ClinicalError('Invalid submission key')
        now = datetime.datetime.now(CLINIC_TZ)
        from services.record_request_workflow import history_entry
        from services.request_tracking import default_due, notification_plan, write_notifications
        actor_profile = db.collection('users').document(user['uid']).get().to_dict() or {}
        new_request = {
            "patient": patient.get('name'),
            "patientId": patient_id,
            "type": document_type,
            "reason": reason,
            "date": now.date().isoformat(),
            "dueDate": default_due(now),
            "status": 'Pending Review',
            "workflowVersion": 2, "revision": 0,
            "history": [history_entry('Pending Review', user, actor_profile)],
            "createdBy": user['uid'],
            **({"requestedSource": requested_source} if requested_source else {}),
            "submissionFingerprint": fingerprint,
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        key = 'submission-' + hashlib.sha256(f'{user["uid"]}:{token}'.encode()).hexdigest() if token else None
        doc_ref = db.collection('requests').document(key)
        def create(tx):
            from services.clinic_registration import require_patient_reference
            require_patient_reference(db, user, patient_id, tx)
            previous = read(doc_ref, tx)
            if previous.exists:
                row = previous.to_dict()
                if row.get('submissionFingerprint') != fingerprint:
                    raise ClinicalError('This submission changed. Reload requests before submitting another request.', 409)
                return request_view(row, doc_ref.id), True
            plan = notification_plan(db, tx, new_request, doc_ref.id, 0, 'create')
            tx.create(doc_ref, new_request)
            write_notifications(db, tx, plan)
            return request_view({key: value for key, value in new_request.items() if key != 'created_at'}, doc_ref.id), False
        response_data, replayed = atomic(db, create)
        return jsonify({
            "status": "success",
            "request": response_data
        }), 200 if replayed else 201
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        logging.getLogger('operations').error('record_request_create_failed')
        return jsonify(status='error', message='The request could not be confirmed. Retry the same submission before creating another.'), 503

@requests_bp.route('/<request_id>/actions', methods=['POST'])
@requires_auth
@requires_role(['Secretary', 'Administrator', 'Doctor'])
def request_action(request_id):
    try:
        from services.record_request_workflow import transition
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or 'expectedRevision' not in data:
            raise ClinicalError('Reload the request and provide its current revision')
        row = transition(db, request.user, request_id, data)
        return jsonify(status='success', request=request_view(row, request_id)), 200
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        logging.getLogger('operations').error('record_request_action_failed')
        return jsonify(status='error', message='The change could not be confirmed. Reload the request before repeating it.'), 503

@requests_bp.route('/<request_id>', methods=['PUT'])
@requires_auth
@requires_role(['Secretary', 'Administrator'])
def update_request(request_id):
    """Compatibility route; clinical approval and revision rules cannot be bypassed."""
    try:
        from services.record_request_workflow import transition
        data = object_payload(request.get_json(silent=True), {'status', 'fileUrl', 'fileName', 'releasedAt', 'expectedRevision', 'reason', 'doctorId'})
        action = {'Processing': 'start', 'Approved': 'prepare', 'Released': 'release', 'Declined': 'decline'}.get(data.pop('status', None))
        data.pop('releasedAt', None)
        row = transition(db, request.user, request_id, {**data, 'action': action}, legacy=True)
        return jsonify(status='success', request=request_view(row, request_id)), 200
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        logging.getLogger('operations').error('record_request_action_failed')
        return jsonify(status='error', message='The change could not be confirmed. Reload before repeating it.'), 503

@requests_bp.route('/<request_id>/sources', methods=['GET'])
@requires_auth
@requires_role(['Secretary', 'Administrator', 'Doctor'])
def request_sources(request_id):
    try:
        from services.request_drafts import sources
        return jsonify(sources=sources(db, request.user, request_id)), 200
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        return jsonify(status='error', message='Source records could not load. Please retry.'), 503

@requests_bp.route('/<request_id>/draft', methods=['POST'])
@requires_auth
@requires_role(['Secretary', 'Administrator'])
def generate_request_draft(request_id):
    return generate_request_document(request_id, False)

@requests_bp.route('/<request_id>/preview-draft', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def preview_request_draft(request_id):
    try:
        from services.request_drafts import generate
        result = generate(db, request.user, request_id, request.get_json(silent=True), final=True, preview=True)
        return jsonify(result), 200, {'Cache-Control': 'private, no-store'}
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        return jsonify(status='error', message='The preview could not load. Please retry.'), 503


@requests_bp.route('/<request_id>/finalize-draft', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def sign_request_draft(request_id):
    return generate_request_document(request_id, True)

def generate_request_document(request_id, final):
    try:
        from services.request_drafts import generate
        row = generate(db, request.user, request_id, request.get_json(silent=True), final=final)
        return jsonify(status='success', request=request_view(row, request_id)), 200
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        logging.getLogger('operations').error('request_document_generation_failed')
        return jsonify(status='error', message='Document generation could not be confirmed. Reload the request before repeating it.'), 503
