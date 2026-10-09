from services.operations import bounded_rows
import logging
from flask import Blueprint, request, jsonify
from firebase_admin import firestore
import datetime
from utils.auth import requires_auth, requires_role, patient_ids_for, patient_access_error
from services.clinical_contract import atomic, read, canonical_patient_id, ClinicalError, object_payload
from utils.audit import log_action

requests_bp = Blueprint('requests', __name__)
db = firestore.client()

@requests_bp.route('/', methods=['GET'])
@requires_auth
def get_requests():
    """Retrieve record requests."""
    try:
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')

        requests_ref = db.collection('requests')
        if role == 'Patient':
            docs = [doc for pid in patient_ids_for(user) for doc in bounded_rows(requests_ref.where('patientId', '==', pid))]
        else:
            docs = bounded_rows(requests_ref)
            
        requests_list = []
        for doc in docs:
            req_data = doc.to_dict()
            req_data['id'] = doc.id
            requests_list.append(req_data)
        
        # Sort by timestamp if exists
        requests_list.sort(key=lambda x: x.get('created_at', 0).timestamp() if hasattr(x.get('created_at'), 'timestamp') else 0, reverse=True)
            
        return jsonify(requests_list), 200
    except Exception as e:
        import traceback
        logging.getLogger('operations').error('operation_failed')
        return jsonify({"status": "error", "message": str(e)}), 500

@requests_bp.route('/', methods=['POST'])
@requires_auth
def create_request():
    """Create a new record request."""
    try:
        data = request.json
        required_fields = ['patient', 'type', 'date']
        if not all(k in data for k in required_fields):
            return jsonify({"status": "error", "message": "Missing required fields"}), 400
            
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        role = user.get('role', 'Patient')
        
        # Determine patient ID link
        patient_id = user.get('patientId') or uid if role == 'Patient' else data.get('patientId')
        denied = patient_access_error(patient_id, clinical=False)
        if denied: return denied
        patient_id, patient = canonical_patient_id(db, patient_id)

        new_request = {
            "patient": patient.get('name'),
            "patientId": patient_id,
            "type": data['type'],
            "reason": data.get('reason', ''),
            "date": data['date'],
            "status": 'Pending Review',
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        doc_ref = db.collection('requests').document()
        atomic(db, lambda tx: tx.create(doc_ref, new_request))
        new_request['id'] = doc_ref.id
        
        response_data = new_request.copy()
        response_data.pop('created_at', None)
        
        user = request.user
        uid = user.get('uid', user.get('user_id', 'unknown'))
        
        return jsonify({
            "status": "success",
            "request": response_data
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@requests_bp.route('/<request_id>', methods=['PUT'])
@requires_auth
@requires_role(['Secretary', 'Administrator'])
def update_request(request_id):
    """Update record request status."""
    try:
        data = object_payload(request.json, {'status', 'fileUrl', 'fileName', 'releasedAt'})
        if data.get('status') not in ('Pending Review', 'Approved', 'Released', 'Declined'):
            raise ClinicalError('Unsupported request status')
        doc_ref = db.collection('requests').document(request_id)
        def update(tx):
            snap = read(doc_ref, tx)
            if not snap.exists: raise ClinicalError('Request not found', 404)
            attachment = None
            if data.get('fileUrl'):
                from services.uploads import filename_from_url
                filename = filename_from_url(data['fileUrl'])
                attachment = db.collection('uploaded_files').document(filename)
                file = read(attachment, tx)
                row = file.to_dict() if file.exists else {}
                if row.get('ownerId') != request.user['uid'] or row.get('state') != 'unattached':
                    raise ClinicalError('The attachment is unavailable to this actor', 403)
            tx.update(doc_ref, {**data, 'updated_at': firestore.SERVER_TIMESTAMP})
            if attachment: tx.update(attachment, {'state': 'linked', 'requestId': request_id, 'patientId': snap.to_dict().get('patientId')})
        atomic(db, update)
        return jsonify({"status": "success", "message": "Request updated"}), 200
            
    except ClinicalError as exc:
        return jsonify(status='error', message=str(exc)), exc.status
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
