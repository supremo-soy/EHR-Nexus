"""Apply an explicitly reviewed proposal with per-record compare-and-swap.

No work occurs without --apply-reviewed and an exact --project match. Use staging
first. Export the affected collections and retain the proposal as the review log.
"""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase2_migration import fingerprint
from services.clinical_contract import atomic, read, ClinicalError

def apply_change(db, change, review_id):
    ref = db.collection(change['collection']).document(change['id'])
    source_ref = db.collection(change.get('sourceCollection', change['collection'])).document(change.get('sourceId', change['id']))
    def apply(tx):
        old = read(source_ref, tx)
        destination = read(ref, tx) if source_ref.path != ref.path else old
        if not old.exists:
            raise ClinicalError('Source is missing; re-export before migration', 409)
        if 'create' in change and destination.exists:
            if destination.to_dict().get('migrationReviewId') == review_id:
                return 'already-applied'
            raise ClinicalError('Destination exists; manual collision review required', 409)
        if old.to_dict().get('migrationReviewId') == review_id and 'patch' in change:
            return 'already-applied'
        if fingerprint(old.to_dict()) != change['beforeHash']:
            raise ClinicalError('Source changed since export; re-review this record', 409)
        if 'create' in change:
            tx.create(ref, {**change['create'], 'migrationReviewId': review_id})
            tx.update(source_ref, {'migratedTo': ref.id})
        else:
            from datetime import datetime
            patch = {key: datetime.fromisoformat(value['$utc']) if isinstance(value, dict) and set(value) == {'$utc'} else value for key, value in change['patch'].items()}
            tx.update(ref, {**patch, 'migrationReviewId': review_id})
        from firebase_admin import firestore
        tx.create(db.collection('auditLogs').document(), {'action': 'REVIEWED_MIGRATION', 'actorId': 'reviewed-migration',
            'userId': 'reviewed-migration', 'resource': ref.path, 'reviewId': review_id, 'timestamp': firestore.SERVER_TIMESTAMP})
        return 'applied'
    return atomic(db, apply)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed_plan', type=Path)
    parser.add_argument('--project', required=True)
    parser.add_argument('--apply-reviewed', action='store_true')
    parser.add_argument('--activate-directory', action='store_true')
    parser.add_argument('--quiesced', action='store_true')
    args = parser.parse_args()
    plan = json.loads(args.reviewed_plan.read_text(encoding='utf-8'))
    if not args.apply_reviewed:
        print('Review-only: no database connection or writes. Pass --apply-reviewed after staging acceptance.')
        sys.exit(0)
    if plan.get('schemaVersion') not in (2, 3) or plan.get('mode') != 'proposal-only':
        parser.error('Unsupported migration proposal')
    import firebase_config
    firebase_config.initialize_firebase()
    from firebase_admin import firestore
    db = firestore.client()
    if db.project != args.project:
        parser.error('Configured Firebase project does not match --project')
    review_id = fingerprint(plan)
    counts = {'applied': 0, 'already-applied': 0, 'conflict': 0}
    for change in plan['changes']:
        try:
            counts[apply_change(db, change, review_id)] += 1
        except ClinicalError:
            counts['conflict'] += 1
    print(json.dumps(counts))
    if args.activate_directory:
        if counts['conflict'] or plan['schemaVersion'] != 3 or not args.quiesced:
            parser.error('Activation requires Phase 5, no conflicts, and --quiesced maintenance acceptance')
        from phase5_migration import activate_directory
        activate_directory(db, review_id)
    sys.exit(1 if counts['conflict'] else 0)
