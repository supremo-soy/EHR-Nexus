import os
import uuid
from flask import Blueprint, request, jsonify, send_from_directory, current_app
from werkzeug.utils import secure_filename
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role

upload_bp = Blueprint('upload', __name__)
db = firestore.client()

ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@upload_bp.route('/', methods=['POST'])
@requires_auth
@requires_role(['Doctor', 'Healthcare Worker', 'Administrator'])
def upload_file():
    """Upload a file (e.g., lab result)."""
    try:
        # Check file size limit (10MB)
        if request.content_length and request.content_length > 10 * 1024 * 1024:
            return jsonify({"status": "error", "message": "File size exceeds 10MB limit"}), 400
            
        if 'file' not in request.files:
            return jsonify({"status": "error", "message": "No file part"}), 400
            
        file = request.files['file']
        if file.filename == '':
            return jsonify({"status": "error", "message": "No selected file"}), 400
            
        if file and allowed_file(file.filename):
            original_filename = secure_filename(file.filename)
            extension = original_filename.rsplit('.', 1)[1].lower()
            
            # Generate a unique filename
            unique_id = str(uuid.uuid4())
            new_filename = f"{unique_id}.{extension}"
            
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], new_filename)
            file.save(filepath)
            
            # Additional metadata might be sent as form data
            patient_id = request.form.get('patientId')
            uploader_id = getattr(request, 'user', {}).get('uid', 'unknown')
            description = request.form.get('description', '')
            
            file_metadata = {
                "originalName": original_filename,
                "savedName": new_filename,
                "patientId": patient_id,
                "uploadedBy": uploader_id,
                "description": description,
                "uploadDate": firestore.SERVER_TIMESTAMP,
                "url": f"/api/v1/upload/files/{new_filename}" # Endpoint to serve the file
            }
            
            # Save metadata to Firestore if patient_id is provided
            if patient_id:
                db.collection('laboratoryResults').add(file_metadata)
            
            # Just preventing JSON serialization issue with SERVER_TIMESTAMP
            response_data = file_metadata.copy()
            response_data['uploadDate'] = datetime.datetime.now().isoformat()
            
            return jsonify({"status": "success", "file": response_data}), 201
            
        return jsonify({"status": "error", "message": "File type not allowed"}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@upload_bp.route('/files/<filename>', methods=['GET'])
@requires_auth
def get_file(filename):
    """Serve the uploaded file."""
    try:
        user = request.user
        role = user.get('role', 'Patient')
        uid = user.get('uid')

        if role == 'Patient':
            docs = db.collection('laboratoryResults').where('savedName', '==', filename).stream()
            docs_list = list(docs)
            if docs_list:
                meta = docs_list[0].to_dict()
                if meta.get('patientId') != uid:
                    return jsonify({"status": "error", "message": "Unauthorized access to this file"}), 403

        return send_from_directory(current_app.config['UPLOAD_FOLDER'], filename)
    except Exception as e:
        return jsonify({"status": "error", "message": "File not found"}), 404
