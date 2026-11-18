"""Combine DDXPlus counts, guideline profiles and the Columbia cross-check into
the runtime knowledge base used by the evidence engine.

Outputs:
  clinical_core/knowledge/knowledge_base.json   runtime knowledge (tracked)
  Ai-System/knowledge/derived/knowledge_review.csv   one row per condition-finding
                                                    weight, for physician review

Weighting
---------
Every weight is a natural-log likelihood ratio added when a finding is present
(`present`) or documented absent (`absent`).

DDXPlus conditions: rate p = P(finding | condition) and q = the mean rate over
the other in-scope conditions (equal weight, so simulated case counts do not
act as prevalence). LR+ = p/q and LR- = (1-p)/(1-q), clamped, then damped,
because DDXPlus patients are simulated. History items are not weighted from
DDXPlus (its simulated risk-factor rates are unrealistic, e.g. HIV in 67% of
MI cases); history weights come only from guideline profiles.

Guideline strengths map to fixed likelihood ratios (STRENGTH_LR).
"""
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

from findings_vocabulary import FINDINGS
from guideline_profiles import (PROFILES, DDXPLUS_ADDITIONS, DDXPLUS_PREVALENCE, OUT_OF_SCOPE, TESTS, RECOMMENDED_TESTS,
                                NO_ROUTINE_TESTS)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from clinical_core.measured_findings import THRESHOLDS, MEASURED_FINDINGS_VERSION  # noqa: E402

COUNTS = HERE / 'derived' / 'ddxplus_findings.json'
COLUMBIA = HERE.parent / 'datasets' / 'sources' / 'columbia' / 'columbia_disease_symptom.csv'
TARGET = ROOT / 'clinical_core' / 'knowledge' / 'knowledge_base.json'
REVIEW = HERE / 'derived' / 'knowledge_review.csv'

KB_VERSION = '4.0.0-draft'
STRENGTH_LR = {'defining': 12.0, 'key': 5.0, 'supporting': 2.5, 'weak': 1.5}
KEY_ABSENT_LR = 0.5          # a documented-absent key/defining finding
DDX = {'damping': 0.75, 'absent_damping': 0.5, 'lr_max': 8.0, 'lr_min': 0.67, 'lr_absent_min': 0.33,
       'lr_absent_max': 1.5, 'rate_floor': 0.01, 'rate_ceiling': 0.95}
PRIOR_LOG = {'common': 0.0, 'occasional': -0.7, 'rare': -1.6}
ADULT_SHARE_MINIMUM = 0.05

# Columbia condition names for cross-checking, and its symptom terms that
# differ from our synonyms.
COLUMBIA_NAMES = {
    'Pneumonia': 'pneumonia', 'Bronchospasm / acute asthma exacerbation': 'asthma', 'Possible NSTEMI / STEMI': 'myocardial infarction',
    'Heart Failure': 'failure heart congestive', 'Stroke': 'accident cerebrovascular', 'Urinary Tract Infection (cystitis)': 'infection urinary tract',
    'Anemia': 'anemia', 'GERD': 'gastroesophageal reflux disease', 'Pulmonary embolism': 'embolism pulmonary', 'Pyelonephritis': 'pyelonephritis',
    'Acute Gastroenteritis': 'gastroenteritis', 'Hypothyroidism': 'hypothyroidism', 'Chronic Kidney Disease': 'chronic kidney failure',
    'Influenza': 'influenza', 'URTI': 'upper respiratory infection', 'Bronchitis': 'bronchitis', 'Spontaneous pneumothorax': 'pneumothorax',
    'Acute COPD exacerbation / infection': 'chronic obstructive airway disease', 'Type 2 Diabetes Mellitus': 'diabetes',
    'Hypertension': 'hypertensive disease', 'Acute pulmonary edema': 'edema pulmonary',
}
COLUMBIA_TERMS = {
    'rale': 'crackles', 'dyspnea': 'shortness of breath', 'haemoptysis': 'coughing blood', 'sweat': 'sweating', 'palpitation': 'palpitations',
    'asthenia': 'fatigue', 'lethargy': 'fatigue', 'chill': 'chills', 'pain abdominal': 'abdominal pain', 'speech slurred': 'slurred speech',
    'hemiplegia': 'one-sided weakness', 'facial paresis': 'one-sided weakness', 'jugular venous distention': 'neck vein distension',
    'pressure chest': 'chest pain', 'angina pectoris': 'chest pain', 'polyuria': 'excessive thirst', 'polydypsia': 'excessive thirst',
    'ecchymosis': 'bleeding', 'urgency of micturition': 'frequent urination', 'renal angle tenderness': 'flank pain', 'yellow sputum': 'productive cough',
    'green sputum': 'productive cough', 'orthopnea': 'breathless lying flat', 'myalgia': 'muscle pain', 'night sweat': 'night sweats',
    'vertigo': 'dizziness', 'syncope': 'fainting', 'non-productive cough': 'cough', 'labored breathing': 'shortness of breath',
    'distress respiratory': 'shortness of breath', 'tachypnea': 'fast breathing', 'hypokalemia': None,
}


