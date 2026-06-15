import os
from functools import wraps
import sys
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv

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

app = Flask(__name__)
app.url_map.strict_slashes = False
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



from utils.auth import requires_auth, requires_role

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint to ensure API is running."""
    return jsonify({
        "status": "success",
        "message": "EHR Nexus API is running properly."
    }), 200

@app.route('/api/ai/correlate', methods=['POST'])
@requires_auth
def ai_correlate():
    """
    Analyzes historical patient records and correlates findings with current consultation.
    Expects JSON: { "history": [...], "current_findings": [...] }
    """
    data = request.json
    patient = data.get('patient', {})
    history = data.get('history', [])
    current = data.get('current', {})
    
    correlations = AIEngine.correlate_diagnostics(patient, history, current)
    
    return jsonify({
        "status": "success",
        "correlations": correlations
    }), 200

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

if __name__ == '__main__':
    # Run the Flask app
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
