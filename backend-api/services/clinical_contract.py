"""Version 2 contracts. Unknown clinical facts are null, never synthetic defaults."""
from datetime import date, datetime, timezone, timedelta
import json
import re
from functools import wraps
from flask import jsonify
from firebase_admin import firestore

CLINIC_TZ = timezone(timedelta(hours=8), 'Asia/Manila')

class ClinicalError(ValueError):
    def __init__(self, message, status=400, *, code=None):
        super().__init__(message)
        self.status = status
        self.code = code

def clinical_errors(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ClinicalError as exc:
            from services import daily_limit
            if daily_limit.exhausted(exc):
                return daily_limit.response()
            from services.public_errors import expected_error
            return expected_error(exc)
    return wrapped

def atomic(db, operation):
    from services.audit_events import audited_operation
    operation = audited_operation(db, operation)
    # The Python SDK retries Aborted at commit, but not when a transactional
    # query/read itself loses its lock. Start a fresh transaction in that case.
    from google.api_core.exceptions import Aborted
    import random
    import time
    for attempt in range(4):
        try:
            return firestore.transactional(operation)(db.transaction())
        except Aborted:
            pass
        except ValueError as exc:
            if not isinstance(exc.__cause__, Aborted):
                raise
        if attempt < 3:
            time.sleep(random.uniform(0.03, 0.12) * (attempt + 1))
    raise ClinicalError('Concurrent changes prevented this operation. Retry the same request.', 503)

def read(ref, transaction=None):
    return ref.get(transaction=transaction) if transaction is not None else ref.get()

def object_payload(data, allowed):
    if not isinstance(data, dict):
        raise ClinicalError('Payload must be an object')
    unknown = set(data) - set(allowed)
    if unknown:
        raise ClinicalError('Request contains unsupported fields')
    return dict(data)

def text(value, field, required=False):
    if not isinstance(value, str) or len(value) > 20000:
        raise ClinicalError(f'{field} must be text')
    value = value.strip()
    if required and not re.sub(r'<[^>]*>|&nbsp;', '', value).strip():
        raise ClinicalError(f'{field} is required')
    return value


def document_id(value, field='ID'):
    if not isinstance(value, str) or not value or value != value.strip() or '/' in value or value in ('.', '..') or len(value.encode('utf-8')) > 1500 or value.startswith('__') and value.endswith('__'):
        raise ClinicalError(f'Invalid {field}')
    return value

def date_value(value, field='date'):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError()
        return parsed
    except (ValueError, TypeError):
        raise ClinicalError(f'{field} must be YYYY-MM-DD')

def age_at(dob, on_date=None):
    if not dob:
        return None
    birthday = date_value(dob, 'dob')
    day = on_date or datetime.now(CLINIC_TZ).date()
    age = day.year - birthday.year - ((day.month, day.day) < (birthday.month, birthday.day))
    if not 0 <= age <= 130:
        raise ClinicalError('dob does not give a supported age on this date')
    return age

ALIASES = {'firstName': 'f_name', 'middleName': 'm_name', 'lastName': 'l_name',
           'birthdate': 'dob', 'phone': 'contactNumber', 'mobileNumber': 'contactNumber',
           'contact': 'contactNumber', 'chronicDiseases': 'chronicConditions'}
PATIENT_FIELDS = {'f_name', 'm_name', 'l_name', 'name', 'age', 'dob', 'gender',
    'contactNumber', 'email', 'address', 'insuranceProvider', 'policyNumber',
    'allergies', 'allergyStatus', 'activeProblems', 'chronicConditions', 'vitals',
    'bloodType', 'status', 'emergencyContact', 'notes', 'medicalHistory', 'suffixName',
    'civilStatus', 'occupation', 'guardianName', 'guardianPhone', 'isPregnant', 'cardiovascularInputs', 'allergyDetails', 'sexAtBirth'}

BLOOD_TYPES = ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'unknown')
CIVIL_STATUSES = ('single', 'married', 'widowed', 'separated', 'divorced', 'unknown')


PHONE_PATTERN = re.compile(r'\+?[\d\s().-]+(?:\s*(?:ext\.?|x|#)\s*\d{1,6})?', re.I)
EMAIL_PATTERN = re.compile(r'[^\s@]+@[^\s@]+\.[^\s@]+')
FIELD_LIMITS = {'address': 400, 'insuranceProvider': 100, 'policyNumber': 100, 'guardianName': 150}


def phone_value(value, label):
    """Same rule as the registration form: 7-15 digits, optional country code and short extension."""
    number = re.sub(r'\s*(?:ext\.?|x|#)\s*\d{1,6}$', '', value, flags=re.I)
    digits = len(re.sub(r'\D', '', number))
    if len(value) > 40 or not PHONE_PATTERN.fullmatch(value) or not 7 <= digits <= 15:
        raise ClinicalError(f'{label} must have 7-15 digits. Country codes and short extensions are supported.')


