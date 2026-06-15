import os
import uuid
from flask import Blueprint, request, jsonify, send_from_directory, current_app
from werkzeug.utils import secure_filename
from firebase_admin import firestore
import datetime

upload_bp = Blueprint('upload', __name__)
db = firestore.client()

ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@upload_bp.route('/', methods=['POST'])
def upload_file():
    """Upload a file (e.g., lab result)."""
    try:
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
                "url": f"/api/upload/files/{new_filename}" # Endpoint to serve the file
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
def get_file(filename):
    """Serve the uploaded file."""
    try:
        return send_from_directory(current_app.config['UPLOAD_FOLDER'], filename)
    except Exception as e:
        return jsonify({"status": "error", "message": "File not found"}), 404
