import logging
import os
from flask import Blueprint, request, jsonify, send_from_directory, current_app
from werkzeug.utils import secure_filename
from utils.auth import requires_auth, requires_role, STAFF_ROLES, patient_ids_for
from firebase_admin import firestore
import uuid
import hashlib
import re
from datetime import datetime, timezone, timedelta
from services.clinical_contract import clinical_errors, object_payload, ClinicalError
from services.cost_limits import budget

upload_bp = Blueprint('upload', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'jfif', 'pdf', 'docx', 'webp', 'bmp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_file_content(file_storage, ext):
    """Inspect file header magic bytes to verify content matches extension."""
    try:
        header = file_storage.read(16)
        file_storage.seek(0)
        if ext == 'pdf':
            return header.startswith(b'%PDF')
        elif ext == 'png':
            return header.startswith(b'\x89PNG\r\n\x1a\n')
        elif ext in ('jpg', 'jpeg', 'jfif'):
            return header.startswith(b'\xff\xd8\xff')
        elif ext == 'webp':
            return header.startswith(b'RIFF') and header[8:12] == b'WEBP'
        elif ext == 'bmp':
            return header.startswith(b'BM')
        elif ext == 'docx':
            return header.startswith(b'PK\x03\x04')
        elif ext == 'doc':
            return header.startswith(b'\xd0\xcf\x11\xe0') or header.startswith(b'PK\x03\x04')
        return True
    except Exception:
        return False

@upload_bp.route('/', methods=['POST'])
@requires_auth
@budget('upload')
def upload_file():
    """Handles file uploads securely."""
    try:
        if 'file' not in request.files:
            return jsonify({"status": "error", "message": "No file part"}), 400
            
        file = request.files['file']
        if file.filename == '':
            return jsonify({"status": "error", "message": "No selected file"}), 400
            
        ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
        if file and allowed_file(file.filename) and validate_file_content(file, ext):
            from services.upload_safety import safe_document
            raw = file.read(16 * 1024 * 1024 + 1)
            file.seek(0)
            if len(raw)>16*1024*1024 or not safe_document(raw,ext):
                return jsonify(status='error',message='Use a readable PDF, single image, or DOCX without active content. Encrypted, oversized, embedded or legacy DOC files are not accepted.'),400
            filename = secure_filename(file.filename)
            key=request.headers.get('X-Upload-Request-ID')
            if key is not None and not re.fullmatch(r'[A-Za-z0-9_-]{8,128}',key): raise ClinicalError('Invalid upload request key')
            identity=hashlib.sha256((request.user['uid']+':'+key).encode()).hexdigest() if key else None
            unique_filename = f"native_{identity}.{ext}" if identity else f"{uuid.uuid4().hex}.{ext}"
            
            upload_folder = current_app.config['UPLOAD_FOLDER']
            if not os.path.exists(upload_folder):
                os.makedirs(upload_folder)
                
            from services.upload_clearance import store, public_status
            upload_db = firestore.client()
            if identity:
                from services.clinical_contract import atomic,read
                command_ref=upload_db.collection('upload_request_commands').document(identity)
                command={'ownerId':request.user['uid'],'filename':unique_filename,'sha256':hashlib.sha256(raw).hexdigest()}
                def reserve(tx):
                    prior=read(command_ref,tx)
                    if prior.exists:
                        if prior.to_dict()!=command:raise ClinicalError('Upload request content changed. Retain the original request.',409)
                    else:tx.create(command_ref,command)
                atomic(upload_db,reserve)
            previous=upload_db.collection('uploaded_files').document(unique_filename).get()
            if identity and previous.exists:
                row=previous.to_dict()
                if row.get('ownerId')!=request.user['uid'] or row.get('uploadRequestHash')!=identity or row.get('sourceSha256')!=hashlib.sha256(raw).hexdigest(): raise ClinicalError('Upload request content changed. Review the retained upload.',409)
                return jsonify(status='success',filename=unique_filename,url=f'/api/v1/upload/{unique_filename}',resultId=row.get('resultId'),**public_status(row)),200
            store(upload_db, upload_folder, unique_filename, raw, {
                'ownerId': request.user['uid'], 'ownerRole': request.user['role'],
                'state': 'unattached', 'originalFilename': filename,
                'contentValidation': 'structural-v1',
                **({'uploadRequestHash':identity} if identity else {}),
                'contentType': file.mimetype, 'sizeBytes': len(raw),
                'expiresAt': datetime.now(timezone.utc) + timedelta(days=7),
                'created_at': firestore.SERVER_TIMESTAMP
            })
            row=upload_db.collection('uploaded_files').document(unique_filename).get().to_dict() or {}
            return jsonify(status='success',
                filename=unique_filename,url=f'/api/v1/upload/{unique_filename}',
                **public_status(row)), 201 if row.get('scanState')=='clean' else 202

            
        return jsonify({"status": "error", "message": "File type not allowed or invalid file format"}), 400
    except ClinicalError as error:
        from services.public_errors import expected_error
        return expected_error(error)
    except Exception as error:
        logging.getLogger('operations').warning('upload_not_confirmed exception_type=%s',type(error).__name__)
        return jsonify(status='error', message='Upload could not be confirmed. Refresh your documents before retrying.'), 503

@upload_bp.route('/pages', methods=['POST'])
@requires_auth
@clinical_errors
@budget('join')
def join_pages():
    """Join the caller's own cleared uploads into one multi-page report."""
    from services.document_pages import join_uploads
    from services.upload_clearance import public_status
    data = object_payload(request.get_json(silent=True), {'filenames'})
    row, name = join_uploads(firestore.client(), request.user, current_app.config['UPLOAD_FOLDER'], data.get('filenames'))
    return jsonify(status='success', filename=name, url=f'/api/v1/upload/{name}', resultId=row.get('resultId'),
                   **public_status(row)), 201 if row.get('scanState') == 'clean' else 202

@upload_bp.route('/request-status',methods=['POST'])
@requires_auth
@clinical_errors
def upload_request_status():
    data=object_payload(request.get_json(silent=True),{'requestId','extension','sha256'})
    key,ext,digest=data.get('requestId'),data.get('extension'),data.get('sha256')
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}',key) or not isinstance(ext,str) or ext not in ALLOWED_EXTENSIONS or not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest): raise ClinicalError('Invalid retained upload reference')
    identity=hashlib.sha256((request.user['uid']+':'+key).encode()).hexdigest();name=f'native_{identity}.{ext}'
    db=firestore.client();command=db.collection('upload_request_commands').document(identity).get()
    if command.exists and command.to_dict()!={'ownerId':request.user['uid'],'filename':name,'sha256':digest}:raise ClinicalError('Retained upload request changed',409)
    snap=db.collection('uploaded_files').document(name).get()
    if not snap.exists:return jsonify(status='success',state='unconfirmed',upload=None),200
    row=snap.to_dict()
    if row.get('ownerId')!=request.user['uid'] or row.get('uploadRequestHash')!=identity or row.get('sourceSha256')!=digest:raise ClinicalError('Retained upload changed; clinic review is required',409)
    from services.upload_clearance import public_status
    return jsonify(status='success',state='confirmed',upload={'filename':name,'url':'/api/v1/upload/'+name,'resultId':row.get('resultId'),**public_status(row)}),200