def ln(value):
    return round(math.log(value), 4)


def clamp(value, low, high):
    return max(low, min(high, value))


def vocabulary():
    findings = {}
    for key, spec in FINDINGS.items():
        findings[key] = {'label': spec['label'], 'kind': spec['kind'], 'synonyms': spec['synonyms'], 'measured': False}
    for key, (label, rule, reference) in THRESHOLDS.items():
        if key in findings:
            raise SystemExit(f'Measured finding collides with vocabulary: {key}')
        findings[key] = {'label': label, 'kind': 'measurement', 'synonyms': [], 'measured': True, 'rule': rule, 'reference': reference}
    return findings


def columbia_findings(findings):
    phrases = {}
    for key, spec in findings.items():
        for phrase in [key, *spec['synonyms']]:
            phrases.setdefault(phrase.lower(), key)
    by_condition = {}
    with COLUMBIA.open(encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            mapped = None
            for term in [row['symptom'], *filter(None, row['symptom_synonyms'].split('|'))]:
                term = term.lower().strip()
                mapped = COLUMBIA_TERMS[term] if term in COLUMBIA_TERMS else phrases.get(term)
                if mapped:
                    break
            by_condition.setdefault(row['disease'], {'mapped': set(), 'unmapped': []})
            if mapped:
                by_condition[row['disease']]['mapped'].add(mapped)
            else:
                by_condition[row['disease']]['unmapped'].append(row['symptom'])
    return by_condition


def strength_weights(strengths, findings, origin):
    weights = {}
    for finding, strength in strengths.items():
        if finding not in findings:
            raise SystemExit(f'{origin}: unknown finding {finding!r}')
        if strength not in STRENGTH_LR:
            raise SystemExit(f'{origin}: unknown strength {strength!r}')
        weights[finding] = {'present': ln(STRENGTH_LR[strength]),
                            'absent': ln(KEY_ABSENT_LR) if strength in ('defining', 'key') and not findings[finding]['measured'] else None,
                            'basis': f'guideline:{strength}'}
    return weights


def main():
    findings = vocabulary()
    data = json.loads(COUNTS.read_text(encoding='utf-8'))['conditions']
    tiers = {name: tier for tier, names in DDXPLUS_PREVALENCE.items() for name in names}
    unknown = sorted((set(tiers) | set(OUT_OF_SCOPE) | set(DDXPLUS_ADDITIONS)) - set(data))
    if unknown:
        raise SystemExit(f'Unknown DDXPlus condition names: {unknown}')
    missing = sorted(set(data) - set(tiers) - set(OUT_OF_SCOPE))
    if missing:
        raise SystemExit(f'DDXPlus conditions without a prevalence tier or scope decision: {missing}')

    def adult_share(row):
        return 1 - row['age'].get('0-15', 0) / row['patients']

    scope = {name: row for name, row in data.items() if name not in OUT_OF_SCOPE and adult_share(row) >= ADULT_SHARE_MINIMUM}
    excluded = {**OUT_OF_SCOPE, **{name: 'Fewer than 5% of DDXPlus cases are adults' for name, row in data.items()
                                   if name not in OUT_OF_SCOPE and adult_share(row) < ADULT_SHARE_MINIMUM}}
    weighted = [f for f, spec in FINDINGS.items() if spec['kind'] != 'history' and spec.get('ddxplus')]

    def rate(row, finding):
        return clamp((row['findings'].get(finding, 0) + 1) / (row['patients'] + 2), DDX['rate_floor'], DDX['rate_ceiling'])

    conditions = {}
    for name, row in scope.items():
        weights = {}
        for finding in weighted:
            p = rate(row, finding)
            q = sum(rate(other, finding) for other_name, other in scope.items() if other_name != name) / (len(scope) - 1)
            lr_present = clamp(p / q, DDX['lr_min'], DDX['lr_max'])
            lr_absent = clamp((1 - p) / (1 - q), DDX['lr_absent_min'], DDX['lr_absent_max'])
            present = round(math.log(lr_present) * DDX['damping'], 4)
            absent = round(math.log(lr_absent) * DDX['absent_damping'], 4)
            if abs(present) < 0.05 and abs(absent) < 0.05:
                continue
            weights[finding] = {'present': present, 'absent': absent if absent < -0.05 else None, 'basis': 'ddxplus', 'rate': round(p, 3)}
        weights.update(strength_weights(DDXPLUS_ADDITIONS.get(name, {}), findings, name))
        conditions[name] = {'icd10': row['icd10'], 'severity': row['severity'], 'prevalence': tiers[name], 'origin': 'ddxplus',
                            'requires_any': [], 'sources': ['DDXPlus (CC BY 4.0), training split rates, damped'],
                            'weights': weights}
    for name, profile in PROFILES.items():
        if profile['prevalence'] not in PREVALENCE_TIERS_OK:
            raise SystemExit(f'{name}: invalid prevalence tier')
        for finding in profile.get('requires_any', []) + profile.get('warning_signs', []):
            if finding not in findings:
                raise SystemExit(f'{name}: unknown finding {finding!r}')
        conditions[name] = {'icd10': profile['icd10'], 'severity': profile['severity'], 'prevalence': profile['prevalence'], 'origin': 'guideline',
                            'requires_any': profile.get('requires_any', []), 'sources': profile['sources'],
                            'weights': strength_weights(profile['findings'], findings, name)}
        for optional in ('warning_signs', 'warning_note', 'note'):
            if profile.get(optional):
                conditions[name][optional] = profile[optional]

    from clinical_core.ocr import NAMES
    lab_names = set(NAMES.values())
    for key, test in TESTS.items():
        unknown = [n for n in test.get('on_file', []) if n not in lab_names] + [f for f in test.get('on_file_findings', []) if f not in findings]
        if unknown:
            raise SystemExit(f'Test {key}: unknown lab names or findings {unknown}')
    for name, (keys, source) in RECOMMENDED_TESTS.items():
        if name not in conditions or any(key not in TESTS for key in keys):
            raise SystemExit(f'Recommended tests for {name!r} reference an unknown condition or test')
        conditions[name]['recommendedTests'] = keys
        conditions[name]['testsSource'] = source
    for name in NO_ROUTINE_TESTS:
        if name not in conditions:
            raise SystemExit(f'Unknown condition in NO_ROUTINE_TESTS: {name!r}')
        conditions[name]['recommendedTests'] = []
        conditions[name]['testsNote'] = 'Usually a clinical diagnosis; routine tests are not needed unless there are red flags or an unusual course.'

    from treatment_references import TREATMENT_REFERENCES
    from clinical_core.safety import ingredients as drug_ingredients, knowledge as drug_knowledge
    known_drugs = drug_knowledge()['known']
    for name, reference in TREATMENT_REFERENCES.items():
        if name not in conditions:
            raise SystemExit(f'Treatment reference for unknown condition {name!r}')
        for item in reference['options']:
            if item['line'] not in ('first-line', 'alternative', 'adjunct', 'avoid'):
                raise SystemExit(f'{name}: invalid line {item["line"]!r}')
            for alternative in item['screen']:
                for drug in (alternative if isinstance(alternative, list) else [alternative]):
                    resolved = drug_ingredients({'name': drug})
                    if not resolved or any(r not in known_drugs for r in resolved):
                        raise SystemExit(f'{name}: screening drug {drug!r} is not recognized by the prescribing screen')
        conditions[name]['treatmentReference'] = reference

    columbia = columbia_findings(findings)
    for name, condition in conditions.items():
        match = COLUMBIA_NAMES.get(name)
        if match and match in columbia:
            positive = {f for f, w in condition['weights'].items() if w['present'] > 0}
            condition['columbiaCrossCheck'] = {'condition': match, 'agrees': sorted(positive & columbia[match]['mapped']),
                                               'columbiaOnly': sorted(columbia[match]['mapped'] - positive)}

    sources = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
               for path in (COUNTS, COLUMBIA, HERE / 'findings_vocabulary.py', HERE / 'guideline_profiles.py', Path(__file__))}
    knowledge = {
        'version': KB_VERSION, 'status': 'draft-pending-physician-review',
        'measuredFindingsVersion': MEASURED_FINDINGS_VERSION, 'sourceHashes': sources,
        'parameters': {'strengthLR': STRENGTH_LR, 'keyAbsentLR': KEY_ABSENT_LR, 'ddxplus': DDX, 'priorLog': PRIOR_LOG},
        'excludedConditions': excluded, 'tests': TESTS, 'findings': findings, 'conditions': dict(sorted(conditions.items())),
    }
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(knowledge, indent=1, ensure_ascii=False), encoding='utf-8')
    with REVIEW.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.writer(stream)
        writer.writerow(['condition', 'icd10', 'prevalence', 'finding', 'finding_label', 'present_weight', 'likelihood_ratio',
                         'absent_weight', 'basis', 'ddxplus_rate', 'columbia_agrees', 'reviewer_decision', 'reviewer_note'])
        for name, condition in sorted(conditions.items()):
            agrees = set(condition.get('columbiaCrossCheck', {}).get('agrees', []))
            for finding, weight in sorted(condition['weights'].items(), key=lambda item: -item[1]['present']):
                writer.writerow([name, condition['icd10'], condition['prevalence'], finding, findings[finding]['label'], weight['present'],
                                 round(math.exp(weight['present']), 2), weight['absent'] if weight['absent'] is not None else '',
                                 weight['basis'], weight.get('rate', ''), 'yes' if finding in agrees else '', '', ''])
    print(f"{len(conditions)} conditions ({sum(c['origin'] == 'ddxplus' for c in conditions.values())} DDXPlus, {len(PROFILES)} guideline), "
          f"{len(findings)} findings, {len(excluded)} excluded")
    print(f'wrote {TARGET.relative_to(ROOT)} and {REVIEW.relative_to(ROOT)}')


PREVALENCE_TIERS_OK = set(PRIOR_LOG)

if __name__ == '__main__':
    main()
