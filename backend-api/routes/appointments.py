from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action
from utils.validators import validate_schema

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
            # Doctors see their assigned appointments (by doctorId or doctor name) + unassigned clinic appointments
            docs_all = list(appointments_ref.stream())
            docs = []
            seen_ids = set()
            user_name = str(user.get('name', '')).lower()
            for d in docs_all:
                data = d.to_dict()
                doc_id = data.get('doctorId')
                doc_name = str(data.get('doctorName') or data.get('doctor') or '').lower()
                
                is_assigned = (doc_id == uid) or (user_name and user_name in doc_name) or (doc_name and user_name and doc_name in user_name)
                is_unassigned = not doc_id or doc_id in ['unknown', 'None', '']

                if is_assigned or is_unassigned:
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

            existing = db.collection('appointments') \
                .where('doctorId', '==', doctor_id) \
                .where('date', '==', data['date']) \
                .where('time', 'in', time_variants) \
                .where('status', 'in', ['pending', 'confirmed', 'approved']) \
                .limit(1).get()
            if len(existing) > 0:
                return jsonify({"status": "error", "message": "This doctor already has an appointment at this date and time."}), 409
            
        doc_name = data.get('doctorName') or data.get('doctor') or ''
        new_appointment = {
            "patientId": data['patientId'],
            "patientName": data['patientName'], # 'patient' in frontend mock is actually the name
            "patient": data['patientName'], # For frontend compatibility
            "doctorId": data.get('doctorId'),
            "doctorName": doc_name,
            "doctor": doc_name, # For frontend compatibility
            "clinic": data.get('clinic', ''),
            "specialty": data.get('specialty', ''),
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

            doc_ref.update(data)
            
            # Check if status was updated to approved or confirmed
            new_status = data.get('status')
            if new_status in ['approved', 'confirmed']:
                db.collection('notifications').add({
                    "recipientId": app_data.get('patientId'),
                    "title": "Appointment Confirmed",
                    "message": f"Your appointment on {app_data.get('date')} at {app_data.get('time')} has been confirmed.",
                    "timestamp": firestore.SERVER_TIMESTAMP,
                    "type": "appointment_approved",
                    "read": False
                })
            elif new_status == 'cancelled':
                db.collection('notifications').add({
                    "recipientId": app_data.get('patientId'),
                    "title": "Appointment Declined",
                    "message": f"Your appointment request for {app_data.get('date')} at {app_data.get('time')} was declined.",
                    "timestamp": firestore.SERVER_TIMESTAMP,
                    "type": "appointment_cancelled",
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
