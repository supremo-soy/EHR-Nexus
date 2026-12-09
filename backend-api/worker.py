"""Durable calculation and document worker with bounded child execution.

Scale worker replicas for bounded concurrency. Kill/restart leaves a recoverable
lease; stale workers cannot publish results. OCR only writes unverified drafts.
"""
import logging
import multiprocessing as mp
import os
import time
import threading
from datetime import datetime, timezone
from google.api_core import exceptions

def failure_details(error, stage='queue_poll'):
    """Classify provider failures without logging their potentially private text."""
    if isinstance(error, exceptions.FailedPrecondition) and 'index' in str(error).lower():
        indexes = {
            'queue_poll': 'tasks status+availableAt and status+leaseUntil',
            'claim': 'tasks status+availableAt and status+leaseUntil',
            'payment_reservation_expiry': 'appointments status+expiryCheckAt',
            'payment_refund_processing': 'appointment_refunds state+nextPollAt',
            'payment_checkout_recovery': 'appointment_payment_attempts state+nextCheckAt',
            'payment_daily_reconciliation': 'appointments paymentVersion+document ID',
        }
        target = indexes.get(stage)
        instruction = (f'Create or enable the {target} index(es) from firestore.indexes.json.' if target
                       else 'Check the failed stage against the indexes in firestore.indexes.json.')
        if stage == 'payment_notification_delivery':
            instruction = 'Check that single-field indexing for appointment_notification_jobs nextAttemptAt is enabled in Firestore.'
        if stage == 'cleanup':
            instruction = 'Check that single-field indexing for tasks expiresAt is enabled in Firestore.'
        return 'missing_index', instruction + ' Wait until Enabled; the worker retries automatically in 30 seconds.'
    if isinstance(error, exceptions.PermissionDenied):
        return 'permission_denied', 'Check Firestore IAM for the configured server credential.'
    if isinstance(error, exceptions.Unauthenticated):
        return 'unauthenticated', 'Check the configured server credential and its expiry.'
    if isinstance(error, (exceptions.ServiceUnavailable, exceptions.DeadlineExceeded)):
        return 'database_unavailable', 'Check network connectivity and Firestore availability.'
    return 'unexpected_failure', 'Inspect the failed stage and exception type; no task payload is logged.'

# Waiting jobs looked at before choosing the next one, and the time allowed for a multi-page report.
QUEUE_LOOKAHEAD = 12
LAB_READ_SECONDS = 600

def calculate(connection, kind, args):
    try:
        if kind == 'lab-read':
            from services.document_processing import read_saved_document
            function = read_saved_document
        else:
            from ai_engine import AIEngine
            function = {'correlate': AIEngine.correlate_diagnostics, 'suggest': AIEngine.generate_suggestion}[kind]
        connection.send((True, function(*args)))
    except Exception as error:
        logging.warning('calculation_failed kind=%s exception_type=%s', kind, type(error).__name__)
        connection.send((False, None))
    finally:
        connection.close()

def execute(job, timeout=90, heartbeat=None):
    args=job['args']
    if job['kind']=='lab-read':
        from firebase_admin import firestore
        from services.upload_clearance import require_clean
        args=[args[0],require_clean(firestore.client(),args[0])]
    context = mp.get_context('spawn')
    reader, writer = context.Pipe(duplex=False)
    child = context.Process(target=calculate, args=(writer, job['kind'], args))
    started = False
    try:
        child.start(); started = True
        writer.close()
        deadline = time.monotonic() + timeout
        while True:
            remaining = max(0, deadline - time.monotonic())
            if reader.poll(min(remaining, 30) if heartbeat else remaining):
                return reader.recv()
            if time.monotonic() >= deadline:
                return False, None
            if heartbeat:
                try:
                    heartbeat()
                except Exception as error:
                    logging.warning('worker_job_heartbeat_failed error_type=%s', type(error).__name__)
    except (EOFError, OSError) as error:
        logging.warning('worker_child_communication_failed exception_type=%s', type(error).__name__)
        return False, None
    finally:
        if started:
            if child.is_alive(): child.terminate()
            child.join(timeout=5)
            if child.is_alive(): child.kill(); child.join()
            child.close()
        writer.close(); reader.close()


