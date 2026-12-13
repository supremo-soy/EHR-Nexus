from services.public_errors import expected_error
from services.operations import bounded_rows
from services.clinical_contract import atomic, ClinicalError, clinical_errors
import logging
from flask import Blueprint, jsonify, request
import datetime
from firebase_admin import firestore, auth as firebase_auth
from utils.auth import requires_auth, requires_role

doctors_bp = Blueprint('doctors', __name__)
db = firestore.client()

@doctors_bp.route('/', methods=['GET'])
@requires_auth
@clinical_errors
def get_doctors():
    """Retrieve all active doctors for patient selection."""
    try:
        from services.scheduling import actor_clinic
        secretary_clinic = actor_clinic(db, request.user)
        users_ref = db.collection('users')
        docs = bounded_rows(users_ref.where('role', '==', 'Doctor'))
        def clinics_of(row):
            names = [item.get('name') for item in (row.get('affiliations') or []) if isinstance(item, dict) and item.get('name')]
            # No clinic recorded means no colleagues, never everyone else without a clinic.
            return set(names or ([row['clinic']] if row.get('clinic') else []))
        # A doctor books with colleagues at their own clinics only, never every doctor in EHR Nexus.
        own_clinics = clinics_of(request.account_profile or {}) if request.user.get('role') == 'Doctor' else None
        
        doctors = []
        for doc in docs:
            doc_data = doc.to_dict()
            if doc_data.get('isActive', True) is not True:
                continue
            if own_clinics is not None and doc.id != request.user['uid'] and not (clinics_of(doc_data) & own_clinics):
                continue
            if secretary_clinic is not None:
                affiliations = [row.get('name') for row in (doc_data.get('affiliations') or [])
                                if isinstance(row, dict) and row.get('name')]
                if secretary_clinic not in (affiliations or [doc_data.get('clinic') or 'General Clinic']):
                    continue
            from services.clinician_names import clinician_name
            doctors.append({
                "id": doc.id,
                "name": clinician_name(doc_data, doc.id) or 'Clinician not recorded',
                "clinic": doc_data.get('clinic', 'General Clinic'),
                "affiliations": doc_data.get('affiliations', []),
                "specialty": doc_data.get('specialty') or doc_data.get('specialization') or 'General Practice'
            })
            
        return jsonify({
            "status": "success",
            "data": doctors
        }), 200
    except ClinicalError:
        raise
    except Exception as e:

        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@doctors_bp.route('/availability/<doctor_id>', methods=['GET'])
