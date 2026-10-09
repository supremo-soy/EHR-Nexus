"""Offline complete-pipeline evaluation. Results are evidence, never approval."""
from collections import Counter, defaultdict
from datetime import date
import math
from . import ENGINE_VERSION
from .correlator import correlate_diagnostics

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

def evaluate_dataset(data, predict=correlate_diagnostics):
    dataset = data['dataset']
    cases = data['cases']
    if not isinstance(cases, list) or not cases or not isinstance(dataset.get('source'), str) or not dataset['source'].strip() or dataset.get('independent') is not True or not dataset.get('trainingEndDate'):
        raise ValueError('Independent dataset provenance and non-empty reviewed cases are required')
    training_patients, training_sites = set(dataset.get('trainingPatientIds', [])), set(dataset.get('trainingSiteIds', []))
    if not training_patients or not training_sites:
        raise ValueError('Training patient/site inventory is required to audit separation')
    seen, totals, subgroups = set(), Counter(), defaultdict(Counter)
    conditions = defaultdict(Counter)
    for case in cases:
        key = case.get('patientKey')
        if not key or key in seen or key in training_patients or not case.get('siteKey') or case['siteKey'] in training_sites:
            raise ValueError('Duplicate or overlapping patient/site partition')
        if date.fromisoformat(case['indexDate']) <= date.fromisoformat(dataset['trainingEndDate']) or case.get('outcomeReviewed') is not True:
            raise ValueError('Cases must follow training cutoff and have clinician-reviewed outcomes')
        if not isinstance(case.get('confirmedDiagnosis'), str) or not case['confirmedDiagnosis'].strip():
            raise ValueError('A reviewed diagnosis label is required')
        seen.add(key)
        rows = predict(case.get('patient', {}), case.get('history', []), case.get('current', {}))
        ranked = [row['condition'].removeprefix('Consider: ') for row in rows if row.get('rankingScore') is not None]
        truth = case['confirmedDiagnosis']
        top = ranked[0] if ranked else None
        totals['cases'] += 1
        totals['abstentions'] += top is None
        totals['top1Correct'] += top == truth
        totals['top3Correct'] += truth in ranked[:3]
        conditions[truth]['support'] += 1
        conditions[truth]['truePositive'] += top == truth
        conditions[truth]['falseNegative'] += top != truth
        if top and top != truth:
            conditions[top]['falsePositive'] += 1
        age = case.get('patient', {}).get('age')
        age_group = 'unknown' if not isinstance(age, (int, float)) or isinstance(age, bool) else 'under40' if age < 40 else '40plus'
        for group in (f"site:{case['siteKey']}", f"sex:{case.get('patient', {}).get('sexAtBirth') or 'unknown'}", f"age:{age_group}"):
            subgroups[group]['cases'] += 1
            subgroups[group]['top1Correct'] += top == truth
            subgroups[group]['abstentions'] += top is None
    n = totals['cases']
    per_condition = {}
    for name, counts in conditions.items():
        tp, fp, fn = counts['truePositive'], counts['falsePositive'], counts['falseNegative']
        per_condition[name] = {**dict(counts), 'precision': tp / (tp + fp) if tp + fp else None,
                               'recall': tp / (tp + fn) if tp + fn else None,
                               'precision95CI': interval(tp, tp+fp), 'recall95CI': interval(tp, tp+fn)}
    return {'engineVersion': ENGINE_VERSION, 'releaseStatus': 'pending-independent-clinical-review',
            'evaluationScope': 'complete-hybrid-pipeline', 'datasetSource': dataset['source'], 'counts': dict(totals),
            'coverage': 1 - totals['abstentions'] / n, 'top1AccuracyAllCases': totals['top1Correct'] / n,
            'top3RecallAllCases': totals['top3Correct'] / n, 'perCondition': per_condition,
            'coverage95CI': interval(n-totals['abstentions'], n), 'top1Accuracy95CI': interval(totals['top1Correct'], n),
            'top3Recall95CI': interval(totals['top3Correct'], n),
            'subgroups': {group: {**dict(counts), 'top1Accuracy95CI': interval(counts['top1Correct'], counts['cases']),
                                  'insufficientEvidence': counts['cases'] < 20} for group, counts in subgroups.items()},
            'calibration': {'status': 'unavailable', 'reason': 'This engine emits rankings, not calibrated probabilities'},
            'limitations': ['Counts below 20 are insufficient subgroup evidence', 'Clinical acceptance thresholds require review; Wilson intervals assume independent cases and do not correct subgroup multiplicity',
                            'No probability, safety or release approval is established by running this script']}
