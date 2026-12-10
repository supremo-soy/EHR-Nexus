"""Read-only appointment and private draft summaries for the consultation worklist."""
import os
from datetime import datetime, timezone
from services.clinical_contract import CLINIC_TZ
from services.consultation_history import history_date, visible_to
from services.dashboard_metrics import visible_patient
from services.operations import record_reads


def queue_date(value):
    parsed = history_date(value)
    if parsed:
        return parsed.date().isoformat()
    if isinstance(value, str):
        for pattern in ('%B %d, %Y', '%b %d, %Y'):
            try:
                return datetime.strptime(value, pattern).date().isoformat()
            except ValueError:
                pass
    return None


def consultation_queue(db, actor, now=None, params=None):
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(CLINIC_TZ).date().isoformat()
    uid = actor['uid']
    # Canonical day/assignment reads come first. Legacy formats have their own
    # bounded continuation; they never force an unbounded whole-history read.
    from services.worklist_pages import page
    params = params or {}
    bookings = db.collection('appointments')
    own = (uid, '', 'unknown', 'None', None)
    sources = []
    # Older bookings may carry other date formats ("October 15, 2026", timestamps). Finding one dated
    # today means scanning other days' bookings: up to 300 reads per load. Every booking saved now
    # passes scheduling.normalize (YYYY-MM-DD only), so a site whose older bookings are all in the
    # past can set QUEUE_LEGACY_DATES=false to skip that scan (Firestore read quota).
    legacy = os.getenv('QUEUE_LEGACY_DATES', 'true').strip().lower() != 'false'
    if actor['role'] == 'Doctor':
        sources.append(('appointments', bookings.where('date', '==', today).where('doctorId', 'in', list(own)), lambda row: 'doctorId' in row))
        sources.append(('appointments', bookings.where('date', '==', today), lambda row: 'doctorId' not in row))
        sources.append(('clinical_drafts', db.collection('clinical_drafts').where('ownerId', '==', uid), lambda row: True))
        if legacy:
            sources.append(('appointments', bookings.where('doctorId', 'in', list(own)), lambda row: 'doctorId' in row and row.get('date') != today))
            sources.append(('appointments', bookings, lambda row: 'doctorId' not in row and row.get('date') != today))
    else:
        sources.append(('appointments', bookings.where('date', '==', today), lambda row: True))
        if legacy:
            sources.append(('appointments', bookings, lambda row: row.get('date') != today))
    from services.clinic_registration import scoped_patient_rows
    clinics, visible = scoped_patient_rows(db, actor)
    def accept(row):
        if not visible(row):
            return False
        if row.get('ownerId') == uid and 'formData' in row:
            return actor['role'] == 'Doctor'
        return (queue_date(row.get('date')) == today
                and (actor['role'] != 'Doctor' or visible_to(row, uid))
                and str(row.get('status', '')).strip().lower() in ('pending', 'confirmed', 'approved', 'pending approval', 'completed'))
    selected = page(db, sources, params, ['consultation-queue-v2', uid, actor['role'], today, clinics],
                    lambda row, key, collection: {'id': key, 'row': row, 'collection': collection}, accept)
    appointments = {item['id']: item['row'] for item in selected['items'] if item['collection'] == 'appointments'}
    page_booking_ids = set(appointments)
    draft_rows = [item for item in selected['items'] if item['collection'] == 'clinical_drafts']
    saved = []
    retained_draft_patients = []
    for item in draft_rows:
        row = item['row']
        if isinstance(row.get('patientId'), str) and '/' not in row['patientId']:
            retained_draft_patients.append(row['patientId'])
        expires = history_date(row.get('expiresAt'))
        if not row.get('formData') or not expires or expires <= now:
            continue
        form = row['formData']
        if not isinstance(form, dict) or not row.get('patientId'):
            continue
        appointment_id = form.get('appointmentId')
        if isinstance(appointment_id, str) and appointment_id and '/' not in appointment_id and appointment_id not in appointments:
            linked = db.collection('appointments').document(appointment_id).get()
            record_reads(1)
            if linked.exists:
                appointments[appointment_id] = linked.to_dict()
        saved.append({'id': item['id'], 'patientId': row['patientId'], 'savedAt': row.get('savedAt'),
                      'appointmentId': appointment_id if isinstance(appointment_id, str) and appointment_id else None,
                      '_invalidLink': bool(appointment_id) and not isinstance(appointment_id, str)})
    todays = {key: row for key, row in appointments.items() if key in page_booking_ids and queue_date(row.get('date')) == today}
    patient_ids = sorted({row.get('patientId') for row in list(todays.values()) + saved
                          if isinstance(row.get('patientId'), str) and '/' not in row['patientId']} | set(retained_draft_patients))
    raw_patients = {}
    pending = patient_ids
    for _ in range(10):
        if not pending:
            break
        snapshots = list(db.get_all([db.collection('patients').document(pid) for pid in pending]))
        record_reads(len(snapshots))
        raw_patients.update({snap.id: snap.to_dict() for snap in snapshots if snap.exists})
        pending = sorted({row.get('mergedInto') for row in raw_patients.values() if isinstance(row.get('mergedInto'), str)
                          and '/' not in row['mergedInto']} - set(raw_patients))
        if len(raw_patients) + len(pending) > 1000:
            from services.clinical_contract import ClinicalError
            raise ClinicalError('Queue identity scope requires administrative review', 503)
    def canonical(pid):
        seen = set()
        for _ in range(10):
            if pid not in raw_patients or pid in seen:
                return None
            seen.add(pid)
            row = raw_patients[pid]
            if not row.get('mergedInto'):
                return pid if visible_patient(row) else None
            pid = row['mergedInto']
        return None
    patients = {pid: row for pid, row in raw_patients.items() if visible_patient(row)}
    appointments = {key: {**row, 'patientId': canonical(row.get('patientId'))} for key, row in appointments.items()}
    todays = {key: appointments[key] for key in todays}
    saved = [{**row, 'patientId': canonical(row['patientId'])} for row in saved]
    from collections import Counter
    draft_counts = Counter(canonical(pid) for pid in retained_draft_patients)
    def patient_name(pid):
        patient = patients[pid]
        return patient.get('name') or ' '.join(patient.get(part) or '' for part in ('f_name', 'm_name', 'l_name')).strip()
    drafts = []
    for row in saved:
        pid, appointment_id = row['patientId'], row['appointmentId']
        if pid not in patients:
            continue
        appointment = appointments.get(appointment_id) if isinstance(appointment_id, str) else None
        # Check retained aliases by their real owner-scoped document IDs even
        # when another draft lies on a different page. Never combine note text.
        from services.patient_identity import record_ids
        from services.draft_identity import draft_key
        aliases = record_ids(db, pid, allow_archived=True)
        if len(aliases) > 100:
            from services.clinical_contract import ClinicalError
            raise ClinicalError('Draft identity scope requires review', 503)
        retained = list(db.get_all([db.collection('clinical_drafts').document(draft_key(uid, alias)) for alias in aliases]))
        record_reads(len(retained))
        if sum(snap.exists for snap in retained) > 1:
            draft_counts[pid] = 2
        resumable = draft_counts[pid] <= 1 and not row['_invalidLink'] and (not appointment_id or bool(appointment and appointment.get('patientId') == pid
            and appointment.get('doctorId') == uid
            and str(appointment.get('status', '')).strip().lower() in ('pending', 'confirmed', 'approved')))
        drafts.append({'id': row['id'], 'patientId': pid, 'appointmentId': appointment_id, 'savedAt': row['savedAt'],
                       'patientName': patient_name(pid), 'canResume': resumable,
                       'blockedReason': '' if resumable else 'Multiple retained drafts need doctor review.' if draft_counts[pid] > 1 else 'The linked booking is closed, unavailable, or assigned to another doctor.'})
    drafts.sort(key=lambda row: str(row.get('savedAt') or ''), reverse=True)
    result, completed = [], 0
    for key, row in todays.items():
        pid = row.get('patientId')
        if pid not in patients:
            continue
        status = str(row.get('status', '')).strip().lower()
        if status == 'completed':
            completed += 1
        if status not in ('pending', 'confirmed', 'approved', 'pending approval'):
            continue
        result.append({'id': key, 'patientId': pid, 'patientName': patient_name(pid), 'date': today,
                       'time': row.get('time'), 'type': row.get('type'), 'reason': row.get('reason'),
                       'status': 'confirmed' if status == 'approved' else 'pending' if status == 'pending approval' else status,
                       'canStart': actor['role'] == 'Doctor' and row.get('doctorId') == uid and status in ('confirmed', 'approved'),
                       'needsAssignment': row.get('doctorId') in (None, '', 'unknown', 'None'),
                       'otherDoctor': row.get('doctorId') not in (uid, None, '', 'unknown', 'None')})
    return {'clinicDate': today, 'appointments': result, 'drafts': drafts, 'completedToday': completed,
            'hasMore': selected['hasMore'], 'nextCursor': selected['nextCursor'],
            'pageSize': selected['pageSize'], 'scanned': selected['scanned'], 'countScope': 'current-page',
            'ordering': 'current-day-bookings-then-private-drafts-then-legacy'}
