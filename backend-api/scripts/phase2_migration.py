"""Offline export -> reviewable migration proposal. Never connects to Firebase.

Input: {"patients": {"id": record}, "laboratories": {"id": record}, "users": {"uid": profile}}
Original records are retained. Review proposals on a staging export before rollout.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.clinical_contract import ALIASES, patient_view
from services.lab_results import lab_view

def json_default(value):
    return value.isoformat() if isinstance(value, datetime) else str(value)

def fingerprint(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False, default=json_default).encode()).hexdigest()

def propose(export):
    changes, duplicates, warnings = [], [], []
    groups = {}
    patients = export.get('patients', {})
    for pid, row in patients.items():
        normalized = patient_view(row, pid)
        patch = {field: normalized[field] for field in set(ALIASES.values()) if field in normalized and field not in row}
        if normalized.get('allergies') != row.get('allergies'):
            patch['allergies'] = normalized.get('allergies')
        patch.update(schemaVersion=2, ageProvenance=normalized.get('ageProvenance'), allergyStatus=normalized['allergyStatus'])
        if normalized.get('ageProvenance') == 'invalid-dob':
            warnings.append({'patientId': pid, 'issue': 'Invalid DOB requires manual review'})
        changes.append({'collection': 'patients', 'id': pid, 'beforeHash': fingerprint(row), 'patch': patch})
        if normalized.get('name') and normalized.get('dob') and not row.get('mergedInto'):
            key = (normalized['name'].strip().casefold(), normalized['dob'])
            groups.setdefault(key, []).append(pid)
    duplicates = [{'patientIds': ids, 'action': 'Human identity review required; do not merge based on name/DOB alone'} for ids in groups.values() if len(ids) > 1]
    for old_id, row in export.get('laboratories', {}).items():
        normalized = lab_view(row, old_id, 'laboratories')
        normalized.pop('id', None)
        normalized.pop('sourceCollection', None)
        normalized.update(schemaVersion=2, state='unreviewed-legacy', legacySource={'collection': 'laboratories', 'id': old_id})
        if not normalized.get('patientId'):
            warnings.append({'labId': old_id, 'issue': 'Missing patient mapping; quarantined from patient access/calculations'})
        changes.append({'collection': 'laboratory', 'id': f'legacy-{old_id}', 'sourceCollection': 'laboratories',
                        'sourceId': old_id, 'beforeHash': fingerprint(row), 'create': normalized})
    for uid, profile in export.get('users', {}).items():
        if profile.get('role') == 'Patient' and profile.get('patientId') not in patients:
            warnings.append({'accountId': uid, 'issue': 'Explicit administrative identity link required; email is not identity evidence'})
    return {'schemaVersion': 2, 'mode': 'proposal-only', 'changes': changes, 'duplicateCandidates': duplicates,
            'warnings': warnings, 'counts': {key: len(export.get(key, {})) for key in ('patients', 'laboratories', 'users')}}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = propose(json.loads(args.export.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=json_default), encoding='utf-8')
    print(f"Wrote proposal: {len(result['changes'])} changes, {len(result['duplicateCandidates'])} duplicate groups, {len(result['warnings'])} review items")
