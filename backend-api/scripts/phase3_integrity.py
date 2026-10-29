"""Offline dry run. Rehearsal writes require an explicit local demo emulator.

No production/staging mutations are enabled by this tool. Export data and proposed
patches are sensitive artifacts; keep real exports out of version control.
"""
import argparse
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.integrity_review import audit_export, apply_derived, fingerprint

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rehearse-demo', action='store_true')
    parser.add_argument('--upload-manifest', type=Path, help='Optional JSON list of filenames from the same export snapshot')
    args = parser.parse_args()
    files = json.loads(args.upload_manifest.read_text(encoding='utf-8-sig')) if args.upload_manifest else None
    if files is not None and (not isinstance(files, list) or any(not isinstance(name, str) for name in files)):
        parser.error('Upload manifest must contain a JSON list of filenames')
    report = audit_export(json.loads(args.export.read_text(encoding='utf-8-sig')), files)
    if args.rehearse_demo:
        if os.getenv('GCLOUD_PROJECT') != 'demo-ehr-nexus' or os.getenv('FIRESTORE_EMULATOR_HOST') != '127.0.0.1:48089':
            parser.error('Rehearsal requires the dedicated loopback demo emulator on port 48089')
        import firebase_admin
        from firebase_admin import credentials, firestore
        from google.auth.credentials import AnonymousCredentials
        class Credential(credentials.Base):
            def get_credential(self): return AnonymousCredentials()
        firebase_admin.initialize_app(Credential(), {'projectId': 'demo-ehr-nexus'})
        db, review_id = firestore.client(), fingerprint(report)
        # Explicit rehearsal only: seed exported synthetic data, apply, rollback,
        # compare. Refuse any occupied target; never reset a user's emulator.
        if any(next(iter(c.list_documents(page_size=1)), None) for c in db.collections()):
            parser.error('Demo rehearsal target must be empty')
        for collection, rows in json.loads(args.export.read_text(encoding='utf-8-sig')).items():
            for key, row in rows.items(): db.collection(collection).document(key).create(row)
        for change in report['changes']: apply_derived(db, change, review_id)
        for change in reversed(report['changes']): apply_derived(db, change, review_id, rollback=True)
        report['rehearsal'] = {'appliedAndRolledBack': len(report['changes']), 'environment': 'local-demo-emulator'}
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'issues': len(report['issues']), 'derivedChanges': len(report['changes']), 'clinicalWrites': False}))
