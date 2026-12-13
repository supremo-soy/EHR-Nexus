"""Canonical observations and explicit human verification."""
import hashlib
from datetime import datetime, timezone
from firebase_admin import firestore
from services.clinical_contract import (ClinicalError, atomic, read, object_payload,
    canonical_patient_id, text, date_value)

LAB_FIELDS = {'patientId', 'orderId', 'consultationId', 'test', 'patient', 'type', 'fileUrl',
              'filename', 'notes', 'biomarkers', 'specimen', 'collectedAt', 'reportedAt', 'ocrProvenance',
              'documentCategory', 'replacesId', 'expectedReplacementRevision'}

def observations(values):
    if not isinstance(values, list) or len(values) > 300:
        raise ClinicalError('biomarkers must be a list of at most 300 observations')
    output = []
    for item in values:
        item = object_payload(item, {'name', 'value', 'unit', 'units', 'ref', 'referenceRange', 'status', 'method', 'source', 'sourceText'})
        item['name'] = text(item.get('name'), 'Biomarker name', True)
        if not isinstance(item.get('value'), (str, int, float)) or type(item.get('value')) is bool:
            raise ClinicalError('Biomarker value must be text or a number')
        if isinstance(item['value'], float):
            import math
            if not math.isfinite(item['value']):
                raise ClinicalError('Biomarker value must be finite')
        if isinstance(item['value'], str):
            item['value'] = text(item['value'], 'Biomarker result', True)
        for alias, canonical in (('units', 'unit'), ('ref', 'referenceRange')):
            if alias in item and canonical in item and item[alias] != item[canonical]:
                raise ClinicalError(f'Conflicting biomarker {alias} and {canonical}')
        item['unit'] = item.pop('units', item.get('unit'))
        if item['unit'] is not None:
            item['unit'] = text(item['unit'], 'unit')
        # Preserve the originating laboratory's range and flag, including absence.
        item.setdefault('referenceRange', item.get('ref'))
        item.setdefault('status', 'uninterpreted')
        output.append(item)
    return output

def lab_view(data, record_id, collection='laboratory'):
    row = dict(data)
    row['id'] = record_id if collection == 'laboratory' else f'legacy:{record_id}'
    row['sourceCollection'] = collection
    row.setdefault('patientId', row.get('patient_id'))
    row.setdefault('state', 'unreviewed-legacy')
    row.setdefault('processingState', 'extracted' if row['state'] in ('extracted', 'verified') and row.get('ocrProvenance') else 'not-started')
    row.setdefault('documentReviewState', 'reviewed' if row['state'] == 'verified' else 'awaiting-review')
    row.setdefault('observationVerificationState', 'verified' if row['state'] == 'verified' and row.get('biomarkers') else 'unverified')
    if row.get('revision') is None:
        row['revision'] = 0
    row['biomarkers'] = [{**bm, 'unit': bm.get('unit', bm.get('units')),
                          'referenceRange': bm.get('referenceRange', bm.get('ref'))}
                         for bm in (row.get('biomarkers') or []) if isinstance(bm, dict)]
    return row

