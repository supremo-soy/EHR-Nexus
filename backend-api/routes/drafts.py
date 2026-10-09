"""Private server drafts. Browser storage never contains clinical note text."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, CLINICAL_ROLES
from services.clinical_contract import atomic, read, ClinicalError, clinical_errors

drafts_bp = Blueprint('drafts', __name__)

def draft_ref(patient_id):
    owner = request.user['uid']
    key = hashlib.sha256(json.dumps([owner, patient_id], separators=(',', ':')).encode()).hexdigest()
    return firestore.client().collection('clinical_drafts').document(key)

@drafts_bp.route('/<patient_id>/draft', methods=['GET', 'PUT', 'DELETE'])
@requires_auth
@requires_role(CLINICAL_ROLES)
@clinical_errors
def clinical_draft(patient_id):
    # This route can only address the caller's own draft, including for admins.
    ref = draft_ref(patient_id)
    if request.method == 'GET':
        doc = ref.get()
        if not doc.exists:
            return jsonify({'draft': None, 'revision': 0}), 200
        draft = doc.to_dict()
        if draft.get('ownerId') != request.user['uid'] or draft.get('patientId') != patient_id:
            return jsonify({'status': 'error', 'message': 'Access denied to this draft'}), 403
        expires = draft.get('expiresAt')
        revision = draft.get('revision', 0)
        if not draft.get('formData') or not isinstance(expires, datetime) or expires <= datetime.now(timezone.utc):
            return jsonify({'draft': None, 'revision': revision}), 200
        return jsonify({'draft': {'formData': draft['formData'], 'savedAt': draft['savedAt'], 'revision': revision}, 'revision': revision}), 200
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({'status': 'error', 'message': 'Draft payload must be an object'}), 400
    deleting = request.method == 'DELETE'
    form = None if deleting else data.get('formData')
    if not deleting and (not isinstance(form, dict) or len(json.dumps(form).encode()) > 128 * 1024):
        return jsonify({'status': 'error', 'message': 'Invalid draft or draft exceeds 128 KB'}), 400
    expected = request.args.get('expectedRevision') if deleting else data.get('expectedRevision', 0)
    if deleting and isinstance(expected, str) and expected.isdigit():
        expected = int(expected)
    if type(expected) is not int or expected < 0:
        raise ClinicalError('expectedRevision must be a non-negative integer')
    now = datetime.now(timezone.utc)
    owner = request.user['uid']
    def commit(transaction):
        doc = read(ref, transaction)
        current = doc.to_dict() if doc.exists else {}
        if current and (current.get('ownerId') != owner or current.get('patientId') != patient_id):
            raise ClinicalError('Access denied to this draft', 403)
        revision = current.get('revision', 0)
        if expected != revision:
            raise ClinicalError('This draft changed in another tab or device. Reload the server draft before saving or discarding.', 409)
        # Keep the revision when clearing to prevent a stale save resurrecting a deleted note.
        transaction.set(ref, {
            'ownerId': owner, 'patientId': patient_id,
            'consultationId': (form or {}).get('id'), 'formData': form,
            'revision': revision + 1, 'savedAt': now.isoformat(),
            'expiresAt': now + timedelta(days=7), 'updated_at': firestore.SERVER_TIMESTAMP,
        })
        return revision + 1
    revision = atomic(firestore.client(), commit)
    return jsonify({'status': 'success', 'savedAt': now.isoformat(), 'revision': revision}), 200
