"""Firestore leased calculations. Claims and completion are token fenced.

Only side-effect-free AI calculations are retryable. Signing remains a separate
idempotent clinical command. Payloads are private and never returned by polling.
"""
import json
import uuid
from datetime import datetime, timezone, timedelta
from google.cloud.firestore_v1.base_query import FieldFilter
from services.clinical_contract import atomic, read, ClinicalError

KINDS = {'correlate', 'suggest'}
MAX_ATTEMPTS = 3
LEASE_SECONDS = 120

class DurableTaskQueue:
    def __init__(self, db): self.db = db

    def submit(self, kind, args, owner_id, patient_id, now=None):
        now = now or datetime.now(timezone.utc)
        if kind not in KINDS or not owner_id or not patient_id:
            raise ValueError('A registered task, owner and patient are required')
        if not isinstance(args, (list, tuple)):
            raise ValueError('Task arguments must be positional')
        if len(json.dumps(args, default=str).encode()) > 700000:
            raise ClinicalError('The task context is too large', 413)
        ref = self.db.collection('tasks').document(uuid.uuid4().hex)
        payload = self.db.collection('task_payloads').document(ref.id)
        def create(tx):
            # Firestore forbids an array directly inside an array. Correlation
            # arguments include a history list, so store positions in a map.
            tx.create(payload, {'schemaVersion': 4, 'args': {str(i): value for i, value in enumerate(args)},
                                'expiresAt': now + timedelta(days=7)})
            tx.create(ref, {'schemaVersion': 3, 'kind': kind, 'ownerId': owner_id, 'patientId': patient_id,
                'status': 'PENDING', 'attempts': 0, 'availableAt': now, 'leaseUntil': None, 'leaseId': None,
                'created_at': now, 'updated_at': now, 'expiresAt': now + timedelta(days=7), 'result': None, 'error': None})
        atomic(self.db, create)
        return ref.id

    def candidates(self, now=None, limit=4):
        now = now or datetime.now(timezone.utc)
        tasks = self.db.collection('tasks')
        pending = tasks.where(filter=FieldFilter('status', '==', 'PENDING')).where(filter=FieldFilter('availableAt', '<=', now)).order_by('availableAt').limit(limit)
        abandoned = tasks.where(filter=FieldFilter('status', '==', 'RUNNING')).where(filter=FieldFilter('leaseUntil', '<=', now)).order_by('leaseUntil').limit(limit)
        return list(dict.fromkeys(doc.id for query in (pending, abandoned) for doc in query.stream()))

    def claim(self, task_id, now=None):
        now = now or datetime.now(timezone.utc)
        ref = self.db.collection('tasks').document(task_id)
        payload_ref = self.db.collection('task_payloads').document(task_id)
        token = uuid.uuid4().hex
        def claim(tx):
            snap, payload = read(ref, tx), read(payload_ref, tx)
            if not snap.exists: return None
            row = snap.to_dict()
            eligible = (row.get('status') == 'PENDING' and row.get('availableAt', now) <= now) or (
                row.get('status') == 'RUNNING' and row.get('leaseUntil') is not None and row['leaseUntil'] <= now)
            if not eligible: return None
            if row.get('expiresAt', now) <= now or row.get('attempts', 0) >= MAX_ATTEMPTS or not payload.exists or row.get('kind') not in KINDS:
                tx.update(ref, {'status': 'FAILED', 'error': 'Task expired or exhausted recovery attempts. Submit a new request.',
                                'updated_at': now, 'leaseUntil': None})
                return None
            args = payload.to_dict().get('args')
            if isinstance(args, dict) and set(args) == {str(i) for i in range(len(args))}:
                args = [args[str(i)] for i in range(len(args))]
            # Existing flat-list suggestion payloads remain recoverable.
            if not isinstance(args, list):
                tx.update(ref, {'status': 'FAILED', 'error': 'Task arguments are unavailable. Submit a new request.',
                                'updated_at': now, 'leaseUntil': None})
                return None
            tx.update(ref, {'status': 'RUNNING', 'leaseId': token, 'leaseUntil': now + timedelta(seconds=LEASE_SECONDS),
                            'attempts': row.get('attempts', 0) + 1, 'updated_at': now})
            return {**row, 'id': task_id, 'leaseId': token, 'attempts': row.get('attempts', 0) + 1, 'args': args}
        return atomic(self.db, claim)

    def finish(self, job, result=None, failed=False, now=None):
        now = now or datetime.now(timezone.utc)
        ref = self.db.collection('tasks').document(job['id'])
        if not failed and len(json.dumps(result, default=str).encode()) > 700000:
            failed = True
        def finish(tx):
            snap = read(ref, tx)
            row = snap.to_dict() if snap.exists else {}
            if row.get('status') != 'RUNNING' or row.get('leaseId') != job['leaseId'] or row.get('leaseUntil', now) <= now:
                return False
            retry = failed and row['attempts'] < MAX_ATTEMPTS
            tx.update(ref, {'status': 'PENDING' if retry else ('FAILED' if failed else 'SUCCESS'),
                'result': None if failed else result, 'error': 'Task execution failed. Retry is pending.' if retry else ('Task execution failed. Submit a new request.' if failed else None),
                'availableAt': now + timedelta(seconds=5 * row['attempts']), 'leaseUntil': None, 'leaseId': None, 'updated_at': now})
            return True
        return atomic(self.db, finish)

    def purge_expired(self, now=None, limit=100):
        now = now or datetime.now(timezone.utc)
        count = 0
        for snap in self.db.collection('tasks').where(filter=FieldFilter('expiresAt', '<=', now)).order_by('expiresAt').limit(limit).stream():
            def remove(tx):
                current = read(snap.reference, tx)
                row = current.to_dict() if current.exists else {}
                if row.get('expiresAt', now) > now or (row.get('status') == 'RUNNING' and row.get('leaseUntil', now) > now): return False
                tx.delete(snap.reference)
                tx.delete(self.db.collection('task_payloads').document(snap.id))
                return True
            count += bool(atomic(self.db, remove))
        return count
