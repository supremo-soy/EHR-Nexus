"""Transactional, private in-app document updates. No OCR values or notes."""
import hashlib
from datetime import datetime, timezone
from services.clinical_contract import ClinicalError, canonical_patient_id, read
from services.request_tracking import limited

PATHS = {'Patient':'/patient/records', 'Secretary':'/secretary/documents',
         'Administrator':'/dashboard/laboratories', 'Doctor':'/dashboard/laboratories'}

def account_key(value):
    return isinstance(value, str) and bool(value) and len(value) <= 240 and '/' not in value


def notification_plan(db, tx, row, report_id, event, actor_id=None):
    from services.workflow_notifications import prepare
    return prepare('document', row, report_id, row.get('revision', 0), event, actor_id)


def write_notifications(db, tx, plan):
    from services.workflow_notifications import write_plan
    write_plan(db, tx, plan)
