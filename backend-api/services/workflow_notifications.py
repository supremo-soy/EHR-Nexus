"""Transactional routing jobs; authorized recipient delivery happens after commit."""
import hashlib
import time
from datetime import datetime, timezone, timedelta
from typing import NamedTuple
from firebase_admin import firestore
from services.clinical_contract import atomic, read

COLLECTION = 'workflow_notification_jobs'


class DeliveryJob(NamedTuple):
    collection: str
    key: str
    data: dict


def prepare(kind, row, key, revision, event, actor_id=None):
    scope = {field: row.get(field) for field in ('patientId', 'assignedDoctorId', 'orderId', 'consultationId', 'type', 'dueDate', 'processingGeneration')}
    identity = f'{kind}:{key}:{revision}:{scope.get("processingGeneration", 0)}:{event}'
    return [DeliveryJob(COLLECTION, hashlib.sha256(identity.encode()).hexdigest(), {
        'kind': kind, 'resourceId': key, 'revision': revision, 'scope': scope, 'event': event,
        'actorId': actor_id, 'state': 'pending', 'stage': 0, 'cursor': None,
        'nextAttemptAt': datetime.now(timezone.utc), 'createdAt': firestore.SERVER_TIMESTAMP, 'failures': 0})]


def write_plan(db, tx, plan):
    for item in plan:
        if isinstance(item, DeliveryJob):
            tx.create(db.collection(item.collection).document(item.key), item.data)
        else:
            key, value = item
            tx.create(db.collection('notifications').document(key), value)
    # Wake the worker so the bell message appears now, not at its next idle poll.
    from services.worker_wake import notify
    notify()


def context(db, tx, job):
    from services.patient_identity import retained_patient_context, record_ids
    from services.document_notifications import account_key
    collection = {'request': 'requests', 'order': 'orders'}.get(job['kind'], 'laboratory')
    snap = read(db.collection(collection).document(job['resourceId']), tx)
    if not snap.exists:
        return None
    current, scope = snap.to_dict(), job['scope']
    aliases, accounts, doctors = set(), set(), set()
    if scope.get('patientId') and not (job['kind'] == 'document' and job['event'] == 'reading-failed'):
        pid, patient, active = retained_patient_context(db, scope['patientId'], tx)
        if active:
            aliases = record_ids(db, pid, tx, allow_archived=True)
            # If an unassigned document was later assigned elsewhere, the old
            # event never acquires the new patient's notification permission.
            if current.get('patientId') not in aliases:
                aliases = set()
            if aliases:
                accounts.add(pid)
                if account_key(patient.get('uid')):
                    accounts.add(patient['uid'])
                if job['kind'] == 'document' and job['event'] == 'submitted':
                    for field in ('assignedDoctorId', 'doctorId'):
                        if account_key(patient.get(field)):
                            doctors.add(patient[field])
                    for name, field in (('orders', 'orderId'), ('consultations', 'consultationId')):
                        key = scope.get(field)
                        if account_key(key):
                            linked = read(db.collection(name).document(key), tx).to_dict() or {}
                            if linked.get('patientId') in aliases and account_key(linked.get('doctorId')):
                                doctors.add(linked['doctorId'])
    if job['kind'] == 'request' and job['event'] in ('prepare', 'generate', 'return', 'due'):
        doctor = scope.get('assignedDoctorId')
        if account_key(doctor) and current.get('assignedDoctorId') == doctor:
            doctors.add(doctor)
    staff = job['kind'] == 'request' or job['event'] in ('submitted', 'reading-failed')
    return aliases, accounts, doctors, staff


def notice(job, role, uid):
    key, revision, scope, event = job['resourceId'], job['revision'], job['scope'], job['event']
    if job['kind'] == 'order':
        # Doctor's orders reach the patient only; the notice never names the medicine or test.
        title, message = {'issued': ("New doctor's orders", "Your doctor issued new orders or a prescription. Open Doctor's Orders to see them."),
                          'cancelled': ("Doctor's order cancelled", "An order from your doctor was cancelled. Open Doctor's Orders for details.")}.get(
                              event, ("Doctor's orders updated", "Open Doctor's Orders to see the latest."))
        identity = f'order:{key}:{event}:{revision}:{uid}'
        value = {'title': title, 'message': message, 'href': '/patient/orders', 'kind': 'doctor-order', 'category': 'orders',
                 'event': event, 'orderId': key, 'orderRevision': revision}
    elif job['kind'] == 'request':
        messages = {'create': 'Request received for review.', 'start': 'Request is being processed.',
            'prepare': 'Document prepared for the next review step.', 'generate': 'Document draft prepared for review.',
            'recover': 'Unavailable document returned to preparation. A new document is required.',
            'reopen': 'Request reopened for preparation with a new reviewing doctor.',
            'approve': 'Signed document approved. Awaiting front-desk release.', 'return': 'Document returned for changes.',
            'decline': 'Request declined. Open its history for the reason.', 'release': 'Document released and available to download.',
            'due': f'Target date updated to {scope.get("dueDate", "")}. Please check request history.'}
        document = scope.get('type') if scope.get('type') in ('Medical Records', 'Lab Report', 'Medical Certificate', 'Referral Letter') else 'Document'
        paths = {'Secretary': '/secretary/requests', 'Administrator': '/admin/requests', 'Doctor': '/dashboard/requests', 'Patient': '/patient/records'}
        identity = f'{key}:{revision}:{uid}'
        value = {'title': 'Document request update', 'message': f'{document}: {messages.get(event, "Request updated.")}',
                 'href': paths[role], 'requestId': key, 'requestRevision': revision, 'kind': 'record-request'}
    else:
        from services.document_notifications import PATHS
        messages = {
            'submitted': ('Document received', 'Your uploaded document is available to the clinic.', 'A document is available for review.'),
            'reviewed': ('Document reviewed', 'Your document was reviewed. Open it to check its status.', ''),
            'verified': ('Document review updated', 'Your document review was updated. Open it to see its current status.', ''),
            'replacement-requested': ('Replacement document requested', 'The clinic requested a clearer or corrected document. Open the document for the reason.', ''),
            'reading-failed': ('Document reading needs attention', '', 'Automatic reading could not finish. The original remains available in document intake.'),
        }
        title, patient_message, staff_message = messages[event]
        generation = scope.get('processingGeneration') or 0
        identity = f'document:{key}:{event}:{revision}:{generation}:{uid}'
        value = {'title': title, 'message': patient_message if role == 'Patient' else staff_message,
                 'href': PATHS[role], 'kind': 'uploaded-document', 'category': 'documents', 'event': event,
                 'documentId': key, 'documentRevision': revision}
    return hashlib.sha256(identity.encode()).hexdigest(), {**value, 'recipientId': uid, 'read': False, 'timestamp': firestore.SERVER_TIMESTAMP}