def name_value(value, label, limit):
    if len(value) > limit:
        raise ClinicalError(f'{label} must be {limit} characters or fewer')
    if not any(ch.isalpha() for ch in value) or re.search(r'[<>\x00-\x1f]', value):
        raise ClinicalError(f'Enter a valid {label.lower()}')


def identity_checks(data, existing=None):
    """Server copy of the registration form's rules, so records saved by any screen or app version match.

    A value that is unchanged from the stored record is not re-checked: edit forms send every field back,
    and an older record must stay editable until someone corrects that field.
    """
    existing = existing or {}
    def unchanged(field):
        old = existing.get(field)
        if field == 'contactNumber':
            old = old or existing.get('phone') or existing.get('mobileNumber')
        return bool(existing) and data.get(field) == old
    for field, label, limit in (('f_name', 'First name', 150), ('m_name', 'Middle name', 150),
                                ('l_name', 'Last name', 150), ('suffixName', 'Suffix', 40), ('name', 'Name', 400)):
        if data.get(field) and not unchanged(field):
            name_value(data[field], label, limit)
    if data.get('email') and not unchanged('email') and (len(data['email']) > 254 or not EMAIL_PATTERN.fullmatch(data['email'])):
        raise ClinicalError('Enter a valid email address, or leave it blank')
    if data.get('contactNumber') and not unchanged('contactNumber'):
        phone_value(data['contactNumber'], 'Phone number')
    for field, limit in FIELD_LIMITS.items():
        if data.get(field) and not unchanged(field) and len(data[field]) > limit:
            raise ClinicalError(f'{field} must be {limit} characters or fewer')
    contact = None if unchanged('emergencyContact') else data.get('emergencyContact')
    if isinstance(contact, dict):
        contact = object_payload(contact, {'name', 'phone', 'relationship'})
        for key, label, limit in (('name', 'Emergency contact name', 150), ('phone', 'Emergency contact number', 40),
                                  ('relationship', 'Relationship', 60)):
            value = contact.get(key)
            if value is None:
                continue
            value = text(value, label)
            if len(value) > limit:
                raise ClinicalError(f'{label} must be {limit} characters or fewer')
            contact[key] = value
        if contact.get('phone'):
            phone_value(contact['phone'], 'Emergency contact number')
        data['emergencyContact'] = contact
    elif isinstance(contact, str) and len(contact) > 400:
        raise ClinicalError('Emergency contact must be 400 characters or fewer')
    if data.get('medicalHistory') is not None and not unchanged('medicalHistory') and len(json.dumps(data['medicalHistory'], default=str)) > 20000:
        raise ClinicalError('Medical history is too long; keep it under 20,000 characters')
    for field, limit in (('allergies', 200), ('activeProblems', 500), ('chronicConditions', 500)):
        if isinstance(data.get(field), list) and not unchanged(field) and any(isinstance(v, str) and len(v) > limit for v in data[field]):
            raise ClinicalError(f'Each item in {field} must be {limit} characters or fewer')


