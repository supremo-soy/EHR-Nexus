import os
from flask import Blueprint, request, jsonify, send_from_directory, current_app
from werkzeug.utils import secure_filename
from utils.auth import requires_auth, requires_role
import time

upload_bp = Blueprint('upload', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'doc', 'docx', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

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
            
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_filename = f"{int(time.time())}_{filename}"
            
            upload_folder = current_app.config['UPLOAD_FOLDER']
            if not os.path.exists(upload_folder):
                os.makedirs(upload_folder)
                
            file_path = os.path.join(upload_folder, unique_filename)
            file.save(file_path)
            
            return jsonify({
                "status": "success",
                "message": "File uploaded successfully",
                "filename": unique_filename,
                "url": f"/api/v1/upload/{unique_filename}"
            }), 201
            
        return jsonify({"status": "error", "message": "File type not allowed"}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@upload_bp.route('/<filename>', methods=['GET'])
def get_file(filename):
    """Serve uploaded files securely."""
    try:
        upload_folder = current_app.config['UPLOAD_FOLDER']
        return send_from_directory(upload_folder, filename)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error serving file: {filename} from {current_app.config.get('UPLOAD_FOLDER')}")
        return jsonify({"status": "error", "message": "File not found", "error": str(e)}), 404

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
        print(f"Lab extraction error: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500
