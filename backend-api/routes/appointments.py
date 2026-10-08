from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action
from utils.validators import validate_schema, whitelist_fields

appointments_bp = Blueprint('appointments', __name__)
db = firestore.client()

@appointments_bp.route('/', methods=['GET'])
@requires_auth
def get_appointments():
    """Retrieve appointments for a doctor or patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        date_filter = request.args.get('date')
        
        appointments_ref = db.collection('appointments')

        if role == 'Patient':
            docs = list(appointments_ref.where('patientId', '==', uid).stream())
        elif role == 'Doctor':
            # Doctors see their assigned appointments + unassigned clinic appointments
            docs_assigned = list(appointments_ref.where('doctorId', '==', uid).stream())
            docs_all = list(appointments_ref.stream())
            docs_unassigned = [d for d in docs_all if not d.to_dict().get('doctorId') or d.to_dict().get('doctorId') in ['unknown', 'None', '']]
            seen_ids = set()
            docs = []
            for d in docs_assigned + docs_unassigned:
                if d.id not in seen_ids:
                    seen_ids.add(d.id)
                    docs.append(d)
        else:
            docs = list(appointments_ref.stream())

        if date_filter:
            docs = [d for d in docs if d.to_dict().get('date') == date_filter]
            
        appointments = []
        for doc in docs:
            app_data = doc.to_dict()
            app_data['id'] = doc.id
            appointments.append(app_data)
            
        log_action(uid, user.get('email'), role, 'READ_APPOINTMENTS', 'appointments')
            
        return jsonify(appointments), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@appointments_bp.route('/', methods=['POST'])
@requires_auth
def create_appointment():
    """Create a new appointment."""
    try:
        data = request.json
        
        is_valid, error_msg = validate_schema(
            data=data,
            required_fields=['patientId', 'patientName', 'date', 'time', 'type'],
            type_map={'patientId': str, 'patientName': str, 'date': str, 'time': str, 'type': str}
        )
        if not is_valid:
            return jsonify({"status": "error", "message": error_msg}), 400
            
        doctor_id = data.get('doctorId')
        if doctor_id:
            req_time = str(data['time']).strip()
            time_variants = [req_time]
            if req_time.startswith('0'):
                time_variants.append(req_time[1:])
            elif len(req_time) > 0 and req_time[1] == ':':
                time_variants.append('0' + req_time)

            active_statuses = ['pending', 'confirmed', 'approved']
            existing_docs = db.collection('appointments') \
                .where('doctorId', '==', doctor_id) \
                .where('date', '==', data['date']) \
                .where('status', 'in', active_statuses) \
                .stream()

            collision = any(doc.to_dict().get('time') in time_variants for doc in existing_docs)
            if collision:
                return jsonify({"status": "error", "message": "This doctor already has an appointment at this date and time."}), 409
            
        new_appointment = {
            "patientId": data['patientId'],
            "patientName": data['patientName'], # 'patient' in frontend mock is actually the name
            "patient": data['patientName'], # For frontend compatibility
            "doctorId": data.get('doctorId'),
            "doctorName": data.get('doctor'), # 'doctor' in frontend is the name/ID passed from the form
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
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_APPOINTMENT', f"appointments/{doc_ref.id}")
        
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
        
        is_valid, error_msg = validate_schema(
            data=data,
            type_map={'status': str, 'date': str, 'time': str}
        )
        if not is_valid:
            return jsonify({"status": "error", "message": error_msg}), 400
            
        doc_ref = db.collection('appointments').document(appointment_id)
        doc = doc_ref.get()
        if doc.exists:
            app_data = doc.to_dict()
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            role = user.get('role', 'Patient')

            # Enforce ownership/access rules
            if role == 'Patient' and app_data.get('patientId') != uid:
                return jsonify({"status": "error", "message": "Unauthorized access to this appointment"}), 403
            elif role == 'Doctor' and app_data.get('doctorId') != uid:
                return jsonify({"status": "error", "message": "Unauthorized access to this appointment"}), 403

            # Check for doctor availability conflicts
            new_date = data.get('date', app_data.get('date'))
            new_time = data.get('time', app_data.get('time'))
            new_status = data.get('status', app_data.get('status'))
            new_doctor_id = data.get('doctorId', app_data.get('doctorId'))

            if new_doctor_id and new_status in ['pending', 'confirmed', 'approved']:
                conflict_query = db.collection('appointments') \
                    .where('doctorId', '==', new_doctor_id) \
                    .where('date', '==', new_date) \
                    .where('time', '==', new_time) \
                    .where('status', 'in', ['pending', 'confirmed', 'approved']) \
                    .get()
                
                has_conflict = False
                for doc_item in conflict_query:
                    if doc_item.id != appointment_id:
                        has_conflict = True
                        break
                
                if has_conflict:
                    return jsonify({"status": "error", "message": "This doctor already has an appointment at this date and time."}), 409

            allowed_update_fields = [
                'date', 'time', 'status', 'type', 'doctorId', 'doctor', 
                'doctorName', 'notes', 'reason', 'clinic', 'symptoms'
            ]
            sanitized_data = whitelist_fields(data, allowed_update_fields)
            if not sanitized_data:
                return jsonify({"status": "error", "message": "No valid fields to update"}), 400
            
            doc_ref.update(sanitized_data)
            
            # Check if status was updated to approved
            if data.get('status') == 'approved':
                db.collection('notifications').add({
                    "recipientId": app_data.get('patientId'),
                    "title": "Appointment Approved",
                    "message": f"Your appointment on {app_data.get('date')} at {app_data.get('time')} has been approved.",
                    "timestamp": firestore.SERVER_TIMESTAMP,
                    "type": "appointment_approved",
                    "read": False
                })
            
            user = request.user
            uid = user.get('uid', user.get('user_id', 'unknown'))
            log_action(uid, user.get('email'), user.get('role'), 'UPDATE_APPOINTMENT', f"appointments/{appointment_id}")
            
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
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'DELETE_APPOINTMENT', f"appointments/{appointment_id}")
        return jsonify({"status": "success", "message": "Appointment deleted"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
