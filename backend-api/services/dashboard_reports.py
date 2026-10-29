"""Versioned dashboard read model. Explicit snapshot time, bounded API reads.

The separate projector scans in pages, computes reports, and publishes only if
no clinical mutation crossed its snapshot. Reads never claim a stale clinic day
or actor scope. Clinical records remain authoritative.
"""
import hashlib
import json
from datetime import datetime, timezone
from services.clinical_contract import ClinicalError, CLINIC_TZ
from services.dashboard_metrics import metrics

COLLECTIONS = ('patients', 'appointments', 'consultations', 'laboratory', 'orders')
PROJECTION_FIELDS = {
    'patients': ['name', 'f_name', 'm_name', 'l_name', 'dob', 'age', 'gender', 'status', 'isDeleted', 'mergedInto', 'clinicId'],
    'appointments': ['patientId', 'doctorId', 'clinicId', 'date', 'time', 'type', 'status'],
    'consultations': ['patientId', 'doctorId', 'clinicId', 'date', 'status', 'finalizedAt', 'finalized_at', 'updated_at'],
    'laboratory': ['patientId', 'clinicId', 'state', 'status', 'replacedBy', 'documentReviewState', 'fileUrl', 'filename', 'test', 'documentCategory', 'created_at'],
    'orders': ['patientId', 'doctorId', 'clinicId', 'type', 'status', 'created_at'],
    'users': ['role', 'isActive', 'clinicId'],
}

def report_key(actor, clinic_id):
    scope = ['doctor', actor['uid'], clinic_id] if actor['role'] == 'Doctor' else ['staff', clinic_id]
    return hashlib.sha256(json.dumps(scope, separators=(',', ':')).encode()).hexdigest()

def generation(db):
    snap = db.collection('operations').document('dashboard_generation').get()
    return (snap.to_dict() or {}).get('generation', 0) if snap.exists else 0

def read_report(db, actor, clinic_id, now=None):
    now = now or datetime.now(timezone.utc)
    ref = db.collection('dashboard_reports').document(report_key(actor, clinic_id))
    snap = ref.get()
    row = snap.to_dict() if snap.exists else {}
    if row.get('clinicDate') != now.astimezone(CLINIC_TZ).date().isoformat() or not row.get('generatedAt'):
        raise ClinicalError('The current clinic report is being prepared. Retry shortly.', 503)
    if (now - row['generatedAt']).total_seconds() > 300:
        raise ClinicalError('The clinic report has expired. Operational recovery is required.', 503)
    report = dict(row['report'])
    lagging = row['generation'] != generation(db)
    stamp = row['generatedAt'].astimezone(CLINIC_TZ).strftime('%H:%M:%S')
    report['metricLabel'] = f'Persisted records as of {stamp} Asia/Manila' + ('; refresh pending' if lagging else '')
    report['reportStatus'] = 'refresh-pending' if lagging else 'current'
    report['queueLabel'] = 'First 5 open appointments today'
    return report

def paged_rows(db, name, size=200):
    import os
    try: cap = int(os.getenv('REPORT_RECORD_LIMIT', '20000'))
    except ValueError: raise ClinicalError('Invalid report record budget', 503)
    if not 1 <= cap <= 100000: raise ClinicalError('Report record budget must be between 1 and 100000', 503)
    query, cursor = db.collection(name).select(PROJECTION_FIELDS[name]).order_by('__name__'), None
    rows = []
    while True:
        page = list((query.start_after(cursor) if cursor else query).limit(size).stream())
        rows.extend({**doc.to_dict(), 'id': doc.id} for doc in page)
        if len(rows) > cap: raise ClinicalError('Report capacity exceeded; partition the projection before publishing.', 503)
        if len(page) < size: return rows
        cursor = page[-1]

def refresh_reports(db, now=None):
    now = now or datetime.now(timezone.utc)
    before = generation(db)
    rows = [paged_rows(db, name) for name in COLLECTIONS]
    profiles = paged_rows(db, 'users')
    contexts = {(None, 'Administrator', 'staff')}
    for profile in profiles:
        if profile.get('isActive', True) and profile.get('role') in ('Doctor', 'Secretary', 'Administrator'):
            doctor = profile['role'] == 'Doctor'
            contexts.add((profile.get('clinicId'), 'Doctor' if doctor else 'Administrator', profile['id'] if doctor else 'staff'))
    import os
    clinic_default = os.getenv('CLINIC_ID')
    contexts = {(clinic or clinic_default, role, uid) for clinic, role, uid in contexts}
    reports = []
    for clinic_id, role, uid in contexts:
        actor = {'uid': uid, 'role': role}
        report = metrics(*rows, actor, clinic_id, now)
        # Avoid duplicating complete clinical patient records in the read model.
        fields = ('id', 'name', 'initials', 'dob', 'age', 'gender', 'appointmentId', 'reason', 'time', 'lastSignedAt')
        for section in ('upNext', 'recentPatients'):
            report[section] = [{key: row[key] for key in fields if key in row} for row in report[section]]
        if len(json.dumps(report, default=str).encode()) > 750_000:
            raise ClinicalError('Report exceeds the bounded document size', 503)
        reports.append((report_key(actor, clinic_id), {'generation': before, 'generatedAt': now,
            'clinicDate': report['clinicDate'], 'report': report}))
    # Recheck inside the publishing transaction to close the final race.
    from services.clinical_contract import atomic, read
    def publish(tx):
        snap = read(db.collection('operations').document('dashboard_generation'), tx)
        current = (snap.to_dict() or {}).get('generation', 0) if snap.exists else 0
        if current != before: return False
        if len(reports) > 450: raise ClinicalError('Report publication needs partitioned deployment for this staff count', 503)
        for key, row in reports: tx.set(db.collection('dashboard_reports').document(key), row)
        tx.set(db.collection('operations').document('dashboard_projection'), {'publishedAt': now, 'generation': before})
        return True
    return atomic(db, publish)
