"""Persist allowed work before returning 202. A separate worker executes jobs."""
from firebase_admin import firestore
from services.task_queue import DurableTaskQueue

class AsyncTaskRunner:
    def __init__(self):
        self.db = firestore.client()

    def submit_task(self, func, *args, owner_id, patient_id=None, request_id=None, **kwargs):
        if kwargs:
            raise ValueError('Task keyword arguments are unsupported')
        kind = {'correlate_diagnostics': 'correlate', 'generate_suggestion': 'suggest'}.get(func.__name__)
        if not kind:
            raise ValueError('This task type is not registered')
        return DurableTaskQueue(self.db).submit(kind, list(args), owner_id, patient_id, request_id=request_id)
