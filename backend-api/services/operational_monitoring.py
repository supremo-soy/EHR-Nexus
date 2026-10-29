"""Local monitoring with durable transitions and explicit unknown signals."""
import json
import os
import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path
from google.cloud.firestore_v1.base_query import FieldFilter
from services.clinical_contract import ClinicalError, atomic, read, object_payload
from services.runtime import readiness

POLICY_PATH = Path(__file__).resolve().parents[1] / 'config/operations.local.json'
LABELS = {
    'database': 'Database check failed', 'worker': 'Calculation/document worker heartbeat missing',
    'payments': 'Payment maintenance heartbeat missing', 'reports': 'Dashboard report is stale',
    'rateLimiter': 'Rate limiter unavailable', 'uploadStorage': 'Upload storage unavailable',
    'ai': 'AI service unavailable', 'queue_backlog': 'Jobs waiting over 60 seconds',
    'expired_leases': 'Job leases expired', 'job_failures': 'Recent job failures need review',
    'disk_low': 'Upload disk space is low', 'telemetry_unknown': 'Some operational checks are unavailable',
    'backup_overdue': 'Verified local backup is missing or overdue',
}


def policy():
    row = json.loads(POLICY_PATH.read_text(encoding='utf-8'))
    ranges = {'checkIntervalSeconds':(30,3600),'staleAfterSeconds':(120,7200), 'backupMaxAgeHours':(1,168),
              'minimumFreePercent':(1,50),'failedJobsThreshold':(1,100),'backupRetentionDays':(7,3650),'minimumBackups':(2,100)}
    if row.get('schemaVersion') != 1 or row.get('operatorRole') != 'Administrator': raise ValueError('Unsupported operations policy')
    if any(type(row.get(k)) is not int or not low <= row[k] <= high for k,(low,high) in ranges.items()): raise ValueError('Invalid operations thresholds')
    if row['staleAfterSeconds'] <= row['checkIntervalSeconds']: raise ValueError('Monitoring freshness must exceed its interval')
    return row


def queue_count(db, status, field=None, cutoff=None):
    query = db.collection('tasks').where(filter=FieldFilter('status','==',status))
    if field: query = query.where(filter=FieldFilter(field,'>=' if field=='updated_at' else '<=',cutoff))
    return int(query.count().get(timeout=3)[0][0].value)


def collect(db, upload_dir, ai_probe, backup_receipt=None, at=None):
    at = at or datetime.now(timezone.utc)
    checks = readiness(db, at)
    folder=Path(upload_dir)
    checks['uploadStorage']=folder.is_dir() and not folder.is_symlink() and os.access(folder,os.W_OK)
    try: checks['ai'] = ai_probe() is True
    except Exception: checks['ai'] = False
    queue = {}
    for name,status,field,cutoff in (
        ('olderThan60Seconds','PENDING','created_at',at-timedelta(minutes=1)),
        ('expiredLeases','RUNNING','leaseUntil',at),('failedLast15Minutes','FAILED','updated_at',at-timedelta(minutes=15))):
        try: queue[name] = queue_count(db,status,field,cutoff)
        except Exception: queue[name] = None
    free = None
    try:
        space = shutil.disk_usage(upload_dir); free = round(space.free / space.total * 100,1)
    except Exception: checks['uploadStorage'] = False
    # Receipts contain only verification metadata, never source rows or paths.
    backup_at = None
    if (isinstance(backup_receipt,dict) and backup_receipt.get('verified') is True
            and backup_receipt.get('attachmentsComplete',True) is True and backup_receipt.get('project') == db.project):
        try:
            stamp = datetime.fromisoformat(backup_receipt['verifiedAt'])
            if stamp.tzinfo and 0 <= (at-stamp).total_seconds(): backup_at = stamp.isoformat()
        except (KeyError,TypeError,ValueError): pass
    return {'checkedAt':at.isoformat(),'readiness':checks,'queue':queue,'freePercent':free,'lastVerifiedBackupAt':backup_at}