def patient_input(data, existing=None, create=False):
    data = object_payload(data, PATIENT_FIELDS | set(ALIASES) | {'id', 'schemaVersion', 'name_lowercase'})
    for alias, canonical in ALIASES.items():
        if alias in data:
            if canonical in data and data[canonical] != data[alias]:
                raise ClinicalError(f'Conflicting {alias} and {canonical}')
            data[canonical] = data.pop(alias)
    for ignored in ('id', 'schemaVersion', 'name_lowercase'):
        data.pop(ignored, None)
    for field in PATIENT_FIELDS - {'allergies', 'activeProblems', 'chronicConditions', 'vitals',
                                   'age', 'emergencyContact', 'medicalHistory', 'isPregnant', 'cardiovascularInputs', 'allergyDetails'}:
        if field in data and data[field] is not None:
            data[field] = text(data[field], field)
    identity_checks(data, existing)
    if 'age' in data:
        if data['age'] is not None and (type(data['age']) is not int or not 0 <= data['age'] <= 130):
            raise ClinicalError('age must be an integer between 0 and 130 or null')
        data['ageProvenance'] = 'reported' if data['age'] is not None else 'unknown'
    effective_dob = data.get('dob') if 'dob' in data else (existing or {}).get('dob', (existing or {}).get('birthdate'))
    if effective_dob:
        if date_value(effective_dob, 'dob') > datetime.now(CLINIC_TZ).date():
            raise ClinicalError('dob cannot be in the future')
        data['age'] = age_at(effective_dob)
        data['ageProvenance'] = 'derived-from-dob'
    elif 'dob' in data and 'age' not in data:
        data['age'] = None
        data['ageProvenance'] = 'unknown'
    if 'gender' in data:
        gender = (data['gender'] or 'unknown').lower()
        if gender not in ('male', 'female', 'other', 'unknown'):
            raise ClinicalError('Unsupported gender')
        data['gender'] = gender
    if 'status' in data:
        statuses = {'active': 'Active', 'inactive': 'Inactive', 'archived': 'Archived'}
        if data['status'] not in (None, '') and str(data['status']).lower() in statuses:
            data['status'] = statuses[data['status'].lower()]
        else:
            raise ClinicalError('Patient status must be Active, Inactive, or Archived')
    if 'sexAtBirth' in data and data['sexAtBirth'] not in ('male', 'female', 'other', 'unknown', None):
        raise ClinicalError('Unsupported recorded sex')
    if data.get('bloodType') not in (None, '', *BLOOD_TYPES):
        raise ClinicalError('Blood type must be A+, A-, B+, B-, AB+, AB-, O+, O- or unknown')
    if isinstance(data.get('civilStatus'), str):
        data['civilStatus'] = data['civilStatus'].strip().lower()  # older forms saved 'Single', 'Married'
    if data.get('civilStatus') not in (None, '', *CIVIL_STATUSES):
        raise ClinicalError('Civil status must be single, married, widowed, separated, divorced or not recorded')
    if data.get('guardianPhone'):
        digits = len(re.sub(r'\D', '', data['guardianPhone']))
        if len(data['guardianPhone']) > 40 or not re.fullmatch(r'\+?[\d\s().-]+(?:\s*(?:ext\.?|x|#)\s*\d{1,6})?', data['guardianPhone'], re.I) or not 7 <= digits <= 21:
            raise ClinicalError('Guardian phone must have 7-15 digits')
    if data.get('occupation') and len(data['occupation']) > 100:
        raise ClinicalError('Occupation must be 100 characters or fewer')
    if 'allergyDetails' in data:
        if not isinstance(data['allergyDetails'], list) or len(data['allergyDetails']) > 200:
            raise ClinicalError('allergyDetails must be a list')
        details = []
        for record in data['allergyDetails']:
            record = object_payload(record, {'substance', 'reaction', 'severity'})
            details.append({'substance': text(record.get('substance'), 'Allergy substance', True),
                            'reaction': text(record.get('reaction', ''), 'Reaction'),
                            'severity': text(record.get('severity', 'unknown'), 'Severity')})
        data['allergyDetails'] = details
        if details:
            data['allergyStatus'] = 'known'
    for field in ('allergies', 'activeProblems', 'chronicConditions'):
        if field in data:
            value = data[field]
            # Transitional adapter for profile text inputs.
            if isinstance(value, str):
                value = [v.strip() for v in value.split(',') if v.strip()]
            if value is not None and (not isinstance(value, list) or len(value) > 200 or
                                      any(not isinstance(v, str) for v in value)):
                raise ClinicalError(f'{field} must be a list of text or null')
            data[field] = value
    if 'allergyStatus' in data and data['allergyStatus'] not in ('unknown', 'known', 'none-known'):
        raise ClinicalError('allergyStatus must be unknown, known or none-known')
    if 'allergies' in data and 'allergyStatus' not in data:
        data['allergyStatus'] = 'known' if data['allergies'] else 'unknown'
    if data.get('allergyStatus') == 'none-known' and data.get('allergies'):
        raise ClinicalError('No-known-allergies contradicts recorded allergies')
    if 'vitals' in data:
        if not isinstance(data['vitals'], dict):
            raise ClinicalError('vitals must be an object')
        allowed_vitals = {'bp', 'blood_pressure', 'systolic', 'diastolic', 'hr', 'heart_rate', 'rr',
                          'respiration_rate', 'respiration', 'spo2', 'oxygen_saturation', 'weight', 'height',
                          'temp', 'temperature', 'temperatureUnit', 'blood_sugar', 'sugar', 'supplementalOxygen',
                          'consciousness', 'mentalStatus', 'spo2Scale', 'scale2Authorized', 'hypercapnicRespiratoryFailure'}
        if set(data['vitals']) - allowed_vitals:
            raise ClinicalError('Vitals contain unsupported fields; record clinical context at the patient-update level')
        from utils.validators import validate_vitals
        valid, message = validate_vitals(data['vitals'])
        if not valid:
            raise ClinicalError(message)
    if 'cardiovascularInputs' in data:
        factors = object_payload(data['cardiovascularInputs'], {'isSmoker', 'hasDiabetes', 'onBpMeds', 'hasASCVD', 'pceCohort', 'recordedAt', 'source'})
        for field in ('isSmoker', 'hasDiabetes', 'onBpMeds', 'hasASCVD'):
            if field in factors and factors[field] is not None and type(factors[field]) is not bool:
                raise ClinicalError(f'{field} must be boolean or null')
        if factors.get('pceCohort') not in (None, 'white', 'black', 'not-applicable'):
            raise ClinicalError('Unsupported PCE cohort')
        data['cardiovascularInputs'] = factors
    if 'isPregnant' in data and type(data['isPregnant']) is not bool and data['isPregnant'] is not None:
        raise ClinicalError('isPregnant must be boolean or null')
    for field in ('emergencyContact', 'medicalHistory'):
        if field in data and not isinstance(data[field], (dict, list, str, type(None))):
            raise ClinicalError(f'Invalid {field}')
    merged = {**(existing or {}), **data}
    if merged.get('allergyStatus') == 'none-known' and (merged.get('allergies') or merged.get('allergyDetails')):
        raise ClinicalError('Clear recorded allergies explicitly before recording no-known-allergies')
    if create and not (merged.get('f_name') and merged.get('l_name')):
        # Version 1 full-name clients remain accepted without guessing name parts.
        if not merged.get('name'):
            raise ClinicalError('First and last name, or a full name, are required')
    if any(k in data for k in ('f_name', 'm_name', 'l_name')) or ('suffixName' in data and merged.get('f_name') and merged.get('l_name')):
        data['name'] = ' '.join(filter(None, (merged.get(k) for k in ('f_name', 'm_name', 'l_name', 'suffixName')))).strip()
    if 'name' in data:
        data['name_lowercase'] = data['name'].lower()
    data['schemaVersion'] = 2
    if create:
        data = {'age': None, 'ageProvenance': 'unknown', 'dob': None, 'gender': 'unknown',
                'allergies': None, 'allergyStatus': 'unknown', 'status': 'Active', **data}
    from services.operations import directory_fields
    data.update(directory_fields({**(existing or {}), **data}))
    return data

