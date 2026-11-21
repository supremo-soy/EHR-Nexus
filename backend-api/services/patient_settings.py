"""Patient-owned settings: a small editable surface and read-only health summary."""
import hashlib
import json
from services.clinical_contract import ClinicalError, object_payload, patient_input
from services.account_settings import bounded_text

EDITABLE = {'dob', 'sexAtBirth', 'address', 'emergencyContact', 'civilStatus', 'occupation'}

def settings_version(row):
    # Only these fields can be overwritten by this form. Account phone changes
    # share the same patient row but must not invalidate an unrelated DOB draft.
    fields = {key: row.get(key) for key in (*sorted(EDITABLE), 'birthdate')}
    return hashlib.sha256(json.dumps(fields, sort_keys=True, default=str).encode()).hexdigest()

def settings_view(row):
    return {
        'registeredName': row.get('name') or ' '.join(row.get(key) or '' for key in ('f_name', 'm_name', 'l_name')).strip(),
        'dob': row.get('dob', row.get('birthdate')),
        'sexAtBirth': row.get('sexAtBirth') or 'unknown',
        'address': row.get('address') or '',
        'civilStatus': row.get('civilStatus') or 'unknown',
        'occupation': row.get('occupation') or '',
        'emergencyContact': row.get('emergencyContact'),
        'guardianName': row.get('guardianName') or '',
        'health': {key: row.get(key) for key in ('allergies', 'allergyStatus', 'allergyDetails', 'chronicConditions', 'chronicDiseases', 'bloodType', 'isPregnant')},
        'version': settings_version(row),
    }

def settings_changes(data, row):
    data = object_payload(data, EDITABLE | {'expectedVersion'})
    if not isinstance(data.get('expectedVersion'), str) or data['expectedVersion'] != settings_version(row):
        raise ClinicalError('Patient details changed. Reload before saving.', 409)
    changes = {key: value for key, value in data.items() if key in EDITABLE}
    if 'address' in changes:
        changes['address'] = bounded_text(changes['address'], 'Address', 500)
    if 'occupation' in changes:
        changes['occupation'] = bounded_text(changes['occupation'], 'Occupation', 100)
    if 'emergencyContact' in changes:
        contact = object_payload(changes['emergencyContact'], {'name', 'phone', 'relationship'})
        contact = {key: bounded_text(contact.get(key, ''), label, maximum) for key, label, maximum in (
            ('name', 'Emergency contact name', 150), ('phone', 'Emergency contact number', 40), ('relationship', 'Relationship', 60))}
        if any(contact.values()) and not (contact['name'] and contact['phone']):
            raise ClinicalError('Add both a name and phone number for the emergency contact')
        changes['emergencyContact'] = contact
    return patient_input(changes, row)