def signals(sample, rules):
    result = {key: not value for key,value in sample['readiness'].items() if key in LABELS and type(value) is bool}
    queue = sample.get('queue',{})
    for code,metric,threshold in (('queue_backlog','olderThan60Seconds',1),('expired_leases','expiredLeases',1),('job_failures','failedLast15Minutes',rules['failedJobsThreshold'])):
        value=queue.get(metric);result[code]=value>=threshold if type(value) is int else None
    result['telemetry_unknown'] = any(type(queue.get(k)) is not int for k in ('olderThan60Seconds','expiredLeases','failedLast15Minutes')) or sample.get('freePercent') is None
    result['disk_low'] = sample['freePercent'] < rules['minimumFreePercent'] if type(sample.get('freePercent')) in (int,float) else None
    stamp = sample.get('lastVerifiedBackupAt')
    result['backup_overdue'] = not stamp or datetime.fromisoformat(sample['checkedAt'])-datetime.fromisoformat(stamp)>timedelta(hours=rules['backupMaxAgeHours'])
    return result


def publish(db, sample, rules=None):
    rules = rules or policy()
    states = signals(sample,rules)
    def save(tx):
        latest=read(db.collection('operations').document('local_monitor'),tx)
        if latest.exists and latest.to_dict().get('checkedAt','')>=sample['checkedAt']:return
        refs = {code:db.collection('operational_alerts').document(code) for code in states}
        previous = {code:read(ref,tx) for code,ref in refs.items()}
        tx.set(db.collection('operations').document('local_monitor'),sample)
        for code,active in states.items():
            if active is None: continue  # Unknown cannot resolve a known incident.
            snap=previous[code];old=snap.to_dict() if snap.exists else {}
            if not active and not old: continue
            changed = old.get('active') is not active
            row={**old,'code':code,'active':active,'checkedAt':sample['checkedAt'],'ownerRole':'Administrator',
                 'revision':old.get('revision',0)+(1 if changed else 0)}
            if changed:
                row['transitionAt']=sample['checkedAt']
                row['acknowledgedBy']=None;row['acknowledgedAt']=None
                row['incident']=old.get('incident',0)+(1 if active else 0)
                tx.create(db.collection('operational_events').document(), {'code':code,'active':active,'at':sample['checkedAt'],'incident':row['incident']})
            tx.set(refs[code],row)
    atomic(db,save)


def inbox(db):
    rules=policy();snap=db.collection('operations').document('local_monitor').get()
    sample=snap.to_dict() if snap.exists else {}
    at=datetime.now(timezone.utc)
    try:
        stamp=datetime.fromisoformat(sample['checkedAt']);fresh=stamp.tzinfo is not None and 0<=(at-stamp).total_seconds()<=rules['staleAfterSeconds']
    except (KeyError,TypeError,ValueError): fresh=False
    docs=list(db.collection('operational_alerts').where(filter=FieldFilter('active','==',True)).limit(51).stream())
    return {'monitorFresh':fresh,'checkedAt':sample.get('checkedAt'),'lastVerifiedBackupAt':sample.get('lastVerifiedBackupAt'),
            'hasMore':len(docs)>50,'delivery':'local_admin_inbox','externalDeliveryVerified':False,
            'alerts':[{'id':s.id,'label':LABELS.get(s.id,'Operational issue needs review'),**{k:s.to_dict().get(k) for k in ('active','ownerRole','revision','incident','transitionAt','acknowledgedAt')}} for s in docs[:50]]}


def acknowledge(db,actor,code,payload):
    if actor.get('role')!='Administrator': raise ClinicalError('Administrator access required',403)
    if code not in LABELS: raise ClinicalError('Unknown operational alert',404)
    data=object_payload(payload,{'expectedRevision'})
    if type(data.get('expectedRevision')) is not int: raise ClinicalError('Reload this alert before acknowledging it',409)
    ref=db.collection('operational_alerts').document(code)
    def change(tx):
        snap=read(ref,tx);row=snap.to_dict() if snap.exists else {}
        if not row.get('active') or row.get('revision')!=data['expectedRevision']: raise ClinicalError('Alert changed. Refresh before acknowledging it.',409)
        if row.get('acknowledgedAt'): return {'acknowledged':True,'active':True}
        tx.update(ref,{'acknowledgedBy':actor['uid'],'acknowledgedAt':datetime.now(timezone.utc).isoformat()})
        return {'acknowledged':True,'active':True}
    return atomic(db,change)
