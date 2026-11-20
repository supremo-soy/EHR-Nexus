"""Server-owned medication reconciliation and auditable clinician review."""
from firebase_admin import firestore
from services.clinical_contract import ClinicalError, canonical_patient_id, object_payload, patient_input, patient_view, read, text
from services.patient_identity import record_ids
from services.ai.safety import medication_review, RULE_VERSION
from services.encounters import digest
import re
from datetime import date, datetime, timedelta, timezone

MANILA = timezone(timedelta(hours=8))
UNIT_DAYS = {'day': 1, 'week': 7, 'month': 30}


def course_end(row):
    """Last day of a fixed-length course, or None when it cannot be read (kept as active)."""
    match = re.fullmatch(r'\s*(\d{1,3})\s*(day|week|month)s?\s*', str(row.get('duration') or '').lower())
    try:
        start = date.fromisoformat(str(row.get('startDate') or '')[:10])
    except ValueError:
        return None
    if not match or int(match.group(1)) < 1:
        return None
    return start + timedelta(days=int(match.group(1)) * UNIT_DAYS[match.group(2)] - 1)


def course_finished(row, today=None):
    end = course_end(row)
    return end is not None and end < (today or datetime.now(MANILA).date())

def build_review(db, patient_id, medications, patient_update=None, transaction=None):
    from services.prescription_contract import proposed
    medications = proposed(medications)
    pid, patient = canonical_patient_id(db, patient_id, transaction)
    patient = patient_view(patient, pid)
    changes = patient_input(patient_update or {}, patient)
    effective = {**patient, **changes}
    lock = db.collection('medication_revisions').document(pid)
    lock_snap = read(lock, transaction)
    revision = (lock_snap.to_dict() or {}).get('revision', 0)
    active, finished = [], 0
    for alias in record_ids(db, pid, transaction):
        for snap in db.collection('medications').where('patientId', '==', alias).stream(transaction=transaction):
            row = snap.to_dict()
            if str(row.get('status', '')).lower() != 'active':
                continue
            if course_finished(row):
                finished += 1
                continue
            active.append({**{key: row.get(key) for key in ('name', 'genericName', 'ingredients', 'dosage', 'frequency', 'duration', 'status')}, 'id': snap.id})
    active.sort(key=lambda m: m['id'])
    allergies = (effective.get('allergies') or []) + (effective.get('allergyDetails') or [])
    # Verified laboratory results supply kidney function and potassium for dose and safety checks.
    labs = []
    for alias in record_ids(db, pid, transaction):
        for snap in db.collection('laboratory').where('patientId', '==', alias).stream(transaction=transaction):
            row = snap.to_dict()
            if row.get('state') == 'verified':
                labs.append({'id': snap.id, 'state': 'verified', 'biomarkers': row.get('biomarkers') or [],
                             'collectedAt': str(row.get('collectedAt') or ''), 'reportedAt': str(row.get('reportedAt') or ''),
                             'date': str(row.get('date') or '')})
    context = {'age': effective.get('age'), 'sexAtBirth': effective.get('sexAtBirth'), 'isPregnant': effective.get('isPregnant')}
    report = medication_review(medications, active, allergies, context, labs)
    report['allergyHistoryProvided']=bool(allergies) or effective.get('allergyStatus')=='none-known'
    report.update(patientId=pid, activeMedications=active, finishedCourses=finished, allergyStatus=effective.get('allergyStatus', 'unknown'),
                  fingerprint=digest([RULE_VERSION, report['knowledgeHash'], pid, medications, active, allergies, effective.get('allergyStatus'),
                                      revision, report['patientContext']]))
    return report, lock, revision

def require_review(report, approval):
    approval = object_payload(approval or {}, {'fingerprint', 'coverageAcknowledged', 'unknownAllergiesAcknowledged', 'overrideConflictIds', 'reason'})
    if approval.get('fingerprint') != report['fingerprint']:
        raise ClinicalError('Medication context changed or has not been reviewed. Refresh the prescribing review.', 409)
    if approval.get('coverageAcknowledged') is not True:
        raise ClinicalError('Acknowledge the limited screening coverage before prescribing', 422)
    if report['allergyStatus'] == 'unknown' and approval.get('unknownAllergiesAcknowledged') is not True:
        raise ClinicalError('Allergy history is unknown; record it or explicitly document review of the uncertainty', 422)
    expected = {c['id'] for c in report['conflicts']}
    overrides = approval.get('overrideConflictIds') or []
    if not isinstance(overrides, list) or any(not isinstance(value, str) for value in overrides) or set(overrides) != expected:
        raise ClinicalError('Each listed conflict requires an explicit clinician override', 422)
    reason = text(approval.get('reason'), 'Clinical review rationale', True)
    if len(reason) < 10:
        raise ClinicalError('Document a specific clinical review rationale (at least 10 characters)', 422)
    return {**report, 'reason': reason, 'coverageAcknowledged': True,
            'unknownAllergiesAcknowledged': approval.get('unknownAllergiesAcknowledged') is True,
            'overrideConflictIds': sorted(expected)}
