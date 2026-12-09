"""Shared clinic availability for doctors and front desk staff."""
from datetime import datetime
import hashlib
import re
from firebase_admin import firestore
from services.clinical_contract import ClinicalError, CLINIC_TZ, atomic, date_value, object_payload, read

DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
DURATIONS = (15, 20, 30, 45, 60)


def schedule_ref(db, doctor_id, clinic):
    return db.collection('doctor_schedules').document(hashlib.sha256(f'{doctor_id}\n{clinic}'.encode()).hexdigest())


def doctor_schedule(db, doctor_id, clinic, tx=None):
    """The saved schedule of this doctor at this clinic, or None."""
    row = read(schedule_ref(db, doctor_id, clinic), tx).to_dict() or {}
    return row if row.get('doctorId') == doctor_id and row.get('clinicName') == clinic else None


def open_on(schedule, day):
    """False when the doctor does not see patients at this clinic on this YYYY-MM-DD day."""
    return day not in schedule.get('blockedDates', []) and date_value(day).strftime('%A') in schedule.get('workingDays', [])


def _time(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', value):
        raise ClinicalError(f'Enter the {label} time as HH:MM.')
    return value


def schedule_input(data, hours):
    days = data.get('workingDays')
    if not isinstance(days, list) or not days or any(day not in DAYS for day in days) or len(set(days)) != len(days):
        raise ClinicalError('Choose at least one day.')
    start, end = _time(data.get('startTime'), 'start'), _time(data.get('endTime'), 'end')
    if start >= end:
        raise ClinicalError('The start time must be before the end time.')
    if hours and (start < hours[0] or end > hours[1]):
        raise ClinicalError(f'Keep the hours inside the clinic hours ({hours[0]} to {hours[1]}).')
    duration = data.get('slotMinutes', 30)
    if duration not in DURATIONS:
        raise ClinicalError('Choose a visit length of 15, 20, 30, 45 or 60 minutes.')
    blocked = data.get('blockedDates', [])
    if not isinstance(blocked, list) or len(blocked) > 60:
        raise ClinicalError('Add up to 60 days off.')
    today = datetime.now(CLINIC_TZ).date().isoformat()
    if any(not isinstance(day, str) for day in blocked):
        raise ClinicalError('Enter days off as dates.')
    blocked = sorted({date_value(day, 'day off').isoformat() for day in blocked})
    return {'workingDays': [day for day in DAYS if day in days], 'startTime': start, 'endTime': end, 'slotMinutes': duration,
            'blockedDates': [day for day in blocked if day >= today]}


def affiliations(profile):
    return list(dict.fromkeys(row['name'] for row in profile.get('affiliations') or []
                              if isinstance(row, dict) and row.get('name'))) or [profile.get('clinic') or 'General Clinic']


def _clinic_doctor(db, clinic, doctor_id, tx=None):
    snap = read(db.collection('users').document(doctor_id), tx)
    profile = snap.to_dict() or {}
    names = affiliations(profile)
    if not snap.exists or profile.get('role') != 'Doctor' or profile.get('isActive', True) is not True or clinic not in names:
        raise ClinicalError('Doctor not found at your clinic', 404)
    return profile


def _secretary_clinic(db, actor, tx=None):
    from services.scheduling import actor_clinic
    clinic = actor_clinic(db, actor, tx)
    if not clinic:
        raise ClinicalError('Only a clinic secretary can set doctor schedules', 403)
    return clinic


def _view(doctor_id, profile, schedule):
    from services.clinician_names import clinician_name
    return {'doctorId': doctor_id, 'name': clinician_name(profile, doctor_id) or 'Doctor', 'specialty': profile.get('specialty') or 'General Practice',
            'schedule': {key: schedule[key] for key in ('workingDays', 'startTime', 'endTime', 'slotMinutes', 'blockedDates', 'revision')} if schedule else None}


def listing(db, actor, requested_clinic=None):
    from services.operations import bounded_rows
    from services.scheduling import clinic_hours
    if actor['role'] == 'Doctor':
        uid = actor['uid']
        profile = read(db.collection('users').document(uid)).to_dict() or {}
        clinics = affiliations(profile)
        clinic = requested_clinic or clinics[0]
        _clinic_doctor(db, clinic, uid)
        hours = clinic_hours(db, profile, clinic)
        return {'clinic': clinic, 'clinics': clinics,
                'clinicHours': {'startTime': hours[0], 'endTime': hours[1]} if hours else None,
                'doctors': [_view(uid, profile, doctor_schedule(db, uid, clinic))]}
    clinic = _secretary_clinic(db, actor)
    doctors = []
    for snap in bounded_rows(db.collection('users').where('role', '==', 'Doctor')):
        try:
            profile = _clinic_doctor(db, clinic, snap.id)
        except ClinicalError:
            continue
        doctors.append(_view(snap.id, profile, doctor_schedule(db, snap.id, clinic)))
    hours = clinic_hours(db, {'clinic': clinic}, clinic)
    return {'clinic': clinic, 'clinicHours': {'startTime': hours[0], 'endTime': hours[1]} if hours else None,
            'doctors': sorted(doctors, key=lambda row: row['name'].casefold())}


def save(db, actor, doctor_id, payload):
    from services.audit_events import event
    from services.scheduling import clinic_hours
    if not isinstance(doctor_id, str) or not doctor_id or '/' in doctor_id or len(doctor_id) > 128:
        raise ClinicalError('Choose a doctor')
    data = object_payload(payload, {'workingDays', 'startTime', 'endTime', 'slotMinutes', 'blockedDates', 'expectedRevision', 'clinicName'})
    def write(tx):
        requested = data.get('clinicName')
        if actor['role'] == 'Doctor':
            if doctor_id != actor['uid']:
                raise ClinicalError('You can only edit your own availability', 403)
            if not isinstance(requested, str) or not requested:
                raise ClinicalError('Choose an affiliated clinic')
            clinic = requested
        else:
            clinic = _secretary_clinic(db, actor, tx)
            if requested and requested != clinic:
                raise ClinicalError('Schedule is outside your assigned clinic', 403)
        profile = _clinic_doctor(db, clinic, doctor_id, tx)
        ref = schedule_ref(db, doctor_id, clinic)
        current = read(ref, tx).to_dict() or {}
        if not current and actor['role'] == 'Secretary':
            raise ClinicalError('The doctor must publish their availability first', 409)
        if data.get('expectedRevision', 0) != current.get('revision', 0):
            raise ClinicalError('This schedule was changed by someone else. Reload it first.', 409)
        changes = schedule_input(data, clinic_hours(db, {'clinic': clinic}, clinic, tx))
        from services.scheduling import appointment_in_clinic, minutes
        from services.appointment_billing import instant
        stamp = datetime.now(CLINIC_TZ)
        today = stamp.date().isoformat()
        visits = db.collection('appointments').where('doctorId', '==', doctor_id).where('date', '>=', today)
        for visit in visits.stream(transaction=tx):
            booking = visit.to_dict()
            if booking.get('status') != 'confirmed' or not appointment_in_clinic(booking, clinic):
                continue
            # Read the visit's day and time from its exact start; older bookings may store the date in another format.
            starts = instant(booking.get('startsAt'))
            if starts:
                local = starts.astimezone(CLINIC_TZ)
                day, start = local.date().isoformat(), local.hour * 60 + local.minute
            else:
                try:
                    day, start = date_value(booking.get('date')).isoformat(), minutes(booking.get('time'))
                except ClinicalError:
                    continue  # an unreadable old booking cannot be placed on any schedule
            if day < today or (day == today and start <= stamp.hour * 60 + stamp.minute):
                continue
            end = start + (booking.get('durationMinutes') or 30)
            if (not open_on(changes, day) or start < minutes(changes['startTime'])
                    or end > minutes(changes['endTime'])):
                raise ClinicalError(f"Reschedule the confirmed visit on {day} before changing these hours.", 409)
        row = {**changes, 'doctorId': doctor_id, 'clinicName': clinic, 'revision': current.get('revision', 0) + 1,
               'updatedBy': actor['uid'], 'updatedAt': firestore.SERVER_TIMESTAMP}
        tx.set(ref, row)
        tx.create(db.collection('auditLogs').document(), event(actor, 'DOCTOR_SCHEDULE_UPDATE', [f'users/{doctor_id}']))
        return _view(doctor_id, profile, row)
    return atomic(db, write)
