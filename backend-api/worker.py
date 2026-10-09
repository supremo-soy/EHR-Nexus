"""Durable calculation worker: one child per process, hard 90-second deadline.

Scale worker replicas for bounded concurrency. Kill/restart leaves a recoverable
lease; stale workers cannot publish results. No clinical mutation runs here.
"""
import logging
import multiprocessing as mp
import os
import time
from datetime import datetime, timezone
from google.api_core import exceptions

def failure_details(error):
    """Classify provider failures without logging their potentially private text."""
    if isinstance(error, exceptions.FailedPrecondition) and 'index' in str(error).lower():
        return 'missing_index', 'Create the tasks status+availableAt and status+leaseUntil indexes from firestore.indexes.json; wait until Enabled, then restart the worker.'
    if isinstance(error, exceptions.PermissionDenied):
        return 'permission_denied', 'Check Firestore IAM for the configured server credential.'
    if isinstance(error, exceptions.Unauthenticated):
        return 'unauthenticated', 'Check the configured server credential and its expiry.'
    if isinstance(error, (exceptions.ServiceUnavailable, exceptions.DeadlineExceeded)):
        return 'database_unavailable', 'Check network connectivity and Firestore availability.'
    return 'unexpected_failure', 'Inspect the failed stage and exception type; no task payload is logged.'

def calculate(connection, kind, args):
    try:
        from ai_engine import AIEngine
        function = {'correlate': AIEngine.correlate_diagnostics, 'suggest': AIEngine.generate_suggestion}[kind]
        connection.send((True, function(*args)))
    except Exception:
        connection.send((False, None))
    finally:
        connection.close()

def execute(job, timeout=90):
    context = mp.get_context('spawn')
    reader, writer = context.Pipe(duplex=False)
    child = context.Process(target=calculate, args=(writer, job['kind'], job['args']))
    child.start()
    writer.close()
    try:
        if reader.poll(timeout):
            try: return reader.recv()
            except EOFError: return False, None
        return False, None
    finally:
        if child.is_alive(): child.terminate()
        child.join(timeout=5)
        if child.is_alive(): child.kill(); child.join()
        reader.close()

def main():
    from dotenv import load_dotenv
    from pathlib import Path
    load_dotenv(Path(__file__).parent / '.env')
    load_dotenv(Path(__file__).parent.parent / '.env')
    from firebase_config import initialize_firebase
    initialize_firebase()
    from firebase_admin import firestore
    from services.task_queue import DurableTaskQueue
    db, worker_id = firestore.client(), os.getenv('WORKER_ID', 'worker-' + str(os.getpid()))
    queue = DurableTaskQueue(db)
    logging.basicConfig(level=logging.INFO)
    logging.info('worker_started; connecting to the durable calculation queue')
    last_cleanup = 0
    last_failure = None
    announced_ready = False
    while True:
        stage = 'queue_poll'
        try:
            if os.getenv('MAINTENANCE_MODE') == 'true':
                time.sleep(2)
                continue
            candidates = queue.candidates()[:1]
            for task_id in candidates:
                stage = 'claim'
                job = queue.claim(task_id)
                if job:
                    stage = 'execution'
                    success, result = execute(job)
                    stage = 'completion'
                    queue.finish(job, result, failed=not success)
            if time.monotonic() - last_cleanup > 300:
                stage = 'cleanup'
                queue.purge_expired()
                last_cleanup = time.monotonic()
            stage = 'heartbeat'
            db.collection('worker_heartbeats').document(worker_id).set({'at': datetime.now(timezone.utc)})
            if not announced_ready:
                logging.info('worker_ready; waiting for calculation jobs')
                announced_ready = True
            if last_failure is not None: logging.info('worker_cycle_recovered')
            last_failure = None
        except Exception as error:
            cause, instruction = failure_details(error)
            signature = (stage, type(error).__name__, cause)
            if signature != last_failure:
                logging.error('worker_cycle_failed stage=%s error_type=%s cause=%s next_retry_seconds=30 instruction=%s',
                              stage, type(error).__name__, cause, instruction)
            last_failure = signature
            time.sleep(30)
            continue
        time.sleep(2)

if __name__ == '__main__': main()
