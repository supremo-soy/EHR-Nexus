import uuid
import threading
from concurrent.futures import ThreadPoolExecutor
from firebase_admin import firestore

class AsyncTaskRunner:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(AsyncTaskRunner, cls).__new__(cls)
                cls._instance.executor = ThreadPoolExecutor(max_workers=4)
                cls._instance.db = firestore.client()
        return cls._instance
        
    def submit_task(self, func, *args, **kwargs):
        """
        Submits a task for background execution, initializes a Firestore task doc,
        and returns the task ID.
        """
        task_id = str(uuid.uuid4())
        
        # Initialize status in Firestore
        self.db.collection('tasks').document(task_id).set({
            "status": "PENDING",
            "created_at": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP,
            "result": None,
            "error": None
        })
        
        # Submit execution
        self.executor.submit(self._run_task, task_id, func, *args, **kwargs)
        return task_id

    def _run_task(self, task_id, func, *args, **kwargs):
        db = firestore.client()
        task_ref = db.collection('tasks').document(task_id)
        
        try:
            # Update status to RUNNING
            task_ref.update({
                "status": "RUNNING",
                "updated_at": firestore.SERVER_TIMESTAMP
            })
            
            # Execute target function
            result = func(*args, **kwargs)
            
            # Update status to SUCCESS
            task_ref.update({
                "status": "SUCCESS",
                "result": result,
                "updated_at": firestore.SERVER_TIMESTAMP
            })
            
        except Exception as e:
            import traceback
            err_msg = str(e)
            tb = traceback.format_exc()
            print(f"Async task {task_id} failed: {err_msg}\n{tb}")
            
            # Update status to FAILED
            task_ref.update({
                "status": "FAILED",
                "error": err_msg,
                "updated_at": firestore.SERVER_TIMESTAMP
            })