def deliver_page(db, job_id, page_size=25):
    if type(page_size) is not int or not 1 <= page_size <= 100:
        raise ValueError('Invalid notification page size')
    ref = db.collection(COLLECTION).document(job_id)
    def deliver(tx):
        stamp = datetime.now(timezone.utc)
        job = read(ref, tx).to_dict() or {}
        if job.get('state') != 'pending' or job.get('nextAttemptAt', stamp) > stamp:
            return False
        resolved = context(db, tx, job)
        if resolved is None:
            finished = {**job, 'state': 'complete', 'lastError': None, 'updatedAt': stamp}
            finished.pop('nextAttemptAt', None)
            tx.set(ref, finished)
            return True
        aliases, accounts, doctors, staff = resolved
        stages = job.get('stages')
        if stages is None:
            stages = [{'kind': 'direct', 'ids': sorted(accounts | doctors)}]
            stages += [{'kind': 'patient', 'patientId': alias} for alias in sorted(aliases)]
            if staff:
                stages += [{'kind': 'staff', 'role': role} for role in ('Secretary', 'Administrator')]
        index = job.get('stage', 0)
        stage = stages[index]
        if stage['kind'] == 'direct':
            offset = job.get('cursor') or 0
            ids = stage['ids'][offset:offset + page_size]
            candidates = [(uid, read(db.collection('users').document(uid), tx)) for uid in ids]
            more = offset + len(ids) < len(stage['ids'])
            cursor = offset + len(ids) if more else None
        else:
            field, value = ('patientId', stage['patientId']) if stage['kind'] == 'patient' else ('role', stage['role'])
            query = db.collection('users').where(field, '==', value).order_by('__name__')
            if job.get('cursor'):
                query = query.start_after({'__name__': db.collection('users').document(job['cursor'])})
            docs = list(query.limit(page_size + 1).stream(transaction=tx))
            candidates = [(doc.id, doc) for doc in docs[:page_size]]
            more = len(docs) > page_size
            cursor = candidates[-1][0] if more else None
        pending = []
        for uid, snapshot in candidates:
            profile = snapshot.to_dict() or {}
            role = profile.get('role')
            if profile.get('isActive', True) is not True or profile.get('pendingInvitationId'):
                continue
            if job['kind'] == 'document' and uid == job.get('actorId') and role != 'Patient':
                continue
            allowed = ((role == 'Patient' and bool(aliases) and (profile.get('patientId') in aliases
                        or uid in accounts and profile.get('patientId') in (None, '')))
                       or role == 'Doctor' and uid in doctors
                       or staff and role in ('Secretary', 'Administrator'))
            if allowed:
                key, row = notice(job, role, uid)
                notice_ref = db.collection('notifications').document(key)
                if not read(notice_ref, tx).exists:
                    pending.append((notice_ref, row))
        for notice_ref, row in pending:
            tx.create(notice_ref, row)
        next_stage = index if more else index + 1
        complete = next_stage >= len(stages)
        progress = {**job, 'stages': stages, 'stage': next_stage, 'cursor': cursor,
                    'state': 'complete' if complete else 'pending', 'updatedAt': stamp, 'lastError': None}
        if complete:
            progress.pop('nextAttemptAt', None)
        else:
            progress['nextAttemptAt'] = stamp
        tx.set(ref, progress)
        return True
    return atomic(db, deliver)


def process_pending_notifications(db, limit=5, budget_seconds=10):
    deadline = time.monotonic() + budget_seconds
    query = db.collection(COLLECTION).where('nextAttemptAt', '<=', datetime.now(timezone.utc)).order_by('nextAttemptAt')
    found = 0  # due jobs found; the worker slows down when none are
    for snap in query.limit(limit).stream():
        found += 1
        if time.monotonic() >= deadline:
            break
        try:
            # Finish every recipient stage of this job now instead of one stage per worker cycle.
            while time.monotonic() < deadline and deliver_page(db, snap.id):
                pass
        except Exception:
            ref = db.collection(COLLECTION).document(snap.id)
            def defer(tx):
                row = read(ref, tx).to_dict() or {}
                if row.get('state') == 'pending':
                    tx.update(ref, {'nextAttemptAt': datetime.now(timezone.utc) + timedelta(seconds=30),
                        'failures': row.get('failures', 0) + 1, 'lastError': 'Delivery unavailable; retry scheduled'})
            try:
                atomic(db, defer)
            except Exception:
                pass
            import logging
            logging.getLogger('operations').warning('workflow_notice_delivery_retry')
    return found
