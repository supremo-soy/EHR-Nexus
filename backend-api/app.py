import os
from functools import wraps
import sys
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import HTTPException

# Add Ai-System to Python path
ai_system_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Ai-System'))
if ai_system_path not in sys.path:
    sys.path.insert(0, ai_system_path)

from ai_engine import AIEngine
from firebase_config import initialize_firebase, verify_token

# Load environment variables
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

app = Flask(__name__)
app.url_map.strict_slashes = False

# Rate limiting
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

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

@app.after_request
def log_request_info(response):
    with open('request_log.txt', 'a') as f:
        f.write(f"{request.method} {request.url} -> {response.status_code}\n")
    return response

# Enable CORS for the React frontend
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Ensure uploads directory exists
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Register blueprints
app.register_blueprint(patients_bp, url_prefix='/api/patients')
app.register_blueprint(appointments_bp, url_prefix='/api/appointments')
app.register_blueprint(consultations_bp, url_prefix='/api/consultations')
app.register_blueprint(orders_bp, url_prefix='/api/orders')
app.register_blueprint(laboratory_bp, url_prefix='/api/laboratory')
app.register_blueprint(profile_bp, url_prefix='/api/profile')
app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
app.register_blueprint(upload_bp, url_prefix='/api/upload')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(requests_bp, url_prefix='/api/requests')
app.register_blueprint(doctors_bp, url_prefix='/api/doctors')

from routes.messages import messages_bp
app.register_blueprint(messages_bp, url_prefix='/api/messages')



from utils.auth import requires_auth, requires_role

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint to ensure API is running."""
    return jsonify({
        "status": "success",
        "message": "EHR Nexus API is running properly."
    }), 200

@app.route('/api/test', methods=['GET', 'POST'])
def test_route():
    return "TEST OK", 200

@app.route('/api/ai/correlate', methods=['POST'])
@requires_auth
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
        from ai_engine import AIEngine
        raw_correlations = AIEngine.correlate_diagnostics(patient, history, current)
        
        # AIEngine already maps perfectly to the frontend structure
        return jsonify({"correlations": raw_correlations}), 200
    except Exception as e:
        print(f"ML Engine failed: {e}")
        return jsonify({"correlations": []}), 500

    # Deleted duplicate fallback logic as AIEngine handles it natively

@app.route('/api/ai/medication-check', methods=['POST'])
@requires_auth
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

@app.route('/api/ai/alerts', methods=['POST'])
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

@app.route('/api/ai/suggest', methods=['POST'])
@requires_auth
def generate_suggestion():
    """
    Generates AI suggestions for specific SOAP fields.
    """
    data = request.json or {}
    field = data.get('field')
    patient = data.get('patient', {})
    soap_data = data.get('soap', {})
    
    try:
        from ai_engine import AIEngine
        suggestion = AIEngine.generate_suggestion(field, patient, soap_data)
        return jsonify({"status": "success", "suggestion": suggestion}), 200
    except Exception as e:
        print(f"AI Suggest failed: {e}")
        return jsonify({"status": "error", "suggestion": ""}), 500

if __name__ == '__main__':
    # Run the Flask app
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
