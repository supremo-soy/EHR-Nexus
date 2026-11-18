"""Assemble authorized server facts once, before remote/local AI execution."""
from services.clinical_contract import canonical_patient_id, patient_view
from services.patient_identity import record_ids
from services.lab_results import lab_view
import json
from services.operations import bounded_rows

def signed_addenda(db, note_id, limit=100):
    rows = [dict(doc.to_dict(), id=doc.id) for doc in bounded_rows(
        db.collection("consultations").document(note_id).collection("addenda"), min(100, max(1, limit)))]
    rows.sort(key=lambda row: (str(row.get("signedAt") or row.get("created_at") or row.get("date") or ""), row["id"]))
    return rows


def assemble_context(db, patient_id, current):
    from services.clinical_contract import ClinicalError
    if not isinstance(current, dict):
        raise ClinicalError('Current clinical inputs must be an object')
    from services.clinical_contract import patient_input
    from utils.validators import validate_vitals
    if current.get('vitals') is not None and not isinstance(current['vitals'], dict):
        raise ClinicalError('Current vitals must be an object')
    valid, message = validate_vitals({**(current.get('vitals') or {}), **current})
    if not valid:
        raise ClinicalError(message)
    patient_input({key: current[key] for key in ('cardiovascularInputs', 'sexAtBirth', 'isPregnant') if key in current})
    pid, patient = canonical_patient_id(db, patient_id)
    from services.finding_reviews import resolve_reviews
    finding_reviews = resolve_reviews(db, pid, current)
    ids = record_ids(db, pid)
    history, labs = [], []
    reads = 0
    for alias in ids:
        for snap in bounded_rows(db.collection('consultations').where('patientId', '==', alias)):
            reads += 1
            if reads > 1000:
                raise ClinicalError("Clinical context exceeds the combined read budget", 503)
            row = snap.to_dict()
            if row.get('status') == 'Finalized':
                if reads >= 1000:
                    raise ClinicalError("Clinical context exceeds the combined read budget", 503)
                addenda = signed_addenda(db, snap.id, 1000 - reads)
                reads += len(addenda)
                history.append({**row, 'id': snap.id, 'addenda': addenda})
        for snap in bounded_rows(db.collection('laboratory').where('patientId', '==', alias)):
            reads += 1
            if reads > 1000:
                raise ClinicalError("Clinical context exceeds the combined read budget", 503)
            row = lab_view(snap.to_dict(), snap.id)
            if row.get('state') == 'verified':
                labs.append(row)
        if reads > 1000:
            raise ClinicalError('Clinical context exceeds the combined read budget; narrow the reviewed history before analysis.', 503)
    # Active medicines let guideline treatment references be screened for this patient.
    medications = []
    for alias in ids:
        for snap in bounded_rows(db.collection('medications').where('patientId', '==', alias)):
            reads += 1
            if reads > 1000:
                raise ClinicalError('Clinical context exceeds the combined read budget; narrow the reviewed history before analysis.', 503)
            row = snap.to_dict()
            if str(row.get('status', '')).lower() == 'active':
                medications.append({key: row.get(key) for key in ('name', 'genericName', 'ingredients', 'dosage', 'frequency')})
    medications.sort(key=lambda row: str(row.get('name')))
    # A failed database read fails the request; it is not silently replaced by no labs.
    history.sort(key=lambda row: str(row.get('finalizedAt') or row.get('date') or row['id']))
    labs.sort(key=lambda row: str(row.get('collectedAt') or row.get('reportedAt') or row.get('date') or row['id']))
    current = {key: value for key, value in current.items() if key in {'subjective', 'objective', 'assessment', 'plan', 'bp', 'systolic', 'hr', 'temp', 'temperatureUnit', 'rr', 'spo2', 'supplementalOxygen', 'consciousness', 'mentalStatus', 'spo2Scale', 'scale2Authorized', 'hypercapnicRespiratoryFailure', 'cardiovascularInputs', 'sexAtBirth', 'isPregnant', 'vitals'}}
    values = patient_view(patient, pid), history, {**current, 'clinicalContext': {
        'status': 'assembled', 'patientIds': sorted(ids), 'laboratories': labs, 'activeMedications': medications, 'schemaVersion': 4,
        'source': 'authorized-gateway', 'historyCount': len(history), 'findingReviews': finding_reviews}}
    return tuple(json.loads(json.dumps(values, default=lambda value: value.isoformat(), allow_nan=False)))
