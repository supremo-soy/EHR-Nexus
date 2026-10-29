"""Operational counts from persisted records, with explicit clinic day and scope."""
from datetime import datetime, timedelta, timezone
from services.clinical_contract import CLINIC_TZ, patient_view, ClinicalError
from services.scheduling import minutes


def clinic_day(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=value.tzinfo or timezone.utc).astimezone(CLINIC_TZ).date().isoformat()
    if isinstance(value, str):
        try:
            if len(value) == 10:
                return datetime.strptime(value, '%Y-%m-%d').date().isoformat()
            return clinic_day(datetime.fromisoformat(value.replace('Z', '+00:00')))
        except ValueError:
            return None
    return None


def visible_patient(row):
    return not row.get('isDeleted') and not row.get('mergedInto') and str(row.get('status', 'active')).lower() not in ('archived', 'inactive', 'deleted', 'merged')


def metrics(patients, appointments, consultations, labs, orders, actor, clinic_id=None, now=None):
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(CLINIC_TZ).date()
    belongs = lambda row: not clinic_id or row.get('clinicId') == clinic_id
    all_patients = {row['id']: row for row in patients if belongs(row)}
    def canonical(pid):
        seen = set()
        while pid in all_patients and pid not in seen and len(seen) < 32:
            seen.add(pid)
            target = all_patients[pid].get('mergedInto')
            if not target:
                return pid if visible_patient(all_patients[pid]) else None
            pid = target
        return None
    def resolve(rows):
        return [{**row, 'patientId': canonical(row.get('patientId'))} for row in rows]
    appointments, consultations, orders, labs = map(resolve, (appointments, consultations, orders, labs))
    patients = {pid: row for pid, row in all_patients.items() if visible_patient(row)}
    own = lambda row: belongs(row) and (actor['role'] != 'Doctor' or row.get('doctorId') == actor['uid'])
    appointments = [row for row in appointments if own(row) and row.get('patientId') in patients]
    consultations = [row for row in consultations if own(row) and row.get('patientId') in patients]
    orders = [row for row in orders if own(row) and row.get('patientId') in patients]
    if actor['role'] == 'Doctor':
        cohort = {row.get('patientId') for row in appointments + consultations + orders}
        patients = {pid: row for pid, row in patients.items() if pid in cohort}
    labs = [row for row in labs if belongs(row) and row.get('patientId') in patients]
    appointment_day = lambda row: clinic_day(row.get('date'))
    signed = [row for row in consultations if str(row.get('status', '')).lower() == 'finalized']
    signed_day = lambda row: clinic_day(row.get('finalizedAt') or row.get('finalized_at') or row.get('updated_at') or row.get('date'))
    valid_appointments = [row for row in appointments if str(row.get('status', '')).lower() in ('pending', 'confirmed', 'approved', 'completed')]
    todays = [row for row in valid_appointments if appointment_day(row) == today.isoformat()]
    pending = [row for row in consultations if str(row.get('status', '')).lower() == 'draft']
    review_labs = [row for row in labs if not row.get('replacedBy')
                   and row.get('documentReviewState') not in ('reviewed', 'replacement-requested')
                   and str(row.get('state') or row.get('status', '')).lower() != 'verified'
                   and (row.get('fileUrl') or row.get('filename')
                        or str(row.get('state') or row.get('status', '')).lower() in ('submitted', 'extracted', 'ready'))]
    def stat(value):
        return {'value': str(value), 'trend': None, 'trendValue': None}
    def chart(start):
        return [{'date': (start + timedelta(days=i)).isoformat(), 'name': (start + timedelta(days=i)).strftime('%b %d'),
                 'patients': len({row['patientId'] for row in signed if signed_day(row) == (start + timedelta(days=i)).isoformat()})} for i in range(7)]
    recent = {}
    for row in signed:
        day = signed_day(row)
        if day:
            recent[row['patientId']] = max(recent.get(row['patientId'], ''), str(row.get('finalizedAt') or row.get('finalized_at') or day))
    recent_ids = sorted(recent, key=lambda pid: (recent[pid], pid), reverse=True)[:5]
    queue = []
    def queue_order(row):
        try:
            return minutes(row.get('time')), row['id']
        except ClinicalError:
            return 24 * 60, row['id']
    for row in sorted(todays, key=queue_order):
        if str(row.get('status', '')).lower() == 'completed':
            continue
        patient = patient_view(patients[row['patientId']], row['patientId'])
        queue.append({**patient, 'appointmentId': row['id'], 'reason': row.get('type') or 'Appointment', 'time': row.get('time') or 'Time not recorded'})
    alerts = [{'id': 'lab-' + row['id'], 'type': 'insight', 'title': 'Document awaiting review',
               'patient': patients[row['patientId']].get('name') or 'Name not recorded',
               'message': row.get('test') or {'imaging':'Imaging report','other':'Medical document'}.get(row.get('documentCategory'), 'Laboratory report'), 'time': clinic_day(row.get('created_at')) or 'Date not recorded',
               'href': '/dashboard/laboratories', 'patientId':row['patientId'], 'resourceId':row['id'], 'resourceKind':'document'} for row in review_labs[:5]]
    alerts += [{'id': 'order-' + row['id'], 'type': 'insight', 'title': 'Pending order',
                'patient': patients[row['patientId']].get('name') or 'Name not recorded', 'message': row.get('type') or 'Order',
                'time': clinic_day(row.get('created_at')) or 'Date not recorded', 'href': '/dashboard/orders',
                'patientId':row['patientId'], 'resourceId':row['id'], 'resourceKind':'order'}
               for row in orders if str(row.get('status', '')).lower() == 'pending'][:5]
    return {'stats': {'appointments': stat(len(todays)), 'consultations': stat(len(pending)),
                     'labResults': stat(len(review_labs)), 'activePatients': stat(len(patients))},
            'chartData': chart(today - timedelta(days=6)), 'previousChartData': chart(today - timedelta(days=13)),
            'chartMetric': 'Unique patients with signed consultations per clinic day',
            'clinicDate': today.isoformat(), 'timezone': 'Asia/Manila', 'generatedAt': now.isoformat(),
            'scope': ('Clinic ' + clinic_id if clinic_id else 'Single clinic database (clinic partition not configured)') +
                     (' / your care records' if actor['role'] == 'Doctor' else ' / staff records'),
            'upNext': queue[:5], 'alerts': alerts,
            'recentPatients': [{**patient_view(patients[pid], pid), 'initials': ''.join(word[0] for word in patients[pid].get('name', '?').split()[:2]),
                                'lastSignedAt': recent[pid]} for pid in recent_ids]}
