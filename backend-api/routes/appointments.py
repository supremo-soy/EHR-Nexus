from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

appointments_bp = Blueprint('appointments', __name__)
db = firestore.client()

@appointments_bp.route('/', methods=['GET'])
@requires_auth
def get_appointments():
    """Retrieve appointments for a doctor or patient."""
    try:
        # In a real app, we would filter by the logged-in doctor/patient's ID from request.user
        # For prototype, we return all or filter by optional query params
        date_filter = request.args.get('date')
        
        appointments_ref = db.collection('appointments')
        if date_filter:
            docs = appointments_ref.where('date', '==', date_filter).stream()
        else:
            docs = appointments_ref.stream()
            
        appointments = []
        for doc in docs:
            app_data = doc.to_dict()
            app_data['id'] = doc.id
            appointments.append(app_data)
            
        return jsonify(appointments), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@appointments_bp.route('/', methods=['POST'])
@requires_auth
def create_appointment():
    """Create a new appointment."""
    try:
        data = request.json
        required_fields = ['patientId', 'patientName', 'date', 'time', 'type']
        if not all(k in data for k in required_fields):
            return jsonify({"status": "error", "message": "Missing required fields"}), 400
            
        new_appointment = {
            "patientId": data['patientId'],
            "patientName": data['patientName'], # 'patient' in frontend mock is actually the name
            "patient": data['patientName'], # For frontend compatibility
            "date": data['date'],
            "time": data['time'],
            "type": data['type'],
            "status": data.get('status', 'pending'),
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = db.collection('appointments').add(new_appointment)
        new_appointment['id'] = doc_ref.id
        
        response_data = new_appointment.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'CREATE_APPOINTMENT', f"appointments/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "appointment": response_data
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@appointments_bp.route('/<appointment_id>', methods=['PUT'])
@requires_auth
def update_appointment(appointment_id):
    """Update appointment status (e.g. confirm or decline)."""
    try:
        data = request.json
        doc_ref = db.collection('appointments').document(appointment_id)
        if doc_ref.get().exists:
            doc_ref.update(data)
            
            # Check if status was updated to approved
            if data.get('status') == 'approved':
                db.collection('notifications').add({
                    "title": "Appointment Approved",
                    "message": f"Appointment {appointment_id} has been approved.",
                    "timestamp": firestore.SERVER_TIMESTAMP,
                    "type": "appointment_approved"
                })
            
            user = request.user
            log_action(user['uid'], user.get('email'), user.get('role'), 'UPDATE_APPOINTMENT', f"appointments/{appointment_id}")
            
            return jsonify({"status": "success", "message": "Appointment updated"}), 200
        else:
            return jsonify({"status": "error", "message": "Appointment not found"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@appointments_bp.route('/<appointment_id>', methods=['DELETE'])
@requires_auth
@requires_role(['Administrator', 'Secretary'])
def delete_appointment(appointment_id):
    """Delete an appointment."""
    try:
        db.collection('appointments').document(appointment_id).delete()
        user = request.user
        log_action(user['uid'], user.get('email'), user.get('role'), 'DELETE_APPOINTMENT', f"appointments/{appointment_id}")
        return jsonify({"status": "success", "message": "Appointment deleted"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
