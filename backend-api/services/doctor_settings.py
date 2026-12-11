"""Own professional profile; account name, photo and preferences stay separate."""
import base64
import hashlib
import json
import re
from io import BytesIO
from services.clinical_contract import ClinicalError, object_payload
from services.account_settings import bounded_text

FIELDS = {'specialty', 'credentials', 'license', 'extension', 'prcNumber', 'ptrNumber', 'signatureUrl', 'affiliations'}

def version(row):
    return hashlib.sha256(json.dumps({key: row.get(key) for key in sorted(FIELDS)}, sort_keys=True, default=str).encode()).hexdigest()

def doctor_view(row):
    fields = {key: row.get(key) if isinstance(row.get(key), str) else '' for key in FIELDS - {'affiliations'}}
    fields['affiliations'] = [{key: aff.get(key, '') for key in ('id', 'name', 'type', 'startTime', 'endTime')}
                              for aff in row.get('affiliations', []) if isinstance(aff, dict)] if isinstance(row.get('affiliations'), list) else []
    return {**fields, 'clinicsManagedByAdmin': bool(row.get('managedClinicIds')),
            'prcReviewed': bool(row.get('doctorRegistrationReviewed')), 'version': version(row)}

def signature(value):
    from PIL import Image, UnidentifiedImageError
    if value == '': return ''
    if not isinstance(value, str) or len(value) > 2800000:
        raise ClinicalError('Choose a signature image of 2 MB or smaller')
    match = re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)', value)
    if not match: raise ClinicalError('Choose a PNG, JPEG or WebP signature image')
    try:
        raw = base64.b64decode(match[2], validate=True)
        if len(raw) > 2 * 1024 * 1024: raise ClinicalError('Signature image must be 2 MB or smaller')
        from services.upload_clearance import scan_inline
        scan_inline(raw)
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ('PNG', 'JPEG', 'WEBP') or image.width * image.height > 16000000:
                raise ClinicalError('Choose a smaller signature image')
            image.thumbnail((700, 240))
            image = image.convert('RGBA')
            output = BytesIO(); image.save(output, format='PNG')
            if len(output.getvalue()) > 200000: raise ClinicalError('Choose a simpler signature image')
            return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
    except ClinicalError:
        raise  # size, format and security-scan messages stay specific
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        raise ClinicalError('The signature image could not be read')

def changes(data, row):
    data = object_payload(data, FIELDS | {'expectedVersion'})
    if data.get('expectedVersion') != version(row): raise ClinicalError('Professional details changed. Reload before saving.', 409)
    result = {}
    for key in FIELDS - {'signatureUrl', 'affiliations'}:
        if key in data: result[key] = bounded_text(data[key], key, 150 if key == 'specialty' else 60)
    # Specialty and PRC number are required at activation and printed on prescriptions and certificates.
    for key, label in (('specialty', 'Specialty'), ('prcNumber', 'PRC number')):
        if key in result and not result[key]:
            raise ClinicalError(f'{label} is required. It appears on your prescriptions and certificates.')
    if result.get('credentials') and not re.fullmatch(r"[A-Za-z][A-Za-z.,()&' -]*", result['credentials']):
        raise ClinicalError('Credentials can use letters, periods, commas and spaces, for example "MD, FPCP".')
    if row.get('doctorRegistrationReviewed') and result.get('prcNumber', row.get('prcNumber')) != row.get('prcNumber'):
        raise ClinicalError('Ask the administrator to review changes to your PRC number.', 403)
    if 'signatureUrl' in data: result['signatureUrl'] = signature(data['signatureUrl'])
    if 'affiliations' in data:
        if not isinstance(data['affiliations'], list) or len(data['affiliations']) > 20: raise ClinicalError('Add no more than 20 affiliations')
        affiliations = []
        for item in data['affiliations']:
            item = object_payload(item, {'id', 'name', 'type', 'startTime', 'endTime'})
            name = bounded_text(item.get('name', ''), 'Affiliation name', 150, True)
            kind = item.get('type', 'Clinic')
            if kind not in ('Hospital', 'Clinic'): raise ClinicalError('Choose Clinic or Hospital')
            start, end = item.get('startTime', ''), item.get('endTime', '')
            if not isinstance(start, str) or not isinstance(end, str): raise ClinicalError('Affiliation hours must be text')
            if any((start, end)):
                if not all(isinstance(t, str) and re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', t) for t in (start, end)) or start >= end:
                    raise ClinicalError('Affiliation hours need a start time before the end time')
            aff = {'name': name, 'type': kind, 'startTime': start, 'endTime': end}
            if item.get('id') not in (None, ''):
                if not isinstance(item['id'], (str, int)) or isinstance(item['id'], bool) or len(str(item['id'])) > 100: raise ClinicalError('Invalid affiliation reference')
                aff['id'] = item['id']
            affiliations.append(aff)
        managed = set(row.get('managedClinicIds') or [])
        if managed:
            existing = {(aff.get('id'), aff.get('name'), aff.get('type', 'Clinic')) for aff in row.get('affiliations', [])}
            proposed = {(aff.get('id'), aff['name'], aff['type']) for aff in affiliations}
            if len(proposed) != len(affiliations) or not proposed <= existing or any(
                    aff[0] in managed and aff not in proposed for aff in existing):
                raise ClinicalError('Ask the administrator to change your registered clinic affiliations.', 403)
        result['affiliations'] = affiliations
    return result
