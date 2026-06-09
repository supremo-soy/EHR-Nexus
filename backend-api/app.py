import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
from ai_engine import AIEngine

# Load environment variables
load_dotenv()

app = Flask(__name__)
# Enable CORS for the React frontend
CORS(app, resources={r"/api/*": {"origins": "*"}})

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint to ensure API is running."""
    return jsonify({
        "status": "success",
        "message": "EHR Nexus API is running properly."
    }), 200

@app.route('/api/ai/correlate', methods=['POST'])
def ai_correlate():
    """
    Analyzes historical patient records and correlates findings with current consultation.
    Expects JSON: { "history": [...], "current_findings": [...] }
    """
    data = request.json
    history = data.get('history', [])
    findings = data.get('current_findings', [])
    
    correlations = AIEngine.correlate_diagnostics(history, findings)
    
    return jsonify({
        "status": "success",
        "correlations": correlations
    }), 200

@app.route('/api/ai/medication-check', methods=['POST'])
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
