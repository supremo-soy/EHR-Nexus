from firebase_admin import firestore
import logging
from services.clinical_contract import ClinicalError
from services.audit_events import event

db = firestore.client()

def log_action(user_id, user_email, role, action, resource, details=None):
    """
    Logs an action to the 'auditLogs' collection in Firestore.
    """
    try:
        log_entry = event({'uid': user_id, 'role': role}, action, [resource])
        db.collection('auditLogs').add(log_entry)
        return True
    except Exception:
        logging.getLogger(__name__).error('audit_write_failed')
        raise ClinicalError('Required audit recording is unavailable. Please retry.', 503)
