"""Durable financial appointment notices, delivered in bounded atomic pages."""
import hashlib
import time
from datetime import datetime, timezone, timedelta
from firebase_admin import firestore
from services.clinical_contract import atomic, read
from services.document_notifications import account_key
from services.appointment_notifications import PATHS

COLLECTION = 'appointment_notification_jobs'


def event_scope(row):
    return {key: row.get(key) for key in ('patientId', 'doctorId', 'revision')} | {
        'clinicName': (row.get('feeQuote') or {}).get('clinicName') or row.get('clinicName')}


def change_summary(row, old=None):
    """What changed, for the notice wording: status, date and time only (no notes, amounts or names)."""
    pick = lambda item: {'status': str((item or {}).get('status') or '').strip().lower(),
                         'date': (item or {}).get('date'), 'time': (item or {}).get('time')}
    return {'now': pick(row), 'before': pick(old) if old else None}


def when(item):
    """'Dec 15, 2026 at 10:00 AM' from a booking's YYYY-MM-DD date and HH:MM time."""
    try:
        day = datetime.strptime(str(item.get('date')), '%Y-%m-%d')
        text = f"{day.strftime('%b')} {day.day}, {day.year}"
    except (TypeError, ValueError):
        return 'the booked date'
    try:
        hour, minute = (int(part) for part in str(item.get('time')).split(':')[:2])
        return f"{text} at {hour % 12 or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"
    except (TypeError, ValueError):
        return text


def notice_text(summary, event):
    """(title, message) for an appointment notice. Falls back to the general wording."""
    if not summary:
        return 'Appointment update', 'A booking status or schedule changed. Open appointments to review it.'
    now, before = summary.get('now') or {}, summary.get('before') or {}
    status, moved = now.get('status'), before and (now.get('date'), now.get('time')) != (before.get('date'), before.get('time'))
    changed_status = not before or status != before.get('status')
    if changed_status and status == 'cancelled':
        return 'Appointment cancelled', f'The visit on {when(now)} was cancelled.'
    if changed_status and status == 'declined':
        return 'Appointment request declined', f'The request for {when(now)} was declined.'
    if changed_status and status == 'expired':
        return 'Booking expired', f'The unpaid booking for {when(now)} expired.'
    if changed_status and status == 'awaiting_payment':
        return 'Payment needed', f'Pay to keep the visit on {when(now)}.'
    if moved:
        return 'Appointment rescheduled', f'Moved from {when(before)} to {when(now)}.'
    if changed_status and status in ('confirmed', 'approved'):
        return 'Appointment confirmed', f'The visit on {when(now)} is confirmed.'
    if changed_status and status == 'completed':
        return 'Visit completed', f'The visit on {when(now)} is complete.'
    if event == 'created':
        return 'New appointment request', f'A visit was requested for {when(now)}.'
    return 'Appointment update', 'A booking status or schedule changed. Open appointments to review it.'


def prepare(row, appointment_id, actor_id=None, old=None, origin=None):
    from services.workflow_notifications import DeliveryJob
    key = hashlib.sha256(f'appointment:{appointment_id}:{row.get("revision", 0)}'.encode()).hexdigest()
    value = {'appointmentId': appointment_id, 'scope': event_scope(row),
        'oldScope': event_scope(old) if old else None, 'actorId': actor_id, 'summary': change_summary(row, old),
        'event': 'updated' if old else 'created', 'state': 'pending', 'stage': 0,
        'cursor': None, 'nextAttemptAt': datetime.now(timezone.utc), 'failures': 0,
        'createdAt': firestore.SERVER_TIMESTAMP}
    if origin:
        value['origin'] = origin
    return DeliveryJob(COLLECTION, key, value)


def enqueue(db, tx, row, appointment_id, actor_id=None, old=None):
    job = prepare(row, appointment_id, actor_id, old)
    tx.create(db.collection(job.collection).document(job.key), job.data)
    # Wake the worker so the bell message appears now, not at its next idle poll.
    from services.worker_wake import notify
    notify()


def context(db, tx, job):
    from services.patient_identity import retained_patient_context, record_ids
    scope, old = job['scope'], job.get('oldScope') or {}
    pid, patient, active = retained_patient_context(db, scope.get('patientId'), tx)
    aliases = record_ids(db, pid, tx, allow_archived=True) if active else set()
    accounts = {pid} if active else set()
    if active and account_key(patient.get('uid')): accounts.add(patient['uid'])
    doctors = {value for value in (scope.get('doctorId'), old.get('doctorId'))
               if account_key(value) and value not in ('unknown', 'None')}
    clinics = {row['clinicName'] for row in (scope, old) if row.get('clinicName')}
    for row in (scope, old):
        doctor_id = row.get('doctorId')
        if not row or row.get('clinicName') or doctor_id not in doctors: continue
        profile = read(db.collection('users').document(doctor_id), tx).to_dict() or {}
        names = [item['name'] for item in profile.get('affiliations', []) if isinstance(item, dict) and item.get('name')]
        primary = profile.get('clinic') or 'General Clinic'
        clinics.add(primary if not names or primary in names else names[0])
    return aliases, accounts, doctors, clinics


