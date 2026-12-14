from services.operations import bounded_rows
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
import hashlib
import json
import re
from utils.auth import requires_auth, requires_role, patient_ids_for, patient_access_error
from utils.audit import log_action
from utils.validators import validate_schema, whitelist_fields
from services.clinical_contract import ClinicalError, clinical_errors, date_value
from services.scheduling import actor_clinic, appointment_in_clinic, require_appointment_clinic
from services.clinic_registration import clinic_patient_id, require_patient_reference, scoped_patient_rows

appointments_bp = Blueprint('appointments', __name__)
db = firestore.client()

@appointments_bp.route('/', methods=['GET'])
@requires_auth
@clinical_errors
def get_appointments():
    """Retrieve appointments for a doctor or patient."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')
        clinic = actor_clinic(db, user)

        date_filter = request.args.get('date')
        if set(request.args) - {'date', 'paging', 'pageSize', 'cursor', 'status'}: raise ClinicalError('Unsupported appointment filter')
        if date_filter: date_value(date_filter)
        
        from services.worklist_pages import paged, worklist
        if paged(request.args):
            result = worklist(db, user, 'appointments', request.args, appointment_clinic=clinic)
            log_action(uid, user.get('email'), role, 'READ_APPOINTMENTS', 'appointments')
            return jsonify(result), 200
        appointments_ref = db.collection('appointments')
        if date_filter: appointments_ref = appointments_ref.where('date', '==', date_filter)

        if role == 'Patient':
            docs = []
            for patient_id in patient_ids_for(user):
                docs.extend(bounded_rows(appointments_ref.where('patientId', '==', patient_id)))
        elif role == 'Doctor':
            # Doctors see their assigned appointments + unassigned clinic appointments
            docs_assigned = list(bounded_rows(appointments_ref.where('doctorId', '==', uid)))
            docs_all = list(bounded_rows(appointments_ref))
            docs_unassigned = [d for d in docs_all if not d.to_dict().get('doctorId') or d.to_dict().get('doctorId') in ['unknown', 'None', '']]
            seen_ids = set()
            docs = []
            for d in docs_assigned + docs_unassigned:
                if d.id not in seen_ids:
                    seen_ids.add(d.id)
                    docs.append(d)
        else:
            docs = list(bounded_rows(appointments_ref))

        if date_filter:
            docs = [d for d in docs if d.to_dict().get('date') == date_filter]
            
        appointments = []
        _, visible = scoped_patient_rows(db, user)
        for doc in docs:
            app_data = doc.to_dict()
            if not visible(app_data):
                continue
            if clinic is not None and not appointment_in_clinic(app_data, clinic):
                continue
            app_data.pop('creationCommandHash', None)
            app_data['id'] = doc.id
            appointments.append(app_data)
            
        log_action(uid, user.get('email'), role, 'READ_APPOINTMENTS', 'appointments')
            
        from services.clinician_names import fill_missing_clinician_names
        return jsonify(fill_missing_clinician_names(db, appointments)), 200
    except ClinicalError: raise
    except Exception:
        return jsonify(status='error', message='Appointments could not be loaded. Please retry.'), 503

from services.clinical_contract import atomic, read, ClinicalError, clinical_errors
from services.scheduling import normalize, prepare_booking, write_locks, FIELDS
from services.appointment_billing import accept_quote, apply_payment_transition
from services.appointment_notifications import notification_plan, write_notifications

@appointments_bp.route('/', methods=['POST'])
@requires_auth
@clinical_errors
def create_appointment():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ClinicalError('Payload must be an object')
    denied = patient_access_error(data.get('patientId'), clinical=False)
    if denied:
        return denied
    user = request.user
    if user['role'] == 'Patient' and data.get('status', 'pending') != 'pending':
        raise ClinicalError('Patients may only request pending appointments', 403)
    if data.get('status') == 'completed':
        raise ClinicalError('Complete an appointment by signing its consultation')
    # Native Doctor creation can reconcile an interrupted response by this exact
    # actor-scoped command ID. Legacy callers keep their existing random IDs.
    command_key = data.get('idempotencyKey')
    patient_key = data.get('requestId')
    command_hash = None
    if patient_key is not None:
        if user['role'] != 'Patient' or command_key is not None: raise ClinicalError('Use the Patient request contract',403)
        if not isinstance(patient_key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,160}',patient_key): raise ClinicalError('Invalid Patient request key')
        data = {key:value for key,value in data.items() if key != 'requestId'}
        command_hash = hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
        key = 'patient-booking-' + hashlib.sha256(f"{user['uid']}:{patient_key}".encode()).hexdigest()
        ref = db.collection('appointments').document(key)
    elif command_key is not None:
        if user['role'] != 'Doctor': raise ClinicalError('This command key is only supported for Doctor bookings', 403)
        if not isinstance(command_key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,160}', command_key):
            raise ClinicalError('Invalid booking command key')
        data = {key: value for key, value in data.items() if key != 'idempotencyKey'}
        command_hash = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()
        key = 'doctor-booking-' + hashlib.sha256(f"{user['uid']}:{command_key}".encode()).hexdigest()
        ref = db.collection('appointments').document(key)
    else:
        ref = db.collection('appointments').document()
    def book(tx):
        if command_hash:
            existing = read(ref, tx)
            if existing.exists:
                saved = existing.to_dict()
                if saved.get('creationCommandHash') != command_hash or saved.get('createdBy') != user['uid']:
                    raise ClinicalError('The booking command was already used for different inputs', 409)
                if user['role']=='Doctor' and saved.get('doctorId') not in (None, '', 'unknown', 'None', user['uid']):
                    raise ClinicalError('The saved booking assignment changed. Review the schedule.', 409)
                if user['role']=='Patient' and saved.get('patientId') not in patient_ids_for(user): raise ClinicalError('Access denied',403)
                if user['role'] in ('Doctor', 'Secretary'):
                    require_patient_reference(db, user, saved.get('patientId'), tx)
                if user['role'] == 'Secretary':
                    require_appointment_clinic(saved, actor_clinic(db, user, tx))
                return {k: v for k, v in saved.items() if k not in ('created_at', 'updated_at', 'creationCommandHash')}
        pid = data['patientId']
        if user['role'] == 'Patient' and pid == user['uid'] and user.get('patientId'):
            pid = user['patientId']
        pid, patient = clinic_patient_id(db, user, pid, tx)
        booking_data = {k: v for k, v in data.items() if k not in ('quoteId', 'acceptedPolicyVersion')}
        row = normalize({**booking_data, 'patientId': pid})
        clinic = None
        if user['role'] == 'Secretary':
            clinic = actor_clinic(db, user, tx)
            row['clinicName'] = row.get('clinicName') or clinic
            require_appointment_clinic(row, clinic)
        quote_usage = None
        if user['role'] == 'Patient':
            quote_usage = accept_quote(db, tx, user, row, data, ref.id)
        elif 'quoteId' in data or 'acceptedPolicyVersion' in data:
            raise ClinicalError('Use a patient account to accept a payable quote')
        if row['status'] == 'completed':
            raise ClinicalError('Complete an appointment by signing its consultation')
        row.update(patientName=patient.get('name'), patient=patient.get('name'), revision=1,
                   createdBy=user['uid'], created_at=firestore.SERVER_TIMESTAMP)
        if command_hash: row['creationCommandHash'] = command_hash
        locks = prepare_booking(db, tx, row, ref.id)
        require_appointment_clinic(row, clinic)
        notifications = [] if row.get('payFirst') else notification_plan(db, tx, row, ref.id, user['uid'])
        if quote_usage:
            tx.set(*quote_usage)
        tx.create(ref, row)
        write_locks(tx, locks)
        write_notifications(db, tx, notifications)
        return {k: v for k, v in row.items() if k not in ('created_at', 'creationCommandHash')}
    row = atomic(db, book)
    return jsonify(status='success', appointment={**row, 'id': ref.id}), 201

@appointments_bp.route('/<appointment_id>/intake', methods=['GET','PUT'])
@requires_auth
@clinical_errors
def visit_intake(appointment_id):
    from services.clinical_contract import document_id
    document_id(appointment_id, 'appointmentId')
    user = request.user
    writing = request.method == 'PUT'
    if user['role'] not in ('Secretary', 'Doctor') or (writing and user['role'] != 'Secretary'):
        raise ClinicalError('Intake access denied', 403)
    ref = db.collection('appointments').document(appointment_id)
    intake = ref.collection('intake').document('current')
    def process(tx):
        booking = read(ref, tx).to_dict() or {}
        if not booking:
            raise ClinicalError('Appointment unavailable', 404)
        if user['role'] == 'Secretary':
            require_appointment_clinic(booking, actor_clinic(db,user,tx))
        elif booking.get('doctorId') != user['uid']:
            raise ClinicalError('Appointment unavailable', 403)
        pid = booking.get('patientId')
        require_patient_reference(db,user,pid,tx)
        row = read(intake,tx).to_dict() or {'revision':0}
        recorder = None
        if user['role'] == 'Secretary':
            profile = read(db.collection('users').document(user['uid']), tx).to_dict() or {}
            recorder = profile.get('name') or user.get('name') or user.get('email') or 'Secretary'
        if not writing:
            patient = read(db.collection('patients').document(pid),tx).to_dict() or {}
            return {**row,'patientId':pid,'appointmentId':appointment_id,'background':{k:patient.get(k) for k in ('bloodType','allergies','chronicConditions')},
                    **({'measuringSecretary': recorder} if recorder else {})}  # whoever saves next is recorded as the measurer
        if booking.get('status') != 'confirmed':
            raise ClinicalError('Intake is closed for this visit',409)
        data = request.get_json(silent=True)
        if not isinstance(data,dict) or type(data.get('revision')) is not int or data['revision'] != row['revision']:
            raise ClinicalError('Intake changed. Reload before editing.',409)
        values = data.get('values')
        allowed = {'bp','hr','temp','weight','height','temperatureUnit','background','measuredBy','measuredAt'}
        if not isinstance(values,dict) or set(values)-allowed or any(not isinstance(v,str) or len(v)>500 for v in values.values()):
            raise ClinicalError('Invalid intake fields')
        values = {k:v.strip() for k,v in values.items() if v.strip()}
        values.pop('measuredAt', None)  # set by the server below; a typed or edited time is never accepted
        if not set(values) & {'bp','hr','temp','weight','height','background'}:
            raise ClinicalError('Enter a measurement or reported background')
        if values.get('temperatureUnit','C') not in ('C','F') or ('bp' in values and not re.fullmatch(r'[0-9]{2,3}/[0-9]{2,3}',values['bp'])):
            raise ClinicalError('Check blood pressure and temperature unit')
        from clinical_core.input_validation import vital_issues
        issues = vital_issues(values)
        if issues:
            raise ClinicalError(issues[0]['message'])
        ranges = {'hr':(1,300),'weight':(0.1,500),'height':(20,250),'temp':(77,113) if values.get('temperatureUnit')=='F' else (25,45)}
        for key,(low,high) in ranges.items():
            if key in values and (not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',values[key]) or not low <= float(values[key]) <= high):
                raise ClinicalError('Check the ' + key + ' measurement')
        stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
        # The measurement time is the moment the vitals were saved, in clinic time, and cannot be typed or edited.
        # It moves only when a measurement itself changes; correcting the reported background keeps it.
        vitals = ('bp', 'hr', 'temp', 'weight', 'height', 'temperatureUnit')
        previous = row.get('values', {}) or {}
        if any(values.get(key) != previous.get(key) for key in vitals) or not previous.get('measuredAt'):
            from services.clinical_contract import CLINIC_TZ
            if any(key in values for key in vitals[:-1]):
                values['measuredAt'] = datetime.datetime.now(CLINIC_TZ).strftime('%Y-%m-%dT%H:%M')
        else:
            values['measuredAt'] = previous['measuredAt']
        # The latest secretary to save the intake measured these values.
        values['measuredBy'] = recorder or row.get('values', {}).get('measuredBy') or row.get('recorder')
        updated = {'revision': row['revision'] + 1, 'values': values, 'recordedAt': row.get('recordedAt') or stamp,
                   'recorderId': row.get('recorderId') or user['uid'], 'recorder': row.get('recorder') or recorder,
                   'updatedAt': stamp, 'updatedBy': user['uid']}
        tx.set(intake,updated)
        tx.create(intake.collection('versions').document(str(updated['revision'])),updated)
        return updated
    return jsonify(status='success',data=atomic(db,process))


@appointments_bp.get('/front-desk')
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def front_desk():
    """Whether a secretary handles this doctor's appointments. Without one (solo practice, or a clinic with
    no active secretary) the doctor cancels confirmed visits personally."""
    profile = request.account_profile or {}
    names = {item.get('name') for item in (profile.get('affiliations') or []) if isinstance(item, dict) and item.get('name')}
    names |= {profile.get('clinic')} - {None, ''}
    db = firestore.client()
    staffed = set()
    for snap in bounded_rows(db.collection('users').where('role', '==', 'Secretary')):
        row = snap.to_dict() or {}
        if row.get('isActive', True) is True and not row.get('pendingInvitationId') and row.get('clinic') in names:
            staffed.add(row['clinic'])
    # Per clinic: a doctor at two clinics may have a secretary at one and none at the other.
    return jsonify(available=bool(staffed), clinics=sorted(staffed)), 200


@appointments_bp.route('/request-status', methods=['POST'])
@requires_auth
@clinical_errors
def patient_request_status():
    from services.clinical_contract import object_payload
    user=request.user
    if user['role']!='Patient': raise ClinicalError('Patient account required',403)
    body=object_payload(request.get_json(silent=True),{'command'})
    command=body.get('command')
    if not isinstance(command,dict): raise ClinicalError('The exact retained booking request is required')
    key=command.get('requestId')
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,160}',key): raise ClinicalError('Invalid Patient request key')
    denied=patient_access_error(command.get('patientId'),clinical=False)
    if denied:return denied
    identity='patient-booking-'+hashlib.sha256(f"{user['uid']}:{key}".encode()).hexdigest()
    snap=db.collection('appointments').document(identity).get()
    if not snap.exists:return jsonify(status='success',state='unconfirmed',appointment=None),200
    row=snap.to_dict()
    fingerprint=hashlib.sha256(json.dumps({k:v for k,v in command.items() if k!='requestId'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
    if row.get('creationCommandHash')!=fingerprint or row.get('createdBy')!=user['uid'] or row.get('patientId') not in patient_ids_for(user): raise ClinicalError('The saved booking does not match this request; clinic review is required',409)
    log_action(user['uid'],None,'Patient','READ_BOOKING_REQUEST_STATUS','appointments/'+identity)
    return jsonify(status='success',state='confirmed',appointment={**{k:v for k,v in row.items() if k not in ('creationCommandHash','created_at','updated_at')},'id':identity}),200

@appointments_bp.route('/<appointment_id>', methods=['GET'])
@requires_auth
@clinical_errors
def get_appointment(appointment_id):
    from services.clinical_contract import document_id
    document_id(appointment_id, 'appointmentId')
    snap = db.collection('appointments').document(appointment_id).get()
    if not snap.exists: raise ClinicalError('Appointment not found', 404)
    row = snap.to_dict(); user = request.user
    if user['role'] == 'Secretary':
        require_appointment_clinic(row, actor_clinic(db, user))
    if user['role'] == 'Patient' and row.get('patientId') not in patient_ids_for(user):
        raise ClinicalError('Access denied', 403)
    if user['role'] == 'Doctor' and row.get('doctorId') not in (None, '', 'unknown', 'None', user['uid']):
        raise ClinicalError('Access denied to another doctor booking', 403)
    if user['role'] in ('Doctor', 'Secretary'):
        require_patient_reference(db, user, row.get('patientId'))
    if user['role'] not in ('Doctor', 'Patient', 'Secretary', 'Administrator'):
        raise ClinicalError('Access denied', 403)
    log_action(user['uid'], user.get('email'), user['role'], 'READ_APPOINTMENT', f'appointments/{appointment_id}')
    return jsonify(status='success', appointment={**{k:v for k,v in row.items() if k != 'creationCommandHash'}, 'revision':row.get('revision') or 0, 'id':snap.id}), 200

def unpaid_request(row):
    """A request the patient has not paid for; withdrawing it only frees the time."""
    return (row.get('paymentStatus') != 'paid' and not row.get('paidCreditMinor')
            and str(row.get('status', '')).strip().lower() in ('pending', 'pending approval', 'awaiting_payment'))


@appointments_bp.route('/<appointment_id>', methods=['PUT', 'DELETE'])
@requires_auth
@clinical_errors
def update_appointment(appointment_id):
    user = request.user
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ClinicalError('Payload must be an object')
    if 'expectedRevision' in data and (type(data['expectedRevision']) is not int or data['expectedRevision'] < 0):
        raise ClinicalError('expectedRevision must be a non-negative integer')
    if request.method == 'DELETE':
        if user['role'] not in ('Administrator', 'Secretary'):
            raise ClinicalError('Access denied', 403)
        data = {'status': 'cancelled', **({'expectedRevision': data['expectedRevision']} if 'expectedRevision' in data else {})}
    ref = db.collection('appointments').document(appointment_id)
    authorized_ids = patient_ids_for(user) if user['role'] == 'Patient' else set()
    withdrawing = (user['role'] == 'Patient' and str(data.get('status', '')).strip().lower() in ('cancelled', 'canceled')
                   and not set(data) - {'status', 'expectedRevision'})
    if withdrawing:
        current = ref.get().to_dict() or {}
        if (current.get('patientId') in authorized_ids and unpaid_request(current) and current.get('checkoutAttemptId')
                and isinstance(data.get('expectedRevision'), int)):
            # Close the patient's open checkout so no payment can arrive for a withdrawn request.
            from services.payment_operations import close_pending_checkout
            close_pending_checkout(db, appointment_id, data['expectedRevision'], user)
    if user['role'] in ('Secretary', 'Doctor', 'Administrator') and str(data.get('status', '')).strip().lower() == 'declined' and not set(data) - {'status', 'expectedRevision'}:
        current = ref.get().to_dict() or {}
        if current.get('payFirst') and current.get('paymentStatus') == 'paid' and current.get('status') == 'pending':
            if user['role'] == 'Doctor' and current.get('doctorId') != user['uid']:
                raise ClinicalError('Access denied to another doctor booking', 403)
            from services.payment_operations import decline_paid_request
            row = decline_paid_request(db, user, appointment_id, data.get('expectedRevision'))
            return jsonify(status='success', appointment={**{k: v for k, v in row.items() if k not in ('created_at', 'updated_at', 'creationCommandHash')}, 'id': appointment_id}), 200
    if user['role'] == 'Doctor' and str(data.get('status', '')).strip().lower() == 'cancelled' and not set(data) - {'status', 'expectedRevision'}:
        current = ref.get().to_dict() or {}
        if current.get('paymentStatus') == 'paid' and current.get('status') == 'confirmed':
            # A doctor without a secretary cancels a paid visit: the clinic cancels, so the patient is refunded in full.
            if current.get('doctorId') != user['uid']:
                raise ClinicalError('Access denied to another doctor booking', 403)
            from services.payment_operations import cancel_paid_visit
            row = cancel_paid_visit(db, user, appointment_id, data.get('expectedRevision'))
            return jsonify(status='success', appointment={**{k: v for k, v in row.items() if k not in ('created_at', 'updated_at', 'creationCommandHash')}, 'id': appointment_id}), 200
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Appointment not found', 404)
        old = snap.to_dict()
        clinic = None
        if user['role'] == 'Secretary':
            clinic = actor_clinic(db, user, tx)
            require_appointment_clinic(old, clinic)
        if user['role'] == 'Patient':
            if old.get('patientId') not in authorized_ids:
                raise ClinicalError('Access denied', 403)
            # Withdrawing an unpaid request only frees the time, so it needs no notice.
            if ('date' in data or 'time' in data or data.get('status') == 'cancelled') and not (withdrawing and unpaid_request(old)):
                from services.appointment_billing import LATE_CANCELLATION, PATIENT_CHANGE_NOTICE, instant, now
                start = instant(old.get('startsAt')) or normalize({},old)['startsAt']
                if start - now() < PATIENT_CHANGE_NOTICE:
                    raise ClinicalError(LATE_CANCELLATION if data.get('status') == 'cancelled' else 'Rescheduling requires 48 hours of notice', 409)
            if set(data) - {'date', 'time', 'reason', 'notes', 'symptoms', 'status', 'expectedRevision'}:
                raise ClinicalError('Patients may only reschedule or cancel their own booking', 403)
            if 'status' in data and data['status'] != 'cancelled':
                raise ClinicalError('Patients cannot approve appointments', 403)
        elif user['role'] == 'Doctor' and old.get('doctorId') not in (None, '', 'unknown', 'None', user['uid']):
            raise ClinicalError('Access denied to another doctor booking', 403)
        if user['role'] in ('Doctor', 'Secretary'):
            require_patient_reference(db, user, old.get('patientId'), tx)
        if str(old.get('status', '')).strip().lower() in ('completed', 'cancelled', 'canceled', 'declined', 'expired', 'payment_review'):
            if data == {'status': old['status']}:
                return old
            raise ClinicalError('Closed bookings cannot be edited; create a new booking', 409)
        if data.get('status') == 'completed':
            raise ClinicalError('Complete an appointment by signing its consultation')
        revision = old.get('revision') if old.get('revision') is not None else 0
        if 'expectedRevision' not in data:
            raise ClinicalError('expectedRevision is required. Refresh appointments before editing.', 409)
        if data['expectedRevision'] != revision:
            raise ClinicalError('Appointment was changed; reload before retrying', 409)
        if 'patientId' in data and data['patientId'] != old.get('patientId'):
            raise ClinicalError('Patient assignment cannot be changed')
        closing = str(data.get('status', '')).strip().lower() in ('declined', 'cancelled', 'canceled')
        if closing and not set(data) - {'status', 'expectedRevision'}:
            # A malformed historical time must not prevent releasing a booking.
            row = {**old, 'status': 'declined' if str(data['status']).strip().lower() == 'declined' else 'cancelled'}
        else:
            row = normalize(data, old)
        if row['status'] == 'completed':
            raise ClinicalError('Complete an appointment by signing its consultation')
        if row.get('doctorId') and row['status'] not in ('declined', 'cancelled'):
            doctor = read(db.collection('users').document(row['doctorId']), tx)
            profile = doctor.to_dict() if doctor.exists else {}
            row['doctorName'] = profile.get('name') or ' '.join(profile.get(part) or '' for part in ('f_name', 'm_name', 'l_name')).strip() or None
        if user['role'] == 'Patient' and row['status'] != 'cancelled' and any(field in data for field in ('date', 'time')):
            row['status'] = 'pending'
        attempt_id = old.get('checkoutAttemptId')
        checkout_closed = bool(withdrawing and attempt_id and unpaid_request(old)
                               and (read(db.collection('appointment_payment_attempts').document(attempt_id), tx).to_dict() or {}).get('state') == 'expired')
        apply_payment_transition(row, old, data, checkout_closed)
        row.update(revision=revision + 1, updated_at=firestore.SERVER_TIMESTAMP)
        require_appointment_clinic(row, clinic)
        locks = prepare_booking(db, tx, row, ref.id, old)
        require_appointment_clinic(row, clinic)
        notifications = notification_plan(db, tx, row, ref.id, user['uid'], old)
        tx.set(ref, row)
        write_locks(tx, locks)
        write_notifications(db, tx, notifications)
        return {k: v for k, v in row.items() if k not in ('created_at', 'updated_at', 'creationCommandHash')}
    row = atomic(db, update)
    return jsonify(status='success', appointment={**row, 'id': ref.id}), 200
