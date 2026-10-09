import logging
import os
from flask import Blueprint, request, jsonify, send_from_directory, current_app
from werkzeug.utils import secure_filename
from utils.auth import requires_auth, requires_role, STAFF_ROLES, patient_ids_for
from firebase_admin import firestore
import uuid
from datetime import datetime, timezone, timedelta
from services.clinical_contract import clinical_errors, object_payload

upload_bp = Blueprint('upload', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'doc', 'docx'}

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
        elif ext in ('jpg', 'jpeg'):
            return header.startswith(b'\xff\xd8\xff')
        elif ext == 'docx':
            return header.startswith(b'PK\x03\x04')
        elif ext == 'doc':
            return header.startswith(b'\xd0\xcf\x11\xe0') or header.startswith(b'PK\x03\x04')
        return True
    except Exception:
        return False

@upload_bp.route('/', methods=['POST'])
@requires_auth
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
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            
            upload_folder = current_app.config['UPLOAD_FOLDER']
            if not os.path.exists(upload_folder):
                os.makedirs(upload_folder)
                
            file_path = os.path.join(upload_folder, unique_filename)
            file.save(file_path)
            try:
                from services.clinical_contract import atomic
                upload_db = firestore.client()
                atomic(upload_db, lambda tx: tx.create(upload_db.collection('uploaded_files').document(unique_filename), {
                    'ownerId': request.user['uid'], 'ownerRole': request.user['role'],
                    'state': 'unattached', 'originalFilename': filename,
                    'contentType': file.mimetype, 'sizeBytes': os.path.getsize(file_path),
                    'expiresAt': datetime.now(timezone.utc) + timedelta(days=7),
                    'created_at': firestore.SERVER_TIMESTAMP
                }))
            except Exception:
                os.remove(file_path)
                raise
            
            return jsonify({
                "status": "success",
                "message": "File uploaded successfully",
                "filename": unique_filename,
                "url": f"/api/v1/upload/{unique_filename}"
            }), 201
            
        return jsonify({"status": "error", "message": "File type not allowed or invalid file format"}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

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
    from services.uploads import expired_unattached, remove_unattached
    data = object_payload(request.get_json(silent=True) or {}, {'dryRun'})
    candidates = expired_unattached(firestore.client())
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
    return jsonify(status='success', candidates=candidates, deleted=deleted, skipped=skipped), 200

@upload_bp.route('/<filename>', methods=['GET'])
@requires_auth
def get_file(filename):
    """Serve uploaded files securely with authentication and role-based access control."""
    try:
        user = request.user
        role = user.get('role', 'Patient')
        uid = user.get('uid', user.get('user_id', 'unknown'))

        upload_folder = current_app.config['UPLOAD_FOLDER']
        safe_filename = secure_filename(filename)
        file_path = os.path.join(upload_folder, safe_filename)
        
        if not os.path.exists(file_path):
            return jsonify({"status": "error", "message": "File not found"}), 404

        # Staff can view medical documents
        if role in STAFF_ROLES:
            return send_from_directory(upload_folder, safe_filename)

        # For Patients, verify that the document belongs to them
        db = firestore.client()
        has_access = False
        target_url = f"/api/v1/upload/{safe_filename}"

        owner_doc = db.collection('uploaded_files').document(safe_filename).get()
        if owner_doc.exists and owner_doc.to_dict().get('ownerId') == uid and owner_doc.to_dict().get('ownerRole') == 'Patient':
            has_access = True
        # Historical generated files require a real record relationship.
        for patient_id in patient_ids_for(user):
            if has_access:
                break
            for collection, field in [('orders', 'pdfUrl'), ('orders', 'resultUrl'),
                                      ('laboratory', 'fileUrl'), ('laboratories', 'fileUrl'), ('requests', 'fileUrl')]:
                matches = db.collection(collection).where(field, '==', target_url).where('patientId', '==', patient_id).limit(1).stream()
                if any(matches):
                    has_access = True
                    break

        if not has_access:
            return jsonify({"status": "error", "message": "Unauthorized access to this document"}), 403

        return send_from_directory(upload_folder, safe_filename)
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": "Failed to retrieve file", "error": str(e)}), 500

@upload_bp.route('/extract-labs', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def extract_labs():
    """
    Automated Clinical OCR & Text Extraction Endpoint.
    Extracts laboratory biomarkers, reference ranges, and abnormal flags from document text.
    """
    try:
        data = request.json or {}
        raw_text = data.get('text', '')
        
        # If uploaded as a file
        if not raw_text and 'file' in request.files:
            file = request.files['file']
            try:
                raw_text = file.read().decode('utf-8', errors='ignore')
            except:
                pass
                
        if not raw_text:
            return jsonify({"status": "error", "message": "No document text provided for extraction"}), 400

        from ai_engine import AIEngine
        extraction_result = AIEngine.parse_and_extract_lab_document(raw_text)

        return jsonify({
            "status": "success",
            "extracted": extraction_result
        }), 200
    except Exception as e:
        logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        return jsonify({"status": "error", "message": str(e)}), 500