def patient_version(row):
    import hashlib, json
    keys = PATIENT_FIELDS | set(ALIASES) | {'uid', 'mergedInto', 'isDeleted'}
    return hashlib.sha256(json.dumps({k: row.get(k) for k in sorted(keys)}, sort_keys=True, default=str).encode()).hexdigest()


def patient_view(data, patient_id, on_date=None):
    result = dict(data)
    result['version'] = patient_version(data)
    # Legacy visibility/directory filters already interpret an absent status as
    # Active. Declare that read projection rather than making clients invent it.
    result.setdefault('status', 'Active')
    for alias, canonical in ALIASES.items():
        if canonical not in result and alias in result:
            result[canonical] = result[alias]
    result['id'] = patient_id
    if result.get('dob'):
        try:
            result['age'] = age_at(result['dob'], on_date)
            result['ageProvenance'] = 'derived-from-dob'
        except ClinicalError:
            result['age'] = None
            result['ageProvenance'] = 'invalid-dob'
    else:
        result.setdefault('age', None)
        result.setdefault('ageProvenance', 'legacy-unverified' if result['age'] is not None else 'unknown')
    result.setdefault('allergyStatus', 'known' if result.get('allergies') else 'unknown')
    result.setdefault('allergies', None)
    for field in ('allergies', 'chronicConditions', 'activeProblems'):
        if isinstance(result.get(field), str):
            result[field] = [part.strip() for part in result[field].split(',') if part.strip()]
    if result.get('allergies') in (['None Known'], ['None'], ['NKA']) and result.get('allergyStatus') != 'none-known':
        result['allergies'] = None
        result['allergyStatus'] = 'unknown'
    return result

def canonical_patient_id(db, patient_id, transaction=None, allow_archived=False, check_record=None):
    document_id(patient_id, 'patientId')
    seen = set()
    for _ in range(10):
        if patient_id in seen:
            raise ClinicalError('Patient merge mapping is invalid', 409)
        seen.add(patient_id)
        snap = read(db.collection('patients').document(patient_id), transaction)
        if not snap.exists:
            raise ClinicalError('Patient not found', 404)
        row = snap.to_dict()
        if check_record is not None:
            check_record(row)
        if not row.get('mergedInto'):
            if row.get('isDeleted') and not allow_archived:
                raise ClinicalError('Patient is archived', 409)
            return patient_id, row
        patient_id = row['mergedInto']
        document_id(patient_id, 'patient merge mapping')
    raise ClinicalError('Patient merge history exceeds the supported depth; review its identity links', 409)

def soap_input(soap, complete=False):
    soap = object_payload(soap, {'subjective', 'objective', 'assessment', 'plan'})
    return {key: text(soap.get(key, ''), key, complete)
            for key in ('subjective', 'objective', 'assessment', 'plan')}
