"""Doctor mutations and read-only oversight are separate permissions."""
from services.clinical_contract import ClinicalError, read

CLINICAL_PATIENT_FIELDS = {'allergies', 'allergyStatus', 'allergyDetails', 'activeProblems',
    'chronicConditions', 'vitals', 'medicalHistory', 'isPregnant', 'sexAtBirth', 'cardiovascularInputs', 'bloodType'}


def enforce_patient_changes(role, old, changes):
    """Use the same clinical-write boundary for edits and identity reconciliation."""
    if role != 'Doctor' and any(changes[key] != old.get(key) for key in CLINICAL_PATIENT_FIELDS if key in changes):
        raise ClinicalError('Only a doctor can change existing clinical information. Administrative contact details remain editable.', 403)


def assert_merge_clinical_compatibility(source, target):
    """Do not hide clinical facts when identity resolution starts using the target."""
    import json
    from services.clinical_contract import patient_input, ALIASES
    fields = CLINICAL_PATIENT_FIELDS | {'sexAtBirth'}
    def projection(row):
        values = {key: value for key, value in row.items()
                  if key in fields or ALIASES.get(key) in fields}
        try:
            # Stored values are compared, not re-validated against rules newer than the record.
            normalized = patient_input(values, values)
        except ClinicalError as error:
            raise ClinicalError('Clinical information needs doctor review before these records can be merged.', 409) from error
        return {key: value for key, value in normalized.items() if key in fields}
    def comparable(value):
        if isinstance(value, list):
            return sorted(json.dumps(item, sort_keys=True, default=str) for item in value)
        return value
    source_values, target_values = projection(source), projection(target)
    for field, value in source_values.items():
        if value is None or value == '' or value == [] or value == {} or value == 'unknown':
            continue
        if comparable(value) != comparable(target_values.get(field)):
            raise ClinicalError('Clinical information differs between these records. A doctor must reconcile it before merging; no patient links were changed.', 409)


def require_doctor(user):
    if user.get('role') != 'Doctor':
        raise ClinicalError('Only a doctor can change clinical information', 403)

def assert_current_doctor(db, user, tx):
    require_doctor(user)
    profile = read(db.collection('users').document(user['uid']), tx).to_dict() or {}
    if profile.get('role') != 'Doctor' or profile.get('isActive', True) is not True:
        raise ClinicalError('Doctor access changed. Sign in again.', 403)

MUTATIONS = {
    'drafts.clinical_draft', 'orders.create_order', 'orders.update_order',
    'medications.update_medication', 'laboratory.upload_laboratory_result',
    'laboratory.review', 'finding_reviews.create_finding_review',
    'submit_ai_feedback', 'review_ai_feedback',
    'ai_correlate', 'generate_suggestion',
    'consultations.create_consultation', 'consultations.update_consultation',
    'consultations.complete', 'consultations.finalize_consultation', 'consultations.append_addendum',
}

OVERSIGHT_READS = {
    'upload.get_file','upload.scan_status','upload.security_queue',
    'consultations.get_consultation_record', 'consultations.get_doctor_consultations',
    'consultations.get_consultations', 'laboratory.get_laboratory_results',
    'laboratory.get_laboratory_result', 'get_ai_feedback', 'get_task_status',
}