@upload_bp.route('/<filename>', methods=['DELETE'])
@requires_auth
@clinical_errors
def discard_upload(filename):
    from services.uploads import remove_unattached
    remove_unattached(firestore.client(), current_app.config['UPLOAD_FOLDER'], filename, request.user)
    return jsonify(status='success'), 200

@upload_bp.route('/cleanup-unattached', methods=['POST'])
@requires_auth
@requires_role(['Administrator'])
@clinical_errors
def cleanup_uploads():
    from services.uploads import expired_unattached_page, remove_unattached
    data = object_payload(request.get_json(silent=True) or {}, {'dryRun', 'cursor'})
    review = expired_unattached_page(firestore.client(), data.get('cursor'))
    candidates = review['items']
    deleted = []
    skipped = []
    if data.get('dryRun', True) is False:
        from services.clinical_contract import ClinicalError
        for filename in candidates:
            try:
                remove_unattached(firestore.client(), current_app.config['UPLOAD_FOLDER'], filename, request.user)
                deleted.append(filename)
            except ClinicalError:
                skipped.append(filename)
    return jsonify(status='success', candidates=candidates, deleted=deleted, skipped=skipped, hasMore=review['hasMore'], nextCursor=review['nextCursor'], scanned=review['scanned']), 200

def accessible_upload(db,user,filename):
    from services.upload_clearance import safe_path, folder
    from services.clinical_contract import ClinicalError
    try:safe_path(folder(),filename)
    except ClinicalError:raise ClinicalError('Upload unavailable',404) from None
    snap=db.collection('uploaded_files').document(filename).get()
    row=snap.to_dict() if snap.exists else {}
    if user['role'] in STAFF_ROLES:
        from services.clinic_registration import patient_clinics, patient_reference_visible
        clinics = patient_clinics(db, user)
        if clinics is None:
            return row
        patient_id = row.get('patientId')
        if patient_id and patient_reference_visible(db, patient_id, clinics):
            return row
        owner_id = row.get('ownerId')
        if not patient_id and owner_id == user['uid'] and (row.get('state') == 'unattached' or None in clinics):
            return row
        if not patient_id and isinstance(owner_id, str) and row.get('state') == 'unattached' and None in clinics:
            owner = db.collection('users').document(owner_id).get().to_dict() or {}
            linked = owner.get('patientId')
            if owner.get('role') == 'Patient' and linked and patient_reference_visible(db, linked, clinics):
                return row
        raise ClinicalError('Upload unavailable', 403)
    if row.get('ownerId')==user['uid']:
        return row
    url='/api/v1/upload/'+filename
    for pid in patient_ids_for(user):
        for collection,field in [('orders','pdfUrl'),('orders','resultUrl'),('laboratory','fileUrl'),('laboratories','fileUrl'),('requests','fileUrl')]:
            matches=db.collection(collection).where(field,'==',url).where('patientId','==',pid).limit(1).stream()
            if any(d.to_dict().get('status')=='Released' if collection=='requests' else True for d in matches):
                return row
    from services.clinical_contract import ClinicalError
    raise ClinicalError('Upload unavailable',403)

