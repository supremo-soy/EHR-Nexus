import os
from functools import wraps
import sys
import logging
import time
import uuid
from flask import Flask, jsonify, request, redirect, g
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import HTTPException

# Ensure backend directory takes precedence in sys.path
backend_dir = os.path.abspath(os.path.dirname(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

# Load environment variables
sys.path.insert(0, os.path.dirname(backend_dir))
from clinical_core.error_safety import generic_message
from clinical_core.safe_access_logging import install_access_redaction
install_access_redaction()
from clinical_core.runtime_secrets import load_local_environment
load_local_environment(backend_dir)
from services.runtime import validate_production, readiness
validate_production()
from services.payment_setup import validate_payment_environment
validate_payment_environment()

from ai_engine import AIEngine
from services.clinical_contract import ClinicalError
from clinical_core.input_validation import ClinicalInputError
from services.public_errors import expected_error
from firebase_config import initialize_firebase, verify_token

# Initialize Firebase Connection BEFORE importing blueprints
initialize_firebase()
from firebase_admin import firestore
db = firestore.client()

# Import blueprints
from routes.patients import patients_bp
from routes.appointments import appointments_bp
from routes.consultations import consultations_bp
from routes.orders import orders_bp
from routes.laboratory import laboratory_bp
from routes.profile import profile_bp
from routes.account import account_bp
from routes.dashboard import dashboard_bp
from routes.upload import upload_bp
from routes.admin import admin_bp
from routes.requests import requests_bp
from routes.doctors import doctors_bp
from routes.clinic import clinic_bp
from routes.payments import payments_bp
from routes.cds_hooks import cds_hooks_bp
from routes.medications import medications_bp
from routes.notifications import notifications_bp
from routes.drafts import drafts_bp
from routes.operations import operations_bp
from routes.finding_reviews import finding_reviews_bp

app = Flask(__name__)
if os.getenv('CLINIC_DOCUMENT_NAME', '').strip():
    app.config['CLINIC_DOCUMENT_INFO'] = {
        'name': os.environ['CLINIC_DOCUMENT_NAME'].strip(),
        'address': os.getenv('CLINIC_DOCUMENT_ADDRESS', '').strip(),
        'contact': os.getenv('CLINIC_DOCUMENT_CONTACT', '').strip(),
    }
app.register_blueprint(finding_reviews_bp, url_prefix='/api/v1/ai')
app.url_map.strict_slashes = False
logging.basicConfig(level=logging.INFO)

@app.before_request
def request_metadata():
    g.request_id, g.request_started = uuid.uuid4().hex, time.monotonic()
    if os.getenv('MAINTENANCE_MODE') == 'true' and request.endpoint not in ('health_check', 'ready_check'):
        return jsonify(status='error', message='The system is undergoing maintenance. Please retry later.'), 503

@app.after_request
def response_metadata(response):
    from services.public_errors import normalize_error
    response=normalize_error(response)
    response.headers['X-Request-ID'] = getattr(g, 'request_id', '')
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    if response.status_code in (401,403,429) and not getattr(g,'security_denial_recorded',False):
        from services.access_security import security_event
        security_event('rate_limit' if response.status_code==429 else 'request_denied',response.status_code,getattr(request,'user',{}).get('role'))
    logging.getLogger('operations').info('request_completed endpoint=%s status=%s duration_ms=%s query_documents=%s request_id=%s',
        request.endpoint or 'unmatched', response.status_code, round((time.monotonic() - getattr(g, 'request_started', time.monotonic())) * 1000), getattr(g, 'query_documents', 0), getattr(g, 'request_id', ''))
    return response

def get_user_key():
    if hasattr(request, 'user') and request.user:
        return request.user.get('uid', get_remote_address())
    return get_remote_address()

# Rate limiting
limiter = Limiter(
    get_user_key,
    app=app,
    default_limits=["5000 per day", "1000 per hour"],
    storage_uri=os.getenv('RATELIMIT_STORAGE_URI', 'memory://')
)

@app.post('/api/v1/auth/password-reset')
@limiter.limit('5 per minute', key_func=get_remote_address)
def password_reset_email():
    from services.password_recovery import recover
    from services.clinical_contract import ClinicalError
    from services.public_errors import expected_error
    try:
        message = recover(firestore.client(), request.get_json(silent=True), get_remote_address())
        return jsonify(status='success', message=message)
    except ClinicalError as exc:
        return expected_error(exc)
    except Exception:
        return jsonify(status='error', message='Password recovery is temporarily unavailable. Please try again later.'), 503

@app.before_request
def redirect_to_v1():
    # If the request path starts with /api/ but not /api/v1/ or /api/health or /api/test
    if request.path.startswith('/api/') and not request.path.startswith('/api/v1/'):
        if request.path in ['/api/health', '/api/test']:
            return
        new_path = request.path.replace('/api/', '/api/v1/', 1)
        if request.query_string:
            new_path += '?' + request.query_string.decode('utf-8')
        return redirect(new_path, code=307)

@app.errorhandler(Exception)
def handle_exception(e):
    # pass through HTTP errors
    if isinstance(e, HTTPException):
        response=e.get_response()
        response.set_data(jsonify({
            "status": "error",
            "message": generic_message(e.code),
            "code": e.code
        }).get_data())
        response.content_type='application/json'
        return response
    # now you're handling non-HTTP exceptions only
    from services import daily_limit
    if daily_limit.exhausted(e):
        logging.getLogger('operations').error('request_failed exception_type=ResourceExhausted cause=daily_quota request_id=%s', getattr(g,'request_id',''))
        return daily_limit.response()
    logging.getLogger('operations').error('request_failed exception_type=%s request_id=%s', type(e).__name__,getattr(g,'request_id',''))
    return jsonify({
        "status": "error",
        "message": "An unexpected error occurred. Please try again later.",
        "code": 500
    }), 500

# Enable CORS for the React frontend
allowed_origins = os.getenv('ALLOWED_ORIGINS', 'http://localhost:5173').split(',')
CORS(app, resources={r"/api/*": {"origins": allowed_origins}}, expose_headers=['X-Request-ID','X-Application-Session'])

# Ensure uploads directory exists
UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER') or os.path.join(os.path.dirname(__file__), 'uploads')
os.environ['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_CONTENT_LENGTH', 16 * 1024 * 1024))  # 16 MB max upload limit

# Register blueprints
app.register_blueprint(patients_bp, url_prefix='/api/v1/patients')
app.register_blueprint(appointments_bp, url_prefix='/api/v1/appointments')
app.register_blueprint(consultations_bp, url_prefix='/api/v1/consultations')
app.register_blueprint(orders_bp, url_prefix='/api/v1/orders')
app.register_blueprint(laboratory_bp, url_prefix='/api/v1/laboratory')
app.register_blueprint(profile_bp, url_prefix='/api/v1/profile')
app.register_blueprint(account_bp, url_prefix='/api/v1/account')
app.register_blueprint(dashboard_bp, url_prefix='/api/v1/dashboard')
app.register_blueprint(upload_bp, url_prefix='/api/v1/upload')
app.register_blueprint(admin_bp, url_prefix='/api/v1/admin')
app.register_blueprint(requests_bp, url_prefix='/api/v1/requests')
app.register_blueprint(doctors_bp, url_prefix='/api/v1/doctors')
app.register_blueprint(clinic_bp, url_prefix='/api/v1/clinic')
app.register_blueprint(payments_bp, url_prefix='/api/v1/payments')
app.register_blueprint(cds_hooks_bp, url_prefix='/api/v1/cds-services')
app.register_blueprint(medications_bp, url_prefix='/api/v1/medications')
app.register_blueprint(notifications_bp, url_prefix='/api/v1/notifications')
app.register_blueprint(drafts_bp, url_prefix='/api/v1/patients')
app.register_blueprint(operations_bp, url_prefix='/api/v1/admin')

from utils.auth import (requires_auth, requires_role, CLINICAL_ROLES,
                        patient_access_error, can_access_task, patient_ids_for)

@app.route('/api/v1/health', methods=['GET'])
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint to ensure API is running."""
    return jsonify({
        "status": "success",
        "message": "EHR Nexus API is running properly."
    }), 200

@app.route('/api/v1/ready', methods=['GET'])
def ready_check():
    checks = readiness(db)
    ready = all(checks.values()) and os.getenv('MAINTENANCE_MODE') != 'true'
    return jsonify(status='ready' if ready else 'unavailable', checks=checks), 200 if ready else 503

def json_object():
    """The request body as an object. A missing body counts as empty; any other shape returns None."""
    data = request.get_json(silent=True)
    if data is None:
        return {}
    return data if isinstance(data, dict) else None

def not_an_object():
    return jsonify(status='error', message='The request must be a JSON object.'), 400

@app.route('/api/v1/ai/summarize', methods=['POST'])
@requires_auth
def ai_summarize_notes():
    data = json_object()
    if data is None:
        return not_an_object()
    try:
        patient_id = data.get('patientId')
        if not patient_id:
            return jsonify({"status": "error", "message": "Missing patientId"}), 400
        denied = patient_access_error(patient_id)
        if denied:
            return denied
            
        patient_ids = patient_ids_for(request.user) if request.user['role'] == 'Patient' else {patient_id}
        docs = [doc for pid in patient_ids for doc in db.collection('consultations').where('patientId', '==', pid).stream()]
        consultations = []
        for doc in docs:
            c_data = doc.to_dict()
            c_data['id'] = doc.id
            consultations.append(c_data)
            
        try:
            from datetime import datetime
            consultations.sort(key=lambda x: datetime.strptime(x.get('date', ''), "%b %d, %Y") if x.get('date') else datetime.min, reverse=True)
        except:
            consultations.sort(key=lambda x: x.get('date', ''), reverse=True)
            
        summaries = AIEngine.summarize_notes(consultations)
        return jsonify({
            "status": "success",
            "summaries": summaries
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@app.route('/api/v1/ai/correlate', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@limiter.limit("10 per minute")
def ai_correlate():
    """
    Analyzes historical patient records and correlates findings with current consultation.
    Expects JSON: { "patient": {...}, "history": [...], "current": {...} }
    """
    data = json_object()
    if data is None:
        return not_an_object()
    patient = data.get('patient', {})
    history = data.get('history', [])
    current = data.get('current', {})
    if not isinstance(patient, dict) or not patient.get('id'):
        return jsonify({'status': 'error', 'message': 'patient.id is required'}), 400
    denied = patient_access_error(patient['id'])
    if denied:
        return denied

    try:
        from services.clinical_context import assemble_context
        requested = patient['id']
        patient, history, current = assemble_context(db, patient['id'], current)
        from services.subscriptions import count_use, patient_clinic_id
        from services.clinical_contract import canonical_patient_id
        request_key = data.get('analysisRequestId')
        count_use(db, patient_clinic_id(canonical_patient_id(db, requested, allow_archived=True)[1]), 'aiUses',
                  [request.user['uid'], requested, request_key] if isinstance(request_key, str) else None)

        from ai_engine import AIEngine
        from utils.async_runner import AsyncTaskRunner
        task_id = AsyncTaskRunner().submit_task(
            AIEngine.correlate_diagnostics, patient, history, current,
            owner_id=request.user['uid'], patient_id=patient['id'], request_id=data.get('analysisRequestId'))
        return jsonify({"status": "accepted", "taskId": task_id}), 202
    except (ClinicalError,ClinicalInputError) as e:
        return expected_error(e if isinstance(e,ClinicalError) else ClinicalError(str(e),422))
    except Exception as e:
        logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

    # Deleted duplicate fallback logic as AIEngine handles it natively

@app.route('/api/v1/ai/medication-check', methods=['POST'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@limiter.limit("20 per minute")
def medication_check():
    """
    Checks for allergy conflicts and drug interactions.
    Expects JSON: { "new_medications": [...], "current_medications": [...], "allergies": [...] }
    """
    data = json_object()
    if data is None:
        return not_an_object()
    if data.get('patientId'):
        denied = patient_access_error(data['patientId'])
        if denied:
            return denied
        from services.prescribing import build_review
        from services.clinical_contract import ClinicalError
        try:
            report, _, _ = build_review(db, data['patientId'], data.get('new_medications', []), data.get('patientUpdate'))
            return jsonify({**report, 'screeningStatus': report['status'], 'status': 'success'}), 200
        except ClinicalError as exc:
            return expected_error(exc)
    new_meds = data.get('new_medications', [])
    current_meds = data.get('current_medications', [])
    allergies = data.get('allergies', [])
    
    from services.ai.safety import medication_review
    review = medication_review(new_meds, current_meds, allergies)
    
    return jsonify({**review, 'screeningStatus': review['status'], 'status': 'success'}), 200

@app.route('/api/v1/ai/alerts', methods=['POST'])
@requires_auth
@requires_role(CLINICAL_ROLES)
def get_alerts():
    """
    Generates clinical alerts based on provided patient data.
    """
    data = json_object()
    if data is None:
        return not_an_object()
    alerts = AIEngine.generate_clinical_alerts(data)
    
    return jsonify({
        "status": "success",
        "alerts": alerts
    }), 200

@app.route('/api/v1/ai/suggest', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@limiter.limit("10 per minute")
def generate_suggestion():
    """
    Generates AI suggestions for specific SOAP fields.
    """
    data = json_object()
    if data is None:
        return not_an_object()
    field = data.get('field')
    patient = data.get('patient', {})
    soap_data = data.get('soap', {})
    if not isinstance(patient, dict) or not patient.get('id'):
        return jsonify({'status': 'error', 'message': 'patient.id is required'}), 400
    denied = patient_access_error(patient['id'])
    if denied:
        return denied
    
    try:
        from services.clinical_context import assemble_context
        requested = patient['id']
        patient, _, soap_data = assemble_context(db, patient['id'], soap_data)
        from services.subscriptions import patient_clinic_id, require_writable
        from services.clinical_contract import canonical_patient_id
        require_writable(db, patient_clinic_id(canonical_patient_id(db, requested, allow_archived=True)[1]))

        from ai_engine import AIEngine
        from utils.async_runner import AsyncTaskRunner
        task_id = AsyncTaskRunner().submit_task(
            AIEngine.generate_suggestion, field, patient, soap_data,
            owner_id=request.user['uid'], patient_id=patient['id'])
        return jsonify({"status": "accepted", "taskId": task_id}), 202
    except (ClinicalError,ClinicalInputError) as e:
        return expected_error(e if isinstance(e,ClinicalError) else ClinicalError(str(e),422))
    except Exception as e:
        logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@app.route('/api/v1/ai/feedback', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def submit_ai_feedback():
    """
    Captures clinician feedback (accept/reject/override) on AI diagnostic recommendations.
    Records feedback for clinician review and offline evaluation; never trains online.
    """
    from services.clinical_contract import ClinicalError, atomic, read
    try:
        data = json_object()
        if data is None: raise ClinicalError('Feedback must be an object')
        patient_id = data.get('patientId')
        if not patient_id:
            return jsonify({'status': 'error', 'message': 'patientId is required'}), 400
        denied = patient_access_error(patient_id)
        if denied:
            return denied
        condition = data.get('condition')
        action = data.get('action') # 'accepted' | 'rejected' | 'modified'
        notes = data.get('notes', '')
        doctor_id = getattr(request, 'user', {}).get('uid', 'anonymous')
        doctor_email = getattr(request, 'user', {}).get('email', 'unknown')

        if not condition or not action:
            return jsonify({"status": "error", "message": "Missing required fields 'condition' and 'action'"}), 400
        if action not in ['accepted', 'rejected', 'modified']:
            return jsonify({'status': 'error', 'message': 'Invalid feedback action'}), 400

        feedback_key = data.get('requestId')
        feedback_fingerprint = None
        feedback_ref = None
        if feedback_key is not None:
            import re, hashlib, json
            if not isinstance(feedback_key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', feedback_key):
                raise ClinicalError('Invalid feedback request key')
            if not isinstance(notes, str) or not 10 <= len(notes.strip()) <= 2000:
                raise ClinicalError('Document feedback in 10-2000 characters')
            feedback_fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
            identity = hashlib.sha256(json.dumps([doctor_id, feedback_key]).encode()).hexdigest()
            feedback_ref = db.collection('ai_feedback_logs').document(identity)
            prior = feedback_ref.get()
            if prior.exists:
                if prior.to_dict().get('requestFingerprint') != feedback_fingerprint:
                    raise ClinicalError('Feedback request changed; review the retained request', 409)
                return jsonify(status='success', id=identity), 201
        feedback_entry = {
            "patientId": patient_id,
            "condition": condition,
            "action": action,
            "notes": notes,
            "doctorId": doctor_id,
            "doctorEmail": doctor_email,
            "timestamp": firestore.SERVER_TIMESTAMP,
            "metadata": data.get('metadata', {})
        }
        metadata = feedback_entry['metadata']
        if not isinstance(metadata, dict):
            return jsonify(status='error', message='Feedback metadata must be an object'), 400
        source = None
        if metadata.get('taskId'):
            task = db.collection('tasks').document(metadata['taskId']).get()
            if not task.exists or not can_access_task(request.user, task.to_dict()):
                return jsonify(status='error', message='Prediction task is unavailable to this actor'), 403
            task_row = task.to_dict()
            from services.clinical_contract import canonical_patient_id
            pid, _ = canonical_patient_id(db, patient_id)
            if task_row.get('status') != 'SUCCESS' or task_row.get('patientId') != pid or not isinstance(task_row.get('result'), list):
                return jsonify(status='error', message='Task does not contain a completed prediction for this patient'), 409
            source = next((row for row in task_row['result'] if row.get('predictionId') == metadata.get('predictionId') and row.get('condition') == condition), None)
            if not source:
                return jsonify(status='error', message='Prediction does not match the stored task result'), 400
            if 'expectedInputFingerprint' in data:
                from services.diagnostic_currentness import require_current_analysis
                require_current_analysis(db, request.user, metadata['taskId'], data['expectedInputFingerprint'])
            metadata = {'taskId': metadata['taskId'], 'predictionId': source['predictionId'],
                        'contextHash': source['contextHash'], **source.get('provenance', {})}
        else:
            # Transitional feedback is retained, but cannot claim prediction provenance.
            metadata = {'linkStatus': 'legacy-unlinked'}
        feedback_entry['metadata'] = metadata
        feedback_entry.update(reviewStatus='pending-clinician-review', trainingEligible=False,
                              predictionId=metadata.get('predictionId'), engineVersion=metadata.get('engineVersion'),
                              modelVersion=metadata.get('modelVersion'), contextHash=metadata.get('contextHash'),
                              predictionLinked=source is not None, outcome=None)

        feedback_ref = feedback_ref or db.collection('ai_feedback_logs').document()
        def save_feedback(tx):
            if feedback_fingerprint:
                prior = read(feedback_ref, tx)
                if prior.exists:
                    if prior.to_dict().get('requestFingerprint') != feedback_fingerprint: raise ClinicalError('Feedback request changed',409)
                    return
            tx.create(feedback_ref, {**feedback_entry, **({'requestFingerprint': feedback_fingerprint} if feedback_fingerprint else {})})
        atomic(db, save_feedback)
        
        # Log to audit trail

        return jsonify({
            "status": "success",
            "message": f"Feedback '{action}' recorded successfully for {condition}",
            "id": feedback_ref.id
        }), 201
    except ClinicalError as e:
        return expected_error(e)
    except Exception as e:
        logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@app.route('/api/v1/ai/feedback', methods=['GET'])
@requires_auth
@requires_role(CLINICAL_ROLES)
def get_ai_feedback():
    """
    Fetches clinician feedback metrics and recent logs.
    """
    try:
        try:
            limit_num = min(max(int(request.args.get('limit', 50)), 1), 100)
        except ValueError:
            return jsonify({'status': 'error', 'message': 'Invalid limit'}), 400
        from services.feedback_history import feedback_history
        return jsonify(feedback_history(db, request.user, limit_num)), 200
    except Exception as e:
        from services.clinical_contract import ClinicalError
        if isinstance(e, ClinicalError):
            return expected_error(e)
        logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@app.route('/api/v1/ai/feedback/<feedback_id>/review', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
def review_ai_feedback(feedback_id):
    from services.clinical_contract import ClinicalError, atomic, read, object_payload, text
    try:
        data = object_payload(request.get_json(silent=True), {'outcome', 'reason', 'expectedReviewStatus'})
        outcome = text(data.get('outcome'), 'Reviewed clinical outcome', True)
        reason = text(data.get('reason'), 'Review rationale', True)
        if len(reason) < 10:
            raise ClinicalError('Document a specific review rationale (at least 10 characters)')
        ref = db.collection('ai_feedback_logs').document(feedback_id)
        def review(tx):
            snap = read(ref, tx)
            if not snap.exists:
                raise ClinicalError('Feedback not found', 404)
            row = snap.to_dict()
            if not row.get('predictionLinked'):
                raise ClinicalError('Unlinked legacy feedback requires offline reconciliation', 409)
            if row.get('reviewStatus') != 'pending-clinician-review' or data.get('expectedReviewStatus') != row.get('reviewStatus'):
                raise ClinicalError('Feedback was already reviewed or changed; reload its status', 409)
            tx.update(ref, {'reviewStatus': 'clinician-reviewed', 'outcome': outcome, 'reviewReason': reason,
                           'reviewedBy': request.user['uid'], 'reviewedAt': firestore.SERVER_TIMESTAMP,
                           'trainingEligible': False})
            tx.create(db.collection('auditLogs').document(), {'action': 'AI_FEEDBACK_REVIEWED', 'actorId': request.user['uid'],
                'resourceId': feedback_id, 'reason': reason, 'timestamp': firestore.SERVER_TIMESTAMP})
        atomic(db, review)
        return jsonify(status='success', reviewStatus='clinician-reviewed', trainingEligible=False,
                       message='Outcome recorded for offline evaluation; no model update or release approval was performed'), 200
    except ClinicalError as exc:
        return expected_error(exc)

@app.route('/api/v1/tasks/<task_id>', methods=['GET'])
@requires_auth
def get_task_status(task_id):
    """
    Retrieve status and result of a background task.
    """
    try:
        task_doc = db.collection('tasks').document(task_id).get()
        if not task_doc.exists:
            return jsonify({"status": "error", "message": "Task not found"}), 404
            
        task_data = task_doc.to_dict()
        if not can_access_task(request.user, task_data):
            return jsonify({'status': 'error', 'message': 'Access denied to this task'}), 403
        task_data = {key: task_data.get(key) for key in ('status', 'result', 'error', 'created_at', 'updated_at', 'attempts', 'ownerId', 'patientId')}
        # Historical failures may contain raw provider exceptions.
        if task_data.get('error') or task_data.get('status') == 'FAILED':
            task_data['error'] = 'Task execution could not complete. Refresh its status before submitting again.'
            task_data['result'] = None
        for k in ['created_at', 'updated_at']:
            if k in task_data and task_data[k] is not None:
                if hasattr(task_data[k], 'isoformat'):
                    task_data[k] = task_data[k].isoformat()
                else:
                    task_data[k] = str(task_data[k])
        return jsonify(task_data), 200
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

if __name__ == '__main__':
    # Run the Flask app
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '127.0.0.1')
    app.run(host=host, port=port, debug=os.getenv('APP_ENV', 'development') == 'development')
