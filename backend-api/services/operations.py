"""Operational contracts: derived directory fields and bounded compatibility reads."""
import os
import base64
import hashlib
import json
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
    try: cap = int(limit if limit is not None else os.getenv('LEGACY_QUERY_LIMIT', '1000'))
    except (ValueError, TypeError): raise ClinicalError('Invalid compatibility read budget; contact an administrator.', 503)
    if not 1 <= cap <= 5000: raise ClinicalError('Compatibility read budget must be between 1 and 5000.', 503)
    docs = list(query.limit(cap + 1).stream())
    record_reads(len(docs))
    if len(docs) > cap:
        raise ClinicalError('This dataset exceeds the compatibility read limit. Use the indexed paginated directory or complete the operational migration.', 503)
    return docs

def indexed_directory(db, params, clinics=None):
    """Requires a reviewed complete backfill; snapshot cursor includes the ID tie-breaker."""
    from firebase_admin import firestore
    from services.clinical_contract import patient_view
    try: size = min(max(int(params.get('pageSize', 50)), 1), 100)
    except (TypeError, ValueError): raise ClinicalError('pageSize must be an integer')
    status = (params.get('status') or ('all' if params.get('includeArchived') == 'true' else 'active')).lower()
    if status not in ('active', 'inactive', 'archived', 'deleted', 'all'):
        raise ClinicalError('Unsupported directory status')
    if status in ('deleted', 'all') and params.get('includeArchived') != 'true':
        raise ClinicalError('Archived records require includeArchived=true')
    from google.cloud.firestore_v1.base_query import FieldFilter
    statuses = ['active', 'inactive', 'archived', 'deleted'] if status == 'all' else [status]
    query = db.collection('patients').where(filter=FieldFilter('directoryStatus', 'in', statuses))
    gender = (params.get('gender') or '').lower()
    if gender:
        if gender not in ('male', 'female', 'other', 'unknown'):
            raise ClinicalError('Unsupported directory gender')
        query = query.where(filter=FieldFilter('directoryGender', '==', gender))
    prefix = (params.get('search') or '').strip().lower()
    if len(prefix) > 150: raise ClinicalError('Directory search must contain at most 150 characters')
    if prefix:
        query = query.where(filter=FieldFilter('name_lowercase', '>=', prefix)).where(filter=FieldFilter('name_lowercase', '<=', prefix + '\uf8ff'))
    query = query.order_by('name_lowercase').order_by('__name__')
    cursor = params.get('startAfter')
    filters = [statuses, gender, prefix]
    if clinics is not None:
        filters.append(clinics)
        from services.clinic_registration import patient_in_clinics
    def visible(row):
        return clinics is None or patient_in_clinics(row, clinics)
    scope = hashlib.sha256(json.dumps(filters, ensure_ascii=False).encode()).hexdigest()
    if cursor:
        if cursor.startswith('v1.'):
            try:
                if len(cursor) > 3000: raise ValueError()
                anchor = json.loads(base64.urlsafe_b64decode(cursor[3:] + '=' * (-len(cursor[3:]) % 4)))
                if set(anchor) != {'id', 'name', 'scope'} or not isinstance(anchor['id'], str) or not anchor['id'] or '/' in anchor['id'] or not isinstance(anchor['name'], str) or anchor['scope'] != scope:
                    raise ValueError()
            except (ValueError, TypeError, KeyError): raise ClinicalError('Invalid directory cursor or changed filters. Refresh the directory.', 409)
            query = query.start_after({'name_lowercase': anchor['name'], '__name__': db.collection('patients').document(anchor['id'])})
        else:
            # Transitional ID cursors remain accepted; new responses freeze the
            # sort anchor so archiving/deleting a prior page cannot break paging.
            if '/' in cursor or len(cursor) > 1500: raise ClinicalError('Invalid directory cursor')
            snap = db.collection('patients').document(cursor).get()
            row = snap.to_dict() if snap.exists else {}
            if row.get('directoryStatus') not in statuses or (gender and row.get('directoryGender') != gender) or not row.get('name_lowercase', '').startswith(prefix):
                raise ClinicalError('The directory changed. Refresh before requesting the next page.', 409)
            if not visible(row):
                raise ClinicalError('The directory changed. Refresh before requesting the next page.', 409)
            query = query.start_after(snap)
    budget = size + 1 if clinics is None else 1000
    page, more, last = [], False, None
    examined = 0
    for doc in query.limit(budget + (clinics is not None)).stream():
        examined += 1
        if examined > budget:
            more = True
            break
        if visible(doc.to_dict()):
            if len(page) == size:
                more = True
                break
            page.append(doc)
            last = doc
    record_reads(examined)
    if more and last is None:
        raise ClinicalError('Too many records to search across clinics. Enter a more specific patient name.', 503)
    anchor = {'id': last.id, 'name': last.to_dict()['name_lowercase'], 'scope': scope} if more else None
    token = 'v1.' + base64.urlsafe_b64encode(json.dumps(anchor, ensure_ascii=False).encode()).decode().rstrip('=') if anchor else None
    return {'patients': [patient_view(doc.to_dict(), doc.id) for doc in page],
            'hasMore': more, 'nextCursor': token, 'pageSize': size, 'searchMode': 'name-prefix', 'snapshot': False}
