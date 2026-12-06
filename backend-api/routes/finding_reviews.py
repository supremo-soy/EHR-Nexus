"""Immutable interpretation reviews linked to authorized stored diagnostic results."""
import hashlib
import json
import re
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from firebase_admin import firestore
from utils.auth import requires_auth, requires_role, CLINICAL_ROLES, can_access_task, patient_access_error
from services.clinical_contract import atomic, read, ClinicalError, clinical_errors, object_payload
from services.ai.diagnostic_engine import matches_active_engine
from clinical_core.finding_review import REVIEW_FIELDS

finding_reviews_bp = Blueprint('finding_reviews', __name__)

@finding_reviews_bp.route('/analysis-requests/status', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def analysis_request_status():
    data = object_payload(request.get_json(silent=True), {'patientId', 'analysisRequestId'})
    from services.clinical_contract import document_id
    document_id(data.get('patientId'), 'patientId')
    request_id = data.get('analysisRequestId')
    if not isinstance(request_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', request_id): raise ClinicalError('Invalid analysis request key')
    denied = patient_access_error(data['patientId'])
    if denied: return denied
    # Use the original canonical ID from the retained command, not a newly merged alias.
    key = hashlib.sha256(json.dumps([request.user['uid'], data['patientId'], 'correlate', request_id]).encode()).hexdigest()
    snap = firestore.client().collection('tasks').document(key).get()
    if not snap.exists: return jsonify(status='success', state='unconfirmed', taskId=None), 200
    row = snap.to_dict()
    if row.get('ownerId') != request.user['uid'] or row.get('patientId') != data['patientId'] or row.get('kind') != 'correlate': raise ClinicalError('Analysis needs review',409)
    return jsonify(status='success', state='confirmed', taskId=key), 200

@finding_reviews_bp.route('/tasks/<task_id>/context-status', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def diagnostic_context_status(task_id):
    data = object_payload(request.get_json(silent=True), {'current'})
    from services.diagnostic_currentness import analysis_context_status
    status = analysis_context_status(firestore.client(), request.user, task_id, data.get('current'))
    from utils.audit import log_action
    log_action(request.user['uid'], None, 'Doctor', 'READ_DIAGNOSTIC_CONTEXT_STATUS', 'tasks/'+task_id)
    return jsonify(status), 200


@finding_reviews_bp.route('/tasks/<task_id>/finding-reviews', methods=['POST'])
@requires_auth
@requires_role(['Doctor'])
@clinical_errors
def create_finding_review(task_id):
    data = object_payload(request.get_json(silent=True), {'findingId', 'contextHash', 'corrected', 'reason', 'requestId', 'expectedInputFingerprint'})
    if not isinstance(data.get('requestId'), str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}', data['requestId']):
        raise ClinicalError('A valid review request key is required')
    corrected = object_payload(data.get('corrected'), REVIEW_FIELDS)
    if set(corrected) != set(REVIEW_FIELDS) or any(corrected[key] not in values for key, values in REVIEW_FIELDS.items()):
        raise ClinicalError('Choose a supported assertion, timing and experiencer')
    reason = data.get('reason')
    if not isinstance(reason, str) or not 10 <= len(reason.strip()) <= 1000:
        raise ClinicalError('Explain the correction in 10–1000 characters')
    db = firestore.client()
    task_ref = db.collection('tasks').document(task_id)
    snapshot = task_ref.get()
    if not snapshot.exists or not can_access_task(request.user, snapshot.to_dict()):
        raise ClinicalError('Analysis is unavailable to this account', 403)
    denied = patient_access_error(snapshot.to_dict().get('patientId'))
    if denied:
        return denied
    key = hashlib.sha256(json.dumps([request.user['uid'], task_id, data['requestId']]).encode()).hexdigest()
    ref = db.collection('ai_finding_reviews').document(key)
    fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    prior = ref.get()
    if prior.exists:
        if prior.to_dict().get('requestFingerprint') != fingerprint: raise ClinicalError('Review request changed; use a new request key',409)
        return jsonify(status='success',reviewId=key,reviewIds=prior.to_dict()['priorReviewIds']+[key]),201
    if 'expectedInputFingerprint' in data:
        from services.diagnostic_currentness import require_current_analysis
        require_current_analysis(db, request.user, task_id, data['expectedInputFingerprint'])

    def save(tx):
        task, prior = read(task_ref, tx), read(ref, tx)
        if not task.exists or not can_access_task(request.user, task.to_dict()):
            raise ClinicalError('Analysis is unavailable to this account', 403)
        if prior.exists:
            if prior.to_dict().get('requestFingerprint') != fingerprint:
                raise ClinicalError('Review request changed; use a new request key', 409)
            return prior.to_dict()
        row = task.to_dict()
        result = row.get('result')
        if row.get('status') != 'SUCCESS' or row.get('kind') != 'correlate' or not isinstance(result, list) or not result:
            raise ClinicalError('A completed diagnostic analysis is required', 409)
        prediction = result[0]
        if prediction.get('contextHash') != data.get('contextHash') or not matches_active_engine(prediction.get('provenance')):
            raise ClinicalError('Analysis changed or uses an older engine; run it again', 409)
        finding = next((f for f in prediction.get('findingEvidence', []) if f.get('findingId') == data.get('findingId')), None)
        if not finding:
            raise ClinicalError('Finding does not belong to this analysis', 400)
        original = {key: finding[key] for key in REVIEW_FIELDS}
        if original == corrected:
            raise ClinicalError('Change an interpretation before saving a correction')
        review = {'id': key, 'taskId': task_id, 'patientId': row['patientId'], 'ownerId': request.user['uid'],
                  'findingId': finding['findingId'], 'contextHash': prediction['contextHash'], 'notesHash': prediction['notesHash'],
                  'engineVersion': prediction['provenance']['engineVersion'], 'rankingPolicyHash': prediction['provenance']['rankingPolicyHash'],
                  'original': original, 'corrected': corrected, 'source': finding['source'], 'sourceText': finding['sourceText'],
                  'concept': finding['concept'], 'reason': reason.strip(), 'reviewedAt': datetime.now(timezone.utc).isoformat(),
                  'priorReviewIds': [r['id'] for r in prediction.get('findingReviews', [])], 'requestFingerprint': fingerprint,
                  'trainingEligible': False}
        tx.create(ref, review)
        tx.create(db.collection('auditLogs').document(), {'action': 'AI_FINDING_INTERPRETATION_CORRECTED',
                  'actorId': request.user['uid'], 'resourceId': key, 'taskId': task_id, 'timestamp': firestore.SERVER_TIMESTAMP})
        return review

    review = atomic(db, save)
    return jsonify(status='success', reviewId=key, reviewIds=review['priorReviewIds'] + [key]), 201
