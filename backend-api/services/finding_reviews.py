"""Load only trusted, current-note review records for gateway analysis."""
import re
from flask import has_request_context, request
from services.clinical_contract import ClinicalError
from clinical_core import ENGINE_VERSION
from clinical_core.finding_review import notes_hash
from clinical_core.evidence_engine import ranking_policy_hash


def resolve_reviews(db, patient_id, current):
    ids = current.get('findingReviewIds', [])
    if not isinstance(ids, list) or len(ids) > 30 or any(not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{64}', key) for key in ids) or len(set(ids)) != len(ids):
        raise ClinicalError('Invalid finding review references')
    if not ids:
        return []
    actor = request.user if has_request_context() else {}
    result = []
    for key in ids:
        snap = db.collection('ai_finding_reviews').document(key).get()
        if not snap.exists:
            raise ClinicalError('Finding review is unavailable', 409)
        review = snap.to_dict()
        if review.get('patientId') != patient_id or review.get('ownerId') != actor.get('uid'):
            raise ClinicalError('Finding review is unavailable to this account or patient', 403)
        if review.get('notesHash') != notes_hash(current) or review.get('engineVersion') != ENGINE_VERSION or review.get('rankingPolicyHash') != ranking_policy_hash():
            raise ClinicalError('Source notes or engine changed. Review findings again.', 409)
        if review.get('priorReviewIds') != [r['id'] for r in result]:
            raise ClinicalError('Finding review sequence changed. Run a fresh analysis.', 409)
        result.append({k:v for k,v in review.items() if k not in ('requestFingerprint', 'priorReviewIds')})
    return result