@upload_bp.route('/security', methods=['GET'])
@requires_auth
@clinical_errors
def security_queue():
    from services.upload_clearance import public_status
    db=firestore.client();query=db.collection('uploaded_files')
    if request.user['role']!='Administrator':query=query.where('ownerId','==',request.user['uid'])
    rows=[]
    for snap in query.limit(100).stream():
        row=snap.to_dict();status=public_status(row)
        rows.append({'filename':snap.id,'originalFilename':row.get('originalFilename') or 'Document',
                     'url':'/api/v1/upload/'+snap.id,'state':row.get('state'),**status,
                     'canRetry':status['retryable'] and (request.user['role']=='Administrator' or row.get('ownerId')==request.user['uid']),
                     'canAttach':row.get('ownerId')==request.user['uid'] and row.get('state')=='unattached' and status['scanState']=='clean'})
    return jsonify(status='success',data=rows,limit=100,mayHaveMore=len(rows)==100)

@upload_bp.route('/<filename>', methods=['GET'])
@requires_auth
@clinical_errors
def get_file(filename):
    from io import BytesIO
    from flask import send_file
    from services.upload_clearance import require_clean
    db=firestore.client(); row=accessible_upload(db,request.user,filename)
    raw=require_clean(db,filename,metadata=row)
    response=send_file(BytesIO(raw),download_name=filename,as_attachment=True)
    response.headers['Content-Security-Policy']="sandbox; default-src 'none'; frame-ancestors 'none'"
    response.headers['Cache-Control']='no-store'
    return response

@upload_bp.route('/<filename>/scan', methods=['GET'])
@requires_auth
@clinical_errors
def scan_status(filename):
    from services.upload_clearance import public_status,require_clean
    from services.clinical_contract import ClinicalError
    db=firestore.client();row=accessible_upload(db,request.user,filename)
    result=public_status(row)
    if result['scanState']=='clean':
        try: require_clean(db,filename,metadata=row)
        except ClinicalError:
            result={'scanState':'scan-failed','retryable':False,'message':'Cleared file changed or is unavailable. Preserve it for review and upload a new document.'}
    return jsonify(status='success',**result)

@upload_bp.route('/<filename>/scan', methods=['POST'])
@requires_auth
@clinical_errors
@budget('scan-retry')
def retry_scan(filename):
    from services.upload_clearance import retry,public_status
    object_payload(request.get_json(silent=True) or {},set())
    db=firestore.client(); retry(db,filename,request.user)
    return jsonify(status='success',**public_status(db.collection('uploaded_files').document(filename).get().to_dict())),202

@upload_bp.route('/extract-labs', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Administrator'])
@budget('extract')
def extract_labs():
    """
    Automated Clinical OCR & Text Extraction Endpoint.
    Extracts laboratory biomarkers, reference ranges, and abnormal flags from document text.
    """
    try:
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            return jsonify({'status': 'error', 'message': 'Provide a text object for extraction.'}), 400
        raw_text = data.get('text', '')
        if not isinstance(raw_text, str) or not raw_text.strip():
            return jsonify({"status": "error", "message": "No document text provided for extraction"}), 400
        if len(raw_text) > 200_000:
            return jsonify({'status': 'error', 'message': 'Document text exceeds 200,000 characters. Split the report.'}), 400

        from ai_engine import AIEngine
        extraction_result = AIEngine.parse_and_extract_lab_document(raw_text)

        return jsonify({
            "status": "success",
            "extracted": extraction_result
        }), 200
    except Exception as e:
        logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": 'Service unavailable. Please retry.'}), 500
