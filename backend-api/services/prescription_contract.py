"""Shared metadata validation; quantities are amounts, not inferred dose advice."""
import math
from services.clinical_contract import ClinicalError, object_payload, text

FIELDS = {'id', 'name', 'genericName', 'ingredients', 'dosage', 'frequency', 'duration', 'sig', 'quantity'}


def medication(value, complete=False):
    if isinstance(value, str) and not complete:
        return text(value, 'Medication name', True)
    row = object_payload(value, FIELDS)
    row.pop('id', None)
    row['name'] = text(row.get('name'), 'Medication name', True)
    for field in ('genericName', 'dosage', 'frequency', 'duration', 'sig'):
        if row.get(field) is None and field in ('sig', 'genericName'):
            row.pop(field, None)
        elif field in row or complete and field in ('dosage', 'frequency', 'duration'):
            row[field] = text(row.get(field, ''), field, field != 'sig')
    if 'ingredients' in row:
        if (not isinstance(row['ingredients'], list) or not row['ingredients'] or len(row['ingredients']) > 100
                or any(not isinstance(item, str) or not item.strip() or len(item) > 20000 for item in row['ingredients'])):
            raise ClinicalError('ingredients must be a bounded non-empty list of ingredient names')
        row['ingredients'] = [item.strip() for item in row['ingredients']]
    if row.get('quantity') is None:
        row.pop('quantity', None)
    elif (type(row['quantity']) not in (int, float) or not 0 < row['quantity'] <= 9007199254740991
          or not math.isfinite(row['quantity'])):
        raise ClinicalError('quantity must be a positive finite numeric amount within the supported representation range')
    return row


def proposed(values, complete=False):
    if not isinstance(values, list) or len(values) > 100:
        raise ClinicalError('Proposed medications must be a list of at most 100 entries')
    return [medication(value, complete) for value in values]


def validate_frozen(prescription):
    """Inspect legacy snapshots without changing their signed contents."""
    for item in prescription.get('medications') or []:
        if not isinstance(item, dict):
            raise ClinicalError('Stored prescription metadata requires clinician review', 409)
        medication({key: value for key, value in item.items() if key in FIELDS})
        if item.get('instructions') is not None:
            text(item['instructions'], 'Instructions')
