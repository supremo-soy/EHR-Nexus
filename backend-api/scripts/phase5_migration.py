"""Offline operational inventory and repeatable reviewed directory/audit proposal.

Clinical status/date facts are retained. Ambiguous timestamps are flagged instead
of guessed. Use the Phase 2 apply tool; activation requires a complete backfill.
"""
import argparse
import json
import sys
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.operations import directory_fields
from phase2_migration import fingerprint

def propose(export):
    changes, warnings, inventory = [], [], {}
    for collection, rows in export.items():
        if not isinstance(rows, dict): continue
        statuses, timestamps = {}, {}
        for key, row in rows.items():
            status = str(row.get('status', '<missing>'))
            statuses[status] = statuses.get(status, 0) + 1
            for field in ('created_at', 'createdAt', 'updated_at', 'timestamp', 'date'):
                if field in row:
                    kind = type(row[field]).__name__
                    timestamps[field + ':' + kind] = timestamps.get(field + ':' + kind, 0) + 1
            patch = {}
            if collection == 'patients':
                patch.update(directory_fields(row))
            if collection == 'auditLogs':
                actor = row.get('userId') or row.get('actorId')
                if not actor: warnings.append({'collection': collection, 'id': key, 'issue': 'Audit actor unresolved'})
                else: patch.update(userId=actor, actorId=actor, schemaVersion=3)
            if collection == 'tasks' and row.get('status') in ('RUNNING', 'PENDING') and row.get('schemaVersion') != 3:
                patch.update(status='FAILED', error='Legacy in-process job cannot be recovered. Submit a new request.')
            for field in ('created_at', 'updated_at', 'createdAt', 'timestamp'):
                value = row.get(field)
                if isinstance(value, str):
                    try:
                        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
                        if not parsed.tzinfo: raise ValueError()
                        patch[field] = {'$utc': parsed.astimezone(timezone.utc).isoformat()}
                    except ValueError:
                        warnings.append({'collection': collection, 'id': key, 'issue': f'{field} is ambiguous; original retained'})
            patch = {k: v for k, v in patch.items() if row.get(k) != v}
            if patch: changes.append({'collection': collection, 'id': key, 'beforeHash': fingerprint(row), 'patch': patch})
        inventory[collection] = {'count': len(rows), 'statuses': statuses, 'timestampTypes': timestamps}
    return {'schemaVersion': 3, 'mode': 'proposal-only', 'changes': changes, 'inventory': inventory,
            'warnings': warnings, 'activation': 'Run activate_directory only after complete reviewed backfill and index deployment'}

def activate_directory(db, review_id):
    from services.clinical_contract import ClinicalError, atomic, read
    # Operator holds the maintenance window. Activation is never a silent fallback.
    for snap in db.collection('patients').stream():
        row = snap.to_dict()
        if any(row.get(k) != v for k, v in directory_fields(row).items()):
            raise ClinicalError('Incomplete or stale directory backfill; activation refused', 409)
    marker = db.collection('operations').document('directory')
    def activate(tx):
        tx.set(marker, {'version': 3, 'reviewId': review_id, 'activatedAt': datetime.now(timezone.utc)})
        tx.create(db.collection('auditLogs').document(), {'action': 'DIRECTORY_ACTIVATED', 'actorId': 'reviewed-migration',
            'userId': 'reviewed-migration', 'reviewId': review_id, 'timestamp': datetime.now(timezone.utc)})
    atomic(db, activate)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = propose(json.loads(args.export.read_text(encoding='utf-8')))
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f"Proposal: {len(result['changes'])} changes, {len(result['warnings'])} review items")
