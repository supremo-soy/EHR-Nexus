"""Operational contracts: derived directory fields and bounded compatibility reads."""
import os
from services.clinical_contract import ClinicalError

DIRECTORY_VERSION = 3

def record_reads(count):
    from flask import has_request_context, g
    if has_request_context(): g.query_documents = getattr(g, 'query_documents', 0) + count

def directory_fields(row):
    status = str(row.get('status') or 'Active').lower()
    if row.get('mergedInto'):
        status = 'merged'
    elif row.get('isDeleted'):
        status = 'deleted'
    elif status not in ('active', 'inactive', 'archived'):
        status = 'inactive'
    return {'directoryVersion': DIRECTORY_VERSION, 'directoryStatus': status,
            'name_lowercase': str(row.get('name') or '').strip().lower(),
            'directoryGender': str(row.get('gender') or 'unknown').lower()}

def bounded_rows(query, limit=None):
    cap = limit or int(os.getenv('LEGACY_QUERY_LIMIT', '1000'))
    docs = list(query.limit(cap + 1).stream())
    record_reads(len(docs))
    if len(docs) > cap:
        raise ClinicalError('This dataset exceeds the compatibility read limit. Use the indexed paginated directory or complete the operational migration.', 503)
    return docs

def indexed_directory(db, params):
    """Requires a reviewed complete backfill; snapshot cursor includes the ID tie-breaker."""
    from firebase_admin import firestore
    from services.clinical_contract import patient_view
    try: size = min(max(int(params.get('pageSize', 50)), 1), 100)
    except (TypeError, ValueError): raise ClinicalError('pageSize must be an integer')
    status = (params.get('status') or 'active').lower()
    if status not in ('active', 'inactive', 'archived', 'deleted'):
        raise ClinicalError('Unsupported directory status')
    if status == 'deleted' and params.get('includeArchived') != 'true':
        raise ClinicalError('Archived records require includeArchived=true')
    query = db.collection('patients').where('directoryStatus', '==', status)
    gender = (params.get('gender') or '').lower()
    if gender:
        if gender not in ('male', 'female', 'other', 'unknown'):
            raise ClinicalError('Unsupported directory gender')
        query = query.where('directoryGender', '==', gender)
    prefix = (params.get('search') or '').strip().lower()
    if prefix:
        query = query.where('name_lowercase', '>=', prefix).where('name_lowercase', '<=', prefix + '\uf8ff')
    query = query.order_by('name_lowercase').order_by('__name__')
    cursor = params.get('startAfter')
    if cursor:
        if '/' in cursor:
            raise ClinicalError('Invalid directory cursor')
        snap = db.collection('patients').document(cursor).get()
        row = snap.to_dict() if snap.exists else {}
        if row.get('directoryStatus') != status or (gender and row.get('directoryGender') != gender) or not row.get('name_lowercase', '').startswith(prefix):
            raise ClinicalError('The directory changed. Refresh before requesting the next page.', 409)
        query = query.start_after(snap)
    docs = list(query.limit(size + 1).stream())
    record_reads(len(docs))
    more = len(docs) > size
    page = docs[:size]
    return {'patients': [patient_view(doc.to_dict(), doc.id) for doc in page],
            'hasMore': more, 'nextCursor': page[-1].id if more else None, 'pageSize': size}