def found_work(result):
    """True when a maintenance step reports that it found due items (a positive count)."""
    return result is True or (isinstance(result, (int, float)) and not isinstance(result, bool) and result > 0)


def idle_backoff(delay, busy, base, ceiling):
    """Firestore read budget: every query costs at least one read even when nothing is due.
    Stay at the base interval while there is work; double the wait while idle, up to ceiling."""
    return base if busy else min(ceiling, delay * 2)


def payment_loop(db, worker_id, stop=None, base=60, ceiling=600):
    """Independent bounded maintenance; OCR never occupies this execution lane."""
    stop = stop or threading.Event()
    last_failures = {}
    completed_reconciliation_day = None
    subscription_day, subscription_failed = None, False
    delay = base
    from services.clinical_contract import CLINIC_TZ
    from services.appointment_payments import expire_due_reservations
    from services.payment_operations import process_pending_refunds
    from services.payment_reconciliation import process_pending_checkouts, daily_reconciliation
    while not stop.is_set():
        busy = False
        if os.getenv('MAINTENANCE_MODE') != 'true':
            healthy = True
            # A failure in expiry must not starve refund reconciliation.
            for stage, operation in (('payment_reservation_expiry', expire_due_reservations),
                                     ('payment_refund_processing', process_pending_refunds),
                                     ('payment_checkout_recovery', process_pending_checkouts),
                                     ('payment_daily_reconciliation', daily_reconciliation),
                                     ):
                try:
                    if stage == 'payment_daily_reconciliation':
                        today = datetime.now(CLINIC_TZ).date()
                        if completed_reconciliation_day == today:
                            continue
                        result = operation(db)
                        # Busy only while today's reconciliation is still in progress.
                        busy = result.get('state') not in ('complete', 'configuration_required', 'already_running_or_complete') or busy
                        if result.get('state') == 'complete':
                            completed_reconciliation_day = today
                    else:
                        busy = found_work(operation(db)) or busy
                    if last_failures.pop(stage, None): logging.info('payment_stage_recovered stage=%s', stage)
                except Exception as error:
                    healthy = False
                    cause, instruction = failure_details(error, stage)
                    signature = (type(error).__name__, cause)
                    if last_failures.get(stage) != signature:
                        logging.error('payment_cycle_failed stage=%s error_type=%s cause=%s next_retry_seconds=60 instruction=%s',
                                      stage, type(error).__name__, cause, instruction)
                    last_failures[stage] = signature
            # Subscription reminders once a day, after a healthy cycle. A failure here never slows payment maintenance.
            today = datetime.now(CLINIC_TZ).date()
            if healthy and subscription_day != today:
                try:
                    from services.subscriptions import daily_maintenance
                    daily_maintenance(db)
                    subscription_day, subscription_failed = today, False
                except Exception as error:
                    if not subscription_failed:
                        logging.error('subscription_maintenance_failed error_type=%s', type(error).__name__)
                    subscription_failed = True
            if healthy:
                try: db.collection('payment_worker_heartbeats').document(worker_id).set({'at': datetime.now(timezone.utc)})
                except Exception: logging.warning('payment_heartbeat_failed')
            if not healthy: busy = True  # retry failures at the base interval
        delay = idle_backoff(delay, busy, base, ceiling)
        stop.wait(delay)


WAKE_FOLLOW_UP = 2


