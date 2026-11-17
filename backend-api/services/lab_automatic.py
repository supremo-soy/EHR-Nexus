"""Doctor actions on automatically verified lab reports.

Automatic verification puts agreed values in the chart without approval. These
actions keep a doctor in control of what patients see and of fixing mistakes:

* release_to_patient: a doctor marks the results seen; only then do patients
  see the values and receive the result notification.
* correct_result: a doctor corrects a value, or adds a row the reader held
  back. The previous value and the reason are kept in an append-only history.
"""
from datetime import datetime, timezone
from firebase_admin import firestore
from services.clinical_contract import ClinicalError, atomic, read, object_payload, text, canonical_patient_id

MAX_CORRECTIONS = 200


def _load(db, user, result_id, expected, tx):
    from services.clinical_permissions import require_doctor
    from services.clinic_registration import require_patient_clinic
    require_doctor(user)
    if type(expected) is not int or expected < 0:
        raise ClinicalError('expectedRevision must be a non-negative integer')
    ref = db.collection('laboratory').document(result_id)
    snap = read(ref, tx)
    if not snap.exists:
        raise ClinicalError('Result not found', 404)
    row = snap.to_dict()
    if row.get('state') != 'verified' or row.get('verificationMethod') != 'automatic':
        raise ClinicalError('This action applies to automatically verified reports only', 409)
    if row.get('replacedBy'):
        raise ClinicalError('This report was replaced; open the newer report', 409)
    if (row.get('revision') or 0) != expected:
        raise ClinicalError('Result changed; reload before continuing', 409)
    _, patient = canonical_patient_id(db, row.get('patientId'), tx)
    require_patient_clinic(db, user, patient, tx)
    return ref, row


def release_to_patient(db, user, result_id, payload):
    payload = object_payload(payload, {'expectedRevision'})
    def release(tx):
        ref, row = _load(db, user, result_id, payload.get('expectedRevision'), tx)
        if row.get('doctorSeenAt'):
            raise ClinicalError('These results were already shared with the patient', 409)
        changes = {'doctorSeenBy': user['uid'], 'doctorSeenAt': firestore.SERVER_TIMESTAMP,
                   'revision': row.get('revision', 0) + 1}
        from services.document_notifications import notification_plan, write_notifications
        notifications = notification_plan(db, tx, {**row, **changes}, result_id, 'verified', user['uid']) if row.get('fileUrl') else []
        tx.update(ref, changes)
        write_notifications(db, tx, notifications)
    atomic(db, release)
    return result_id


def correct_result(db, user, result_id, payload):
    """Correct one value (by index) or add a held-back row (index omitted)."""
    from services.lab_results import observations
    payload = object_payload(payload, {'expectedRevision', 'index', 'name', 'value', 'unit', 'referenceRange', 'reason'})
    reason = text(payload.get('reason'), 'Correction reason', True)
    index = payload.get('index')
    def correct(tx):
        ref, row = _load(db, user, result_id, payload.get('expectedRevision'), tx)
        rows = [dict(item) for item in row.get('biomarkers') or []]
        history = list(row.get('corrections') or [])
        if len(history) >= MAX_CORRECTIONS:
            raise ClinicalError('This report has too many corrections; submit a corrected report instead', 409)
        if index is None:
            if 'name' not in payload or 'value' not in payload:
                raise ClinicalError('A test name and value are required to add a row')
            previous = None
            updated = {'name': payload['name'], 'value': payload['value'], 'unit': payload.get('unit'),
                       'referenceRange': payload.get('referenceRange'), 'status': 'uninterpreted',
                       'source': 'Entered by doctor from the original report'}
            position = len(rows)
            rows.append(updated)
        else:
            if type(index) is not int or not 0 <= index < len(rows):
                raise ClinicalError('Choose an existing result to correct')
            previous = {key: rows[index].get(key) for key in ('name', 'value', 'unit', 'referenceRange')}
            updated = dict(rows[index])
            for key in ('value', 'unit', 'referenceRange'):
                if key in payload:
                    updated[key] = payload[key]
            if {key: updated.get(key) for key in previous} == previous:
                raise ClinicalError('The correction does not change the result')
            position = index
            rows[index] = updated
        rows = observations(rows)
        history.append({'index': position, 'action': 'add' if previous is None else 'correct',
                        'previous': previous,
                        'corrected': {key: rows[position].get(key) for key in ('name', 'value', 'unit', 'referenceRange')},
                        'reason': reason, 'correctedBy': user['uid'],
                        'correctedAt': datetime.now(timezone.utc).isoformat()})
        tx.update(ref, {'biomarkers': rows, 'corrections': history,
                        'observationRevision': row.get('observationRevision', 0) + 1,
                        'revision': row.get('revision', 0) + 1})
    atomic(db, correct)
    return result_id
