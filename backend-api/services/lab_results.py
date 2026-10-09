"""Canonical observations and explicit human verification."""
import hashlib
from datetime import datetime, timezone
from firebase_admin import firestore
from services.clinical_contract import (ClinicalError, atomic, read, object_payload,
    canonical_patient_id, text, date_value)

LAB_FIELDS = {'patientId', 'orderId', 'consultationId', 'test', 'patient', 'type', 'fileUrl',
              'filename', 'notes', 'biomarkers', 'specimen', 'collectedAt', 'reportedAt', 'ocrProvenance'}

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
    row['biomarkers'] = [{**bm, 'unit': bm.get('unit', bm.get('units')),
                          'referenceRange': bm.get('referenceRange', bm.get('ref'))}
                         for bm in row.get('biomarkers', []) if isinstance(bm, dict)]
    return row

def submit_result(db, user, payload, order_id=None):
    payload = object_payload(payload, LAB_FIELDS)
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
    if user['role'] == 'Patient' and not order_id:
        raise ClinicalError('Patients submit results against their own lab order', 403)
    biomarkers = observations(payload.get('biomarkers', []))
    from services.encounters import digest
    submission_hash = digest({**payload, 'orderId': order_id})
    if user['role'] == 'Patient' and (biomarkers or payload.get('ocrProvenance')):
        raise ClinicalError('Clinical extraction must be performed by staff', 403)
    if not filename and not biomarkers:
        raise ClinicalError('A file or measured observations are required')
    for field in ('collectedAt', 'reportedAt'):
        if payload.get(field):
            date_value(payload[field][:10], field)
    if payload.get('ocrProvenance') and not isinstance(payload['ocrProvenance'], dict):
        raise ClinicalError('ocrProvenance must be an object')
    ref = db.collection('laboratory').document(hashlib.sha256(filename.encode()).hexdigest() if filename else None)
    def submit(tx):
        previous = read(ref, tx)
        order_ref = db.collection('orders').document(order_id) if order_id else None
        order = read(order_ref, tx) if order_ref else None
        order_data = order.to_dict() if order and order.exists else {}
        if order_ref and not order_data:
            raise ClinicalError('Order not found', 404)
        if order_ref and order_data.get('type') != 'Laboratory Request':
            raise ClinicalError('Results require a laboratory order')
        requested = order_data.get('patientId') or payload.get('patientId')
        if authorized is not None and requested not in authorized:
            raise ClinicalError('Access denied to this order', 403)
        pid, patient = canonical_patient_id(db, requested, tx)
        if payload.get('patientId') and canonical_patient_id(db, payload['patientId'], tx)[0] != pid:
            raise ClinicalError('Result patient does not match its order')
        if previous.exists:
            old = previous.to_dict()
            if old.get('patientId') != pid or old.get('orderId') != order_id or old.get('uploadedBy') != user['uid']:
                raise ClinicalError('This file is already linked to another submission', 409)
            if old.get('submissionHash') != submission_hash:
                raise ClinicalError('This file was already submitted with different content', 409)
            return lab_view(old, ref.id)
        upload_ref = db.collection('uploaded_files').document(filename) if filename else None
        upload = read(upload_ref, tx) if upload_ref else None
        metadata = upload.to_dict() if upload and upload.exists else {}
        if upload_ref and (metadata.get('ownerId') != user['uid'] or metadata.get('resultId') or metadata.get('state') == 'deleting'):
            raise ClinicalError('Upload is unavailable or belongs to another uploader', 403)
        consultation_id = order_data.get('consultationId') or payload.get('consultationId')
        if payload.get('consultationId') and order_data.get('consultationId') and payload['consultationId'] != order_data['consultationId']:
            raise ClinicalError('Result encounter does not match the order')
        if consultation_id:
            encounter = read(db.collection('consultations').document(consultation_id), tx)
            if not encounter.exists or canonical_patient_id(db, encounter.to_dict().get('patientId'), tx)[0] != pid:
                raise ClinicalError('Result encounter does not belong to this patient')
        row = {**payload, 'submissionHash': submission_hash, 'patientId': pid, 'patient': patient.get('name'), 'orderId': order_id,
               'consultationId': consultation_id,
               'fileUrl': f'/api/v1/upload/{filename}' if filename else None, 'filename': filename,
               'test': payload.get('test') or order_data.get('details'), 'biomarkers': biomarkers,
               'attachment': {'filename': filename, 'originalFilename': metadata.get('originalFilename'),
                              'contentType': metadata.get('contentType'), 'sizeBytes': metadata.get('sizeBytes')} if filename else None,
               'notes': text(payload.get('notes', ''), 'notes'), 'schemaVersion': 2,
               'state': 'extracted' if payload.get('ocrProvenance') else 'submitted',
               'status': 'submitted', 'uploadedBy': user['uid'], 'uploaderRole': user['role'],
               'reviewedBy': None, 'reviewedAt': None, 'revision': 1,
               'date': datetime.now(timezone.utc).date().isoformat(), 'created_at': firestore.SERVER_TIMESTAMP}
        tx.create(ref, row)
        if order_ref:
            if order_data.get('status') in ('completed', 'cancelled') or order_data.get('resultId'):
                raise ClinicalError('Order already has a result or is closed', 409)
            tx.update(order_ref, {'resultId': ref.id, 'resultUrl': row['fileUrl'], 'resultFilename': filename,
                                  'resultNotes': row['notes'], 'status': 'submitted', 'updated_at': firestore.SERVER_TIMESTAMP})
        if upload_ref:
            tx.update(upload_ref, {'patientId': pid, 'orderId': order_id, 'resultId': ref.id, 'state': 'linked', 'expiresAt': None})
        return lab_view({k: v for k, v in row.items() if k != 'created_at'}, ref.id)
    return atomic(db, submit)

def review_result(db, user, result_id, payload):
    payload = object_payload(payload, {'expectedRevision', 'biomarkers', 'notes', 'state', 'ocrProvenance'})
    state = payload.get('state', 'verified')
    if state not in ('extracted', 'verified'):
        raise ClinicalError('Review state must be extracted or verified')
    ref = db.collection('laboratory').document(result_id)
    def review(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Result not found', 404)
        row = snap.to_dict()
        if row.get('state') == 'verified':
            raise ClinicalError('Verified observations are immutable; submit a corrected result separately', 409)
        if payload.get('expectedRevision') != row.get('revision', 0):
            raise ClinicalError('Result changed; reload before reviewing', 409)
        order_ref = db.collection('orders').document(row['orderId']) if row.get('orderId') else None
        order = read(order_ref, tx) if order_ref else None
        changes = {'state': state, 'status': state, 'revision': row.get('revision', 0) + 1,
                   'biomarkers': observations(payload.get('biomarkers', row.get('biomarkers', [])))}
        if state == 'verified':
            if not changes['biomarkers'] and not row.get('fileUrl'):
                raise ClinicalError('There is no result to verify')
            changes.update(reviewedBy=user['uid'], reviewedAt=firestore.SERVER_TIMESTAMP)
        else:
            changes['ocrProvenance'] = payload.get('ocrProvenance')
            if not isinstance(changes['ocrProvenance'], dict):
                raise ClinicalError('Extraction requires OCR provenance')
        if 'notes' in payload:
            changes['notes'] = text(payload['notes'], 'notes')
        tx.update(ref, changes)
        if order_ref and order.exists and state == 'verified':
            tx.update(order_ref, {'status': 'completed', 'reviewedBy': user['uid'], 'reviewedAt': firestore.SERVER_TIMESTAMP})
        return changes['revision']
    return atomic(db, review)