def notification_loop(db, stop, interval=60, ceiling=300, wake=None):
    """Deliver in-app notifications promptly; separate from the 60-second payment maintenance cycle.

    Saving a notification sends the wake signal (services.worker_wake), so delivery starts at once
    even after an idle stretch. The signal can arrive before the saving transaction commits, so one
    quick follow-up poll runs WAKE_FOLLOW_UP seconds later; then the earlier idle pace resumes."""
    from services.appointment_notification_outbox import process_pending_notifications
    from services.workflow_notifications import process_pending_notifications as process_workflow_notifications
    from services.worker_wake import wait
    failing = set()
    delay = interval
    woken, resume = False, None
    while not stop.is_set():
        busy = False
        if os.getenv('MAINTENANCE_MODE') != 'true':
            for stage, operation in (('payment_notification_delivery', process_pending_notifications),
                                     ('workflow_notification_delivery', process_workflow_notifications)):
                try:
                    busy = found_work(operation(db, limit=20)) or busy
                    if stage in failing:
                        failing.discard(stage); logging.info('notification_stage_recovered stage=%s', stage)
                except Exception as error:
                    if stage not in failing:
                        failing.add(stage)
                        logging.error('notification_cycle_failed stage=%s error_type=%s next_retry_seconds=%s', stage, type(error).__name__, interval)
        if woken:
            woken, pause = False, WAKE_FOLLOW_UP
        else:
            if resume is not None:
                delay, resume = resume, None
            delay = idle_backoff(delay, busy or bool(failing), interval, ceiling)
            pause = delay
        if wait(wake, stop, pause):
            woken = True
            if resume is None:
                resume = delay


def start_notification_worker(db, wake=None):
    stop = threading.Event()
    threading.Thread(target=notification_loop, args=(db, stop), kwargs={'wake': wake}, daemon=True, name='notification-delivery').start()
    return stop


def start_payment_worker(db, worker_id):
    stop = threading.Event()
    thread = threading.Thread(target=payment_loop, args=(db, worker_id, stop), daemon=True, name='payment-maintenance')
    thread.start()
    return stop


def start_recovery_worker(db, wake=None):
    from services.password_recovery import process_pending_delivery
    from services.worker_wake import wait

    def run():
        failed = False
        delay = 5
        while True:
            if os.getenv('MAINTENANCE_MODE') != 'true':
                try:
                    found_work = process_pending_delivery(db)
                    failed = False
                    # A new request wakes this loop at once; idle polling is only a safety net.
                    delay = 5 if found_work else min(600, delay * 2)
                except Exception as error:
                    if not failed:
                        logging.warning('password_recovery_worker_failed error_type=%s', type(error).__name__)
                    failed = True
            if wait(wake, None, 60 if failed else delay):
                delay = 5

    threading.Thread(target=run, daemon=True, name='password-recovery-delivery').start()


