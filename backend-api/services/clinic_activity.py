"""Counts for the clinic administrator's overview.

Only the fields needed for counting are read. Patient names, reasons for visits and clinical records are never loaded.
"""
from collections import Counter
from datetime import timedelta
from services import clinic_registration as registration
from services.appointment_billing import now
from services.clinic_portal import other_clinics, works_here
from services.clinical_contract import CLINIC_TZ, ClinicalError
from services.dashboard_metrics import visible_patient
from services.operations import bounded_rows

DAYS = 7
APPOINTMENT_FIELDS = ['date', 'status', 'clinicName', 'feeQuote', 'doctorId']
PATIENT_FIELDS = ['clinic', 'clinicName', 'clinicId', 'status', 'isDeleted', 'mergedInto', 'created_at']
GROUPS = {'confirmed': 'confirmed', 'approved': 'confirmed', 'completed': 'completed', 'cancelled': 'cancelled', 'declined': 'cancelled', 'expired': 'cancelled'}


def status_group(row):
    return GROUPS.get(str(row.get('status') or '').strip().lower(), 'waiting')


def belongs(row, name, own_doctors):
    """An appointment without a clinic counts only when its doctor works at this clinic and nowhere else."""
    places = {value for value in (row.get('clinicName'), (row.get('feeQuote') or {}).get('clinicName')) if value}
    return places == {name} if places else row.get('doctorId') in own_doctors


def appointment_counts(db, name, own_doctors, today):
    days = [(today - timedelta(days=back)).isoformat() for back in reversed(range(DAYS))]
    rows = [snap.to_dict() for snap in bounded_rows(db.collection('appointments').where('date', 'in', days).select(APPOINTMENT_FIELDS))]
    rows = [row for row in rows if belongs(row, name, own_doctors)]
    booked = [row for row in rows if status_group(row) != 'cancelled']
    per_day = Counter(row['date'] for row in booked)
    groups = Counter(status_group(row) for row in rows if row['date'] == days[-1])
    per_doctor = Counter(row.get('doctorId') for row in booked if row['date'] == days[-1])
    return {'today': {**{group: groups[group] for group in ('confirmed', 'waiting', 'completed', 'cancelled')}, 'total': per_day[days[-1]]},
            'days': [{'date': day, 'count': per_day[day]} for day in days]}, per_doctor


def patient_counts(db, key, name, today):
    found = {}
    for field, value in (('clinic', name), ('clinicName', name), ('clinicId', key)):
        for snap in bounded_rows(db.collection('patients').where(field, '==', value).select(PATIENT_FIELDS)):
            found[snap.id] = snap.to_dict()
    rows = [row for row in found.values() if visible_patient(row) and registration.patient_in_clinics(row, (name, key))]
    new = 0
    for row in rows:
        created = row.get('created_at')
        if hasattr(created, 'astimezone') and created.astimezone(CLINIC_TZ).strftime('%Y-%m') == today.strftime('%Y-%m'):
            new += 1
    return {'total': len(rows), 'newThisMonth': new}


def last_sign_ins(uids):
    """Sign-in times from the sign-in provider. They are extra: without them the overview still loads."""
    from firebase_admin import auth
    result = {}
    try:
        for start in range(0, len(uids), 100):
            for user in auth.get_users([auth.UidIdentifier(uid) for uid in uids[start:start + 100]]).users:
                stamp = user.user_metadata.last_sign_in_timestamp
                if stamp:
                    result[user.uid] = stamp
    except Exception:
        return None
    return result


def activity(db, actor):
    key, clinic = registration.admin_clinic(db, actor)
    name, today = clinic['name'], now().astimezone(CLINIC_TZ).date()
    doctors = {snap.id: snap.to_dict() for snap in bounded_rows(db.collection('users').where('role', '==', 'Doctor'))}
    doctors = {uid: user for uid, user in doctors.items() if works_here(user, key, clinic)}
    only_here = {uid for uid, user in doctors.items() if not other_clinics(user, key, clinic)}
    appointments, per_doctor = appointment_counts(db, name, only_here, today)
    try:
        patients = patient_counts(db, key, name, today)
    except ClinicalError:
        patients = None  # more patients than one read allows; never shown as zero
    active = [uid for uid, user in doctors.items() if user.get('isActive', True) is True and not user.get('pendingInvitationId')]
    seen = last_sign_ins(active)
    return {'date': today.isoformat(), 'appointments': appointments, 'patients': patients,
            'doctors': [{'id': uid, 'appointmentsToday': per_doctor[uid], **({'lastSignInAt': seen.get(uid)} if seen is not None else {})} for uid in active]}
