from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

patients_bp = Blueprint('patients', __name__)
db = firestore.client()

@patients_bp.route('/', methods=['GET'])
@requires_auth
def get_patients():
    """Retrieve all patients, optionally filtered by search term or status."""
    try:
        search_query = request.args.get('search', '').lower()
        status_filter = request.args.get('status')
        
        patients_ref = db.collection('patients')
        
        # In Firestore, true full-text search requires external services, 
        # so we fetch all and filter in Python for simplicity in this prototype.
        # Alternatively, we could filter by status if provided.
        if status_filter:
            docs = patients_ref.where('status', '==', status_filter).stream()
        else:
            docs = patients_ref.stream()
            
        patients = []
        for doc in docs:
            patient_data = doc.to_dict()
            patient_data['id'] = doc.id
            
            # Simple text search filter
            if search_query:
                name = patient_data.get('name', '').lower()
                pid = patient_data.get('id', '').lower()
                if search_query not in name and search_query not in pid:
                    continue
                    
            patients.append(patient_data)
            
        return jsonify(patients), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
def create_patient():
    """Create a new patient."""
    try:
        data = request.json
        if not data or 'name' not in data:
            return jsonify({"status": "error", "message": "Patient name is required"}), 400
            
        new_patient = {
            "name": data.get('name'),
            "age": data.get('age'),
            "gender": data.get('gender'),
            "contactNumber": data.get('contactNumber', ''),
            "status": data.get('status', 'Active'),
            "lastVisit": "Never",
            "created_at": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        # If an explicit ID is provided, use it, else let Firestore auto-generate
        patient_id = data.get('id')
        if patient_id:
            db.collection('patients').document(patient_id).set(new_patient)
            new_patient['id'] = patient_id
        else:
            update_time, doc_ref = db.collection('patients').add(new_patient)
            new_patient['id'] = doc_ref.id
            
        # Prevent JSON serialization error for Sentinel object
        response_data = new_patient.copy()
        response_data.pop('created_at', None)
        response_data.pop('updated_at', None)
            
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'CREATE_PATIENT', f"patients/{new_patient['id']}")

        return jsonify({"status": "success", "patient": response_data}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['GET'])
@requires_auth
def get_patient(patient_id):
    """Get a specific patient by ID."""
    try:
        doc_ref = db.collection('patients').document(patient_id)
        doc = doc_ref.get()
        if doc.exists:
            patient_data = doc.to_dict()
            patient_data['id'] = doc.id
            return jsonify(patient_data), 200
        else:
            return jsonify({"status": "error", "message": "Patient not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['PUT'])
@requires_auth
@requires_role(['Doctor', 'Secretary', 'Administrator'])
def update_patient(patient_id):
    """Update a specific patient."""
    try:
        data = request.json
        data['updated_at'] = firestore.SERVER_TIMESTAMP
        
        doc_ref = db.collection('patients').document(patient_id)
        if doc_ref.get().exists:
            doc_ref.update(data)
            
            user = request.user
            log_action(user['uid'], user.get('email'), user.get('role'), 'UPDATE_PATIENT', f"patients/{patient_id}")
            
            return jsonify({"status": "success", "message": "Patient updated successfully"}), 200
        else:
            return jsonify({"status": "error", "message": "Patient not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@patients_bp.route('/<patient_id>', methods=['DELETE'])
@requires_auth
@requires_role(['Administrator'])
def delete_patient(patient_id):
    """Delete a patient."""
    try:
        db.collection('patients').document(patient_id).delete()
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'DELETE_PATIENT', f"patients/{patient_id}")
        return jsonify({"status": "success", "message": "Patient deleted successfully"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
