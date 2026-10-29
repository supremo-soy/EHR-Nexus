"""Private, transactional booking notices; no symptoms, notes or payment data."""
import hashlib
from firebase_admin import firestore
from services.clinical_contract import ClinicalError, read
from services.document_notifications import account_key, write_notifications
from services.request_tracking import limited

PATHS = {'Patient': '/patient/appointments', 'Doctor': '/dashboard/appointments',
         'Secretary': '/secretary/appointments'}


def notification_plan(db, tx, row, appointment_id, actor_id, old=None):
    # This is a pure plan. All recipient resolution runs after the authoritative
    # booking/encounter transaction, using the existing appointment outbox.
    fields = ('date', 'time', 'durationMinutes', 'status', 'doctorId', 'clinicName')
    comparison = dict(old or {})
    if old and not comparison.get('clinicName') and row.get('clinicName'):
        comparison['clinicName'] = (old.get('feeQuote') or {}).get('clinicName') or (row.get('clinicName') if old.get('doctorId') == row.get('doctorId') else None)
    if old and all(comparison.get(key) == row.get(key) for key in fields):
        return []
    from services.appointment_notification_outbox import prepare
    return [prepare(row, appointment_id, actor_id, old, origin='workflow')]
