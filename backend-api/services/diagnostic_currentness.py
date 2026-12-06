"""Check a stored analysis against freshly authorized chart/history/lab context."""
import hashlib
import json
from datetime import datetime, timezone
from services.clinical_contract import ClinicalError
from utils.auth import can_access_task


def analysis_context_status(db, user, task_id, current=None):
    snap = db.collection('tasks').document(task_id).get()
    if not snap.exists or not can_access_task(user, snap.to_dict()):
        raise ClinicalError('Analysis is unavailable to this account', 403)
    task = snap.to_dict()
    if task.get('kind') != 'correlate' or task.get('ownerId') != user['uid']:
        raise ClinicalError('A diagnostic task owned by this doctor is required', 403)
    expires = task.get('expiresAt')
    if not isinstance(expires, datetime) or expires <= datetime.now(timezone.utc):
        raise ClinicalError('Analysis expired; review current inputs before a new analysis', 409)
    payload = db.collection('task_payloads').document(task_id).get()
    args = payload.to_dict().get('args') if payload.exists else None
    if not isinstance(args, dict) or not isinstance(args.get('2'), dict):
        raise ClinicalError('Analysis context is unavailable; review current inputs before a new analysis', 409)
    if current is None:
        current = dict(args['2'])
        reviews = (current.pop('clinicalContext', None) or {}).get('findingReviews') or []
        if reviews: current['findingReviewIds'] = [row['id'] for row in reviews]
    if not isinstance(current, dict): raise ClinicalError('Current inputs must be an object')
    from services.clinical_context import assemble_context
    values = assemble_context(db, task['patientId'], current)
    fingerprint = hashlib.sha256(json.dumps(list(values), sort_keys=True, default=str).encode()).hexdigest()
    from clinical_core import ENGINE_VERSION
    from clinical_core.evidence_engine import ranking_policy_hash
    result = task.get('result')
    from services.ai.diagnostic_engine import active_identity
    ENGINE_VERSION, knowledge_hash = active_identity()
    engine_current = isinstance(result, list) and all(isinstance(row, dict) and isinstance(row.get('provenance'), dict)
        and row['provenance'].get('engineVersion') == ENGINE_VERSION and row['provenance'].get('rankingPolicyHash') == knowledge_hash for row in result)
    return {'status': 'success', 'taskId': task_id, 'patientId': task['patientId'],
            'contextCurrent': fingerprint == task.get('inputFingerprint'),
            'engineCurrent': engine_current,
            'inputFingerprint': task.get('inputFingerprint'), 'taskStatus': task.get('status'),
            'policy': 'Recheck chart, verified laboratories and signed amendments; no result is a diagnosis or release approval'}


def require_current_analysis(db, user, task_id, expected):
    if not isinstance(expected, str) or len(expected) != 64:
        raise ClinicalError('The checked analysis fingerprint is required')
    status = analysis_context_status(db, user, task_id)
    if not status['contextCurrent'] or not status['engineCurrent'] or status['inputFingerprint'] != expected:
        raise ClinicalError('Patient history, source review or diagnostic inputs changed. Run a fresh analysis before review.', 409)
