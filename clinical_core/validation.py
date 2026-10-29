"""Offline release evidence checks. No approval, credentials or database access."""
import hashlib
import json
from datetime import datetime
from . import ENGINE_VERSION
from .evidence_ranking import load_policy
from .nlp import NLP_VERSION


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def release_evidence_issues(evidence, card, rules):
    """Fail closed on stale, synthetic, incomplete or unreviewed evidence."""
    from .governance import governance_issues
    issues = governance_issues(evidence, card)
    from .governance import software_identity
    expected = {'engineVersion': ENGINE_VERSION, 'nlpVersion': NLP_VERSION,'softwareIdentityHash':digest(software_identity()),
                'rankingPolicyHash': load_policy()['hash'], 'ruleSetHash': digest(rules)}
    if evidence.get('reportSchemaVersion') != 3 or evidence.get('datasetKind') != 'independent-clinical':
        issues.append('Independent clinical report schema 3 is required')
    artifacts = {name: card.get('artifactHashes', {}).get(name) for name in ('disease_rf_model.pkl', 'encoder_disease.pkl', 'encoder_gender.pkl')}
    if any(not isinstance(value, str) or len(value) != 64 for value in artifacts.values()):
        issues.append('Model artifact hashes are missing')
    if evidence.get('pipelineIdentity') != {**expected, 'modelVersion': card.get('modelVersion'), 'mlStatus': 'available', 'modelArtifactHashes': artifacts}:
        issues.append('Evaluated engine, NLP, rules, policy or model does not match this release')
    if not evidence.get('datasetHash') or evidence.get('counts', {}).get('errors', 0):
        issues.append('Dataset identity is missing or evaluation contains errors')
    review = evidence.get('acceptanceReview') or {}
    # Criteria are clinician-specified before evaluation, not invented by the engine.
    criteria = evidence.get('acceptanceCriteria') or {}
    dataset_review = evidence.get('datasetReview') or {}
    if (dataset_review.get('independent') is not True or not dataset_review.get('outcomeReviewer') or
            not dataset_review.get('provenanceReviewedBy')):
        issues.append('Independent dataset and outcome review are missing')
    try:
        approved_at = datetime.fromisoformat(criteria['approvedAt'])
        evaluated_at = datetime.fromisoformat(evidence['evaluatedAt'])
        reviewed_at = datetime.fromisoformat(review['reviewedAt'])
        if not all(t.tzinfo for t in (approved_at, evaluated_at, reviewed_at)) or not approved_at <= evaluated_at <= reviewed_at:
            raise ValueError('Invalid review order')
    except (KeyError, TypeError, ValueError):
        issues.append('Criteria approval, evaluation and review require ordered timezone-aware timestamps')
    if (not criteria.get('approvedBy') or not criteria.get('approvedAt') or
            not criteria.get('intendedUse') or not criteria.get('targetPopulation') or
            not criteria.get('criteria') or evidence.get('criteriaAssessment', {}).get('passed') is not True):
        issues.append('Predeclared acceptance criteria are missing or not met')
    try:
        recalculated = assess_criteria(evidence, criteria)
        if not recalculated['passed'] or recalculated != evidence.get('criteriaAssessment'):
            issues.append('Acceptance criteria results do not match report metrics')
    except (ValueError, TypeError):
        issues.append('Acceptance criteria cannot be verified')
    if (evidence.get('reviewDecision') != 'approved-for-intended-use' or not evidence.get('reviewedBy') or
            not evidence.get('reviewRationale') or evidence.get('counts', {}).get('cases', 0) <= 0 or
            not evidence.get('perCondition') or not evidence.get('subgroups')):
        issues.append('Clinical decision and condition/subgroup evidence are incomplete')
    report_body = {k: v for k, v in evidence.items() if k not in ('reportHash', 'acceptanceReview', 'reviewDecision', 'reviewedBy', 'reviewRationale')}
    if (evidence.get('reportHash') != digest(report_body) or review.get('reportHash') != digest(report_body) or not review.get('reviewedAt') or
            not review.get('monitoringPlan') or not review.get('rollbackPlan') or
            review.get('decision') != 'approved-for-intended-use'):
        issues.append('Hash-bound clinical review, monitoring and rollback plans are required')
    return issues


def assess_criteria(report, criteria):
    """Explicit numeric criteria only; unavailable metrics never pass."""
    checks = []
    for criterion in criteria.get('criteria', []):
        if not isinstance(criterion, dict) or set(criterion) != {'metric', 'operator', 'value'}:
            raise ValueError('Criteria require metric, operator and value')
        path, op, threshold = criterion['metric'], criterion['operator'], criterion['value']
        if op not in ('>=', '<=') or isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            raise ValueError('Invalid acceptance criterion')
        import math
        if not math.isfinite(threshold) or not isinstance(path, list) or not path or any(not isinstance(k, str) for k in path):
            raise ValueError('Invalid metric path or threshold')
        value = report
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        available = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        checks.append({**criterion, 'observed': value, 'passed': bool(available and (value >= threshold if op == '>=' else value <= threshold))})
    return {'passed': bool(checks) and all(c['passed'] for c in checks), 'checks': checks,
            'meaning': 'Mechanical criteria check only; not clinical approval'}


def compare_reports(current, baseline):
    if current.get('datasetHash') != baseline.get('datasetHash') or not current.get('datasetHash'):
        raise ValueError('Baseline comparison requires the exact same dataset')
    metrics = ('coverage', 'top1AccuracyAllCases', 'top3RecallAllCases')
    return {'baselinePipeline': baseline.get('pipelineIdentity'),
            'deltas': {name: current[name] - baseline[name] for name in metrics},
            'meaning': 'Descriptive paired-dataset deltas; not statistical significance or release approval'}