def main():
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from clinical_core.runtime_secrets import load_local_environment
    load_local_environment(Path(__file__).parent)
    from services.payment_setup import validate_payment_environment
    validate_payment_environment()
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    from services.task_queue import DurableTaskQueue, MAX_ATTEMPTS, RETRY_STEP_SECONDS
    db, worker_id = firestore.client(), os.getenv('WORKER_ID', 'worker-' + str(os.getpid()))
    queue = DurableTaskQueue(db)
    logging.basicConfig(level=logging.INFO)
    logging.info('worker_started; connecting to the durable calculation and document queue')
    from services import worker_wake
    listener = worker_wake.start_listener()
    queue_wake = listener.event() if listener else None
    start_payment_worker(db, worker_id)
    start_notification_worker(db, wake=listener.event() if listener else None)
    start_recovery_worker(db, wake=listener.event() if listener else None)
    from services.upload_clearance import start_scan_worker
    start_scan_worker(db, wake=listener.event() if listener else None)
    last_cleanup = 0
    last_failure = None
    announced_ready = False
    idle_delay = 2
    last_heartbeat = None
    retry_at = None  # when a failed job becomes due again; the worker wakes for it instead of waiting out idle_delay

    def heartbeat():
        nonlocal last_heartbeat
        now = time.monotonic()
        if last_heartbeat is None or now - last_heartbeat >= 60:
            db.collection('worker_heartbeats').document(worker_id).set(
                {'at': datetime.now(timezone.utc)}, timeout=5, retry=None)
            last_heartbeat = now

    while True:
        stage = 'queue_poll'
        try:
            if os.getenv('MAINTENANCE_MODE') == 'true':
                time.sleep(2)
                continue
            # A batch of lab reports must not hold up a doctor's AI request: calculations go first.
            candidates = sorted(queue.candidates(limit=QUEUE_LOOKAHEAD), key=lambda task_id: task_id.startswith('lab-read-'))[:1]
            for task_id in candidates:
                stage = 'claim'
                job = queue.claim(task_id)
                if job:
                    stage = 'execution'
                    success, result = execute(job, timeout=LAB_READ_SECONDS if job['kind'] == 'lab-read' else 90, heartbeat=heartbeat)
                    stage = 'completion'
                    queue.finish(job, result, failed=not success)
                    if not success and job.get('attempts', 0) < MAX_ATTEMPTS:
                        due = time.monotonic() + RETRY_STEP_SECONDS * job.get('attempts', 0)
                        retry_at = due if retry_at is None else min(retry_at, due)
            if time.monotonic() - last_cleanup > 1800:
                stage = 'cleanup'
                queue.purge_expired()
                last_cleanup = time.monotonic()
            stage = 'heartbeat'
            heartbeat()
            if not announced_ready:
                logging.info('worker_ready; waiting for calculation and document jobs')
                announced_ready = True
            if last_failure is not None: logging.info('worker_cycle_recovered')
            last_failure = None
        except Exception as error:
            cause, instruction = failure_details(error, stage)
            signature = (stage, type(error).__name__, cause)
            if signature != last_failure:
                logging.error('worker_cycle_failed stage=%s error_type=%s cause=%s next_retry_seconds=30 instruction=%s',
                              stage, type(error).__name__, cause, instruction)
            last_failure = signature
            last_heartbeat = None
            idle_delay = 2
            time.sleep(30)
            continue
        if candidates:
            idle_delay = 2
        pause = idle_delay
        if retry_at is not None:
            remaining = retry_at - time.monotonic()
            if remaining <= idle_delay:
                pause, retry_at = max(0.5, remaining + 0.5), None  # a moment past the due time
        # New uploads and jobs wake the worker at once (services.worker_wake); otherwise poll after idle_delay.
        if queue_wake is None:
            time.sleep(pause)
            woke = False
        else:
            woke = worker_wake.wait(queue_wake, None, pause)
        if woke:
            idle_delay = 2
        elif not candidates:
            idle_delay = min(300, idle_delay * 2)  # new jobs wake the worker at once


def single_instance_guard(port=None):
    """Hold a local port so a second worker on this computer refuses to start.

    Each worker polls Firestore continuously, so an accidental second copy (for example
    START_NEXUS.bat run twice) doubles the read usage. Returns the held socket, False when
    another worker already holds it, or None when WORKER_ALLOW_MULTIPLE=true.
    """
    if os.getenv('WORKER_ALLOW_MULTIPLE', 'false').lower() == 'true':
        return None
    import socket
    port = int(port if port is not None else os.getenv('WORKER_LOCK_PORT', '47213'))
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
        holder.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        holder.bind(('127.0.0.1', port))
        holder.listen(1)
    except OSError:
        holder.close()
        return False
    return holder


if __name__ == '__main__':
    _instance = single_instance_guard()
    if _instance is False:
        import sys
        print('EHR Nexus worker is already running on this computer. Close the other "EHR Nexus Worker" window first '
              '(set WORKER_ALLOW_MULTIPLE=true only if more workers are intended).', file=sys.stderr)
        raise SystemExit(1)
    main()
