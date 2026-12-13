r"""One-time: add the case-insensitive emailKey to patient records saved before it existed.

Dry run unless --apply is supplied. Only adds emailKey (the email in lowercase); nothing else changes.
Run from this computer:  backend-api\venv\Scripts\python backend-api\scripts\backfill_email_keys.py
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend-api'))


def plan(rows):
    """[(patient id, emailKey)] for records with an email whose key is missing or out of step."""
    result = []
    for key, row in rows:
        email = str(row.get('email') or '').strip()
        wanted = email.casefold() or None
        if email and row.get('emailKey') != wanted:
            result.append((key, wanted))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        from clinical_core.runtime_secrets import load_local_environment
        load_local_environment(ROOT / 'backend-api')
        import firebase_config
        firebase_config.initialize_firebase()
        db = firebase_config.get_db()
        rows = [(snap.id, snap.to_dict() or {}) for snap in db.collection('patients').select(['email', 'emailKey']).stream()]
        changes = plan(rows)
        if args.apply:
            for start in range(0, len(changes), 400):
                batch = db.batch()
                for key, value in changes[start:start + 400]:
                    batch.update(db.collection('patients').document(key), {'emailKey': value})
                batch.commit()
        print(json.dumps({'project': db.project, 'applied': args.apply, 'patientsChecked': len(rows), 'recordsToUpdate': len(changes)}))
    except Exception as error:
        print(json.dumps({'status': 'failed', 'errorType': type(error).__name__}))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