def submit_result(db, user, payload, order_id=None, standalone=False):
    payload = object_payload(payload, LAB_FIELDS)
    for field in ('orderId', 'replacesId', 'filename'):
        if payload.get(field) is not None:
            payload[field] = text(payload[field], field, True)
            if '/' in payload[field] or len(payload[field]) > 240:
                raise ClinicalError(f'Invalid {field}')
    if 'expectedReplacementRevision' in payload and not payload.get('replacesId'):
        raise ClinicalError('Replacement version requires an original report')
    from utils.auth import patient_ids_for
    authorized = patient_ids_for(user) if user['role'] == 'Patient' else None
    order_id = order_id or payload.get('orderId')
    url = payload.get('fileUrl')
    filename = payload.get('filename')
    if url:
        if not isinstance(url, str) or not url.startswith('/api/v1/upload/') or '/' in url[len('/api/v1/upload/'):]:
            raise ClinicalError('fileUrl must identify a server upload')
        actual = url[len('/api/v1/upload/'):]
        if filename and actual != filename:
            raise ClinicalError('File URL and filename disagree')
        filename = actual
    if user['role'] == 'Patient' and not order_id and not standalone:
        raise ClinicalError('Patients submit results against their own lab order', 403)
    biomarkers = observations(payload.get('biomarkers', []))
    if (biomarkers or payload.get('ocrProvenance')) and user.get('role') != 'Doctor':
        raise ClinicalError('Only a doctor can submit clinical extraction or observations', 403)
    from services.encounters import digest
    submission_hash = digest({**payload, 'orderId': order_id})
    if user['role'] == 'Patient' and (biomarkers or payload.get('ocrProvenance')):
        raise ClinicalError('Clinical extraction must be performed by staff', 403)
    if not filename and not biomarkers:
        raise ClinicalError('A file or measured observations are required')
    for field in ('collectedAt', 'reportedAt'):
        if payload.get(field):
            if not isinstance(payload[field], str): raise ClinicalError(f'{field} must be an ISO date or timestamp')
            day = date_value(payload[field][:10], field)
            # One day of slack for time zones; a later date is a typing mistake.
            if (day - datetime.now(timezone.utc).date()).days > 1:
                raise ClinicalError(('Collection' if field == 'collectedAt' else 'Report') + ' date cannot be in the future')
    if payload.get('ocrProvenance') and not isinstance(payload['ocrProvenance'], dict):
        raise ClinicalError('ocrProvenance must be an object')
    ref = db.collection('laboratory').document(hashlib.sha256(filename.encode()).hexdigest() if filename else None)
    def submit(tx):
        previous = read(ref, tx)
        replaced_ref = db.collection('laboratory').document(payload['replacesId']) if payload.get('replacesId') else None
        replaced = read(replaced_ref, tx) if replaced_ref else None
        old_report = replaced.to_dict() if replaced and replaced.exists else {}
        order_ref = db.collection('orders').document(order_id) if order_id else None
        order = read(order_ref, tx) if order_ref else None
        order_data = order.to_dict() if order and order.exists else {}
        if order_ref and not order_data:
            raise ClinicalError('Order not found', 404)
        if order_ref:
            # A lab report answers a lab order and an imaging report an imaging order (no lab reader for images).
            kind = str(order_data.get('type', '')).strip().lower()
            imaging_order = kind in ('imaging', 'radiology', 'imaging request')
            if imaging_order != (payload.get('documentCategory') == 'imaging') or (not imaging_order and kind not in ('laboratory request', 'laboratory', 'lab', 'lab test')):
                raise ClinicalError('Results require a laboratory order' if not imaging_order else 'Upload an imaging report for an imaging order')
        requested = order_data.get('patientId') or payload.get('patientId')
        if authorized is not None and requested not in authorized:
            raise ClinicalError('Access denied to this order', 403)
        pid, patient = canonical_patient_id(db, requested, tx)
        from services.clinic_registration import require_patient_clinic
        require_patient_clinic(db, user, patient, tx)
        if payload.get('patientId') and canonical_patient_id(db, payload['patientId'], tx)[0] != pid:
            raise ClinicalError('Result patient does not match its order')
        if previous.exists:
            old = previous.to_dict()
            if old.get('patientId') != pid or old.get('orderId') != order_id or old.get('uploadedBy') != user['uid']:
                raise ClinicalError('This file is already linked to another submission', 409)
            if old.get('submissionHash') != submission_hash:
                raise ClinicalError('This file was already submitted with different content', 409)
            return lab_view(old, ref.id)
        if replaced_ref:
            if not old_report:
                raise ClinicalError('Original report not found', 404)
            old_patient = old_report.get('patientId') or old_report.get('patient_id')
            if not old_patient or canonical_patient_id(db, old_patient, tx)[0] != pid or old_report.get('orderId') != order_id:
                raise ClinicalError('Replacement must belong to the same patient and order', 403)
            if (old_report.get('documentCategory') or 'laboratory') != (payload.get('documentCategory') or 'laboratory'):
                raise ClinicalError('Replacement must use the original document category')
            if old_report.get('documentReviewState') != 'replacement-requested' or old_report.get('replacedBy'):
                raise ClinicalError('This report is not awaiting a replacement', 409)
            expected = payload.get('expectedReplacementRevision')
            if old_report.get('revision') is not None and (type(old_report['revision']) is not int or old_report['revision'] < 0):
                raise ClinicalError('Original report version is invalid', 409)
            if type(expected) is not int or expected < 0 or expected != (old_report.get('revision') or 0):
                raise ClinicalError('Report changed; reload before replacing it', 409)
        upload_ref = db.collection('uploaded_files').document(filename) if filename else None
        upload = read(upload_ref, tx) if upload_ref else None
        metadata = upload.to_dict() if upload and upload.exists else {}
        if upload_ref and (metadata.get('ownerId') != user['uid'] or metadata.get('resultId') or metadata.get('state') == 'deleting'):
            raise ClinicalError('Upload is unavailable or belongs to another uploader', 403)
        if upload_ref:
            from services.upload_clearance import require_clean
            require_clean(db,filename,tx,metadata=metadata)
        if standalone and filename.rsplit('.', 1)[-1].lower() not in ('pdf', 'png', 'jpg', 'jpeg', 'jfif', 'webp', 'bmp'):
            raise ClinicalError('Choose a PDF or supported image')
        consultation_id = order_data.get('consultationId') or payload.get('consultationId')
        if payload.get('consultationId') and order_data.get('consultationId') and payload['consultationId'] != order_data['consultationId']:
            raise ClinicalError('Result encounter does not match the order')
        if consultation_id:
            encounter = read(db.collection('consultations').document(consultation_id), tx)
            if not encounter.exists or canonical_patient_id(db, encounter.to_dict().get('patientId'), tx)[0] != pid:
                raise ClinicalError('Result encounter does not belong to this patient')
        row = {**payload, 'submissionHash': submission_hash, 'patientId': pid, 'patient': patient.get('name') or ' '.join(filter(None,(patient.get('f_name'),patient.get('m_name'),patient.get('l_name')))), 'orderId': order_id,
               'consultationId': consultation_id,
               'fileUrl': f'/api/v1/upload/{filename}' if filename else None, 'filename': filename,
               'test': payload.get('test') or order_data.get('details'), 'biomarkers': biomarkers,
               'attachment': {'filename': filename, 'originalFilename': metadata.get('originalFilename'),
                              'contentType': metadata.get('contentType'), 'sizeBytes': metadata.get('sizeBytes')} if filename else None,
               'notes': text(payload.get('notes', ''), 'notes'), 'schemaVersion': 2,
               'state': 'extracted' if payload.get('ocrProvenance') else 'submitted',
               'processingState': 'extracted' if payload.get('ocrProvenance') else ('not-applicable' if payload.get('documentCategory') in ('imaging', 'other') else 'not-started'),
               'documentReviewState': 'awaiting-review', 'observationVerificationState': 'unverified',
               'status': 'submitted', 'uploadedBy': user['uid'], 'uploaderRole': user['role'],
               'reviewedBy': None, 'reviewedAt': None, 'revision': 1,
               'date': datetime.now(timezone.utc).date().isoformat(), 'created_at': firestore.SERVER_TIMESTAMP}
        row.update(intakeState='pending', observationRevision=0, submissionNotes=row['notes'])
        from services.document_notifications import notification_plan, write_notifications
        notifications = notification_plan(db, tx, row, ref.id, 'submitted', user['uid']) if filename else []
        if filename and not biomarkers and not payload.get('ocrProvenance') and payload.get('documentCategory', 'laboratory') == 'laboratory':
            from services.document_processing import create_read_job
            from services.subscriptions import patient_clinic_id, reserve_use
            try:
                count_read = reserve_use(db, tx, patient_clinic_id(patient), 'labReads')
            except ClinicalError as limit:
                # The upload itself is never refused: the report is stored, and values can be entered by hand.
                row.update(processingState='not-started', processingMessage=str(limit))
            else:
                row.update(processingGeneration=1, processingState='queued')
                row['processingTaskId'] = create_read_job(tx, db, row, ref.id)
                count_read()
        tx.create(ref, row)
        if order_ref:
            # A requested replacement may follow a completed order (the doctor then reviews the new file).
            replacing = bool(payload.get('replacesId')) and order_data.get('resultId') == payload.get('replacesId')
            if order_data.get('status') == 'cancelled' or (order_data.get('status') == 'completed' and not replacing) or (order_data.get('resultId') and order_data.get('resultId') != payload.get('replacesId')):
                raise ClinicalError('Order already has a result or is closed', 409)
            tx.update(order_ref, {'resultId': ref.id, 'resultUrl': row['fileUrl'], 'resultFilename': filename,
                                  'resultNotes': row['notes'], 'status': 'submitted', 'updated_at': firestore.SERVER_TIMESTAMP})
        if upload_ref:
            tx.update(upload_ref, {'patientId': pid, 'orderId': order_id, 'resultId': ref.id, 'state': 'linked', 'expiresAt': None})
        if replaced_ref:
            tx.update(replaced_ref, {'replacedBy': ref.id, 'revision': (old_report.get('revision') or 0) + 1})
        write_notifications(db, tx, notifications)
        return lab_view({k: v for k, v in row.items() if k != 'created_at'}, ref.id)
    return atomic(db, submit)

