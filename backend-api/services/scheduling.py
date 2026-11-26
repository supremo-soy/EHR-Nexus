"""A doctor/day lock serializes bookings, including historical appointments.

Every mutation reads the lock before querying overlaps and updates it atomically.
This avoids one reservation per minute and covers legacy records without a risky
live backfill. Completed slots remain occupied; cancelled slots are released.
"""
from datetime import datetime, timedelta
import hashlib
from firebase_admin import firestore
from services.clinical_contract import (ClinicalError, date_value, text, read,
                                        object_payload, canonical_patient_id, CLINIC_TZ)

OCCUPIED = {'pending', 'awaiting_payment', 'confirmed', 'approved', 'completed'}
STATUSES = OCCUPIED | {'cancelled', 'declined', 'expired', 'payment_review'}
FIELDS = {'patientId', 'patientName', 'patient', 'patientEmail', 'doctorId', 'doctor',
          'doctorName', 'date', 'time', 'type', 'status', 'durationMinutes', 'timezone',
          'reason', 'notes', 'symptoms', 'expectedRevision', 'clinicName'}


def secretary_clinic(profile):
    if profile.get('role') != 'Secretary' or profile.get('isActive', True) is not True or profile.get('pendingInvitationId'):
        raise ClinicalError('Secretary access changed. Sign in again.', 403)
    return profile.get('clinic') or 'General Clinic'


def actor_clinic(db, actor, tx=None):
    if actor.get('role') != 'Secretary':
        return None
    from services.clinic_registration import patient_clinics
    return patient_clinics(db, actor, tx)[0]


def appointment_in_clinic(row, clinic):
    locations = [value for value in (row.get('clinicName'), (row.get('feeQuote') or {}).get('clinicName')) if value]
    return all(value == clinic for value in (locations or ['General Clinic']))


def require_appointment_clinic(row, clinic):
    if clinic is not None and not appointment_in_clinic(row, clinic):
        raise ClinicalError('Appointment is outside your assigned clinic', 403)


def clinic_hours(db, profile, clinic_name=None, tx=None):
    """Opening hours set by the clinic administrator for the selected clinic, or None."""
    from services.clinic_registration import clinic_key
    name = selected_clinic(profile, clinic_name)
    row = read(db.collection('clinics').document(clinic_key({'name': name})), tx).to_dict() or {}
    return (row['startTime'], row['endTime']) if row.get('name') == name and row.get('startTime') and row.get('endTime') else None


def selected_clinic(profile, clinic_name=None):
    names = [item['name'] for item in profile.get('affiliations', []) if isinstance(item, dict) and item.get('name')] or [profile.get('clinic') or 'General Clinic']
    return clinic_name or (profile.get('clinic') if profile.get('clinic') in names else names[0])


def working_window(profile, clinic_name=None, hours=None):
    """The doctor's bookable hours at the selected clinic.

    Clinic hours replace the 9-to-5 default. A doctor with one clinic follows them; a doctor with several
    clinics also keeps their own hours at each one.
    """
    availability = profile.get('availability') or {}
    opens, closes = hours or ('09:00', '17:00')
    start, end = minutes(availability.get('startTime', opens)), minutes(availability.get('endTime', closes))
    if hours: start, end = max(start, minutes(opens)), min(end, minutes(closes))
    affiliations = [item for item in profile.get('affiliations', []) if isinstance(item, dict) and item.get('name')]
    names = [item['name'] for item in affiliations] or [profile.get('clinic') or 'General Clinic']
    selected = selected_clinic(profile, clinic_name)
    if selected not in names:
        raise ClinicalError('Doctor is not available at this clinic', 409)
    for affiliation in affiliations if not hours or len(affiliations) > 1 else ():
        if affiliation['name'] != selected or not (affiliation.get('startTime') or affiliation.get('endTime')):
            continue
        if not affiliation.get('startTime') or not affiliation.get('endTime'):
            raise ClinicalError('Clinic hours require review', 409)
        opening, closing = minutes(affiliation['startTime']), minutes(affiliation['endTime'])
        if opening >= closing:
            raise ClinicalError('Clinic hours require review', 409)
        start, end = max(start, opening), min(end, closing)
    return start, end, selected

def minutes(value):
    if not isinstance(value, str):
        raise ClinicalError('time is required')
    for fmt in ('%H:%M', '%I:%M %p'):
        try:
            dt = datetime.strptime(value.strip().upper(), fmt)
            return dt.hour * 60 + dt.minute
        except ValueError:
            pass
    raise ClinicalError('time must be HH:mm or h:mm AM/PM')

