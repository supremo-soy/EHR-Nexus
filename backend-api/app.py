import os
from functools import wraps
import sys
from flask import Flask, jsonify, request, redirect
from flask_cors import CORS
from dotenv import load_dotenv
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import HTTPException

# Ensure backend directory takes precedence in sys.path
backend_dir = os.path.abspath(os.path.dirname(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from ai_engine import AIEngine
from firebase_config import initialize_firebase, verify_token

# Load environment variables
load_dotenv()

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
from routes.dashboard import dashboard_bp
from routes.upload import upload_bp
from routes.admin import admin_bp
from routes.requests import requests_bp
from routes.doctors import doctors_bp
from routes.cds_hooks import cds_hooks_bp
from routes.medications import medications_bp
from routes.notifications import notifications_bp

app = Flask(__name__)
app.url_map.strict_slashes = False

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
        return jsonify({
            "status": "error",
            "message": e.description,
            "code": e.code
        }), e.code
    # now you're handling non-HTTP exceptions only
    import traceback
    traceback.print_exc()
    return jsonify({
        "status": "error",
        "message": "An unexpected error occurred. Please try again later.",
        "code": 500
    }), 500

# Enable CORS for the React frontend
allowed_origins = os.getenv('ALLOWED_ORIGINS', 'http://localhost:5173').split(',')
CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

# Ensure uploads directory exists
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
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
app.register_blueprint(dashboard_bp, url_prefix='/api/v1/dashboard')
app.register_blueprint(upload_bp, url_prefix='/api/v1/upload')
app.register_blueprint(admin_bp, url_prefix='/api/v1/admin')
app.register_blueprint(requests_bp, url_prefix='/api/v1/requests')
app.register_blueprint(doctors_bp, url_prefix='/api/v1/doctors')
app.register_blueprint(cds_hooks_bp, url_prefix='/api/v1/cds-services')
app.register_blueprint(medications_bp, url_prefix='/api/v1/medications')
app.register_blueprint(notifications_bp, url_prefix='/api/v1/notifications')

from utils.auth import requires_auth, requires_role

@app.route('/api/v1/health', methods=['GET'])
def health_check():
    """Health check endpoint to ensure API is running."""
    return jsonify({
        "status": "success",
        "message": "EHR Nexus API is running properly."
    }), 200

@app.route('/api/v1/ai/summarize', methods=['POST'])
@requires_auth
def ai_summarize_notes():
    try:
        data = request.json or {}
        patient_id = data.get('patientId')
        if not patient_id:
            return jsonify({"status": "error", "message": "Missing patientId"}), 400
            
        docs = db.collection('consultations').where('patientId', '==', patient_id).stream()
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
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/v1/ai/correlate', methods=['POST'])
@requires_auth
@limiter.limit("10 per minute")
def ai_correlate():
    """
    Analyzes historical patient records and correlates findings with current consultation.
    Expects JSON: { "patient": {...}, "history": [...], "current": {...} }
    """
    data = request.json or {}
    patient = data.get('patient', {})
    history = data.get('history', [])
    current = data.get('current', {})

    try:
        from utils.validators import validate_vitals
        vitals_to_check = {}
        if current:
            for k in ['hr', 'heart_rate', 'temp', 'blood_sugar', 'sugar']:
                if k in current:
                    vitals_to_check[k] = current[k]
        if vitals_to_check:
            is_vitals_valid, vitals_err = validate_vitals(vitals_to_check)
            if not is_vitals_valid:
                return jsonify({"status": "error", "message": vitals_err}), 400

        from ai_engine import AIEngine
        from utils.async_runner import AsyncTaskRunner
        task_id = AsyncTaskRunner().submit_task(AIEngine.correlate_diagnostics, patient, history, current)
        return jsonify({"status": "accepted", "taskId": task_id}), 202
    except Exception as e:
        print(f"ML Engine submission failed: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

    # Deleted duplicate fallback logic as AIEngine handles it natively

@app.route('/api/v1/ai/medication-check', methods=['POST'])
@requires_auth
@limiter.limit("20 per minute")
def medication_check():
    """
    Checks for allergy conflicts and drug interactions.
    Expects JSON: { "new_medications": [...], "current_medications": [...], "allergies": [...] }
    """
    data = request.json
    new_meds = data.get('new_medications', [])
    current_meds = data.get('current_medications', [])
    allergies = data.get('allergies', [])
    
    conflicts = AIEngine.monitor_medications(new_meds, current_meds, allergies)
    
    return jsonify({
        "status": "success",
        "conflicts": conflicts,
        "is_safe": len(conflicts) == 0
    }), 200

@app.route('/api/v1/ai/alerts', methods=['POST'])
@requires_auth
def get_alerts():
    """
    Generates clinical alerts based on provided patient data.
    """
    data = request.json
    alerts = AIEngine.generate_clinical_alerts(data)
    
    return jsonify({
        "status": "success",
        "alerts": alerts
    }), 200

@app.route('/api/v1/ai/suggest', methods=['POST'])
@requires_auth
@limiter.limit("10 per minute")
def generate_suggestion():
    """
    Generates AI suggestions for specific SOAP fields.
    """
    data = request.json or {}
    field = data.get('field')
    patient = data.get('patient', {})
    soap_data = data.get('soap', {})
    
    try:
        from utils.validators import validate_vitals
        vitals_to_check = {}
        if soap_data:
            for k in ['hr', 'heart_rate', 'temp', 'blood_sugar', 'sugar']:
                if k in soap_data:
                    vitals_to_check[k] = soap_data[k]
        if vitals_to_check:
            is_vitals_valid, vitals_err = validate_vitals(vitals_to_check)
            if not is_vitals_valid:
                return jsonify({"status": "error", "message": vitals_err}), 400

        from ai_engine import AIEngine
        from utils.async_runner import AsyncTaskRunner
        task_id = AsyncTaskRunner().submit_task(AIEngine.generate_suggestion, field, patient, soap_data)
        return jsonify({"status": "accepted", "taskId": task_id}), 202
    except Exception as e:
        print(f"AI Suggest submission failed: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/v1/ai/feedback', methods=['POST'])
@requires_auth
def submit_ai_feedback():
    """
    Captures clinician feedback (accept/reject/override) on AI diagnostic recommendations.
    Persists data into 'ai_feedback_logs' for continuous active learning and model tuning.
    """
    try:
        data = request.json or {}
        patient_id = data.get('patientId')
        condition = data.get('condition')
        action = data.get('action') # 'accepted' | 'rejected' | 'modified'
        notes = data.get('notes', '')
        doctor_id = getattr(request, 'user', {}).get('uid', 'anonymous')
        doctor_email = getattr(request, 'user', {}).get('email', 'unknown')

        if not condition or not action:
            return jsonify({"status": "error", "message": "Missing required fields 'condition' and 'action'"}), 400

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

        doc_ref = db.collection('ai_feedback_logs').add(feedback_entry)
        
        # Log to audit trail
        from utils.audit import log_action
        log_action(doctor_id, doctor_email, getattr(request, 'user', {}).get('role', 'Doctor'), 
                   'ai_feedback_submitted', 'ai_feedback_logs', {'condition': condition, 'action': action})

        return jsonify({
            "status": "success",
            "message": f"Feedback '{action}' recorded successfully for {condition}",
            "id": doc_ref[1].id
        }), 201
    except Exception as e:
        print(f"Failed to record AI feedback: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/v1/ai/feedback', methods=['GET'])
@requires_auth
def get_ai_feedback():
    """
    Fetches clinician feedback metrics and recent logs.
    """
    try:
        limit_num = int(request.args.get('limit', 50))
        logs_stream = db.collection('ai_feedback_logs').order_by('timestamp', direction=firestore.Query.DESCENDING).limit(limit_num).stream()
        
        logs = []
        for doc in logs_stream:
            d = doc.to_dict()
            d['id'] = doc.id
            if 'timestamp' in d and d['timestamp'] is not None:
                if hasattr(d['timestamp'], 'isoformat'):
                    d['timestamp'] = d['timestamp'].isoformat()
                else:
                    d['timestamp'] = str(d['timestamp'])
            logs.append(d)

        return jsonify({"status": "success", "feedback": logs, "count": len(logs)}), 200
    except Exception as e:
        print(f"Failed to fetch AI feedback: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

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
        for k in ['created_at', 'updated_at']:
            if k in task_data and task_data[k] is not None:
                if hasattr(task_data[k], 'isoformat'):
                    task_data[k] = task_data[k].isoformat()
                else:
                    task_data[k] = str(task_data[k])
        return jsonify(task_data), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    # Run the Flask app
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
