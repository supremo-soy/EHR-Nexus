"""Private quarantine, server-owned clearance and exact-byte consumer gates."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import os
import secrets
import threading
import subprocess
from flask import current_app, has_app_context
from services.clinical_contract import ClinicalError, atomic, read
from services.malware_scanner import scan, ScanUnavailable
from werkzeug.utils import secure_filename

POLICY='malware-scan-v1'
MAX_BYTES=16*1024*1024
_private_roots=set()
_root_lock=threading.Lock()

def folder(value=None):
    return Path(value or (current_app.config['UPLOAD_FOLDER'] if has_app_context() else os.getenv('UPLOAD_FOLDER')) or Path(__file__).resolve().parents[1]/'uploads').resolve()

def safe_path(root,name):
    if not isinstance(name,str) or not name or name!=secure_filename(name): raise ClinicalError('Invalid upload reference',400)
    target=root/name
    if root.is_symlink() or target.is_symlink() or target.resolve().parent!=root: raise ClinicalError('Upload unavailable',423)
    return target

def quarantine(root):
    target=root/'.quarantine'
    if target.is_symlink(): raise ClinicalError('Upload storage unavailable',503)
    target.mkdir(mode=0o700,parents=True,exist_ok=True)
    with _root_lock:
        if str(target) not in _private_roots:
            if os.name=='nt':
                import csv
                args={'capture_output':True,'check':True,'timeout':10,'creationflags':getattr(subprocess,'CREATE_NO_WINDOW',0)}
                identity=subprocess.run(['whoami','/user','/fo','csv','/nh'],**args).stdout.decode().strip()
                sid=next(csv.reader([identity]))[-1]
                if not sid.startswith('S-1-'):raise ClinicalError('Private upload storage unavailable',503)
                subprocess.run(['icacls',str(target),'/inheritance:r','/grant:r',f'*{sid}:(OI)(CI)F','*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F'],**args)
            else:os.chmod(target,0o700)
            _private_roots.add(str(target))
    return target

def checksum(raw): return hashlib.sha256(raw).hexdigest()

def bytes_at(path):
    with path.open('rb') as stream: raw=stream.read(MAX_BYTES+1)
    if not raw or len(raw)>MAX_BYTES: raise ClinicalError('Upload unavailable',423)
    return raw

def trusted_generated(raw,source):
    # Called only by the server PDF renderers; no HTTP payload accepts this.
    return {'scanState':'clean','scanPolicy':'trusted-generation-v1','sourceSha256':checksum(raw),
            'sizeBytes':len(raw),'generationProvenance':{'renderer':'server-pdf-v1','source':source},
            'scannedAt':datetime.now(timezone.utc)}

def scan_inline(raw):
    """Inline profile images cannot be saved/decoded before scanner acceptance."""
    root=quarantine(folder()); name=secrets.token_hex(16)+'.inline'
    path=safe_path(root,name)
    try:
        with path.open('xb') as stream: stream.write(raw)
        os.chmod(path,0o600)
        evidence=scan(path)
        if evidence.get('verdict')!='clean' or checksum(bytes_at(path))!=checksum(raw): raise ScanUnavailable('inconclusive')
    except Exception: raise ClinicalError('Image security scan did not clear. Try again when scanning is available.',423) from None
    finally: path.unlink(missing_ok=True)

def require_clean(db,name,tx=None,root=None,metadata=None):
    row=metadata if metadata is not None else (read(db.collection('uploaded_files').document(name),tx).to_dict() or {})
    valid=(row.get('state')!='deleting' and row.get('scanState')=='clean' and row.get('scanPolicy') in (POLICY,'trusted-generation-v1')
           and isinstance(row.get('sourceSha256'),str))
    if row.get('scanPolicy')=='trusted-generation-v1': valid=valid and bool(row.get('generationProvenance'))
    else: valid=valid and bool(row.get('scanner',{}).get('engineVersion')) and bool(row.get('scanner',{}).get('signatureUpdatedAt'))
    if not valid: raise ClinicalError('File is quarantined or awaiting a successful security scan. Retry its scan before using it.',423)
    try: raw=bytes_at(safe_path(folder(root),name))
    except (OSError,ValueError): raise ClinicalError('The original file could not be read from storage. Ask your clinic to restore the original or upload a new copy.',423) from None
    if checksum(raw)!=row['sourceSha256']: raise ClinicalError('File changed after security clearance. A new scan is required.',423)
    return raw

def public_status(row):
    return {'scanState':row.get('scanState','unscanned'),'retryable':row.get('scanState') in ('scan-failed',None),
            'message':{'clean':'Security scan passed.','quarantined':'File quarantined; waiting for security scan.',
                'scanning':'Security scan in progress.','rejected':'File rejected by security scanning.',
                'scan-failed':'Security scan unavailable or inconclusive. File remains quarantined.'}.get(row.get('scanState'),'Historical upload requires security scanning.')}

def store(db,root,name,raw,metadata):
    root=folder(root); target=safe_path(quarantine(root),name)
    with target.open('xb') as stream: stream.write(raw)
    os.chmod(target,0o600)
    at=datetime.now(timezone.utc)
    row={**metadata,'sourceSha256':checksum(raw),'scanState':'quarantined','scanPolicy':POLICY,'scanAttempts':0,
         'scanLease':None,'scanLeaseUntil':None,'nextScanAt':at,'scanGeneration':0}
    # Preserve the source on ambiguous metadata acknowledgements.
    atomic(db,lambda tx:tx.create(db.collection('uploaded_files').document(name),row))
    from services.worker_wake import notify
    notify()  # start the security scan now instead of at the worker's next idle poll
    return row

def process_one(db,name,root=None,scanner=None):
    root=folder(root); ref=db.collection('uploaded_files').document(name); at=datetime.now(timezone.utc); lease=secrets.token_hex(16)
    def claim(tx):
        snap=read(ref,tx); row=snap.to_dict() if snap.exists else {}
        if row.get('state')=='deleting' or row.get('scanState') not in ('quarantined','scan-failed','scanning'): return None
        if row.get('nextScanAt') and row['nextScanAt']>at: return None
        if row.get('scanLeaseUntil') and row['scanLeaseUntil']>at: return None
        if row.get('scanAttempts',0)>=5: return None
        change={'scanState':'scanning','scanLease':lease,'scanLeaseUntil':at+timedelta(minutes=3),'scanAttempts':row.get('scanAttempts',0)+1}
        tx.update(ref,change); return {**row,**change}
    row=atomic(db,claim)
    if not row: return None
    state='scan-failed'; details={}; failure='scanner-unavailable'
    try:
        path=safe_path(quarantine(root),name)
        # Historical sources are not moved/deleted; scan a private exact copy.
        if not path.exists():
            raw=bytes_at(safe_path(root,name))
            with path.open('xb') as stream: stream.write(raw)
            os.chmod(path,0o600)
        raw=bytes_at(path); digest=checksum(raw)
        if row.get('sourceSha256') and digest!=row['sourceSha256']: raise ScanUnavailable('source-changed')
        details=(scanner or scan)(path)
        if details.get('verdict') not in ('clean','rejected') or not all(isinstance(details.get(k),str) and details[k] for k in ('engine','engineVersion','signatureVersion')) or not isinstance(details.get('signatureUpdatedAt'),datetime):
            raise ScanUnavailable('scanner-response-invalid')
        from services.malware_scanner import fresh
        fresh(details['signatureUpdatedAt'])
        if checksum(bytes_at(path))!=digest: raise ScanUnavailable('source-changed')
        state=details['verdict']
        if state=='clean':
            from services.upload_safety import safe_document
            if not safe_document(raw,name.rsplit('.',1)[-1].lower()): state='rejected'; failure='format-rejected'
        if state=='clean':
            target=safe_path(root,name); temp=quarantine(root)/(lease+'.publish')
            if target.exists() and checksum(bytes_at(target))!=digest:raise ScanUnavailable('source-changed')
            with temp.open('xb') as stream: stream.write(raw)
            os.chmod(temp,0o600); os.replace(temp,target)
    except ScanUnavailable as error: state='scan-failed'; failure=str(error)
    except Exception: state='scan-failed'; failure='source-or-scanner-unavailable'
    def finish(tx):
        snap=read(ref,tx); current=snap.to_dict() if snap.exists else {}
        if current.get('scanLease')!=lease or current.get('scanState')!='scanning' or current.get('state')=='deleting': return False
        changes={'scanState':state,'scanPolicy':POLICY,'scanLease':None,'scanLeaseUntil':None,'scanFailure':failure if state=='scan-failed' else None,
                 'nextScanAt':at+timedelta(minutes=5) if state=='scan-failed' and row['scanAttempts']<5 else None,'scannedAt':datetime.now(timezone.utc)}
        if state in ('clean','rejected'): changes.update(scanner={k:v for k,v in details.items() if k!='verdict'},sourceSha256=digest)
        tx.update(ref,changes)
        from services.audit_events import event
        tx.create(db.collection('auditLogs').document(),event({'uid':'upload-scanner','role':'System'},'UPLOAD_SECURITY_SCAN',['uploaded_files/'+name],state))
        return True
    atomic(db,finish)
    return state

def retry(db,name,actor,root=None):
    ref=db.collection('uploaded_files').document(name)
    def reset(tx):
        snap=read(ref,tx)
        if not snap.exists: raise ClinicalError('Upload not found',404)
        row=snap.to_dict()
        if actor['role']!='Administrator' and row.get('ownerId')!=actor['uid']: raise ClinicalError('Upload unavailable',403)
        if row.get('state')=='deleting' or row.get('scanState')=='rejected': raise ClinicalError('File cannot be retried. Submit a new safe document.',409)
        if row.get('scanState')=='scanning' and row.get('scanLeaseUntil') and row['scanLeaseUntil']>datetime.now(timezone.utc): raise ClinicalError('Scan is still running',409)
        if row.get('scanState')=='clean':
            try: require_clean(db,name,tx,root,row); return
            except ClinicalError: raise ClinicalError('Cleared source changed. Preserve it for review and upload a new document.',409) from None
        if row.get('nextScanAt') and row['nextScanAt']>datetime.now(timezone.utc) and row.get('scanState')=='scan-failed': raise ClinicalError('Wait five minutes before retrying the scan.',429)
        # Never replace the recorded source hash during retry.
        tx.update(ref,{'scanState':'quarantined','scanAttempts':0,'scanLease':None,'scanLeaseUntil':None,'nextScanAt':datetime.now(timezone.utc),'scanGeneration':row.get('scanGeneration',0)+1})
    atomic(db,reset)
    from services.worker_wake import notify
    notify()

def scan_loop(db,stop,wake=None):
    from services.worker_wake import wait
    delay = 5
    while not stop.is_set():
        if os.getenv('MAINTENANCE_MODE')!='true':
            try:
                query=db.collection('uploaded_files').where('nextScanAt','<=',datetime.now(timezone.utc)).order_by('nextScanAt').limit(20)
                found_work = False
                for snap in query.stream():
                    if stop.is_set(): return
                    found_work = True
                    process_one(db,snap.id)
                # Firestore read budget: back off to 5 minutes while no upload is waiting; new uploads wake this loop.
                delay = 5 if found_work else min(300, delay * 2)
            except Exception:
                import logging
                logging.getLogger('operations').warning('upload_scan_cycle_unavailable')
                delay = 30
        # A new upload wakes this loop at once (services.worker_wake); otherwise poll after `delay`.
        if wait(wake, stop, delay):
            delay = 5

def start_scan_worker(db, wake=None):
    stop=threading.Event(); threading.Thread(target=scan_loop,args=(db,stop,wake),daemon=True,name='upload-security-scanner').start()
    return stop
