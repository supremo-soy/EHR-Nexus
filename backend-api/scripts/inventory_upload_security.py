"""Bounded legacy scan inventory. No clinical contents or filenames are printed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from clinical_core.runtime_secrets import load_local_environment
load_local_environment(Path(__file__).resolve().parents[1])
from services.upload_clearance import folder,safe_path,bytes_at,checksum,quarantine
from services.clinical_contract import atomic,read

def inventory(db,root,apply=False,limit=100,cursor=None):
    from google.cloud.firestore_v1 import FieldPath
    query=db.collection('uploaded_files').order_by(FieldPath.document_id()).limit(limit+1)
    if cursor:query=query.start_after({FieldPath.document_id():cursor})
    snaps=list(query.stream());counts={'reviewed':0,'unscanned':0,'queued':0,'missingOrUnsafe':0,'alreadyClassified':0}
    for snap in snaps[:limit]:
        counts['reviewed']+=1;row=snap.to_dict()
        if row.get('scanState') is not None:counts['alreadyClassified']+=1;continue
        counts['unscanned']+=1
        try:raw=bytes_at(safe_path(root,snap.id));digest=checksum(raw)
        except Exception:counts['missingOrUnsafe']+=1;continue
        if apply:
            def queue(tx):
                current=read(snap.reference,tx).to_dict() or {}
                if current.get('scanState') is not None:return False
                if checksum(bytes_at(safe_path(root,snap.id)))!=digest:raise ValueError('Source changed during inventory')
                tx.update(snap.reference,{'scanState':'quarantined','scanPolicy':'malware-scan-v1','sourceSha256':digest,
                    'scanAttempts':0,'scanGeneration':0,'scanLease':None,'scanLeaseUntil':None,'nextScanAt':datetime.now(timezone.utc)})
                from services.audit_events import event
                tx.create(db.collection('auditLogs').document(),event({'uid':'upload-inventory','role':'System'},'QUEUE_HISTORICAL_UPLOAD',['uploaded_files/'+snap.id]))
                return True
            counts['queued']+=bool(atomic(db,queue))
    return {**counts,'apply':apply,'hasMore':len(snaps)>limit,'nextCursor':snaps[limit-1].id if len(snaps)>limit else None,
            'orphans':'Untracked disk files require explicit ownership review; no owner is inferred.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');parser.add_argument('--project');parser.add_argument('--cursor');parser.add_argument('--resume',action='store_true');parser.add_argument('--local',action='store_true');parser.add_argument('--limit',type=int,default=100);args=parser.parse_args()
    if not 1<=args.limit<=500:parser.error('limit must be 1–500')
    if args.local:
        if args.apply:parser.error('Local inventory cannot apply database changes')
        root=folder();entries=list(root.iterdir()) if root.is_dir() else []
        print(json.dumps({'scope':'local-files-only','filesNeedingMetadataReview':sum(p.is_file() and not p.is_symlink() for p in entries),
            'quarantineDirectoryPresent':(root/'.quarantine').is_dir(),'databaseChecked':False,'changedRecords':0}))
        raise SystemExit(0)
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    db=firestore.client()
    if args.apply and (os.getenv('MAINTENANCE_MODE')!='true' or args.project!=db.project):parser.error('Applying requires MAINTENANCE_MODE=true and the exact --project identifier')
    state=safe_path(quarantine(folder()),'inventory-cursor.json')
    cursor=json.loads(state.read_text())['cursor'] if args.resume and state.exists() else args.cursor
    result=inventory(db,folder(),args.apply,args.limit,cursor)
    continuation=result.pop('nextCursor')
    if continuation:
        state.write_text(json.dumps({'cursor':continuation}));os.chmod(state,0o600)
    else:state.unlink(missing_ok=True)
    print(json.dumps({**result,'continuationSaved':bool(continuation)}))
