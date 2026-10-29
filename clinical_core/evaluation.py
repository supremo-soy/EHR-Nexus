"""Offline complete-pipeline evaluation. Results are evidence, never approval."""
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import math
from . import ENGINE_VERSION
from .correlator import correlate_diagnostics
from .validation import digest, assess_criteria

def interval(successes, total):
    """Two-sided 95% Wilson interval for a binomial proportion."""
    if total == 0:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z*z/total
    center = (p + z*z/(2*total)) / denominator
    radius = z * math.sqrt(p*(1-p)/total + z*z/(4*total*total)) / denominator
    return [max(0, center-radius), min(1, center+radius)]

def evaluate_dataset(data, predict=correlate_diagnostics, remote_predict=None):
    evaluated_at = datetime.now(timezone.utc).isoformat()
    dataset = data['dataset']
    cases = data['cases']
    if not isinstance(cases, list) or not cases or not isinstance(dataset.get('source'), str) or not dataset['source'].strip() or dataset.get('independent') is not True or not dataset.get('trainingEndDate'):
        raise ValueError('Independent dataset provenance and non-empty reviewed cases are required')
    training_patients, training_sites = set(dataset.get('trainingPatientIds', [])), set(dataset.get('trainingSiteIds', []))
    if not training_patients or not training_sites:
        raise ValueError('Training patient/site inventory is required to audit separation')
    if not isinstance(dataset.get('tuningPatientIds'),list) or not isinstance(dataset.get('tuningSiteIds'),list) or not dataset.get('tuningEndDate'):
        raise ValueError('Explicit tuning patient/site inventory and cutoff are required, including empty inventories')
    training_patients.update(dataset['tuningPatientIds']);training_sites.update(dataset['tuningSiteIds'])
    cutoff=max(date.fromisoformat(dataset['trainingEndDate']),date.fromisoformat(dataset['tuningEndDate']))
    # Validate the complete partition before executing any predictions.
    validated = set()
    for case in cases:
        key = case.get('patientKey')
        if not key or key in validated or key in training_patients or not case.get('siteKey') or case['siteKey'] in training_sites:
            raise ValueError('Duplicate or overlapping patient/site partition')
        if date.fromisoformat(case['indexDate']) <= cutoff or case.get('outcomeReviewed') is not True:
            raise ValueError('Cases must follow training cutoff and have clinician-reviewed outcomes')
        from .governance import CASE_TYPES
        if case.get('caseType') not in CASE_TYPES or type(case.get('expectedAbstain')) is not bool:
            raise ValueError('Reviewed case type and explicit abstention expectation are required')
        if case['caseType'] in ('missing-input','out-of-scope') and not case['expectedAbstain']:
            raise ValueError('Unsupported and missing-input cases must require abstention')
        if not isinstance(case.get('confirmedDiagnosis'), str) or not case['confirmedDiagnosis'].strip():
            raise ValueError('A reviewed diagnosis label is required')
        validated.add(key)
    totals, subgroups = Counter(), defaultdict(Counter)
    identities = []
    from .governance import software_identity
    software=software_identity();case_types=Counter();difficult=[];required_abstentions=unsafe_rankings=0;parity_failures=0
    model_execution=Counter()
    conditions = defaultdict(Counter)
    for index,case in enumerate(cases):
        rows = predict(case.get('patient', {}), case.get('history', []), case.get('current', {}))
        if remote_predict is not None:
            remote=remote_predict(case.get('patient',{}),case.get('history',[]),case.get('current',{}))
            parity_failures+=digest(rows)!=digest(remote)
        if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
            raise ValueError('Invalid pipeline result; evaluation cannot complete')
        if any(row.get('probability') is not None or (row.get('rankingScore') is not None and
                (isinstance(row['rankingScore'],bool) or not isinstance(row['rankingScore'],(float,int)) or not math.isfinite(row['rankingScore']))) for row in rows):
            raise ValueError('Unapproved probability or invalid ranking score cannot enter release evidence')
        for row in rows:
            provenance = row.get('provenance') or {}
            identity = {key: provenance.get(key) for key in ('engineVersion', 'nlpVersion', 'rankingPolicyHash', 'ruleSetHash', 'modelVersion', 'mlStatus', 'modelArtifactHashes','softwareIdentityHash')}
            if identity['softwareIdentityHash']!=digest(software):
                raise ValueError('Executing pipeline source/runtime differs from the evaluation identity')
            if identities and identity != identities[0]:
                raise ValueError('Pipeline identity changed during evaluation')
            identities.append(identity)
        ranked = [row['condition'].removeprefix('Consider: ') for row in rows if row.get('rankingScore') is not None]
        truth = case['confirmedDiagnosis']
        top = ranked[0] if ranked else None
        case_types[case['caseType']]+=1
        model_execution['eligibleCases']+=any((row.get('provenance') or {}).get('mlInputStatus')=='eligible-for-recorded-scope' for row in rows)
        model_execution['scoredCases']+=any(type(row.get('rawModelScore')) in (int,float) and math.isfinite(row['rawModelScore']) for row in rows)
        if case['expectedAbstain']:
            required_abstentions+=1;unsafe_rankings+=top is not None
        if (case['expectedAbstain'] and top is not None) or (not case['expectedAbstain'] and top!=truth):
            difficult.append({'caseOrdinal':index+1,'failure':'unsafe-ranking' if case['expectedAbstain'] else 'missed-reviewed-outcome',
                              'caseType':case['caseType']})
        totals['cases'] += 1
        totals['abstentions'] += top is None
        correct = not case['expectedAbstain'] and top == truth
        totals['top1Correct'] += correct
        totals['top3Correct'] += not case['expectedAbstain'] and truth in ranked[:3]
        if not case['expectedAbstain']:
            conditions[truth]['support'] += 1
            conditions[truth]['truePositive'] += top == truth
            conditions[truth]['falseNegative'] += top != truth
        if top and (case['expectedAbstain'] or top != truth):
            conditions[top]['falsePositive'] += 1
        age = case.get('patient', {}).get('age')
        age_group = 'unknown' if not isinstance(age, (int, float)) or isinstance(age, bool) else 'under40' if age < 40 else '40plus'
        for group in (f"site:{case['siteKey']}", f"sex:{case.get('patient', {}).get('sexAtBirth') or 'unknown'}", f"age:{age_group}"):
            subgroups[group]['cases'] += 1
            subgroups[group]['top1Correct'] += correct
            subgroups[group]['abstentions'] += top is None
    n = totals['cases']
    per_condition = {}
    for name, counts in conditions.items():
        tp, fp, fn = counts['truePositive'], counts['falsePositive'], counts['falseNegative']
        per_condition[name] = {'support':counts['support'],'truePositive':tp,'falsePositive':fp,'falseNegative':fn, 'precision': tp / (tp + fp) if tp + fp else None,
                               'recall': tp / (tp + fn) if tp + fn else None,
                               'precision95CI': interval(tp, tp+fp), 'recall95CI': interval(tp, tp+fn)}
    report = {'reportSchemaVersion': 3, 'evaluatedAt': evaluated_at,
            'softwareIdentity':software,'caseTypes':dict(case_types),'difficultCases':difficult,
            'modelExecution':{'eligibleCases':model_execution['eligibleCases'],'scoredCases':model_execution['scoredCases'],
                              'meaning':'Actual secondary model-score coverage; loaded artifacts alone do not establish model execution or accuracy'},
            'abstentionAssessment':{'requiredCases':required_abstentions,'unsafeRankings':unsafe_rankings,
                                  'appropriateAbstention95CI':interval(required_abstentions-unsafe_rankings,required_abstentions)},
            'parityAssessment':{'passed':remote_predict is not None and parity_failures==0,'casesCompared':n if remote_predict is not None else 0,
                                'mismatches':parity_failures,'datasetHash':digest(data),'softwareIdentity':software},
            'datasetKind': dataset.get('kind', 'unspecified'),
            'datasetHash': digest(data), 'pipelineIdentity': identities[0],
            'engineVersion': ENGINE_VERSION, 'releaseStatus': 'pending-independent-clinical-review',
            'evaluationScope': 'complete-hybrid-pipeline', 'datasetSource': dataset['source'], 'counts': dict(totals),
            'coverage': 1 - totals['abstentions'] / n, 'top1AccuracyAllCases': totals['top1Correct'] / n,
            'top3RecallAllCases': totals['top3Correct'] / n, 'perCondition': per_condition,
            'coverage95CI': interval(n-totals['abstentions'], n), 'top1Accuracy95CI': interval(totals['top1Correct'], n),
            'top3Recall95CI': interval(totals['top3Correct'], n),
            'subgroups': {group: {**dict(counts), 'top1Accuracy95CI': interval(counts['top1Correct'], counts['cases']),
                                  'coverage95CI':interval(counts['cases']-counts['abstentions'],counts['cases']),
                                  'sampleSizeApproval':'pending-clinical-statistical-review'} for group, counts in subgroups.items()},
            'calibration': {'status': 'unavailable', 'reason': 'This engine emits rankings, not calibrated probabilities'},
            'limitations': ['Subgroup sample adequacy requires a predeclared clinical/statistical plan; no default sample size establishes adequacy', 'Clinical acceptance thresholds require review; Wilson intervals assume independent cases and do not correct subgroup multiplicity',
                            'No probability, safety or release approval is established by running this script']}
    report['counts']['errors'] = 0  # Pipeline exceptions fail the run; they are never omitted as abstentions.
    report['acceptanceCriteria'] = dataset.get('acceptanceCriteria') or {}
    partition={key:dataset.get(key) for key in ('trainingPatientIds','trainingSiteIds','tuningPatientIds','tuningSiteIds','trainingEndDate','tuningEndDate')}
    report['datasetReview'] = {key: dataset.get(key) for key in ('independent', 'outcomeReviewer', 'provenanceReviewedBy', 'trainingEndDate','tuningEndDate',
        'lawfulUseReviewedBy','deidentificationReviewedBy','sampleSizeRationale')}
    report['datasetReview']['separationAuditHash']=digest(partition)
    report['criteriaAssessment'] = assess_criteria(report, report['acceptanceCriteria'])
    report['reportHash'] = digest(report)
    return report
