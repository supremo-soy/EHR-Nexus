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

OCCUPIED = {'pending', 'confirmed', 'approved', 'completed'}
STATUSES = OCCUPIED | {'cancelled', 'declined'}
FIELDS = {'patientId', 'patientName', 'patient', 'patientEmail', 'doctorId', 'doctor',
          'doctorName', 'date', 'time', 'type', 'status', 'durationMinutes', 'timezone',
          'reason', 'notes', 'symptoms', 'expectedRevision'}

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
    date_value(row.get('date'))
    start = minutes(row.get('time'))
    duration = row.get('durationMinutes', 30)
    if type(duration) is not int or not 5 <= duration <= 240 or start + duration > 1440:
        raise ClinicalError('durationMinutes must be 5–240 within one clinic day')
    status = row.get('status', 'pending').lower()
    status = 'confirmed' if status == 'approved' else status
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
            avail = doctor.to_dict().get('availability') or {}
            working = avail.get('workingDays', ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'])
            if row['date'] in avail.get('blockedDates', []) or date_value(row['date']).strftime('%A') not in working:
                raise ClinicalError('Doctor is unavailable on this date', 409)
            if row['startMinute'] < minutes(avail.get('startTime', '09:00')) or row['endMinute'] > minutes(avail.get('endTime', '17:00')):
                raise ClinicalError('Booking is outside doctor working hours', 409)
        query = db.collection('appointments').where('date', '==', row['date'])
        # Query by date only avoids excluding records with legacy empty doctor IDs.
        for snap in query.stream(transaction=tx):
            other = snap.to_dict()
            other_doctor = other.get('doctorId')
            if other_doctor in ('', 'unknown', 'None'):
                other_doctor = None
            if snap.id == appointment_id or other_doctor != (doctor_id or None) or other.get('status', '').lower() not in OCCUPIED:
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
