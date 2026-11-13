"""Bounded, resumable list reads. Cursors are positions, never authorization.

Every continuation rebuilds its authorized queries. ID ordering also includes
legacy rows without dates/status and survives deletion of the anchor document.
"""
import base64
import hashlib
import json
from services.clinical_contract import ClinicalError
from services.operations import record_reads


def paged(params):
    return params.get('paging') == 'cursor'


def page(db, sources, params, scope, view=lambda row, key, collection: dict(row, id=key), accept=lambda row: True):
    try:
        size = int(params.get('pageSize', 50))
        if not 1 <= size <= 100:
            raise ValueError()
        binding = hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
        source, last = 0, ''
        if params.get('cursor'):
            token = params['cursor']
            if len(token) > 2048:
                raise ValueError()
            state = json.loads(base64.urlsafe_b64decode(token + '=' * (-len(token) % 4)))
            if not isinstance(state, dict):
                raise ValueError()
            if state.get('scope') != binding or state.get('v') != 1:
                raise ValueError()
            source, last = state['source'], state['last']
            if type(source) is not int or not 0 <= source < len(sources) or not isinstance(last, str) or '/' in last:
                raise ValueError()
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise ClinicalError('Invalid page size or continuation. Refresh the list.') from None
    items, scanned, queries = [], 0, 0
    # At most 300 metadata documents per request, including filtered-out rows.
    # An empty page may have a continuation; clients must not treat it as EOF.
    while source < len(sources) and len(items) < size and scanned < 300 and queries < 20:
        collection, query, unique = sources[source]
        query = query.order_by('__name__')
        if last:
            query = query.start_after({'__name__': db.collection(collection).document(last)})
        allowance = min(size - len(items), 300 - scanned)
        queries += 1
        docs = list(query.limit(allowance).stream())
        record_reads(len(docs))
        for doc in docs:
            scanned += 1
            last = doc.id
            row = doc.to_dict()
            if unique(row) and accept(row):
                item = view(row, doc.id, collection)
                if item is not None:
                    items.append(item)
        if len(docs) < allowance:
            source, last = source + 1, ''
    more = source < len(sources)
    token = base64.urlsafe_b64encode(json.dumps({'v': 1, 'scope': binding, 'source': source, 'last': last}, separators=(',', ':')).encode()).decode().rstrip('=') if more else None
    return {'items': items, 'hasMore': more, 'nextCursor': token, 'pageSize': size, 'scanned': scanned, 'ordering': 'record-id'}


def worklist(db, user, kind, params, patient_id=None, appointment_clinic=None):
    from utils.auth import patient_ids_for
    from services.patient_identity import record_ids
    role = user['role']
    state = params.get('status', 'all')
    if not isinstance(state, str) or len(state) > 60:
        raise ClinicalError('Invalid status filter')
    sources, signature = [], []
    ids = sorted(set(patient_ids_for(user))) if role == 'Patient' else sorted(set(record_ids(db, patient_id))) if patient_id else None
    def add(collection, filters=(), unique=lambda row: True):
        query = db.collection(collection)
        for field, value in filters:
            query = query.where(field, '==', value)
        if collection == 'requests' and not filters and state != 'all':
            states = ['Pending Review', 'Processing', 'Awaiting Doctor Approval', 'Approved', 'Released', 'Declined']
            selected = next((value for value in states if value.casefold() == state.casefold()), None)
            if selected is None:
                raise ClinicalError('Invalid request status filter')
            values = {selected, selected.lower(), selected.upper()}
            if selected == 'Pending Review':
                values.update(('Pending', 'pending', 'PENDING'))
            # The global staff queue can use one automatic status index; scoped
            # queries retain bounded post-filtering without new composite indexes.
            query = query.where('status', 'in', sorted(values))
        sources.append((collection, query, unique))
        signature.append([collection, list(filters)])
    if kind == 'laboratory':
        for collection in ('laboratory', 'laboratories'):
            if ids is None:
                add(collection)
            else:
                for pid in ids:
                    add(collection, [('patientId', pid)])
                    # A row matching both spellings belongs to the canonical field.
                    add(collection, [('patient_id', pid)], lambda row: row.get('patientId') not in ids)
    elif ids is not None:
        for pid in ids:
            add(kind, [('patientId', pid)])
    elif role == 'Doctor' and kind == 'requests':
        add(kind, [('assignedDoctorId', user['uid'])])
    else:
        add(kind)
    clinics = None
    if kind in ('requests', 'orders', 'laboratory', 'consultations', 'medications', 'appointments'):
        from services.clinic_registration import scoped_patient_rows
        clinics, visible = scoped_patient_rows(db, user)
    def accept(row):
        if clinics is not None and not visible(row):
            return False
        if appointment_clinic is not None:
            from services.scheduling import appointment_in_clinic
            if not appointment_in_clinic(row, appointment_clinic):
                return False
        if role == 'Doctor' and kind in ('appointments', 'orders', 'consultations') and (not patient_id or kind == 'orders'):
            if row.get('doctorId') not in (None, '', 'unknown', 'None', user['uid']):
                return False
        if params.get('date') and row.get('date') != params['date']:
            return False
        row_state = str(row.get('status', '')).casefold()
        if kind == 'requests' and row_state == 'pending':
            row_state = 'pending review'
        if state != 'all' and row_state != state.casefold():
            return False
        return True
    def view(row, key, collection):
        if kind == 'requests':
            from routes.requests import request_view
            return request_view(row, key)
        if kind == 'laboratory':
            from routes.laboratory import visible_lab
            if collection == 'laboratories' and row.get('migratedTo'):
                if db.collection('laboratory').document(row['migratedTo']).get().exists:
                    return None
            return visible_lab(user, row, key, collection)
        result = {k: v for k, v in row.items() if k not in ('commandFingerprint', 'creationCommandHash')}
        result['id'] = key
        if kind == 'medications':
            result['revision'] = row.get('revision') or 0
        if kind == 'consultations':
            from services.clinical_context import signed_addenda
            result['addenda'] = signed_addenda(db, key)
        return result
    scope = [kind, user['uid'], role, signature, state, params.get('date')]
    if appointment_clinic is not None:
        scope.append(appointment_clinic)
    if clinics is not None:
        scope.append(clinics)
    result = page(db, sources, params, scope, view, accept)
    if kind in ('appointments', 'consultations', 'orders', 'medications'):
        from services.clinician_names import fill_missing_clinician_names
        fill_missing_clinician_names(db, result['items'])
    return result