def normalize(data, old=None):
    data = object_payload(data, FIELDS)
    row = {**(old or {}), **data}
    from services.clinical_contract import document_id
    document_id(row.get('patientId'), 'patientId')
    if row.get('doctorId') not in (None, '', 'unknown', 'None'):
        document_id(row['doctorId'], 'doctorId')
    date_value(row.get('date'))
    start = minutes(row.get('time'))
    duration = row.get('durationMinutes', 30)
    if type(duration) is not int or not 5 <= duration <= 240 or start + duration > 1440:
        raise ClinicalError('durationMinutes must be 5–240 within one clinic day')
    status = str(row.get('status', 'pending')).strip().lower()
    status = {'approved': 'confirmed', 'pending approval': 'pending', 'canceled': 'cancelled'}.get(status, status)
    if status not in STATUSES:
        raise ClinicalError('Unsupported appointment status')
    if row.get('timezone', 'Asia/Manila') != 'Asia/Manila':
        raise ClinicalError('Bookings use the Asia/Manila clinic timezone')
    row.update(time=f'{start // 60:02}:{start % 60:02}', durationMinutes=duration,
               startMinute=start, endMinute=start + duration, timezone='Asia/Manila',
               schemaVersion=2, status=status)
    if row.get('doctorId') in ('', 'unknown', 'None'):
        row['doctorId'] = None
    day = date_value(row['date'])
    row['startsAt'] = datetime(day.year, day.month, day.day, start // 60, start % 60, tzinfo=CLINIC_TZ)
    row['endsAt'] = row['startsAt'] + timedelta(minutes=duration)
    for field in ('reason', 'notes', 'symptoms', 'type'):
        if field in row:
            row[field] = text(row[field], field)
    row.pop('expectedRevision', None)
    return row

def day_ref(db, row):
    key = hashlib.sha256(f"{row.get('doctorId') or 'clinic'}:{row['date']}".encode()).hexdigest()
    return db.collection('appointment_reservations').document(key)

def prepare_booking(db, tx, row, appointment_id, old=None):
    """Return reservation writes after ALL reads. Caller writes them last."""
    locks = {}
    for value in (old, row):
        if value and value.get('date'):
            ref = day_ref(db, value)
            if ref.id not in locks:
                snap = read(ref, tx)
                locks[ref.id] = (ref, (snap.to_dict() or {}).get('revision', 0) + 1)
    if row['status'] in OCCUPIED and (not old or row != old):
        doctor_id = row.get('doctorId')
        if doctor_id:
            doctor = read(db.collection('users').document(doctor_id), tx)
            if not doctor.exists or doctor.to_dict().get('role') != 'Doctor' or not doctor.to_dict().get('isActive', True):
                raise ClinicalError('An active doctor must be selected')
            if not old or old.get('doctorId') != doctor_id:
                from services.clinician_names import clinician_name
                row['doctorName'] = clinician_name(doctor.to_dict(), doctor_id)
            avail = doctor.to_dict().get('availability') or {}
            working = avail.get('workingDays', ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'])
            if row['date'] in avail.get('blockedDates', []):
                raise ClinicalError('Doctor is unavailable on this date', 409)
            wanted = (row.get('feeQuote') or {}).get('clinicName') or row.get('clinicName')
            start, end, clinic = working_window(doctor.to_dict(), wanted, clinic_hours(db, doctor.to_dict(), wanted, tx))
            # Changed clinic hours never block confirming or finishing a visit that keeps its booked time.
            kept = bool(old) and old.get('status') in OCCUPIED and old.get('clinicName') == clinic and all(old.get(key) == row.get(key) for key in ('doctorId', 'date', 'startMinute', 'endMinute'))
            from services.doctor_schedules import doctor_schedule, narrow, open_on
            schedule = doctor_schedule(db, doctor_id, clinic, tx)
            if schedule:
                # The clinic secretary's schedule for this doctor replaces the doctor's own working days.
                if not kept and not open_on(schedule, row['date']):
                    raise ClinicalError('Doctor is unavailable on this date', 409)
                start, end = narrow(schedule, start, end)
            elif date_value(row['date']).strftime('%A') not in working:
                raise ClinicalError('Doctor is unavailable on this date', 409)
            if not kept and (row['startMinute'] < start or row['endMinute'] > end):
                raise ClinicalError('Booking is outside doctor or clinic working hours', 409)
            row['clinicName'] = clinic
        query = db.collection('appointments').where('date', '==', row['date'])
        # Query by date only avoids excluding records with legacy empty doctor IDs.
        for snap in query.stream(transaction=tx):
            other = snap.to_dict()
            other_doctor = other.get('doctorId')
            if other_doctor in ('', 'unknown', 'None'):
                other_doctor = None
            other_status = str(other.get('status', '')).strip().lower()
            other_status = 'pending' if other_status == 'pending approval' else other_status
            if snap.id == appointment_id or other_doctor != (doctor_id or None) or other_status not in OCCUPIED:
                continue
            try:
                start = minutes(other['time'])
                end = start + other.get('durationMinutes', 30)
            except (KeyError, TypeError, ClinicalError):
                raise ClinicalError('A historical booking requires scheduling review', 409)
            if row['startMinute'] < end and start < row['endMinute']:
                raise ClinicalError('This interval is already reserved', 409)
    return list(locks.values())

def write_locks(tx, locks):
    for ref, revision in locks:
        tx.set(ref, {'revision': revision, 'updated_at': firestore.SERVER_TIMESTAMP})
