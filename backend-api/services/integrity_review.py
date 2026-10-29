"""Offline reference audit and reversible derived-field migration contracts.

No identity is inferred from email/name, and no signed or financial record is
rewritten. Reports contain record paths and issue codes rather than clinical text.
"""
import hashlib
import json
from datetime import datetime, timezone, timedelta
from firebase_admin import firestore
from services.operations import directory_fields
from services.clinical_contract import ClinicalError, read


def fingerprint(row):
    def encode(value):
        if isinstance(value, datetime):
            if value.tzinfo is None: raise ClinicalError('Naive migration timestamps require review')
            return value.astimezone(timezone.utc).isoformat()
        raise ClinicalError('Export values must be JSON or timezone-aware timestamps')
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False,
        default=encode).encode()).hexdigest()


def audit_export(data, filenames=None):
    if not isinstance(data, dict) or any(not isinstance(rows, dict) for rows in data.values()):
        raise ClinicalError('Export must map collection names to document maps')
    if any(not isinstance(row, dict) for rows in data.values() for row in rows.values()):
        raise ClinicalError('Export records must be objects')
    patients, users = data.get('patients', {}), data.get('users', {})
    issues, changes = [], []
    def issue(path, code): issues.append({'resource': path, 'code': code, 'action': 'review-required'})
    def canonical(pid):
        seen = set()
        while isinstance(pid, str) and pid in patients and pid not in seen and len(seen) < 100:
            seen.add(pid)
            if not patients[pid].get('mergedInto'): return pid
            pid = patients[pid]['mergedInto']
        return None
    links = {}
    for uid, user in users.items():
        if user.get('role') != 'Patient': continue
        pid = user.get('patientId')
        if not pid: issue('users/' + uid, 'missing-explicit-patient-link'); continue
        target = canonical(pid)
        if not target: issue('users/' + uid, 'missing-or-cyclic-patient-link'); continue
        links.setdefault(target, set()).add(uid)
        if patients[target].get('uid') != uid: issue('users/' + uid, 'identity-link-not-reciprocal')
    for pid, patient in patients.items():
        path = 'patients/' + pid
        if not canonical(pid): issue(path, 'missing-or-cyclic-merge-target')
        uid = patient.get('uid')
        if uid and (not isinstance(uid, str) or uid not in users or users[uid].get('role') != 'Patient' or canonical(users[uid].get('patientId')) != canonical(pid)):
            issue(path, 'patient-account-link-mismatch')
        if len(links.get(pid, set())) > 1: issue(path, 'multiple-protected-accounts')
        patch = {k: v for k, v in directory_fields(patient).items() if patient.get(k) != v}
        if patch: changes.append({'collection': 'patients', 'id': pid, 'beforeHash': fingerprint(patient), 'patch': patch})
    for collection in ('appointments', 'consultations', 'orders', 'medications', 'laboratory', 'laboratories'):
        for key, row in data.get(collection, {}).items():
            path = collection + '/' + key
            pid = row.get('patientId') or row.get('patient_id')
            target = canonical(pid)
            if not target: issue(path, 'missing-or-invalid-patient-reference')
            if row.get('patientId') and row.get('patient_id') and canonical(row['patientId']) != canonical(row['patient_id']):
                issue(path, 'conflicting-patient-aliases')
            for field, parent in (('consultationId', 'consultations'), ('appointmentId', 'appointments'), ('orderId', 'orders')):
                if not row.get(field): continue
                related = data.get(parent, {}).get(row[field]) if isinstance(row[field], str) else None
                if related is None: issue(path, 'missing-' + field)
                elif target and canonical(related.get('patientId') or related.get('patient_id')) != target:
                    issue(path, 'wrong-patient-' + field)
                elif row.get('doctorId') and related.get('doctorId') and row['doctorId'] != related['doctorId']:
                    issue(path, 'doctor-mismatch-' + field)
            if collection == 'appointments' and row.get('status') == 'completed' and row.get('bookingStatus') not in (None, 'completed'):
                issue(path, 'conflicting-completion-states')
            if collection == 'consultations' and row.get('status') == 'Finalized' and not isinstance(row.get('clinicalSnapshot'), dict):
                issue(path, 'legacy-signed-snapshot-review')
            if collection == 'orders' and row.get('resultId'):
                result = data.get('laboratory', {}).get(row['resultId']) if isinstance(row['resultId'], str) else None
                if not result or result.get('orderId') != key: issue(path, 'result-link-not-reciprocal')
            for field in ('fileUrl', 'pdfUrl', 'resultUrl'):
                url = row.get(field)
                if isinstance(url, str) and url.startswith('/api/v1/upload/'):
                    name = url.removeprefix('/api/v1/upload/')
                    metadata = data.get('uploaded_files', {}).get(name)
                    if not metadata: issue(path, 'attachment-metadata-missing')
                    elif metadata.get('patientId') and target and canonical(metadata['patientId']) != target:
                        issue(path, 'wrong-patient-attachment')
                    if filenames is not None and name not in filenames: issue(path, 'attachment-file-missing')
    for path, row in data.get('addenda', {}).items():
        if not isinstance(row.get('consultationId'), str) or row['consultationId'] not in data.get('consultations', {}):
            issue('addenda/' + path, 'missing-signed-parent')
    for collection, rows in data.items():
        parts = collection.split('/')
        if len(parts) == 3 and parts[0] == 'consultations' and parts[2] == 'addenda':
            parent = data.get('consultations', {}).get(parts[1], {})
            for key in rows:
                if parent.get('status') != 'Finalized': issue(collection + '/' + key, 'missing-signed-parent')
    for key, row in data.get('uploaded_files', {}).items():
        if row.get('state') == 'deleting':
            issue('uploaded_files/' + key, 'interrupted-upload-deletion')
        if row.get('state') == 'linked' and filenames is not None and key not in filenames:
            issue('uploaded_files/' + key, 'linked-attachment-file-missing')
        if row.get('state') == 'linked': continue
        if not row.get('expiresAt'):
            stamp = row.get('created_at')
            try:
                stamp = datetime.fromisoformat(stamp.replace('Z', '+00:00')) if isinstance(stamp, str) else stamp
                if not isinstance(stamp, datetime) or stamp.tzinfo is None: raise ValueError()
                changes.append({'collection': 'uploaded_files', 'id': key, 'beforeHash': fingerprint(row),
                                'patch': {'expiresAt': {'$utc': (stamp + timedelta(days=7)).astimezone(timezone.utc).isoformat()}}})
            except (ValueError, TypeError): issue('uploaded_files/' + key, 'legacy-expiry-review')
    return {'schemaVersion': 4, 'mode': 'proposal-only', 'counts': {c: len(r) for c, r in data.items()},
            'issues': issues, 'changes': changes, 'clinicalWrites': False,
            'scope': 'Offline export review; Auth, storage existence and deployed indexes need separate evidence'}


