"""Offline clinical release controls. Recorded attestations are not independently verified approval."""
import hashlib
import platform
from pathlib import Path
from importlib.metadata import version, PackageNotFoundError

ROOT = Path(__file__).resolve().parents[1]
REVIEW_ROLES = {'physician'}
CASE_TYPES = {'in-scope', 'missing-input', 'out-of-scope', 'negation', 'verified-laboratory'}


def software_identity():
    """Pin executing source and relevant installed libraries, not just a version label."""
    files = sorted((ROOT/'clinical_core').glob('*.py')) + [ROOT/'clinical_core/ranking_policy.json']
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_text(encoding='utf-8-sig').replace('\r\n','\n').encode()).hexdigest() for p in files}
    libraries = {}
    for name in ('scikit-learn', 'numpy', 'pandas', 'joblib'):
        try: libraries[name] = version(name)
        except PackageNotFoundError: libraries[name] = None
    return {'sourceHashes': hashes, 'python': platform.python_version(), 'libraries': libraries}


def governance_issues(report, manifest):
    issues = []
    if report.get('softwareIdentity') != software_identity() or manifest.get('softwareIdentity') != report.get('softwareIdentity'):
        issues.append('Executing source and runtime must match the evaluated and approved software identity')
    data = report.get('datasetReview') or {}
    for key in ('lawfulUseReviewedBy','deidentificationReviewedBy','sampleSizeRationale','separationAuditHash'):
        if not isinstance(data.get(key),str) or not data[key].strip():
            issues.append('Dataset lawful use, deidentification, sample-size rationale and partition audit are required'); break
    criteria = report.get('acceptanceCriteria') or {}
    scope = criteria.get('clinicalScope') or {}
    if (criteria.get('approverRole') not in REVIEW_ROLES or not all(scope.get(k) for k in
            ('includedConditions','excludedPopulations','unsupportedInputs','escalationBoundaries','acceptableErrorHarms'))):
        issues.append('A qualified clinical reviewer must predeclare population, scope, exclusions, escalation and harms')
    if (type(scope.get('minimumAge')) is not int or type(scope.get('maximumAge')) is not int or
            not 16<=scope.get('minimumAge',0)<=scope.get('maximumAge',0)<=120 or scope.get('pregnancyAllowed') is not False or
            not isinstance(scope.get('allowedSexAtBirth'),list) or not scope.get('allowedSexAtBirth') or
            any(value not in ('male','female') for value in scope.get('allowedSexAtBirth',[]))):
        issues.append('An enforceable adult non-pregnancy age/sex scope is required for this model implementation')
    if not CASE_TYPES.issubset(report.get('caseTypes') or {}) or any(type((report.get('caseTypes') or {}).get(k)) is not int or report['caseTypes'][k]<=0 for k in CASE_TYPES):
        issues.append('Evaluation must include in-scope, missing-input, out-of-scope, negation and verified-laboratory cases')
    assessment=report.get('abstentionAssessment') or {}
    if not assessment.get('requiredCases') or assessment.get('unsafeRankings') != 0:
        issues.append('Required abstention cases must have zero diagnostic rankings')
    if sum(v for v in (report.get('caseTypes') or {}).values() if type(v) is int) != report.get('counts',{}).get('cases'):
        issues.append('Case-type counts must agree with the complete evaluation count')
    review=report.get('acceptanceReview') or {}
    if review.get('reviewerRole') not in REVIEW_ROLES or review.get('reviewer') != report.get('reviewedBy'):
        issues.append('Named qualified clinical release reviewer is required; administrative review cannot approve clinical use')
    if review.get('evidenceMode') != 'independently-reviewed':
        issues.append('Synthetic fixtures and self-review cannot establish clinical release acceptance')
    if manifest.get('clinicalReviewer') != review.get('reviewer') or manifest.get('clinicalScope') != scope:
        issues.append('Release manifest must name the same reviewer and approved clinical scope')
    paths=[c.get('metric') for c in criteria.get('criteria',[]) if isinstance(c,dict)]
    for condition in scope.get('includedConditions',[]):
        if any(['perCondition',condition,metric] not in paths for metric in ('support','precision','recall')):
            issues.append('Every included condition needs predeclared support, precision and recall thresholds');break
    for key,roles in (('calculatorReview',REVIEW_ROLES),('medicationReview',REVIEW_ROLES|{'pharmacist'})):
        record=review.get(key) or {}
        if (record.get('reviewerRole') not in roles or not record.get('reviewer') or
                not record.get('referenceCaseReportHash') or not record.get('limitationsAccepted') or
                record.get('softwareIdentity') != report.get('softwareIdentity')):
            issues.append('Hash-bound qualified '+key+' with reference cases and accepted limitations is required')
    parity=report.get('parityAssessment') or {}
    if parity.get('passed') is not True or parity.get('datasetHash') != report.get('datasetHash') or parity.get('softwareIdentity') != report.get('softwareIdentity'):
        issues.append('Local/remote parity evidence must match the dataset and executing software')
    usage=report.get('modelExecution') or {}
    if (type(usage.get('eligibleCases')) is not int or type(usage.get('scoredCases')) is not int or
            not 0<usage.get('scoredCases',0)<=usage.get('eligibleCases',0)<=report.get('counts',{}).get('cases',0)):
        issues.append('Clinical ML evidence must include actual in-scope model scoring, not just loaded artifacts')
    return issues


def medication_coverage():
    from .safety import KNOWN, RULE_VERSION, ALIASES
    from .constants import DRUG_CLASSES
    return {'status':'limited-manual-review-required','ruleVersion':RULE_VERSION,
            'recognizedIngredients':sorted(KNOWN),'aliases':ALIASES,'classes':DRUG_CLASSES,
            'screenedRules':['allergy','beta-lactam-review','duplicate','bleeding','serotonin','potassium','dual-ras','myopathy'],
            'notValidated':['dosing','route','timing','pregnancy','renal adjustment','hepatic adjustment','complete interaction coverage'],
            'clinicalApproval':None,'automaticPrescribing':False,'noConflictMeansSafe':False}
