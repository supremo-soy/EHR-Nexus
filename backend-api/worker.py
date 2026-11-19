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


def payment_loop(db, worker_id, stop=None):
    """Independent bounded maintenance; OCR never occupies this execution lane."""
    stop = stop or threading.Event()
    last_failures = {}
    completed_reconciliation_day = None
    from services.clinical_contract import CLINIC_TZ
    from services.appointment_payments import expire_due_reservations
    from services.payment_operations import process_pending_refunds
    from services.payment_reconciliation import process_pending_checkouts, daily_reconciliation
    while not stop.is_set():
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
                        if result.get('state') == 'complete':
                            completed_reconciliation_day = today
                    else:
                        operation(db)
                    if last_failures.pop(stage, None): logging.info('payment_stage_recovered stage=%s', stage)
                except Exception as error:
                    healthy = False
                    cause, instruction = failure_details(error, stage)
                    signature = (type(error).__name__, cause)
                    if last_failures.get(stage) != signature:
                        logging.error('payment_cycle_failed stage=%s error_type=%s cause=%s next_retry_seconds=60 instruction=%s',
                                      stage, type(error).__name__, cause, instruction)
                    last_failures[stage] = signature
            if healthy:
                try: db.collection('payment_worker_heartbeats').document(worker_id).set({'at': datetime.now(timezone.utc)})
                except Exception: logging.warning('payment_heartbeat_failed')
        stop.wait(60)


def notification_loop(db, stop, interval=10):
    """Deliver in-app notifications promptly; separate from the 60-second payment maintenance cycle."""
    from services.appointment_notification_outbox import process_pending_notifications
    from services.workflow_notifications import process_pending_notifications as process_workflow_notifications
    failing = set()
    while not stop.is_set():
        if os.getenv('MAINTENANCE_MODE') != 'true':
            for stage, operation in (('payment_notification_delivery', process_pending_notifications),
                                     ('workflow_notification_delivery', process_workflow_notifications)):
                try:
                    operation(db, limit=20)
                    if stage in failing:
                        failing.discard(stage); logging.info('notification_stage_recovered stage=%s', stage)
                except Exception as error:
                    if stage not in failing:
                        failing.add(stage)
                        logging.error('notification_cycle_failed stage=%s error_type=%s next_retry_seconds=%s', stage, type(error).__name__, interval)
        stop.wait(interval)


def start_notification_worker(db):
    stop = threading.Event()
    threading.Thread(target=notification_loop, args=(db, stop), daemon=True, name='notification-delivery').start()
    return stop


def start_payment_worker(db, worker_id):
    stop = threading.Event()
    thread = threading.Thread(target=payment_loop, args=(db, worker_id, stop), daemon=True, name='payment-maintenance')
    thread.start()
    return stop


def start_recovery_worker(db):
    from services.password_recovery import process_pending_delivery

    def run():
        failed = False
        delay = 5
        while True:
            if os.getenv('MAINTENANCE_MODE') != 'true':
                try:
                    found_work = process_pending_delivery(db)
                    failed = False
                    delay = 5 if found_work else min(60, delay * 2)
                except Exception as error:
                    if not failed:
                        logging.warning('password_recovery_worker_failed error_type=%s', type(error).__name__)
                    failed = True
            time.sleep(60 if failed else delay)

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
    from services.task_queue import DurableTaskQueue
    db, worker_id = firestore.client(), os.getenv('WORKER_ID', 'worker-' + str(os.getpid()))
    queue = DurableTaskQueue(db)
    logging.basicConfig(level=logging.INFO)
    logging.info('worker_started; connecting to the durable calculation and document queue')
    start_payment_worker(db, worker_id)
    start_notification_worker(db)
    start_recovery_worker(db)
    from services.upload_clearance import start_scan_worker
    start_scan_worker(db)
    last_cleanup = 0
    last_failure = None
    announced_ready = False
    idle_delay = 2
    last_heartbeat = None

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
            candidates = queue.candidates(limit=1)[:1]
            for task_id in candidates:
                stage = 'claim'
                job = queue.claim(task_id)
                if job:
                    stage = 'execution'
                    success, result = execute(job, timeout=300 if job['kind'] == 'lab-read' else 90, heartbeat=heartbeat)
                    stage = 'completion'
                    queue.finish(job, result, failed=not success)
            if time.monotonic() - last_cleanup > 300:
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
        time.sleep(idle_delay)
        if not candidates:
            idle_delay = min(30, idle_delay * 2)

if __name__ == '__main__': main()
