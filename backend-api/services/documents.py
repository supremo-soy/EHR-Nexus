"""Durable prescription jobs; explicit retry uses frozen signing snapshots."""
from datetime import datetime, timezone, timedelta
from flask import current_app
import uuid
from firebase_admin import firestore
from services.clinical_contract import atomic, read, ClinicalError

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
        if job['status'] == 'ready':
            return job
        if job.get('leaseUntil') and job['leaseUntil'] > now:
            raise ClinicalError('Document generation is in progress', 409)
        tx.update(job_ref, {'status': 'processing', 'leaseId': lease_id, 'leaseUntil': now + timedelta(minutes=5)})
        return job
    job = atomic(db, claim)
    if job['status'] == 'ready':
        return {'status': 'ready', 'url': job['url']}
    from routes.pdf_generator import generate_prescription_pdf
    filename = f'prescription_{order_id}_{lease_id}.pdf'
    url = f'/api/v1/upload/{filename}'
    failure = False
    try:
        clinic = current_app.config.get('CLINIC_DOCUMENT_INFO', {'name': 'Clinic', 'address': '', 'contact': ''})
        generate_prescription_pdf(job['prescription'], clinic, job['doctor'], job['patient'],
                                  filename=filename, upload_dir=current_app.config['UPLOAD_FOLDER'])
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
                   'patientId': job['patientId'], 'ownerId': job['doctorId'], 'ownerRole': 'Doctor', 'created_at': firestore.SERVER_TIMESTAMP})
    atomic(db, finish)
    if failure:
        raise ClinicalError('The encounter is saved; its prescription document failed. Retry document generation.', 503)
    return {'status': 'ready', 'url': url}
