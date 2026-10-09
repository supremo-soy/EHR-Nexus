from services.operations import bounded_rows
from services.clinical_contract import atomic
import logging
from flask import Blueprint, jsonify, request
import datetime
from firebase_admin import firestore, auth as firebase_auth
from utils.auth import requires_auth, requires_role

doctors_bp = Blueprint('doctors', __name__)
db = firestore.client()

@doctors_bp.route('/', methods=['GET'])
@requires_auth
def get_doctors():
    """Retrieve all active doctors for patient selection."""
    try:
        users_ref = db.collection('users')
        docs = bounded_rows(users_ref.where('role', '==', 'Doctor'))
        
        doctors = []
        for doc in docs:
            doc_data = doc.to_dict()
            if doc_data.get('isActive', True) is not True:
                continue
            doctors.append({
                "id": doc.id,
                "name": doc_data.get('name', 'Unnamed Doctor'),
                "clinic": doc_data.get('clinic', 'General Clinic'),
                "affiliations": doc_data.get('affiliations', []),
                "specialty": doc_data.get('specialty') or doc_data.get('specialization') or 'General Practice'
            })
            
        return jsonify({
            "status": "success",
            "data": doctors
        }), 200
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

@doctors_bp.route('/availability/<doctor_id>', methods=['GET'])
@requires_auth
def get_doctor_availability(doctor_id):
    """Retrieve available appointment time slots for a specific doctor on a given date."""
    try:
        date_str = request.args.get('date') # Format: YYYY-MM-DD
        if not date_str:
            return jsonify({"status": "error", "message": "Missing date query parameter"}), 400

        # Fetch doctor profile
        doc_ref = db.collection('users').document(doctor_id)
        doc = doc_ref.get()
        if not doc.exists:
            return jsonify({"status": "error", "message": "Doctor not found"}), 404
            
        doc_data = doc.to_dict()
        if doc_data.get('role') != 'Doctor':
            return jsonify({"status": "error", "message": "Selected user is not a doctor"}), 400
        if doc_data.get('isActive', True) is not True:
            return jsonify({'status': 'error', 'message': 'Doctor is unavailable'}), 404

        # Availability settings (with sensible defaults)
        avail = doc_data.get('availability', {})
        working_days = avail.get('workingDays', ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
        start_time_str = avail.get('startTime', "09:00")
        end_time_str = avail.get('endTime', "17:00")
        slot_duration = int(avail.get('slotDuration', 30))
        if not 5 <= slot_duration <= 240:
            return jsonify(status='error', message='Doctor availability configuration requires review'), 409
        blocked_dates = avail.get('blockedDates', [])

        # Check if date is blocked or is not a working day
        if date_str in blocked_dates:
            return jsonify({"status": "success", "slots": []}), 200

        selected_date = datetime.datetime.strptime(date_str, "%Y-%m-%d")
        day_name = selected_date.strftime("%A")
        if day_name not in working_days:
            return jsonify({"status": "success", "slots": []}), 200

        # Generate time slots
        slots = []
        curr_time = datetime.datetime.strptime(start_time_str, "%H:%M")
        end_time = datetime.datetime.strptime(end_time_str, "%H:%M")

        while curr_time + datetime.timedelta(minutes=slot_duration) <= end_time:
            slot_str = curr_time.strftime("%I:%M %p")
            # Stripe extra leading 0 in hour if needed to match frontend
            if slot_str.startswith('0'):
                slot_str = slot_str[1:]
            slots.append(slot_str)
            curr_time += datetime.timedelta(minutes=slot_duration)

        # Query existing appointments for the doctor on this date
        appts_ref = db.collection('appointments')
        appts = bounded_rows(appts_ref.where('doctorId', '==', doctor_id).where('date', '==', date_str).where('status', 'in', ['pending', 'confirmed', 'approved', 'completed']))
        
        from services.scheduling import minutes
        from services.clinical_contract import ClinicalError
        intervals = []
        for appt in appts:
            row = appt.to_dict()
            try:
                start = minutes(row.get('time'))
                intervals.append((start, start + row.get('durationMinutes', 30)))
            except (ClinicalError, TypeError):
                return jsonify(status='error', message='Historical bookings require scheduling review'), 409
        available_slots = [slot for slot in slots if not any(minutes(slot) < end and start < minutes(slot) + slot_duration for start, end in intervals)]

        return jsonify({
            "status": "success",
            "slots": available_slots
        }), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@doctors_bp.route('/secretaries', methods=['GET'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
def get_secretaries():
    """Retrieve all secretaries affiliated with the doctor's clinics."""
    try:
        creator_id = request.user.get('uid', request.user.get('user_id'))
        doctor_doc = db.collection('users').document(creator_id).get()
        
        doctor_data = doctor_doc.to_dict() if doctor_doc.exists else {}
        affiliations = doctor_data.get('affiliations', [])
        clinic_names = [aff.get('name') for aff in affiliations if aff.get('name')]
        
        if not clinic_names and doctor_data.get('clinic'):
            clinic_names.append(doctor_data.get('clinic'))
            
        if not clinic_names:
            clinic_names.append('General Clinic')

        # Since Firestore 'in' queries are limited to 30 items, and we might not have many,
        # it's safe to use 'in' here for clinics. Or we can just fetch all secretaries and filter in Python.
        # Fetching all secretaries is safe for a small to medium app.
        users_ref = db.collection('users')
        docs = bounded_rows(users_ref.where('role', '==', 'Secretary'))
        
        secretaries = []
        for doc in docs:
            user_data = doc.to_dict()
            if user_data.get('clinic') in clinic_names:
                user_data['id'] = doc.id
                secretaries.append(user_data)
                
        return jsonify({
            "status": "success",
            "data": secretaries
        }), 200
        
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

@doctors_bp.route('/create-secretary', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
def create_secretary():
    data = request.json
    try:
        email = data.get('email')
        password = data.get('password')
        f_name = data.get('f_name')
        l_name = data.get('l_name')
        m_name = data.get('m_name', '')
        
        # Build backward-compatible name
        name_parts = [f_name]
        if m_name:
            name_parts.append(m_name)
        name_parts.append(l_name)
        name = " ".join([p for p in name_parts if p])
        
        creator_id = request.user.get('uid', request.user.get('user_id'))
        doctor_doc = db.collection('users').document(creator_id).get()
        
        doctor_data = doctor_doc.to_dict() if doctor_doc.exists else {}
        
        # Use provided clinic from frontend, fallback to doctor's first affiliation
        clinic = data.get('clinic')
        if not clinic:
            affiliations = doctor_data.get('affiliations', [])
            if affiliations and len(affiliations) > 0:
                clinic = affiliations[0].get('name', 'General Clinic')
            elif doctor_data.get('clinic'):
                clinic = doctor_data.get('clinic')
            else:
                clinic = 'General Clinic'

        if not all([email, password, f_name, l_name]):
            return jsonify({"status": "error", "message": "Missing required fields (email, password, f_name, l_name)"}), 400
            
        user_record = firebase_auth.create_user(
            email=email,
            password=password,
            display_name=name
        )
        
        firebase_auth.set_custom_user_claims(user_record.uid, {'role': 'Secretary'})
        
        user_data = {
            'uid': user_record.uid,
            'email': email,
            'name': name,
            'f_name': f_name,
            'l_name': l_name,
            'm_name': m_name,
            'role': 'Secretary',
            'clinic': clinic,
            'createdAt': firestore.SERVER_TIMESTAMP,
            'isActive': True
        }
        try:
            atomic(db, lambda tx: tx.create(db.collection('users').document(user_record.uid), user_data))
        except Exception:
            firebase_auth.delete_user(user_record.uid)
            raise
        
        user_data['id'] = user_record.uid
        user_data['createdAt'] = None
        
        return jsonify({
            "status": "success",
            "message": f"Secretary {email} created successfully",
            "data": user_data
        }), 201
        
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500
