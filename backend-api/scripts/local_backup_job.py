"""Maintenance-window backup entry point for a local scheduler. No automatic shutdown."""
import argparse,json,os,sys
from datetime import datetime,timezone,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend-api'))
from services.local_backups import verified_backup,retention_preview,configuration_fingerprints
from services.recovery import snapshot

def consume_window(path,project,at=None):
    """A scheduled invocation needs a fresh one-use operator maintenance ticket."""
    at=at or datetime.now(timezone.utc);path=Path(path)
    if path.is_symlink() or path.stat().st_size>4096:raise ValueError('Unsafe maintenance window ticket')
    row=json.loads(path.read_text())
    issued=datetime.fromisoformat(row['issuedAt']);expires=datetime.fromisoformat(row['expiresAt'])
    if (row.get('project')!=project or row.get('allWritersStopped') is not True or row.get('apiMaintenanceConfirmed') is not True
        or not issued.tzinfo or not expires.tzinfo or not issued<=at<expires or not 0<(expires-issued).total_seconds()<=1800):
        raise ValueError('A fresh reviewed stopped-writer maintenance window is required')
    claimed=path.with_name(path.name+'.consumed')
    if claimed.exists():raise ValueError('This maintenance window was already consumed')
    # Exclusive claim prevents two scheduler invocations consuming one window.
    with claimed.open('x',encoding='utf-8') as out:
        os.chmod(claimed,0o600);out.write(json.dumps({'project':project,'consumedAt':at.isoformat()}))
    path.unlink()

def assert_maintenance(db,env):
    if env.get('MAINTENANCE_MODE')!='true':raise ValueError('The backup job requires a stopped-writer maintenance window')
    from google.cloud.firestore_v1.base_query import FieldFilter
    cutoff=datetime.now(timezone.utc)-timedelta(seconds=150)
    for name in ('worker_heartbeats','payment_worker_heartbeats'):
        if any(db.collection(name).where(filter=FieldFilter('at','>=',cutoff)).limit(1).stream()):raise ValueError('Stop workers and wait for their heartbeat window before backing up')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('project','key-file','uploads','destination'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--quiesced',action='store_true');parser.add_argument('--env-file',type=Path)
    parser.add_argument('--maintenance-ticket',type=Path,required=True);args=parser.parse_args()
    if not args.quiesced:parser.error('Explicit --quiesced acceptance is required after stopping every writer')
    if args.env_file:
        from clinical_core.runtime_secrets import load_environment_file
        load_environment_file(args.env_file)
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    db=firestore.client()
    if db.project!=args.project:parser.error('Configured project differs from the selected backup source')
    assert_maintenance(db,os.environ)
    consume_window(args.maintenance_ticket,args.project)
    receipt=verified_backup(snapshot(db),args.uploads,args.project,args.key_file,args.destination,
                            {'configurationFingerprints':configuration_fingerprints(ROOT),'authCredentialsIncluded':False})
    candidates=retention_preview(args.destination)
    print(json.dumps({'verified':receipt['verified'],'attachmentsComplete':receipt['attachmentsComplete'],
                      'declaredAttachmentExceptions':receipt['declaredAttachmentExceptions'],
                      'documents':receipt['documents'],'attachments':receipt['attachments'],
                      'retentionCandidates':len(candidates),'retentionApplied':False,'authCredentialsIncluded':False}))
    return 0 if receipt['attachmentsComplete'] else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:print(json.dumps({'backupVerified':False,'errorType':type(error).__name__,'previousBackupsPreserved':True}));raise SystemExit(1)
