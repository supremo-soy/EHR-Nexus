"""Durable prescription jobs; explicit retry uses frozen signing snapshots."""
from datetime import datetime, timezone, timedelta
from flask import current_app
import uuid
from firebase_admin import firestore
from services.clinical_contract import atomic, read, ClinicalError


def ready_file_available(db, tx, job, order_id):
    """A ready flag alone is not evidence that the cleared PDF can be served."""
    from services.uploads import filename_from_url
    from services.upload_clearance import require_clean
    try:
        filename = filename_from_url(job.get('url'))
        snapshot = read(db.collection('uploaded_files').document(filename), tx)
        metadata = snapshot.to_dict() if snapshot.exists else {}
        if (metadata.get('state') != 'linked' or metadata.get('orderId') != order_id
                or metadata.get('patientId') != job.get('patientId') or metadata.get('ownerId') != job.get('doctorId')):
            return False
        require_clean(db, filename, tx, metadata=metadata)
        return True
    except ClinicalError:
        return False

def generate_document_job(db, user, order_id):
    job_ref = db.collection('document_jobs').document(order_id)
    order_ref = db.collection('orders').document(order_id)
    now = datetime.now(timezone.utc)
    lease_id = uuid.uuid4().hex
    def claim(tx):
        snap = read(job_ref, tx)
        if not snap.exists:
            raise ClinicalError('Document job not found', 404)
        job = snap.to_dict()
        if user['role'] != 'Administrator' and job.get('doctorId') != user['uid']:
            raise ClinicalError('Only the signing doctor can generate this document', 403)
        from services.clinic_registration import require_patient_reference
        require_patient_reference(db, user, job.get('patientId'), tx)
        if job['status'] == 'ready' and ready_file_available(db, tx, job, order_id):
            return job
        from services.prescription_contract import validate_frozen
        try:
            validate_frozen(job.get('prescription') or {})
        except ClinicalError:
            changes = {'status': 'requires-review', 'leaseUntil': None,
                       'lastFailure': 'Invalid signed prescription metadata; clinician review and correction/reissue required'}
            tx.update(job_ref, changes)
            tx.update(order_ref, {'documentStatus': 'requires-review'})
            return {**job, **changes}
        if job.get('leaseUntil') and job['leaseUntil'] > now:
            raise ClinicalError('Document generation is in progress', 409)
        changes = {'status': 'processing', 'leaseId': lease_id, 'leaseUntil': now + timedelta(minutes=5)}
        tx.update(job_ref, changes)
        return {**job, **changes}
    job = atomic(db, claim)
    if job['status'] == 'requires-review':
        raise ClinicalError('This saved prescription has invalid metadata. Its signing doctor must review and correct/reissue it; retry cannot repair the signed content.', 409)
    if job['status'] == 'ready':
        return {'status': 'ready', 'url': job['url']}
    from routes.pdf_generator import generate_prescription_pdf
    filename = f'prescription_{lease_id}.pdf'
    url = f'/api/v1/upload/{filename}'
    failure = False
    clearance = {}
    try:
        clinic = job.get('clinic') or {'name': 'Clinic details not recorded', 'address': '', 'contact': ''}
        person = dict(job.get('patient') or {})
        if not person.get('name'):
            person['name'] = (order_ref.get().to_dict() or {}).get('patient')
        generate_prescription_pdf(job['prescription'], clinic, job['doctor'], person,
                                  filename=filename, upload_dir=current_app.config['UPLOAD_FOLDER'])
        from services.upload_clearance import trusted_generated,bytes_at,folder,safe_path
        clearance=trusted_generated(bytes_at(safe_path(folder(),filename)),'document_jobs/'+order_id)
    except Exception:
        failure = True
    def finish(tx):
        current = read(job_ref, tx)
        row = current.to_dict() if current.exists else {}
        if row.get('leaseId') != lease_id:
            raise ClinicalError('Document job was reclaimed; reload its status', 409)
        if failure:
            tx.update(job_ref, {'status': 'failed', 'leaseUntil': None, 'lastFailure': 'Document generation failed'})
            tx.update(order_ref, {'documentStatus': 'failed'})
        else:
            tx.update(job_ref, {'status': 'ready', 'url': url, 'leaseUntil': None, 'completed_at': firestore.SERVER_TIMESTAMP})
            tx.update(order_ref, {'documentStatus': 'ready', 'pdfUrl': url})
            tx.set(db.collection('uploaded_files').document(filename), {'state': 'linked', 'orderId': order_id,
                   'patientId': job['patientId'], 'ownerId': job['doctorId'], 'ownerRole': 'Doctor', 'created_at': firestore.SERVER_TIMESTAMP,**clearance})
    atomic(db, finish)
    if failure:
        raise ClinicalError('The encounter is saved; its prescription document failed. Retry document generation.', 503)
    return {'status': 'ready', 'url': url}
