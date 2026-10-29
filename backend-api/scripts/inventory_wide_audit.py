"""Read-only review inventory for W02/W04/W07. Never changes clinical facts.

Only aggregate counts, record references and fixed review actions are exported.
The report is private evidence under .cache, not a clinical-data backup.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend-api'), str(ROOT)]
COLLECTIONS = {
    'patients': ['vitals', 'mergedInto', 'allergies', 'allergyStatus', 'allergyDetails',
                 'activeProblems', 'chronicConditions', 'medicalHistory', 'isPregnant',
                 'sexAtBirth', 'cardiovascularInputs', 'bloodType'],
    'consultations': ['clinicalSnapshot'],
    'document_jobs': ['prescription', 'status'],
}
MISPLACED = {'sexAtBirth', 'cardiovascularInputs', 'isPregnant', 'allergies', 'allergyStatus',
             'allergyDetails', 'activeProblems', 'chronicConditions', 'medicalHistory', 'bloodType'}


def inventory_rows(data, coverage):
    from services.clinical_contract import ClinicalError
    from services.clinical_permissions import assert_merge_clinical_compatibility
    from services.prescription_contract import validate_frozen
    reviews = []
    def add(kind, ref, action):
        reviews.append({'kind': kind, 'reference': ref, 'action': action})
    for collection in ('patients', 'consultations'):
        for key, row in data.get(collection, {}).items():
            facts = row if collection == 'patients' else row.get('clinicalSnapshot') or {}
            vitals = facts.get('vitals') if isinstance(facts, dict) else None
            if isinstance(vitals, dict) and MISPLACED.intersection(vitals):
                add('misplaced-clinical-facts', collection+'/'+key,
                    'Doctor must verify source facts and make a separate versioned correction. Never move clinical values automatically or edit a signed snapshot.')
    patients = data.get('patients', {})
    for key, row in patients.items():
        target = row.get('mergedInto')
        if target:
            if target not in patients:
                add('merge-target-not-in-inventory', 'patients/'+key,
                    'Resolve the target in a separately scoped read. A bounded inventory cannot assume the target is missing from the database.')
            else:
                try:
                    assert_merge_clinical_compatibility(row, patients[target])
                except ClinicalError:
                    add('retained-merge-facts-need-review', 'patients/'+key,
                        'Doctor must review retained source/target facts. Later clinical changes can explain differences; this is not proof of an incorrect merge.')
    for key, row in data.get('document_jobs', {}).items():
        frozen = row.get('prescription')
        if frozen is None:
            continue
        try:
            if not isinstance(frozen, dict):
                raise ValueError()
            validate_frozen(frozen)
        except (ClinicalError, TypeError, ValueError, AttributeError):
            add('malformed-frozen-prescription', 'document_jobs/'+key,
                'Doctor must review and correct/reissue through the supported workflow. Never edit issued prescription snapshots or bulk-replay signing commands.')
    counts = {kind: sum(row['kind'] == kind for row in reviews) for kind in sorted({row['kind'] for row in reviews})}
    return {'schemaVersion': 1, 'checkedAt': datetime.now(timezone.utc).isoformat(),
            'readOnly': True, 'databaseWrites': 0, 'coverage': coverage,
            'completeWithinDeclaredScope': all(coverage.get(name, {}).get('complete') is True for name in COLLECTIONS),
            'counts': counts, 'reviewReferences': reviews,
            'limitations': ['Not a database snapshot; concurrent writes can change records during inspection.',
                           'No duplicate-patient inference, clinical truth adjudication or corrections were performed.',
                           'Zero findings are meaningful only for explicitly complete collection coverage.']}


def live_rows(db, limit):
    data, coverage = {}, {}
    for name, fields in COLLECTIONS.items():
        docs = list(db.collection(name).select(fields).order_by('__name__').limit(limit+1).stream(timeout=20, retry=None))
        data[name] = {doc.id: doc.to_dict() for doc in docs[:limit]}
        coverage[name] = {'inspected': min(len(docs), limit), 'complete': len(docs) <= limit,
                          'lastInspectedId': docs[min(len(docs),limit)-1].id if docs else None}
    return data, coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--live', action='store_true', help='Read the configured Firestore using existing server credentials; no writes.')
    source.add_argument('--snapshot', type=Path, help='Private JSON mapping of the three collections, for offline review.')
    parser.add_argument('--max-records', type=int, default=5000, help='Maximum rows per collection, 1..10000.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT/'.cache').resolve()) or not 1 <= args.max_records <= 10000:
        parser.error('Output must be inside workspace .cache; max-records must be 1..10000.')
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        if args.live:
            from clinical_core.runtime_secrets import load_local_environment
            load_local_environment(ROOT/'backend-api')
            import firebase_config
            firebase_config.initialize_firebase()
            data, coverage = live_rows(firebase_config.get_db(), args.max_records)
            report = inventory_rows(data, coverage)
            report['source'] = 'configured-firestore-read-only'
        else:
            raw = json.loads(args.snapshot.read_text(encoding='utf-8'))
            data = {name: dict(list(raw.get(name, {}).items())[:args.max_records]) for name in COLLECTIONS}
            coverage = {name: {'inspected': len(data[name]), 'complete': False} for name in COLLECTIONS}
            report = inventory_rows(data, coverage)
            report['source'] = 'offline-snapshot-completeness-not-certified'
    except Exception as error:
        # Never publish exception messages/paths, credentials or clinical values.
        report = {'readOnly': True, 'databaseWrites': 0, 'status': 'unavailable',
                  'failureType': type(error).__name__, 'completeWithinDeclaredScope': False,
                  'counts': None, 'limitation': 'Inventory unavailable. No zero-findings or clinical correctness conclusion can be drawn.'}
    output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({key: report.get(key) for key in ('status', 'source', 'completeWithinDeclaredScope', 'counts', 'databaseWrites')}))
    return 1 if report.get('status') == 'unavailable' else 0


if __name__ == '__main__':
    raise SystemExit(main())
