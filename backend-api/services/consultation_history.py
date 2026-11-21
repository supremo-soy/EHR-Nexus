"""Bounded legacy history reads without per-record enrichment on the list route."""
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from services.clinical_contract import ClinicalError, patient_view
from services.operations import bounded_rows, record_reads

MANILA = timezone(timedelta(hours=8))


def visible_to(row, uid):
    return row.get('doctorId') in (None, '', 'unknown', 'None', uid)


def history_date(value):
    """Normalize Firestore timestamps and legacy ISO/HTTP dates for sorting/filtering."""
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).astimezone(MANILA)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return parsed.replace(tzinfo=MANILA) if parsed.tzinfo is None else parsed.astimezone(MANILA)
        except ValueError:
            try:
                return parsedate_to_datetime(value).astimezone(MANILA)
            except (ValueError, TypeError):
                pass
    return None


def date_filters(params):
    result = []
    for key in ('startDate', 'endDate'):
        value = params.get(key)
        try:
            if value and (len(value) != 10 or date.fromisoformat(value).isoformat() != value):
                raise ValueError()
            result.append(date.fromisoformat(value) if value else None)
        except ValueError:
            raise ClinicalError(f'{key} must be a valid YYYY-MM-DD date')
    start, end = result
    if start and end and start > end:
        raise ClinicalError('Start date must be on or before end date')
    return start, end


def history_times(row):
    def timestamp(value):
        # A date-only legacy value does not establish a completion/save time.
        if not isinstance(value, datetime) and not (isinstance(value, str) and ':' in value):
            return None
        parsed = history_date(value)
        return parsed.isoformat() if parsed else None
    finalized = str(row.get('status', '')).strip().lower() == 'finalized'
    return {'finalizedAt': timestamp(row.get('finalizedAt')) if finalized else None,
            'savedAt': timestamp(row.get('updated_at') or row.get('created_at')) if not finalized else None}