def review_result(db, user, result_id, payload):
    from services.clinical_permissions import require_doctor
    require_doctor(user)
    payload = object_payload(payload, {'expectedRevision', 'biomarkers', 'notes', 'state', 'ocrProvenance', 'patientId','sourceCompared'})
    expected = payload.get('expectedRevision')
    if type(expected) is not int or expected < 0:
        raise ClinicalError('expectedRevision must be a non-negative integer')
    state = payload.get('state', 'verified')
    if state not in ('extracted', 'verified'):
        raise ClinicalError('Review state must be extracted or verified')
    if state=='verified' and user.get('role')!='Doctor':raise ClinicalError('Only a doctor can verify clinical observations',403)
    ref = db.collection('laboratory').document(result_id)
    def review(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Result not found', 404)
        row = snap.to_dict()
        if row.get('replacedBy') or row.get('documentReviewState') == 'replacement-requested':
            raise ClinicalError('This report awaits a replacement; review the new submission instead', 409)
        if row.get('filename') or row.get('fileUrl'):
            from services.upload_clearance import require_clean
            from services.uploads import filename_from_url
            require_clean(db,row.get('filename') or filename_from_url(row['fileUrl']),tx)
        if row.get('state') == 'verified':
            raise ClinicalError('Verified observations are immutable; submit a corrected result separately', 409)
        revision = row.get('revision')
        if revision is None:
            revision = 0
        if type(revision) is not int or revision < 0:
            raise ClinicalError('Result version is invalid; contact an administrator', 409)
        if expected != revision:
            raise ClinicalError('Result changed; reload before reviewing', 409)
        if state=='verified' and row.get('processingState') in ('queued','reading'):
            raise ClinicalError('The document is still being read. Reload after extraction finishes before verifying.',409)
        proof=row.get('sourceIdentityReview') or {'requiresSourceComparison':bool(row.get('filename'))}
        if state=='verified' and proof.get('multiplePatients'):
            raise ClinicalError('This source contains multiple patient labels. Request separate patient documents before verification.',422)
        if state=='verified' and proof.get('requiresSourceComparison'):
            if payload.get('sourceCompared') is not True:raise ClinicalError('Confirm the patient and observations against the original source',422)
            if proof.get('sourceSha256'):
                import os
                from pathlib import Path
                root=Path(os.getenv('UPLOAD_FOLDER') or Path(__file__).resolve().parents[1]/'uploads').resolve()
                path=(root/(row.get('filename') or '')).resolve()
                if path.parent!=root or not path.is_file():raise ClinicalError('The original source is unavailable; verification is blocked',409)
                with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
                if actual!=proof['sourceSha256']:raise ClinicalError('The original source changed; verification is blocked',409)
        order_ref = db.collection('orders').document(row['orderId']) if row.get('orderId') else None
        order = read(order_ref, tx) if order_ref else None
        stored_patient = row.get('patientId') or row.get('patient_id')
        patient_id = payload.get('patientId') or stored_patient
        patient_changes = {}
        if state == 'verified' or 'patientId' in payload:
            if not patient_id:
                raise ClinicalError('Assign this report to a patient before verification')
            patient_id, patient = canonical_patient_id(db, patient_id, tx)
            from services.clinic_registration import require_patient_clinic
            require_patient_clinic(db, user, patient, tx)
            if stored_patient:
                original_patient, _ = canonical_patient_id(db, stored_patient, tx)
                if original_patient != patient_id:
                    raise ClinicalError('An assigned report cannot be moved to another patient', 409)
            if order and order.exists:
                order_data = order.to_dict()
                order_patient, _ = canonical_patient_id(db, order_data.get('patientId'), tx)
                if order_patient != patient_id or order_data.get('resultId') not in (None, result_id):
                    raise ClinicalError('Linked order and report no longer match; reload before reviewing', 409)
            patient_changes = {'patientId': patient_id, 'patient': patient.get('name') or ' '.join(filter(None, (patient.get('f_name'), patient.get('l_name'))))}
        changes = {'state': state, 'status': state, 'revision': revision + 1,
                   **patient_changes,
                   'biomarkers': observations(payload.get('biomarkers', row.get('biomarkers', [])))}
        changes.update(observationRevision=row.get('observationRevision', 0) + 1,
                       processingGeneration=row.get('processingGeneration', 0) + 1,
                       processingState='extracted' if changes['biomarkers'] else 'not-applicable')
        if state == 'verified':
            if not changes['biomarkers'] and not row.get('fileUrl'):
                raise ClinicalError('There is no result to verify')
            changes.update(reviewedBy=user['uid'], reviewedAt=firestore.SERVER_TIMESTAMP)
            if proof.get('requiresSourceComparison'):changes['sourceComparedBy']=user['uid']
            changes.update(documentReviewState='reviewed', observationVerificationState='verified' if changes['biomarkers'] else 'unverified')
        else:
            changes.update(processingState='extracted', observationVerificationState='unverified')
            changes['ocrProvenance'] = payload.get('ocrProvenance')
            if not isinstance(changes['ocrProvenance'], dict):
                raise ClinicalError('Extraction requires OCR provenance')
        if 'notes' in payload:
            changes['notes'] = text(payload['notes'], 'notes')
        from services.document_notifications import notification_plan, write_notifications
        notifications = notification_plan(db, tx, {**row, **changes}, result_id, 'verified', user['uid']) if state == 'verified' and row.get('fileUrl') else []
        tx.update(ref, changes)
        if order_ref and order.exists and state == 'verified' and order.to_dict().get('status') != 'cancelled':
            tx.update(order_ref, {'status': 'completed', 'reviewedBy': user['uid'], 'reviewedAt': firestore.SERVER_TIMESTAMP})
        write_notifications(db, tx, notifications)
        return changes['revision']
    return atomic(db, review)


def submit_document(db, user, data):
    """Administrative submission; identity and clinical states are server controlled."""
    payload = object_payload(data, {'fileUrl', 'filename', 'notes', 'reportedAt', 'documentCategory',
                                    'orderId', 'patientId', 'replacesId', 'expectedReplacementRevision'})
    if user['role'] == 'Patient':
        if 'patientId' in payload:
            raise ClinicalError('Patient assignment comes from your account', 403)
        from utils.auth import patient_ids_for
        ids = patient_ids_for(user)
        pid = user.get('patientId') or user['uid']
        if pid not in ids:
            raise ClinicalError('Patient account is not linked to a record', 403)
        try:
            payload['patientId'] = canonical_patient_id(db, pid)[0]
        except ClinicalError:
            raise ClinicalError('Ask the clinic to link your patient record before uploading', 403)
    else:
        payload['patientId'] = text(payload.get('patientId'), 'patientId', True)
    category = payload.get('documentCategory', 'laboratory')
    if category not in ('laboratory', 'imaging', 'other'):
        raise ClinicalError('Choose laboratory, imaging or other')
    if payload.get('orderId') and category == 'other':
        raise ClinicalError('Only laboratory or imaging reports can be linked to an order')
    if payload.get('reportedAt'):
        date_value(payload['reportedAt'], 'reportedAt')
    if not payload.get('fileUrl') or not payload.get('filename'):
        raise ClinicalError('Upload an original document first')
    payload['documentCategory'] = category
    if not payload.get('orderId'):
        payload['test'] = {'laboratory': 'Laboratory report', 'imaging': 'Imaging report', 'other': 'Medical document'}[category]
    return submit_result(db, user, payload, standalone=True)


def document_review(db, user, result_id, data):
    payload = object_payload(data, {'expectedRevision', 'action', 'reason'})
    action = payload.get('action')
    if action not in ('reviewed', 'replacement-requested'):
        raise ClinicalError('Unsupported document review action')
    if user['role'] != 'Doctor' and action != 'replacement-requested':
        raise ClinicalError('Only the doctor can mark a document clinically reviewed', 403)
    reason = text(payload.get('reason', ''), 'Replacement reason', action == 'replacement-requested')
    ref = db.collection('laboratory').document(result_id)
    def update(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Report not found', 404)
        row = snap.to_dict()
        expected = payload.get('expectedRevision')
        from services.clinic_registration import require_patient_reference
        require_patient_reference(db, user, row.get('patientId') or row.get('patient_id'), tx)
        if action=='reviewed':
            from services.upload_clearance import require_clean
            from services.uploads import filename_from_url
            require_clean(db,row.get('filename') or filename_from_url(row.get('fileUrl')),tx)
        if row.get('revision') is not None and (type(row['revision']) is not int or row['revision'] < 0):
            raise ClinicalError('Report version is invalid', 409)
        if type(expected) is not int or expected < 0 or expected != (row.get('revision') or 0):
            raise ClinicalError('Report changed; reload before reviewing', 409)
        if row.get('state') == 'verified' or row.get('replacedBy'):
            raise ClinicalError('This report is already verified or replaced', 409)
        if not row.get('patientId') or not row.get('fileUrl'):
            raise ClinicalError('An assigned original document is required')
        changes = {'documentReviewState': action, 'documentReviewedBy': user['uid'],
                        'documentReviewedAt': firestore.SERVER_TIMESTAMP, 'replacementReason': reason,
                        'revision': expected + 1}
        if action == 'replacement-requested':
            changes.update(processingState='skipped', processingGeneration=row.get('processingGeneration', 0) + 1)
        # An imaging report has no values to verify: the doctor's review completes its imaging order, and a
        # replacement request reopens it so the new file can be uploaded. Only an order still linked to this report.
        imaging_order = imaging_change = None
        if row.get('documentCategory') == 'imaging' and row.get('orderId'):
            order_ref = db.collection('orders').document(row['orderId'])
            order = read(order_ref, tx)
            order_data = order.to_dict() or {} if order.exists else {}
            linked = (order.exists and order_data.get('resultId') in (None, result_id)
                      and str(order_data.get('status') or '').lower() not in ('cancelled', 'canceled'))
            if linked:
                try:
                    linked = canonical_patient_id(db, order_data.get('patientId'), tx)[0] == canonical_patient_id(db, row.get('patientId'), tx)[0]
                except ClinicalError:
                    linked = False  # an order whose patient is gone or archived is left alone; the review still proceeds
            if linked and action == 'reviewed' and order_data.get('status') != 'completed':
                imaging_order, imaging_change = order_ref, {'status': 'completed', 'reviewedBy': user['uid'], 'reviewedAt': firestore.SERVER_TIMESTAMP}
            # Only the doctor reopens a completed order; a front-desk request never erases the doctor's sign-off.
            elif linked and action == 'replacement-requested' and order_data.get('status') == 'completed' and user.get('role') == 'Doctor':
                imaging_order, imaging_change = order_ref, {'status': 'submitted', 'reviewedBy': None, 'reviewedAt': None}
        from services.document_notifications import notification_plan, write_notifications
        changed = row.get('documentReviewState') != action or action == 'replacement-requested' and row.get('replacementReason') != reason
        notifications = notification_plan(db, tx, {**row, **changes}, result_id, action, user['uid']) if changed else []
        tx.update(ref, changes)
        if imaging_order is not None:
            tx.update(imaging_order, imaging_change)
        write_notifications(db, tx, notifications)
    atomic(db, update)
    return lab_view(ref.get().to_dict(), ref.id)


def patient_lab_view(data, record_id, collection='laboratory'):
    row = lab_view(data, record_id, collection)
    # Draft machine output is not a confirmed patient-facing result.
    if row['observationVerificationState'] != 'verified':
        row['biomarkers'] = []
    # Automatically verified values reach the patient only after a doctor has seen them.
    if row.get('verificationMethod') == 'automatic' and not row.get('doctorSeenAt'):
        row['biomarkers'] = []
        row['awaitingDoctorRelease'] = True
    for internal in ('automaticVerification', 'corrections', 'doctorSeenBy'):
        row.pop(internal, None)
    row.pop('ocrProvenance', None)
    row.pop('submissionHash', None)
    row.pop('processingTaskId', None)
    return row


def administrative_lab_view(data, record_id, collection='laboratory'):
    row = patient_lab_view(data, record_id, collection)
    row['biomarkers'] = []
    row['notes'] = row.get('submissionNotes', '')
    return row


def check_intake(db, user, report_id, data):
    payload = object_payload(data, {'expectedRevision', 'confirmedPatient', 'confirmedReadable'})
    if payload.get('confirmedPatient') is not True or payload.get('confirmedReadable') is not True:
        raise ClinicalError('Confirm the patient and document readability')
    expected = payload.get('expectedRevision')
    if type(expected) is not int or expected < 0:
        raise ClinicalError('expectedRevision must be a non-negative integer')
    ref = db.collection('laboratory').document(report_id)
    def check(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Report not found', 404)
        row = snap.to_dict()
        if row.get('revision', 0) != expected:
            raise ClinicalError('Report changed; reload before checking intake', 409)
        if not row.get('patientId') or not row.get('fileUrl'):
            raise ClinicalError('An assigned original is required')
        if row.get('replacedBy') or row.get('documentReviewState') == 'replacement-requested':
            raise ClinicalError('This report is awaiting a replacement', 409)
        tx.update(ref, {'intakeState':'checked', 'intakeCheckedBy':user['uid'],
                        'intakeCheckedAt':firestore.SERVER_TIMESTAMP, 'revision':expected+1})
    atomic(db, check)
    return administrative_lab_view(ref.get().to_dict(), ref.id)
