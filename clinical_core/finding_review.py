"""Apply gateway-verified mention corrections, preserving original source notes."""
import hashlib
import json
from .nlp import mark_conflicts
from .input_validation import ClinicalInputError

REVIEW_FIELDS = {'assertion': ('affirmed', 'negated', 'uncertain'),
                 'temporality': ('current', 'historical'), 'experiencer': ('patient', 'family')}


def notes_hash(current):
    return hashlib.sha256(json.dumps([current.get('subjective') or '', current.get('objective') or ''], ensure_ascii=True).encode()).hexdigest()


def identify_findings(findings, current):
    digest = notes_hash(current)
    for index, finding in enumerate(findings):
        finding['findingId'] = hashlib.sha256(json.dumps([digest, index, finding['concept'], finding['source'], finding['sourceText']]).encode()).hexdigest()
    return findings


def apply_reviews(findings, reviews):
    by_id = {f['findingId']: f for f in findings}
    for review in reviews:
        finding = by_id.get(review['findingId'])
        if finding is None or any(finding[key] != review['original'][key] for key in REVIEW_FIELDS):
            raise ClinicalInputError('Finding review is stale. Run analysis again from the source notes.')
        finding.setdefault('originalInterpretation', {key: finding[key] for key in REVIEW_FIELDS})
        finding.update(review['corrected'])
        finding['reviewId'] = review['id']
    return mark_conflicts(findings)