def deliver_page(db, job_id, page_size=25):
    if type(page_size) is not int or not 1 <= page_size <= 100: raise ValueError('Invalid delivery page size')
    ref = db.collection(COLLECTION).document(job_id)
    def deliver(tx):
        stamp = datetime.now(timezone.utc)
        snap = read(ref, tx)
        job = snap.to_dict() if snap.exists else {}
        if job.get('state') != 'pending' or job.get('nextAttemptAt', stamp) > stamp: return False
        aliases, accounts, doctors, clinics = context(db, tx, job)
        stages = job.get('stages')
        if stages is None:
            stages = [{'kind': 'direct', 'ids': sorted(accounts | doctors)}]
            stages += [{'kind': 'patient', 'patientId': alias} for alias in sorted(aliases)]
            if clinics: stages.append({'kind': 'staff'})
        index = job.get('stage', 0)
        stage = stages[index]
        if stage['kind'] == 'direct':
            candidates = [(uid, read(db.collection('users').document(uid), tx)) for uid in stage['ids']]
            more = False
        else:
            field, value = ('patientId', stage['patientId']) if stage['kind'] == 'patient' else ('role', 'Secretary')
            query = db.collection('users').where(field, '==', value).order_by('__name__')
            if job.get('cursor'): query = query.start_after({'__name__': db.collection('users').document(job['cursor'])})
            page = list(query.limit(page_size + 1).stream(transaction=tx))
            more = len(page) > page_size
            candidates = [(item.id, item) for item in page[:page_size]]
        notices = []
        title, message = notice_text(job.get('summary'), job.get('event'))
        for uid, user in candidates:
            profile = user.to_dict() or {}
            role = profile.get('role')
            if uid == job.get('actorId') or profile.get('isActive', True) is not True: continue
            allowed = ((role == 'Patient' and bool(aliases) and
                        (profile.get('patientId') in aliases or uid in accounts and profile.get('patientId') in (None, '')))
                       or role == 'Doctor' and uid in doctors
                       or role == 'Secretary' and profile.get('clinic') in clinics)
            if not allowed: continue
            key = hashlib.sha256(f'appointment:{job["appointmentId"]}:{job["scope"].get("revision", 0)}:{uid}'.encode()).hexdigest()
            notice = db.collection('notifications').document(key)
            if read(notice, tx).exists: continue
            notices.append((notice, {'recipientId': uid, 'kind': 'appointment-update', 'category': 'appointments',
                'event': job['event'], 'appointmentId': job['appointmentId'],
                'appointmentRevision': job['scope'].get('revision', 0), 'title': title, 'message': message,
                'href': PATHS[role], 'read': False, 'timestamp': firestore.SERVER_TIMESTAMP}))
        for notice, value in notices: tx.create(notice, value)
        next_stage = index if more else index + 1
        complete = next_stage >= len(stages)
        progress = {**job, 'stages': stages, 'stage': next_stage,
            'cursor': candidates[-1][0] if more else None, 'state': 'complete' if complete else 'pending',
            'lastError': None, 'updatedAt': stamp}
        if complete:
            progress.pop('nextAttemptAt', None)
        else:
            progress['nextAttemptAt'] = stamp
        tx.set(ref, progress)
        return True
    return atomic(db, deliver)


def process_pending_notifications(db, limit=5, budget_seconds=10):
    deadline = time.monotonic() + budget_seconds
    # Completed jobs have no nextAttemptAt field, so a single-field indexed
    # due-time query skips them without requiring a new composite index.
    query = db.collection(COLLECTION).where('nextAttemptAt', '<=', datetime.now(timezone.utc)).order_by('nextAttemptAt')
    jobs = list(query.limit(limit).stream())
    for snap in jobs:
        if time.monotonic() >= deadline: break
        try:
            while time.monotonic() < deadline and deliver_page(db, snap.id):
                pass
        except Exception:
            ref = db.collection(COLLECTION).document(snap.id)
            def backoff(tx):
                job = read(ref, tx).to_dict() or {}
                if job.get('state') == 'pending':
                    tx.update(ref, {'nextAttemptAt': datetime.now(timezone.utc) + timedelta(seconds=30),
                        'failures': job.get('failures', 0) + 1, 'lastError': 'Delivery unavailable; retry scheduled'})
            atomic(db, backoff)
            import logging
            logging.getLogger('operations').warning('appointment_notice_delivery_retry')
    return len(jobs)  # due jobs found; the worker slows down when none are
