"""Atomic verified local backup jobs and guarded retention previews."""
import hashlib,json,os,re
from datetime import datetime,timezone,timedelta
from pathlib import Path
from uuid import uuid4
from services.recovery import create_bundle,verify_bundle

NAME=re.compile(r'ehr-backup-[0-9]{8}T[0-9]{12}Z-[a-f0-9]{8}\.enc')
CONFIG_FILES=('firestore.rules','firestore.indexes.json','backend-api/requirements.lock.txt','Ai-System/requirements.lock.txt','Ai-System/models/MODEL_CARD.json')

def configuration_fingerprints(root):
    root=Path(root)
    return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in CONFIG_FILES}

def atomic_file(path,data):
    path=Path(path)
    if path.is_symlink() or path.parent.is_symlink():raise ValueError('Unsafe output path')
    temporary=path.with_name(path.name+'.'+uuid4().hex+'.part')
    try:
        with temporary.open('xb') as output:
            os.chmod(temporary,0o600);output.write(data);output.flush();os.fsync(output.fileno())
        os.replace(temporary,path)
    finally:
        if temporary.exists():temporary.unlink()

def verified_backup(records,uploads,project,key_file,destination,context=None,at=None):
    at=at or datetime.now(timezone.utc)
    root=Path(destination);key_path=Path(key_file)
    if root.resolve().is_relative_to(Path(uploads).resolve()) or Path(uploads).resolve().is_relative_to(root.resolve()):raise ValueError('Backup and upload directories must be separate')
    if root.is_symlink() or key_path.is_symlink() or key_path.resolve().is_relative_to(root.resolve()) or key_path.resolve().is_relative_to(Path(uploads).resolve()):
        raise ValueError('Keep the key separate from backup and upload directories')
    key=key_path.read_bytes()
    root.mkdir(parents=True,exist_ok=True);os.chmod(root,0o700)
    latest=root/'latest.json'
    if latest.is_symlink():raise ValueError('Unsafe backup receipt path')
    if latest.exists():
        previous=json.loads(latest.read_text())
        if previous.get('project')!=project:raise ValueError('Use a separate backup directory for each project')
    bundle=create_bundle(records,uploads,project,key,context)
    manifest,files=verify_bundle(bundle,key)
    name='ehr-backup-'+at.strftime('%Y%m%dT%H%M%S%fZ')+'-'+uuid4().hex[:8]+'.enc'
    target=root/name
    atomic_file(target,bundle)
    # Read back what reached storage, not just the original buffer.
    verify_bundle(target.read_bytes(),key)
    receipt={'schemaVersion':1,'project':project,'verified':True,'verifiedAt':at.isoformat(),
             'attachmentsComplete':manifest.get('attachmentIntegrity',{}).get('complete',True),
             'declaredAttachmentExceptions':len(manifest.get('attachmentIntegrity',{}).get('exceptions',[])),
             'capturedAt':manifest['capturedAt'],'bundle':name,'sha256':hashlib.sha256(bundle).hexdigest(),
             'bytes':len(bundle),'documents':len(records),'attachments':len(files)}
    encoded=json.dumps(receipt,sort_keys=True).encode()
    atomic_file(root/(name+'.receipt.json'),encoded)
    atomic_file(root/'latest.json',encoded)
    return receipt

def retention_preview(destination,days=30,keep=2,at=None):
    if type(days) is not int or not 7<=days<=3650 or type(keep) is not int or keep<2:raise ValueError('Retention requires at least seven days and two verified backups')
    root=Path(destination)
    if root.is_symlink() or not root.is_dir():raise ValueError('Backup directory must be a real directory')
    at=at or datetime.now(timezone.utc);verified=[]
    for path in root.glob('ehr-backup-*.enc.receipt.json'):
        if path.is_symlink() or path.stat().st_size>16384:continue
        try:
            row=json.loads(path.read_text());name=row['bundle'];stamp=datetime.fromisoformat(row['verifiedAt'])
            target=root/name
            if (not NAME.fullmatch(name) or path.name!=name+'.receipt.json' or row.get('verified') is not True
                or row.get('attachmentsComplete',True) is not True
                or not stamp.tzinfo or stamp>at or target.is_symlink() or not target.is_file()
                or target.stat().st_size!=row['bytes'] or hashlib.sha256(target.read_bytes()).hexdigest()!=row['sha256']):continue
            verified.append((stamp,name,row['sha256']))
        except (OSError,KeyError,TypeError,ValueError):continue
    projects={json.loads((root/(name+'.receipt.json')).read_text()).get('project') for _,name,_ in verified}
    if len(projects)>1:raise ValueError('Mixed-project backup directories require separate retention review')
    verified.sort(reverse=True)
    return [{'bundle':name,'sha256':digest} for stamp,name,digest in verified[keep:] if at-stamp>timedelta(days=days)]

def apply_retention(destination,plan,days=30,keep=2):
    supplied=Path(destination)
    if supplied.is_symlink():raise ValueError('Backup directory cannot be a symlink')
    root=supplied.resolve()
    current=retention_preview(root,days,keep)
    if plan!=current:raise ValueError('Backup retention candidates changed; review a new preview')
    for row in plan:
        # Both paths are fixed flat basenames matched by retention_preview.
        target=root/row['bundle'];receipt=root/(row['bundle']+'.receipt.json')
        if target.is_symlink() or receipt.is_symlink() or hashlib.sha256(target.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Backup changed before retention')
        target.unlink();receipt.unlink()
    return len(plan)
