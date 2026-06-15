from firebase_admin import firestore
import datetime

db = firestore.client()

def log_action(user_id, user_email, role, action, resource, details=None):
    """
    Logs an action to the 'auditLogs' collection in Firestore.
    """
    try:
        log_entry = {
            "userId": user_id,
            "userEmail": user_email,
            "role": role,
            "action": action,
            "resource": resource,
            "details": details or {},
            "timestamp": firestore.SERVER_TIMESTAMP
        }
        db.collection('auditLogs').add(log_entry)
        return True
    except Exception as e:
        print(f"Failed to write audit log: {e}")
        return False
