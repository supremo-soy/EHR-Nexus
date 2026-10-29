"""Feedback reads with a scoped, bounded fallback while its index is unavailable."""
from datetime import datetime, timezone
from google.api_core.exceptions import FailedPrecondition
from google.cloud.firestore_v1.base_query import FieldFilter
from firebase_admin import firestore
import logging
from services.clinical_contract import ClinicalError
from services.operations import bounded_rows, record_reads


def timestamp_key(value):
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).timestamp()
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).timestamp()
        except ValueError:
            pass
    return float('-inf')


def feedback_history(db, user, limit):
    query = db.collection('ai_feedback_logs')
    if user['role'] != 'Administrator':
        query = query.where(filter=FieldFilter('doctorId', '==', user['uid']))
    mode = 'indexed'
    try:
        docs = list(query.order_by('timestamp', direction=firestore.Query.DESCENDING).limit(limit).stream())
        record_reads(len(docs))
    except FailedPrecondition as exc:
        if 'requires an index' not in str(exc).lower():
            raise
        # Retain the owner filter and fail explicitly above the compatibility
        # cap. Never widen to a clinic-wide scan for a doctor or fake an empty list.
        logging.getLogger('operations').warning('feedback_index_missing fallback=bounded_scope')
        try:
            docs = bounded_rows(query)
        except ClinicalError as error:
            if error.status != 503:
                raise
            raise ClinicalError('Feedback in this scope exceeds the temporary read limit. An administrator must create the configured feedback index before these records can be loaded.', 503) from error
        # Match Firestore order_by: documents without the sort field are excluded.
        docs = [doc for doc in docs if 'timestamp' in doc.to_dict()]
        docs.sort(key=lambda doc: (timestamp_key(doc.to_dict().get('timestamp')), doc.id), reverse=True)
        docs = docs[:limit]
        mode = 'bounded-fallback'
    rows = []
    patient_ids = sorted({doc.to_dict().get('patientId') for doc in docs if doc.to_dict().get('patientId')})
    names = {}
    if patient_ids:
        patients = list(db.get_all([db.collection('patients').document(pid) for pid in patient_ids], field_paths=['name']))
        record_reads(len(patients))
        names = {patient.id: patient.to_dict().get('name') for patient in patients
                 if patient.exists and isinstance(patient.to_dict().get('name'), str)}
    for doc in docs:
        row = dict(doc.to_dict(), id=doc.id)
        row.pop('requestFingerprint', None)
        row['patientName'] = names.get(row.get('patientId'))
        if row.get('timestamp') is not None:
            value = row['timestamp']
            row['timestamp'] = value.isoformat() if hasattr(value, 'isoformat') else str(value)
        rows.append(row)
    return {'status': 'success', 'feedback': rows, 'count': len(rows), 'queryMode': mode}