def apply_derived(db, change, review_id, rollback=False):
    """CAS and immutable preimage; a changed source is never silently overwritten."""
    collection, key = change['collection'], change['id']
    allowed = set(directory_fields({})) if collection == 'patients' else {'expiresAt'} if collection == 'uploaded_files' else set()
    if not allowed or set(change.get('patch', {})) - allowed or '/' in key:
        raise ClinicalError('Only reviewed derived directory/expiry fields can migrate')
    ref = db.collection(collection).document(key)
    checkpoint_id = fingerprint([review_id, collection, key])
    checkpoint = db.collection('migration_checkpoints').document(checkpoint_id)
    def mutate(tx):
        current, saved = read(ref, tx), read(checkpoint, tx)
        if not current.exists: raise ClinicalError('Migration source is missing', 409)
        row, prior = current.to_dict(), saved.to_dict() if saved.exists else {}
        if rollback:
            if prior.get('state') == 'rolled-back': return 'already-rolled-back'
            if prior.get('state') != 'applied' or fingerprint(row) != prior['afterHash']:
                raise ClinicalError('Record changed after migration; rollback requires a fresh review', 409)
            tx.set(ref, prior['before'])
            tx.update(checkpoint, {'state': 'rolled-back', 'rolledBackAt': firestore.SERVER_TIMESTAMP})
            result = 'rolled-back'
        else:
            if prior.get('state') == 'applied':
                if fingerprint(row) != prior['afterHash']: raise ClinicalError('Migrated record changed; re-review required', 409)
                return 'already-applied'
            if fingerprint(row) != change['beforeHash']: raise ClinicalError('Source changed since export', 409)
            patch = {k: datetime.fromisoformat(v['$utc']) if isinstance(v, dict) and set(v) == {'$utc'} else v for k, v in change['patch'].items()}
            tx.update(ref, patch)
            tx.set(checkpoint, {'state': 'applied', 'before': row, 'afterHash': fingerprint({**row, **patch}),
                                'resource': ref.path, 'reviewId': review_id, 'at': firestore.SERVER_TIMESTAMP})
            result = 'applied'
        tx.create(db.collection('auditLogs').document(), {'action': 'DERIVED_MIGRATION_' + result.upper(),
            'actorId': 'reviewed-migration', 'userId': 'reviewed-migration', 'resource': ref.path,
            'reviewId': review_id, 'timestamp': firestore.SERVER_TIMESTAMP})
        return result
    from services.clinical_contract import atomic
    return atomic(db, mutate)