@requires_auth
def get_doctor_availability(doctor_id):
    """Retrieve available appointment time slots for a specific doctor on a given date."""
    try:
        date_str = request.args.get('date') # Format: YYYY-MM-DD
        if not date_str:
            return jsonify({"status": "error", "message": "Missing date query parameter"}), 400
        from services.clinical_contract import date_value, CLINIC_TZ
        from services.scheduling import OCCUPIED, actor_clinic, clinic_hours, minutes, occupies_slot, require_appointment_clinic, selected_clinic, working_window
        from services.appointment_billing import now as booking_now, patient_booking_cutoff
        from utils.auth import patient_ids_for
        date_value(date_str)
        secretary_scope = actor_clinic(db, request.user)
        original = None
        exclude = request.args.get('excludeAppointmentId')
        if exclude:
            if '/' in exclude or len(exclude) > 240:
                raise ClinicalError('Invalid appointment reference')
            original = db.collection('appointments').document(exclude).get()
            if not original.exists:
                raise ClinicalError('Appointment not found', 404)
            original = original.to_dict()
            actor = request.user
            require_appointment_clinic(original, secretary_scope)
            if actor['role'] == 'Patient' and original.get('patientId') not in patient_ids_for(actor):
                raise ClinicalError('Access denied to this appointment', 403)
            if actor['role'] == 'Doctor' and original.get('doctorId') not in (None, '', 'unknown', 'None', actor['uid']):
                raise ClinicalError('Access denied to this appointment', 403)
            if str(original.get('status', '')).strip().lower() not in OCCUPIED | {'pending approval'} or str(original.get('status', '')).strip().lower() == 'completed':
                raise ClinicalError('Closed appointments cannot be rescheduled', 409)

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
        avail = doc_data.get('availability') or {}
        working_days = avail.get('workingDays', ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
        clinic = request.args.get('clinicName') or ((original or {}).get('feeQuote') or {}).get('clinicName') or (original or {}).get('clinicName')
        if secretary_scope is not None:
            if clinic and clinic != secretary_scope:
                raise ClinicalError('Availability is outside your assigned clinic', 403)
            clinic = secretary_scope
        chosen = selected_clinic(doc_data, clinic)
        from services.doctor_schedules import doctor_schedule
        schedule = doctor_schedule(db, doctor_id, chosen)
        start_minute, end_minute, _ = working_window(doc_data, chosen, clinic_hours(db, doc_data, chosen), schedule)
        if schedule:
            working_days = schedule['workingDays']
        if start_minute >= end_minute:
            return jsonify(status='success', slots=[]), 200
        start_time_str = f'{start_minute // 60:02}:{start_minute % 60:02}'
        end_time_str = f'{end_minute // 60:02}:{end_minute % 60:02}'
        if schedule:
            visit_length = 30
            slot_duration = schedule['slotMinutes']
        else:
            try:
                slot_duration = int(avail.get('slotDuration', 30))
            except (TypeError, ValueError):
                slot_duration = 0
            if not 5 <= slot_duration <= 240:
                raise ClinicalError('Doctor availability configuration requires review', 409)
            visit_length = slot_duration
        try:
            requested_duration = int(request.args.get('durationMinutes', visit_length))
            if not 5 <= requested_duration <= 240:
                raise ValueError()
        except (TypeError, ValueError):
            raise ClinicalError('durationMinutes must be between 5 and 240')
        blocked_dates = schedule['blockedDates'] if schedule else avail.get('blockedDates', [])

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

        while curr_time + datetime.timedelta(minutes=requested_duration) <= end_time:
            slot_str = curr_time.strftime("%I:%M %p")
            # Stripe extra leading 0 in hour if needed to match frontend
            if slot_str.startswith('0'):
                slot_str = slot_str[1:]
            slots.append(slot_str)
            curr_time += datetime.timedelta(minutes=slot_duration)

        # Preserve a valid legacy start (for example 09:45 on a 30-minute grid)
        # when reviewing the same booking. It still passes the overlap check.
        if original and original.get('date') == date_str:
            try:
                original_start = minutes(original.get('time'))
                if minutes(start_time_str) <= original_start and original_start + requested_duration <= minutes(end_time_str):
                    candidate = datetime.datetime(2000, 1, 1, original_start // 60, original_start % 60).strftime('%I:%M %p').lstrip('0')
                    if candidate not in slots:
                        slots.append(candidate)
                        slots.sort(key=minutes)
            except ClinicalError:
                pass

        # Query existing appointments for the doctor on this date
        appts_ref = db.collection('appointments')
        appts = bounded_rows(appts_ref.where('doctorId', '==', doctor_id).where('date', '==', date_str))
        
        intervals = []
        for appt in appts:
            row = appt.to_dict()
            if appt.id == exclude or not occupies_slot(row):
                continue
            try:
                start = minutes(row.get('time'))
                intervals.append((start, start + row.get('durationMinutes', 30)))
            except (ClinicalError, TypeError):
                return jsonify(status='error', message='Historical bookings require scheduling review'), 409
        available_slots = [slot for slot in slots if not any(minutes(slot) < end and start < minutes(slot) + requested_duration for start, end in intervals)]
        stamp = booking_now()
        day = selected_date.replace(tzinfo=CLINIC_TZ)
        if request.user['role'] == 'Patient' and not original:
            available_slots = [slot for slot in available_slots
                               if patient_booking_cutoff(day + datetime.timedelta(minutes=minutes(slot))) >= stamp]
        else:
            available_slots = [slot for slot in available_slots
                               if day + datetime.timedelta(minutes=minutes(slot)) > stamp]

        return jsonify({
            "status": "success",
            "slots": available_slots
        }), 200

    except ClinicalError as e:
        return expected_error(e)
    except Exception as e:
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@doctors_bp.route('/secretaries', methods=['GET'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
def get_secretaries():
    """Retrieve all secretaries affiliated with the doctor's clinics."""
    try:
        creator_id = request.user.get('uid', request.user.get('user_id'))
        doctor_doc = db.collection('users').document(creator_id).get()
        
        doctor_data = doctor_doc.to_dict() if doctor_doc.exists else {}
        affiliations = doctor_data.get('affiliations') or []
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
            if request.user['role']=='Administrator' or user_data.get('clinic') in clinic_names:
                secretaries.append({**{key: user_data.get(key) for key in ('name','f_name','m_name','l_name','email','clinic','isActive')},
                                    'phone': user_data.get('phone') or '', 'position': user_data.get('position') or 'secretary',
                                    'id': doc.id, 'invitationPending': bool(user_data.get('pendingInvitationId'))})
                
        return jsonify({
            "status": "success",
            "data": secretaries
        }), 200
        
    except Exception as e:

        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500

@doctors_bp.route('/create-secretary', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@clinical_errors
def create_secretary():
    from services.secretary_invitations import create_invitation
    return jsonify(status='success', data=create_invitation(db, request.user, request.get_json(silent=True))), 201

@doctors_bp.get('/secretary-invitations')
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@clinical_errors
def secretary_invitations():
    from services.secretary_invitations import list_invitations
    from services.invitation_mail import configuration
    try: configuration(); configured = True
    except ClinicalError: configured = False
    from services.secretary_invitations import actor_profile,clinics
    from services.clinic_registration import has_clinic_admin
    names=clinics(actor_profile(db,request.user))
    # A clinic with its own administrator registers its staff; the doctor then only sees the list.
    return jsonify(status='success', data=list_invitations(db, request.user), emailConfigured=configured,clinics=names,
                   invitableClinics=[name for name in names if not has_clinic_admin(db,name)] if request.user['role']=='Doctor' else [])

@doctors_bp.get('/secretary-invitations/<invitation_id>')
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@clinical_errors
def secretary_invitation_detail(invitation_id):
    from services.secretary_invitations import reference,owned,view
    snap=db.collection('secretary_invitations').document(reference(invitation_id)).get()
    if not snap.exists:raise ClinicalError('Invitation not found',404)
    row=snap.to_dict();owned(db,request.user,row)
    return jsonify(status='success',data=view(row,snap.id))

@doctors_bp.post('/secretary-invitations/<invitation_id>/actions')
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@clinical_errors
def manage_secretary_invitation(invitation_id):
    from services.secretary_invitations import manage
    return jsonify(status='success', data=manage(db, request.user, invitation_id, request.get_json(silent=True)))

@doctors_bp.get('/clinic-requests')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def clinic_requests():
    from services.clinic_portal import doctor_requests
    return jsonify(status='success', data=doctor_requests(db, request.user))

@doctors_bp.post('/clinic-requests/<key>')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def answer_clinic_request(key):
    from services.clinic_portal import answer_request
    return jsonify(status='success', data=answer_request(db, request.user, key, request.get_json(silent=True)))

@doctors_bp.post('/secretary-invitations/activate')
@clinical_errors
def activate_secretary_invitation():
    return activate_staff_invitation('Secretary')

@doctors_bp.post('/doctor-invitations/activate')
@clinical_errors
def activate_doctor_invitation():
    return activate_staff_invitation('Doctor')

@doctors_bp.post('/doctor-invitations/check-setup')
@clinical_errors
def check_doctor_invitation_setup():
    from services.secretary_invitations import check_staff_setup
    return jsonify(status='success', data=check_staff_setup(db, request.get_json(silent=True), 'Doctor'))

@doctors_bp.post('/secretary-invitations/check-setup')
@clinical_errors
def check_secretary_invitation_setup():
    from services.secretary_invitations import check_staff_setup
    return jsonify(status='success', data=check_staff_setup(db, request.get_json(silent=True), 'Secretary'))

def activate_staff_invitation(role):
    # Restricted bootstrap: ordinary API auth must reject pending profiles.
    # A verified Firebase password sign-in plus the emailed proof permits ONLY
    # invitation activation, never access to other inactive-account resources.
    from firebase_config import verify_token
    from services.secretary_invitations import activate
    header = request.headers.get('Authorization', '')
    token = header[7:].strip() if header.startswith('Bearer ') else ''
    decoded = verify_token(token) if token else None
    if not isinstance(decoded, dict): return jsonify(status='error', message='Sign in with your new password.'), 401
    request.user = {'uid': decoded.get('uid') or decoded.get('user_id'), 'role': role}
    return jsonify(status='success', data=activate(db, decoded, request.get_json(silent=True), role=role))


@doctors_bp.route('/schedules', methods=['GET'])
@requires_auth
@requires_role(['Secretary', 'Doctor'])
@clinical_errors
def doctor_schedules():
    """Doctors at the secretary's clinic with the days and hours they see patients there."""
    from services.doctor_schedules import listing
    return jsonify(status='success', data=listing(db, request.user, request.args.get('clinicName'))), 200


@doctors_bp.route('/schedules/<doctor_id>', methods=['PUT'])
@requires_auth
@requires_role(['Secretary', 'Doctor'])
@clinical_errors
def save_doctor_schedule(doctor_id):
    from services.doctor_schedules import save
    return jsonify(status='success', data=save(db, request.user, doctor_id, request.get_json(silent=True))), 200
