from flask import Blueprint, jsonify, request
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role
from utils.audit import log_action

laboratory_bp = Blueprint('laboratory', __name__)

@laboratory_bp.route('', methods=['GET'])
@requires_auth
def get_laboratory_results():
    """Fetch laboratory results (filtered by patientId if Patient)."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        db = firestore.client()
        
        patient_filter = request.args.get('patientId') or request.args.get('patient_id')

        # Merge both 'laboratory' and 'laboratories' collections so no reports are hidden
        raw_docs = []
        for col_name in ['laboratory', 'laboratories']:
            col_ref = db.collection(col_name)
            if role == 'Patient':
                raw_docs.extend(list(col_ref.where('patientId', '==', uid).stream()))
                raw_docs.extend(list(col_ref.where('patient_id', '==', uid).stream()))
            elif patient_filter:
                raw_docs.extend(list(col_ref.where('patientId', '==', patient_filter).stream()))
                raw_docs.extend(list(col_ref.where('patient_id', '==', patient_filter).stream()))
            else:
                raw_docs.extend(list(col_ref.stream()))
        
        from utils.lab_ranges import analyze_biomarker

        labs = []
        seen_ids = set()
        for doc in raw_docs:
            if doc.id in seen_ids:
                continue
            seen_ids.add(doc.id)
            lab_data = doc.to_dict()
            lab_data['id'] = doc.id
            
            biomarkers = lab_data.get('biomarkers', [])
            enriched_biomarkers = []
            for bm in biomarkers:
                name = bm.get('name', '')
                val = bm.get('value', '')
                status = bm.get('status', 'Normal')
                ref = bm.get('ref') or bm.get('referenceRange', 'N/A')
                
                status_calc, ref_calc = analyze_biomarker(name, val)
                if status_calc in ['High', 'Low']:
                    status = status_calc
                if ref_calc != 'N/A':
                    ref = ref_calc
                    
                enriched_biomarkers.append({
                    "name": name,
                    "value": val,
                    "status": status,
                    "ref": ref,
                    "referenceRange": ref,
                    "system": bm.get('system', '')
                })
            lab_data['biomarkers'] = enriched_biomarkers
            lab_data['impression'] = lab_data.get('impression', '')
            labs.append(lab_data)
            
        log_action(uid, user.get('email'), role, 'READ_LAB_RESULTS', 'laboratory')
            
        return jsonify(labs), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@laboratory_bp.route('', methods=['POST'])
@requires_auth
@requires_role(['Healthcare Worker', 'Administrator', 'Doctor'])
def upload_laboratory_result():
    """Upload a new laboratory result with structured biomarkers and AI impression."""
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
            
        db = firestore.client()
        current_date = datetime.datetime.now().strftime("%b %d, %Y")

        # Standardize and preserve all biomarker attributes
        raw_biomarkers = data.get('biomarkers', [])
        formatted_biomarkers = []
        for bm in raw_biomarkers:
            ref_val = bm.get('ref') or bm.get('referenceRange', 'N/A')
            formatted_biomarkers.append({
                "name": bm.get('name', ''),
                "value": str(bm.get('value', '')),
                "status": bm.get('status', 'Normal'),
                "ref": ref_val,
                "referenceRange": ref_val,
                "system": bm.get('system', '')
            })
        
        new_lab = {
            "patient": data.get('patient', 'Unknown Patient'),
            "patientId": data.get('patientId') or data.get('patient_id', ''),
            "test": data.get('test', 'General Lab Test'),
            "type": data.get('type', 'pdf'), # pdf, image, or ocr_extracted
            "status": data.get('status', 'ready'), # ready, processing, duplicate
            "date": data.get('date') or current_date,
            "fileUrl": data.get('fileUrl', ''),
            "biomarkers": formatted_biomarkers,
            "impression": data.get('impression', ''),
            "rawText": data.get('rawText', ''),
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        update_time, doc_ref = db.collection('laboratory').add(new_lab)
        new_lab['id'] = doc_ref.id
        
        response_data = new_lab.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'CREATE_LAB_RESULT', f"laboratory/{doc_ref.id}")
        
        return jsonify({
            "status": "success",
            "message": "Laboratory result metadata uploaded",
            "lab": response_data
        }), 201
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@laboratory_bp.route('/<lab_id>', methods=['PUT', 'PATCH'])
@requires_auth
@requires_role(['Healthcare Worker', 'Administrator', 'Doctor'])
def update_laboratory_result(lab_id):
    """Update a laboratory result (approval, biomarkers, impression, status)."""
    try:
        data = request.json or {}
        db = firestore.client()
        
        target_ref = None
        for col_name in ['laboratory', 'laboratories']:
            ref = db.collection(col_name).document(lab_id)
            if ref.get().exists:
                target_ref = ref
                break
                
        if not target_ref:
            target_ref = db.collection('laboratory').document(lab_id)
            
        update_data = data.copy()
        update_data['updated_at'] = firestore.SERVER_TIMESTAMP
        
        # Standardize biomarkers if provided
        if 'biomarkers' in update_data:
            formatted_bms = []
            for bm in update_data['biomarkers']:
                ref_val = bm.get('ref') or bm.get('referenceRange', 'N/A')
                formatted_bms.append({
                    "name": bm.get('name', ''),
                    "value": str(bm.get('value', '')),
                    "status": bm.get('status', 'Normal'),
                    "ref": ref_val,
                    "referenceRange": ref_val,
                    "system": bm.get('system', '')
                })
            update_data['biomarkers'] = formatted_bms
            
        target_ref.set(update_data, merge=True)
        
        # If this lab is linked to a patient request, synchronize approval status
        request_id = data.get('requestId')
        if not request_id:
            lab_doc = target_ref.get()
            if lab_doc.exists:
                request_id = lab_doc.to_dict().get('requestId')
                
        if request_id:
            req_ref = db.collection('requests').document(request_id)
            if req_ref.get().exists:
                status_to_set = "Released" if update_data.get('approvalStatus') == 'Approved' else update_data.get('status', 'Released')
                req_update = {
                    "status": status_to_set,
                    "releasedAt": datetime.datetime.now().strftime("%b %d, %Y"),
                    "labId": lab_id
                }
                if 'biomarkers' in update_data:
                    req_update['biomarkers'] = update_data['biomarkers']
                if 'impression' in update_data:
                    req_update['impression'] = update_data['impression']
                    
                req_ref.set(req_update, merge=True)
                
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        log_action(uid, user.get('email'), user.get('role'), 'UPDATE_LAB_RESULT', f"laboratory/{lab_id}")
        
        return jsonify({
            "status": "success",
            "message": "Laboratory result updated successfully"
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