def list_history(db, uid, params, *, oversight=False, actor=None):
    from services.clinic_registration import scoped_patient_rows
    clinics, visible = scoped_patient_rows(db, actor or {})
    start, end = date_filters(params)
    search = params.get('search', '').strip().casefold()
    state = params.get('status', 'all')
    if len(search) > 120 or state not in ('all', 'draft', 'finalized', 'other'):
        raise ClinicalError('Invalid history search or status filter')
    try:
        page, size = int(params.get('page', 1)), int(params.get('pageSize', 10))
        if page < 1 or not 1 <= size <= 50:
            raise ValueError()
    except (ValueError, TypeError):
        raise ClinicalError('page must be positive and pageSize must be between 1 and 50')
    from services.worklist_pages import paged, page as cursor_page
    if paged(params):
        def summarize(row, key, collection):
            if not oversight and (not visible_to(row, uid) or not visible(row)):
                return None
            status = str(row.get('status', '')).strip().lower()
            if state != 'all' and (status != state if state != 'other' else status in ('draft', 'finalized')):
                return None
            day = history_date(row.get('date'))
            if (start or end) and (not day or (start and day.date() < start) or (end and day.date() > end)):
                return None
            pid = row.get('patientId')
            snap = db.collection('patients').document(pid).get() if pid else None
            patient = patient_view(snap.to_dict(), pid) if snap and snap.exists else {}
            if search and search not in (str(patient.get('name') or '') + ' ' + str(row.get('finalDiagnosis') or '')).casefold():
                return None
            return {'id': key, 'patientId': pid, 'patient': patient, 'date': day.isoformat() if day else None,
                    'status': row.get('status') or 'Legacy record', 'finalDiagnosis': row.get('finalDiagnosis') or '', **history_times(row)}
        return cursor_page(db, [('consultations', db.collection('consultations').select(['patientId', 'doctorId', 'date', 'status', 'finalDiagnosis', 'finalizedAt', 'updated_at', 'created_at']), lambda row: True)],
                           params, ['history', uid, oversight, str(start), str(end), search, state, clinics], summarize)
    rows = []
    # Legacy records can have absent doctorId or mixed date types. Retain the
    # compatibility cap and fail explicitly above it rather than omit records.
    query = db.collection('consultations').select(['patientId', 'doctorId', 'date', 'status', 'finalDiagnosis', 'finalizedAt', 'updated_at', 'created_at'])
    for doc in bounded_rows(query):
        row = doc.to_dict()
        if not oversight and (not visible_to(row, uid) or not visible(row)):
            continue
        status = str(row.get('status', '')).strip().lower()
        if state != 'all' and (status != state if state != 'other' else status in ('draft', 'finalized')):
            continue
        day = history_date(row.get('date'))
        if (start or end) and (not day or (start and day.date() < start) or (end and day.date() > end)):
            continue
        rows.append((doc.id, row, day))
    rows.sort(key=lambda item: (item[2].timestamp() if item[2] else float('-inf'), item[0]), reverse=True)
    patients = {}
    def load_patients(ids):
        if not ids:
            return
        snapshots = list(db.get_all([db.collection('patients').document(pid) for pid in ids]))
        record_reads(len(snapshots))
        for snap in snapshots:
            if snap.exists:
                patient = patient_view(snap.to_dict(), snap.id)
                if not patient.get('name'):
                    patient['name'] = ' '.join(patient.get(part) or '' for part in ('f_name', 'm_name', 'l_name')).strip()
                patients[snap.id] = patient
    if search:
        load_patients(sorted({row.get('patientId') for _, row, _ in rows if row.get('patientId')}))
        rows = [(key, row, day) for key, row, day in rows if search in
                (str(patients.get(row.get('patientId'), {}).get('name') or '') + ' ' + str(row.get('finalDiagnosis') or '')).casefold()]
    total = len(rows)
    page = min(page, max(1, (total + size - 1) // size))
    selected = rows[(page - 1) * size:page * size]
    if not search:
        load_patients(sorted({row.get('patientId') for _, row, _ in selected if row.get('patientId')}))
    return {'consultations': [{
        'id': key, 'patientId': row.get('patientId'),
        'patient': patients.get(row.get('patientId'), {}),
        'date': day.isoformat() if day else None, 'status': row.get('status') or 'Legacy record',
        'finalDiagnosis': row.get('finalDiagnosis') or '',
        **history_times(row),
    } for key, row, day in selected], 'total': total, 'page': page,
        'pageSize': size, 'hasMore': page * size < total}


def consultation_record(db, uid, key, *, current_signature=None):
    snap = db.collection('consultations').document(key).get()
    record_reads(1)
    if not snap.exists:
        raise ClinicalError('Consultation not found', 404)
    row = snap.to_dict()
    if not visible_to(row, uid):
        raise ClinicalError('Consultation belongs to another doctor', 403)
    row['id'] = key
    from services.clinical_context import signed_addenda
    row['addenda'] = signed_addenda(db, key)
    pid = row.get('patientId')
    orders = {}
    unresolved_legacy = False
    if pid:
        patient = db.collection('patients').document(pid).get()
        record_reads(1)
        row['patient'] = patient_view(patient.to_dict(), pid) if patient.exists else {}
    for doc in bounded_rows(db.collection('orders').where('consultationId', '==', key)):
        data = doc.to_dict()
        if visible_to(data, uid) and data.get('patientId') == pid:
            orders[doc.id] = dict(data, id=doc.id)
    if pid:
        # Date-only legacy association is safe only when exactly one encounter
        # exists for that patient/day. Never attach one order to multiple visits.
        encounter_day = history_date(row.get('date'))
        candidates = [doc.id for doc in bounded_rows(db.collection('consultations').where('patientId', '==', pid))
                      if encounter_day and history_date(doc.to_dict().get('date'))
                      and history_date(doc.to_dict()['date']).date() == encounter_day.date()]
        for doc in bounded_rows(db.collection('orders').where('patientId', '==', pid)):
            data = doc.to_dict()
            order_day = history_date(data.get('date'))
            if (candidates == [key] and not data.get('consultationId') and visible_to(data, uid) and encounter_day
                    and order_day and encounter_day.date() == order_day.date()):
                orders[doc.id] = dict(data, id=doc.id)
            elif (len(candidates) > 1 and not data.get('consultationId') and visible_to(data, uid)
                    and encounter_day and order_day and encounter_day.date() == order_day.date()):
                unresolved_legacy = True
    # Document jobs contain the original signing snapshots. Read them without
    # modifying old records or borrowing a current doctor's identity/signature.
    for order_id, order in orders.items():
        if order.get('type') != 'Prescription' or order.get('prescriptionSnapshot'):
            continue
        job = db.collection('document_jobs').document(order_id).get()
        record_reads(1)
        frozen = job.to_dict() if job.exists else {}
        if (frozen.get('patientId') == pid and frozen.get('doctorId') == order.get('doctorId')
                and frozen.get('prescription', {}).get('consultationId') == key):
            order['prescriptionSnapshot'] = {
                'doctor': {name: frozen.get('doctor', {}).get(name, '') for name in ('name', 'credentials', 'specialty', 'prcNumber', 'ptrNumber', 'license', 'signatureUrl')},
                'patient': {name: frozen.get('patient', {}).get(name) for name in ('name', 'age', 'ageProvenance', 'gender', 'mrn')},
                'clinic': {name: frozen.get('clinic', {}).get(name, '') for name in ('name', 'address', 'contact')},
            }
    if (row.get('status') == 'Finalized' and (row.get('finalizedBy') or row.get('doctorId')) == uid
            and isinstance(current_signature, str) and current_signature.startswith('data:image/')):
        for order in orders.values():
            if order.get('type') == 'Prescription' and order.get('doctorId') == uid:
                order['previewSignatureUrl'] = current_signature
    day = history_date(row.get('date'))
    row['date'] = day.isoformat() if day else None
    return {'consultation': row, 'orders': list(orders.values()), 'unresolvedLegacyOrders': unresolved_legacy}
