"""Private server drafts. Browser storage never contains clinical note text."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, CLINICAL_ROLES
from services.clinical_contract import atomic, read, ClinicalError, clinical_errors

drafts_bp = Blueprint('drafts', __name__)

from services.draft_identity import draft_key, draft_open


def draft_ref(patient_id):
    key = draft_key(request.user['uid'], patient_id)
    return firestore.client().collection('clinical_drafts').document(key)

def resolved_ref(patient_id, transaction=None):
    """Continue the owner's unique retained draft after an identity merge.

    Multiple retained revisions are intentionally not combined or auto-selected.
    """
    from services.patient_identity import record_ids
    db = firestore.client()
    from services.clinic_registration import require_patient_reference
    require_patient_reference(db, request.user, patient_id, transaction)
    try:
        ids = record_ids(db, patient_id, transaction, allow_archived=True)
    except ClinicalError as error:
        if error.status != 404:
            raise
        ids = {patient_id}
    candidates = []
    for pid in sorted(ids):
        ref = draft_ref(pid)
        snap = read(ref, transaction)
        if snap.exists:
            row = snap.to_dict()
            if row.get('ownerId') != request.user['uid'] or row.get('patientId') not in ids:
                raise ClinicalError('Access denied to this draft', 403)
            candidates.append(ref)
    if len(candidates) > 1:
        raise ClinicalError('Multiple retained drafts exist for this merged patient. Doctor review is required; no notes were combined or changed.', 409)
    return (candidates[0] if candidates else draft_ref(patient_id)), ids


@drafts_bp.route('/<patient_id>/draft', methods=['GET', 'PUT', 'DELETE'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def clinical_draft(patient_id):
    # This route can only address the caller's own draft, including for admins.
    if request.method == 'GET':
        ref, aliases = resolved_ref(patient_id)
        doc = ref.get()
        if not doc.exists:
            return jsonify({'draft': None, 'revision': 0}), 200
        draft = doc.to_dict()
        if draft.get('ownerId') != request.user['uid'] or draft.get('patientId') not in aliases:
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
        ref, aliases = resolved_ref(patient_id, transaction)
        doc = read(ref, transaction)
        current = doc.to_dict() if doc.exists else {}
        if current and (current.get('ownerId') != owner or current.get('patientId') not in aliases):
            raise ClinicalError('Access denied to this draft', 403)
        revision = current.get('revision', 0)
        if expected != revision:
            raise ClinicalError('This draft changed in another tab or device. Reload the server draft before saving or discarding.', 409)
        if not deleting and not draft_open(current, now):
            # A new consultation starts with its first saved draft; one already open can always continue.
            from services.clinical_contract import canonical_patient_id
            from services.subscriptions import patient_clinic_id, require_writable
            try:
                _, patient = canonical_patient_id(firestore.client(), patient_id, transaction, allow_archived=True)
            except ClinicalError as error:
                if error.status != 404: raise
                patient = {}
            require_writable(firestore.client(), patient_clinic_id(patient), transaction)
        # Keep the revision when clearing to prevent a stale save resurrecting a deleted note.
        transaction.set(ref, {
            'ownerId': owner, 'patientId': current.get('patientId') or patient_id,
            'consultationId': (form or {}).get('id'), 'formData': form,
            'revision': revision + 1, 'savedAt': now.isoformat(),
            'expiresAt': now + timedelta(days=7), 'updated_at': firestore.SERVER_TIMESTAMP,
        })
        return revision + 1
    revision = atomic(firestore.client(), commit)
    return jsonify({'status': 'success', 'savedAt': now.isoformat(), 'revision': revision}), 200
