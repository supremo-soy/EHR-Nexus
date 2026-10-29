"""Backup/verify/restore tooling. Never restore into a live or nonempty project."""
import argparse
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.recovery import create_bundle, verify_bundle, snapshot, restore_empty, verify_restored

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['keygen', 'backup', 'verify', 'restore', 'verify-restored'])
    parser.add_argument('--key-file', type=Path, required=True)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--uploads', type=Path)
    parser.add_argument('--project')
    parser.add_argument('--quiesced', action='store_true')
    parser.add_argument('--apply-reviewed', action='store_true')
    parser.add_argument('--verify-auth', action='store_true')
    args = parser.parse_args()
    if args.mode == 'keygen':
        with args.key_file.open('xb') as output: output.write(os.urandom(32))
        os.chmod(args.key_file, 0o600)
        print('Created key file; retain separately in the secret manager')
        return
    if not args.bundle: parser.error('--bundle is required')
    key = args.key_file.read_bytes()
    if args.mode == 'verify':
        manifest, files = verify_bundle(args.bundle.read_bytes(), key)
        complete = manifest.get('attachmentIntegrity', {}).get('complete', True)
        print(json.dumps({'documents': len(manifest['records']), 'attachments': len(files),
            'artifactIntegrity': 'passed', 'attachmentsComplete': complete,
            'declaredAttachmentExceptions': len(manifest.get('attachmentIntegrity', {}).get('exceptions', [])),
            'integrity': 'passed' if complete else 'incomplete-history'}))
        if not complete: raise SystemExit(2)
        return
    if not args.project or not args.uploads or not args.quiesced:
        parser.error('Database operations require --project, --uploads and --quiesced maintenance acceptance')
    if args.mode == 'restore' and (not args.apply_reviewed or not (args.project.startswith('demo-') or os.getenv('RECOVERY_STAGING_PROJECT') == args.project)):
        parser.error('Restore requires --apply-reviewed and an explicitly designated staging/demo target')
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    db = firestore.client()
    if db.project != args.project: parser.error('Configured project does not match --project')
    if args.mode == 'backup':
        data = create_bundle(snapshot(db), args.uploads, db.project, key)
        with args.bundle.open('xb') as output: output.write(data)
        os.chmod(args.bundle, 0o600)
        print('Encrypted backup created; verify before ending maintenance')
    else:
        import time
        from services.local_backups import configuration_fingerprints
        started=time.monotonic();data=args.bundle.read_bytes()
        if args.mode=='restore':restore_empty(db,data,key,args.uploads)
        uids=None
        if args.verify_auth:
            from firebase_admin import auth
            uids={user.uid for user in auth.list_users().iterate_all()}
        outcome=verify_restored(db,data,key,args.uploads,uids,configuration_fingerprints(Path(__file__).resolve().parents[2]))
        outcome.update(elapsedSeconds=round(time.monotonic()-started,3),productionRTOEstablished=False)
        print(json.dumps(outcome))
        if outcome.get('attachmentsComplete') is False:raise SystemExit(2)
        if not outcome['integrityPassed']:raise SystemExit(1)
        if not outcome['localChecksComplete']:raise SystemExit(2)

if __name__ == '__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'recoveryCompleted':False,'errorType':type(error).__name__,'instruction':'Keep the target isolated; inspect configuration and verified backup integrity.'}));raise SystemExit(1)
