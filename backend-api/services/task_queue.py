"""Firestore leased calculations. Claims and completion are token fenced.

Only side-effect-free AI calculations are retryable. Signing remains a separate
idempotent clinical command. Payloads are private and never returned by polling.
"""
import json
import uuid
import hashlib
import re
from datetime import datetime, timezone, timedelta
from google.cloud.firestore_v1.base_query import FieldFilter
from services.clinical_contract import atomic, read, ClinicalError

KINDS = {'correlate', 'suggest', 'lab-read'}
MAX_ATTEMPTS = 3
RETRY_STEP_SECONDS = 5  # a failed job is due again after this many seconds x attempts
LEASE_SECONDS = 120
LAB_READ_LEASE_SECONDS = 660  # longer than the worker's time limit for one report

class DurableTaskQueue:
    def __init__(self, db):
        self.db = db
        self._recovery_first = True

    def submit(self, kind, args, owner_id, patient_id, now=None, request_id=None):
        now = now or datetime.now(timezone.utc)
        if kind not in KINDS or not owner_id or not patient_id:
            raise ValueError('A registered task, owner and patient are required')
        if not isinstance(args, (list, tuple)):
            raise ValueError('Task arguments must be positional')
        if len(json.dumps(args, default=str).encode()) > 700000:
            raise ClinicalError('The task context is too large', 413)
        if request_id is not None and (not isinstance(request_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', request_id)):
            raise ClinicalError('Invalid analysis request key', 400)
        fingerprint = hashlib.sha256(json.dumps(args, sort_keys=True, default=str).encode()).hexdigest()
        key = hashlib.sha256(json.dumps([owner_id, patient_id, kind, request_id]).encode()).hexdigest() if request_id else uuid.uuid4().hex
        ref = self.db.collection('tasks').document(key)
        payload = self.db.collection('task_payloads').document(ref.id)
        def create(tx):
            if request_id:
                existing = read(ref, tx)
                if existing.exists:
                    row = existing.to_dict()
                    if row.get('inputFingerprint') != fingerprint or row.get('expiresAt', now) <= now:
                        raise ClinicalError('Analysis context changed or expired. Run a new analysis.', 409)
                    return
            # Firestore forbids an array directly inside an array. Correlation
            # arguments include a history list, so store positions in a map.
            tx.create(payload, {'schemaVersion': 4, 'args': {str(i): value for i, value in enumerate(args)},
                                'expiresAt': now + timedelta(days=7)})
            tx.create(ref, {'schemaVersion': 3, 'kind': kind, 'ownerId': owner_id, 'patientId': patient_id,
                'status': 'PENDING', 'attempts': 0, 'availableAt': now, 'leaseUntil': None, 'leaseId': None,
                'created_at': now, 'updated_at': now, 'expiresAt': now + timedelta(days=7), 'result': None, 'error': None,
                'inputFingerprint': fingerprint})
        atomic(self.db, create)
        from services.worker_wake import notify
        notify()  # start now instead of at the worker's next idle poll
        return ref.id

    def candidates(self, now=None, limit=4):
        now = now or datetime.now(timezone.utc)
        tasks = self.db.collection('tasks')
        pending = tasks.where(filter=FieldFilter('status', '==', 'PENDING')).where(filter=FieldFilter('availableAt', '<=', now)).order_by('availableAt').limit(limit)
        abandoned = tasks.where(filter=FieldFilter('status', '==', 'RUNNING')).where(filter=FieldFilter('leaseUntil', '<=', now)).order_by('leaseUntil').limit(limit)
        # Workers take one candidate. Alternation prevents either a steady new
        # backlog or a stream of expired leases from starving the other class.
        groups = [[doc.id for doc in query.stream()] for query in (pending, abandoned)]
        if self._recovery_first: groups.reverse()
        self._recovery_first = not self._recovery_first
        result = []
        for i in range(max(map(len, groups), default=0)):
            for group in groups:
                if i < len(group) and group[i] not in result: result.append(group[i])
        return result

    def claim(self, task_id, now=None):
        now = now or datetime.now(timezone.utc)
        ref = self.db.collection('tasks').document(task_id)
        payload_ref = self.db.collection('task_payloads').document(task_id)
        token = uuid.uuid4().hex
        def claim(tx):
            snap, payload = read(ref, tx), read(payload_ref, tx)
            if not snap.exists: return None
            row = snap.to_dict()
            from services.document_processing import report_for_task, current_read, processing_change
            report_ref, report = report_for_task(self.db, tx, row)
            eligible = (row.get('status') == 'PENDING' and row.get('availableAt', now) <= now) or (
                row.get('status') == 'RUNNING' and row.get('leaseUntil') is not None and row['leaseUntil'] <= now)
            if not eligible: return None
            if row.get('expiresAt', now) <= now or row.get('attempts', 0) >= MAX_ATTEMPTS or not payload.exists or row.get('kind') not in KINDS:
                processing_change(self.db, tx, report_ref, report, row, 'failed', 'Document reading could not complete. The original remains available.')
                tx.update(ref, {'status': 'FAILED', 'error': 'Task expired or exhausted recovery attempts. Submit a new request.',
                                'updated_at': now, 'leaseUntil': None})
                return None
            if row.get('kind') == 'lab-read' and not current_read(row, report):
                tx.update(ref, {'status':'SUCCESS', 'result':None, 'leaseUntil':None, 'updated_at':now})
                return None
            args = payload.to_dict().get('args')
            if isinstance(args, dict) and set(args) == {str(i) for i in range(len(args))}:
                args = [args[str(i)] for i in range(len(args))]
            # Existing flat-list suggestion payloads remain recoverable.
            if not isinstance(args, list):
                processing_change(self.db, tx, report_ref, report, row, 'failed', 'Document reading could not complete. The original remains available.')
                tx.update(ref, {'status': 'FAILED', 'error': 'Task arguments are unavailable. Submit a new request.',
                                'updated_at': now, 'leaseUntil': None})
                return None
            if row.get('kind') == 'lab-read' and args != [report.get('filename')]:
                processing_change(self.db, tx, report_ref, report, row, 'failed', 'The source document could not be confirmed.')
                tx.update(ref, {'status':'FAILED', 'error':'Invalid document source', 'leaseUntil':None, 'updated_at':now})
                return None
            if row.get('kind')=='lab-read':
                from services.upload_clearance import require_clean
                require_clean(self.db,report['filename'],tx)
            processing_change(self.db, tx, report_ref, report, row, 'reading')
            lease_seconds = LAB_READ_LEASE_SECONDS if row.get('kind') == 'lab-read' else LEASE_SECONDS
            tx.update(ref, {'status': 'RUNNING', 'leaseId': token, 'leaseUntil': now + timedelta(seconds=lease_seconds),
                            'attempts': row.get('attempts', 0) + 1, 'updated_at': now})
            return {**row, 'id': task_id, 'leaseId': token, 'attempts': row.get('attempts', 0) + 1, 'args': args}
        return atomic(self.db, claim)

    def finish(self, job, result=None, failed=False, now=None):
        now = now or datetime.now(timezone.utc)
        ref = self.db.collection('tasks').document(job['id'])
        if not failed and len(json.dumps(result, default=str).encode()) > 700000:
            failed = True
        if job.get('kind') == 'lab-read' and not failed:
            try:
                from services.lab_results import observations
                if not isinstance(result, dict) or result.get('processingState') not in ('extracted','partially-extracted') or not isinstance(result.get('ocrProvenance'), dict):
                    raise ClinicalError('Invalid OCR result')
                observations(result.get('biomarkers'))
            except (ClinicalError, TypeError, ValueError):
                failed = True
        def finish(tx):
            snap = read(ref, tx)
            row = snap.to_dict() if snap.exists else {}
            if row.get('status') != 'RUNNING' or row.get('leaseId') != job['leaseId'] or row.get('leaseUntil', now) <= now:
                return False
            from services.document_processing import report_for_task, processing_change, publish_read
            report_ref, report = report_for_task(self.db, tx, row)
            if row.get('kind')=='lab-read' and not failed:
                from services.upload_clearance import require_clean
                require_clean(self.db,report['filename'],tx)
            retry = failed and row['attempts'] < MAX_ATTEMPTS
            if row.get('kind') == 'lab-read':
                if failed:
                    processing_change(self.db, tx, report_ref, report, row, 'queued' if retry else 'failed',
                                      'Reading will retry automatically.' if retry else 'Document reading could not complete. The original remains available.')
                else:
                    publish_read(tx, report_ref, report, row, result, db=self.db)
            tx.update(ref, {'status': 'PENDING' if retry else ('FAILED' if failed else 'SUCCESS'),
                'result': None if failed or row.get('kind') == 'lab-read' else result, 'error': 'Task execution failed. Retry is pending.' if retry else ('Task execution failed. Submit a new request.' if failed else None),
                'availableAt': now + timedelta(seconds=RETRY_STEP_SECONDS * row['attempts']), 'leaseUntil': None, 'leaseId': None, 'updated_at': now})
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
                from services.document_processing import report_for_task, processing_change
                report_ref, report = report_for_task(self.db, tx, row)
                if row.get('status') in ('PENDING','RUNNING'):
                    processing_change(self.db, tx, report_ref, report, row, 'failed', 'Document reading expired. Retry reading or request a clearer original.')
                tx.delete(snap.reference)
                tx.delete(self.db.collection('task_payloads').document(snap.id))
                return True
            count += bool(atomic(self.db, remove))
        return count
