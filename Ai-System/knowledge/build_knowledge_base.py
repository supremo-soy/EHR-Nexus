"""Build the runtime knowledge base of the evidence engine (version 5).

Inputs
  findings_vocabulary.py + findings_outpatient.py   findings and how notes express them
  condition_profiles.py + added_conditions.py       how often each finding occurs in each condition
  codex_conditions.py                               35 conditions and 60 findings ported from Codex-AI
  guideline_profiles.py                             sources, ICD-10, warnings, recommended tests
  derived/ddxplus_findings.json                     DDXPlus training-split rates (45 conditions)
  clinical_core/measured_findings.py                vital-sign and laboratory thresholds

Outputs
  clinical_core/knowledge/knowledge_base.json       runtime knowledge (tracked)
  Ai-System/knowledge/derived/knowledge_review.csv  one row per condition-finding weight, for physician review

How a weight is made
  p = how often the finding occurs in the condition (textbook class; blended with the
      DDXPlus rate when the two agree within a factor of 2.5)
  q = how often it occurs across all conditions, weighted by how common they are
  present weight = ln(p/q), capped and damped; absent weight = ln((1-p)/(1-q)), capped and damped
  a finding the condition does not list gets the "unexplained" weight ln(base/q)
Findings that meet the diagnostic standard by themselves carry a fixed strong weight.
"""
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
from findings_vocabulary import FINDINGS as BASE_FINDINGS  # noqa: E402
from findings_outpatient import READING, NEW, MORE_WORDING, MEASURED_WORDS, IMPLIES, SAME_FACT, CORRELATED, all_findings  # noqa: E402
from condition_profiles import EXISTING, PREVALENCE_EXISTING, EMERGENCY_WARNINGS  # noqa: E402
from added_conditions import ADDED, ADDED_TESTS, ADDED_TEST_CATALOG, NO_ROUTINE_TESTS_ADDED  # noqa: E402
from codex_conditions import CODEX_ADDED, CODEX_FINDINGS  # noqa: E402
from guideline_profiles import PROFILES, OUT_OF_SCOPE, TESTS, RECOMMENDED_TESTS, NO_ROUTINE_TESTS  # noqa: E402
from clinical_core.measured_findings import THRESHOLDS, MEASURED_FINDINGS_VERSION  # noqa: E402
from clinical_core.nlp import compile_pattern  # noqa: E402

DDX_FINDINGS = all_findings(BASE_FINDINGS)
COUNTS = HERE / 'derived' / 'ddxplus_findings.json'
TARGET = ROOT / 'clinical_core' / 'knowledge' / 'knowledge_base.json'
REVIEW = HERE / 'derived' / 'knowledge_review.csv'

KB_VERSION = '5.1.0-draft'
PREVALENCE_WEIGHT = {'common': 1.0, 'occasional': .6, 'uncommon': .3, 'rare': .12}
PRIOR_LOG = {'common': 0.0, 'occasional': -.35, 'uncommon': -.8, 'rare': -1.4}
WEIGHT = {'present_max': 2.6, 'present_min': -1.1, 'present_scale': .85,
          'absent_min': -1.7, 'absent_scale': .65, 'unexplained_min': -1.1, 'unexplained_scale': .6,
          'course_max': 1.0, 'course_min': -1.6, 'course_scale': .7, 'history_scale': .6,
          'rare_floor': .6, 'rare_slope': 2.2, 'defining': 3.2, 'blend_ratio': 2.5, 'blend_ddxplus': .35}
KIND_BASE = {'symptom': .02, 'sign': .008, 'history': .05, 'test': .003, 'measurement': .03, 'course': .33}
MEASURED_BASE = {'measured fever': .08, 'fast heart rate': .1, 'slow heart rate': .02, 'fast breathing': .06, 'low oxygen saturation': .04, 'high blood pressure reading': .2,
                 'severely high blood pressure': .03, 'low blood pressure': .02, 'reduced consciousness': .01, 'high blood glucose': .06, 'low blood glucose': .01,
                 'fasting glucose in diabetes range': .06, 'hba1c in diabetes range': .08, 'hba1c in prediabetes range': .12, 'fasting glucose in prediabetes range': .12, 'high uric acid': .12,
                 'low hemoglobin': .12, 'low mcv': .08, 'high mcv': .03, 'low platelets': .04, 'high white cell count': .12, 'low white cell count': .04, 'raised creatinine': .07, 'reduced egfr': .08,
                 'high potassium': .03, 'low sodium': .06, 'high calcium': .01, 'high tsh': .05, 'low tsh': .02, 'raised liver enzymes': .08, 'high cholesterol level': .15, 'raised troponin': .01, 'raised crp': .15}
# How often a test is positive in patients with the disease who were tested.
TEST_SENSITIVITY = {
    'Possible NSTEMI / STEMI': {'raised troponin': .93}, 'Unstable angina': {'raised troponin': .02}, 'Stable angina': {'raised troponin': .01}, 'Anemia': {'low hemoglobin': .97},
    'Hypothyroidism': {'high tsh': .96, 'low tsh': .01}, 'Hyperthyroidism': {'low tsh': .97, 'high tsh': .01}, 'Dengue': {'dengue test positive': .8, 'low platelets': .75, 'low white cell count': .7},
    'Type 2 Diabetes Mellitus': {'hba1c in diabetes range': .9, 'fasting glucose in diabetes range': .85, 'high blood glucose': .6}, 'Prediabetes': {'hba1c in diabetes range': .01, 'fasting glucose in diabetes range': .01},
    'Chronic Kidney Disease': {'reduced egfr': .93, 'raised creatinine': .85}, 'Acute Kidney Injury': {'raised creatinine': .97}, 'Tuberculosis': {'afb or xpert positive': .85}, 'Pneumonia': {'infiltrate on chest x-ray': .9},
    'Spontaneous pneumothorax': {'pneumothorax on chest x-ray': .95}, 'Acute Pancreatitis': {'raised amylase or lipase': .93}, 'Pleural Effusion': {'pleural effusion on chest x-ray': .95}, 'Atrial fibrillation': {'atrial fibrillation on ecg': .9},
    'COVID-19': {'covid test positive': .85}, 'Urinary Tract Infection (cystitis)': {'pyuria': .92}, 'Pyelonephritis': {'pyuria': .93}, 'Kidney Stones': {'blood in urine': .85}, 'Ectopic Pregnancy': {'positive pregnancy test': .98},
    'Diabetic Ketoacidosis': {'ketones in urine': .95, 'high blood glucose': .95}, 'Leptospirosis': {'leptospirosis test positive': .7}, 'HIV (initial infection)': {'hiv test positive': .95}, 'Viral Hepatitis': {'hepatitis test positive': .6, 'raised liver enzymes': .96},
    'Syphilis': {'syphilis test positive': .85}, 'Acute Leukemia': {'blasts in blood': .9}, 'Gout': {'high uric acid': .75}, 'Typhoid Fever': {'typhoid test positive': .7}, 'Nephrotic Syndrome': {'protein in urine': .98}, 'Acute Glomerulonephritis': {'blood in urine': .98},
    'Dyslipidemia': {'high cholesterol level': .95}, 'Heart Failure': {'congestion on chest x-ray': .7}, 'Septic Arthritis': {'raised crp': .9},
}
# Too general to bring a condition onto the list by themselves.
GENERAL = {'fatigue', 'nausea', 'sudden onset', 'recurrent episodes', 'loss of appetite', 'sweating', 'weight loss', 'fast heart rate', 'headache', 'dizziness', 'limb weakness', 'chills'}
COURSES = {'a': 'acute course', 's': 'subacute course', 'c': 'chronic course'}
ORIGIN_SOURCE = 'DDXPlus (CC BY 4.0) training-split rates where they agree with the clinical description'


def clip(value, low, high):
    return max(low, min(high, value))


def vocabulary():
    findings = {}
    for key, spec in BASE_FINDINGS.items():
        extra = READING.get(key, {})
        findings[key] = {'label': spec['label'], 'kind': spec['kind'], 'synonyms': spec['synonyms'], 'patterns': list(extra.get('patterns', [])),
                         'base': extra.get('base', KIND_BASE[spec['kind']]), 'measured': False}
    for key, spec in {**NEW, **CODEX_FINDINGS}.items():
        if key in findings:
            raise SystemExit(f'Finding defined twice: {key}')
        findings[key] = {'label': spec['label'], 'kind': spec['kind'], 'synonyms': spec['synonyms'], 'patterns': spec['patterns'], 'base': spec['base'], 'measured': False}
    for key, (label, rule, reference) in THRESHOLDS.items():
        if key in findings:
            raise SystemExit(f'Measured finding collides with vocabulary: {key}')
        findings[key] = {'label': label, 'kind': 'measurement', 'synonyms': [], 'patterns': list(MEASURED_WORDS.get(key, [])), 'base': MEASURED_BASE.get(key, KIND_BASE['measurement']), 'measured': True, 'rule': rule, 'reference': reference}
    for key, extra in MORE_WORDING.items():
        findings[key]['patterns'] += extra
    for key, spec in findings.items():
        for pattern in spec['patterns']:
            try:
                compile_pattern(pattern)
            except re.error as error:
                raise SystemExit(f'{key}: bad pattern {pattern!r}: {error}')
    for name, parents in IMPLIES.items():
        if name not in findings or any(p not in findings for p in parents):
            raise SystemExit(f'IMPLIES names an unknown finding: {name}')
    return findings


def ddxplus_rates():
    data = json.loads(COUNTS.read_text(encoding='utf-8'))['conditions']
    rates = {}
    for name, row in data.items():
        rates[name] = {f: (n + 1) / (row['patients'] + 2) for f, n in row['findings'].items()}
        rates[name]['__meta__'] = {'icd10': row['icd10'], 'severity': row['severity']}
    return rates


def course_shares(text):
    shares = {'a': 0.0, 's': 0.0, 'c': 0.0}
    for part in (text or '').split():
        shares[part[0]] = float(part[1:]) / 100
    total = sum(shares.values())
    if total <= 0:
        return None
    return {COURSES[k]: max(.01, v / total) for k, v in shares.items()}


def assemble():
    findings = vocabulary()
    ddx = ddxplus_rates()
    tiers = {name: tier for tier, names in PREVALENCE_EXISTING.items() for name in names}
    profiles = {}
    for name, profile in EXISTING.items():
        guideline = PROFILES.get(name)
        meta = ddx.get(name, {}).get('__meta__', {})
        profiles[name] = {**profile, 'prevalence': tiers[name], 'origin': 'guideline' if guideline else 'ddxplus',
                          'icd10': (guideline or meta)['icd10'], 'severity': (guideline or meta)['severity'],
                          'sources': (guideline['sources'] if guideline else [ORIGIN_SOURCE, 'Clinical description from standard texts and the guideline named with its tests']),
                          'warning_signs': profile.get('warning_signs') or (guideline or {}).get('warning_signs') or [],
                          'warning_note': profile.get('warning_note') or (guideline or {}).get('warning_note'), 'note': (guideline or {}).get('note')}
    for name, profile in {**ADDED, **CODEX_ADDED}.items():
        if name in profiles:
            raise SystemExit(f'Condition defined twice: {name}')
        profiles[name] = {**profile, 'origin': 'guideline', 'warning_signs': profile.get('warning_signs') or [], 'warning_note': profile.get('warning_note'), 'note': profile.get('note')}
    for name, (signs, note) in EMERGENCY_WARNINGS.items():
        if name not in profiles or profiles[name]['warning_signs']:
            raise SystemExit(f'EMERGENCY_WARNINGS: {name!r} is unknown or already has warning signs')
        profiles[name].update(warning_signs=signs, warning_note=note)
    # 1. Rates per condition.
    rates, basis = {}, {}
    for name, profile in profiles.items():
        rates[name], basis[name] = dict(profile['frequencies']), {}
        for finding in rates[name]:
            if finding not in findings:
                raise SystemExit(f'{name}: unknown finding {finding!r}')
            basis[name][finding] = 'textbook'
        for finding, value in TEST_SENSITIVITY.get(name, {}).items():
            rates[name][finding], basis[name][finding] = value, 'test sensitivity'
        for finding in profile['defining']:
            rates[name].setdefault(finding, .8)
            basis[name][finding] = 'guideline:defining'
        simulated = ddx.get(name)
        if simulated:
            for finding, value in rates[name].items():
                spec = DDX_FINDINGS.get(finding)
                if spec and spec.get('ddxplus') and spec['kind'] != 'history' and finding in simulated and basis[name][finding] == 'textbook':
                    other = clip(simulated[finding], .01, .97)
                    if max(value, other) / min(value, other) <= WEIGHT['blend_ratio']:
                        rates[name][finding] = round(value * (1 - WEIGHT['blend_ddxplus']) + other * WEIGHT['blend_ddxplus'], 4)
                        basis[name][finding] = 'textbook+ddxplus'
        for needed in (profile.get('needs') or []) + profile['warning_signs']:
            if needed not in findings:
                raise SystemExit(f'{name}: unknown finding {needed!r}')
    # 2. Background rate of every finding across conditions.
    total = sum(PREVALENCE_WEIGHT[p['prevalence']] for p in profiles.values())
    background = {}
    for finding, spec in findings.items():
        if spec['kind'] == 'course':
            shares = [(PREVALENCE_WEIGHT[p['prevalence']], (course_shares(p['course']) or {}).get(finding)) for p in profiles.values()]
            known = [(w, s) for w, s in shares if s is not None]
            background[finding] = sum(w * s for w, s in known) / sum(w for w, _ in known)
        else:
            q = sum(PREVALENCE_WEIGHT[p['prevalence']] * rates[n].get(finding, spec['base']) for n, p in profiles.items()) / total
            background[finding] = clip(max(q, spec['base']), .0008, .9)
    unexplained = {}
    for finding, spec in findings.items():
        if spec['kind'] in ('history', 'course'):
            unexplained[finding] = 0.0
        else:
            value = clip(math.log(spec['base'] / background[finding]), WEIGHT['unexplained_min'], 0) * WEIGHT['unexplained_scale']
            unexplained[finding] = round(value, 4)
    # 3. Weights.
    conditions = {}
    for name, profile in sorted(profiles.items()):
        weights = {}
        for finding, p in rates[name].items():
            q, kind = background[finding], findings[finding]['kind']
            # A feature seen in few patients is weaker evidence than its ratio suggests.
            ceiling = min(WEIGHT['present_max'], WEIGHT['rare_floor'] + WEIGHT['rare_slope'] * math.sqrt(p))
            present = clip(math.log(p / q), WEIGHT['present_min'], ceiling) * WEIGHT['present_scale'] * (WEIGHT['history_scale'] if kind == 'history' else 1)
            if basis[name][finding] == 'guideline:defining':
                present = profile.get('defining_weight') or WEIGHT['defining']
            absent = clip(math.log((1 - min(p, .985)) / (1 - q)), WEIGHT['absent_min'], 0) * WEIGHT['absent_scale'] if kind not in ('history', 'course') else 0
            weights[finding] = {'present': round(present, 4), 'absent': round(absent, 4) if absent < -.05 else None, 'basis': basis[name][finding], 'rate': round(p, 3)}
        shares = course_shares(profile['course'])
        if shares:
            for finding, p in shares.items():
                value = clip(math.log(p / background[finding]), WEIGHT['course_min'], WEIGHT['course_max']) * WEIGHT['course_scale']
                weights[finding] = {'present': round(value, 4), 'absent': None, 'basis': 'usual course', 'rate': round(p, 3)}
        # At least one core feature must be present before the condition is listed.
        core = [f for f, p in rates[name].items() if p >= .2 and findings[f]['kind'] not in ('history', 'course') and f not in GENERAL]
        needs = (profile.get('needs') or core) + profile['defining']
        conditions[name] = {'icd10': profile['icd10'], 'severity': profile['severity'], 'prevalence': profile['prevalence'], 'origin': profile['origin'],
                            'requires_any': sorted(set(needs)), 'age': profile.get('age'), 'sex': profile.get('sex'), 'sources': profile['sources'], 'weights': weights}
        for optional in ('warning_signs', 'warning_note', 'note'):
            if profile.get(optional):
                conditions[name][optional] = profile[optional]
    # 4. Tests and treatment references.
    from clinical_core.ocr import LAB_NAMES
    lab_names = set(LAB_NAMES)
    tests = {**TESTS, **ADDED_TEST_CATALOG}
    for key, test in tests.items():
        unknown = [n for n in test.get('on_file', []) if n not in lab_names] + [f for f in test.get('on_file_findings', []) if f not in findings]
        if unknown:
            raise SystemExit(f'Test {key}: unknown lab names or findings {unknown}')
    for name, (keys, source) in {**RECOMMENDED_TESTS, **ADDED_TESTS}.items():
        if name not in conditions or any(key not in tests for key in keys):
            raise SystemExit(f'Recommended tests for {name!r} reference an unknown condition or test')
        conditions[name]['recommendedTests'] = keys
        conditions[name]['testsSource'] = source
    for name in NO_ROUTINE_TESTS + NO_ROUTINE_TESTS_ADDED:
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
    sources = {path.name: hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
               for path in (COUNTS, HERE / 'findings_vocabulary.py', HERE / 'findings_outpatient.py', HERE / 'condition_profiles.py', HERE / 'added_conditions.py', HERE / 'codex_conditions.py', HERE / 'guideline_profiles.py', Path(__file__))}
    excluded = dict(OUT_OF_SCOPE)
    knowledge = {
        'version': KB_VERSION, 'status': 'draft-pending-physician-review', 'measuredFindingsVersion': MEASURED_FINDINGS_VERSION, 'sourceHashes': sources,
        'parameters': {'weights': WEIGHT, 'priorLog': PRIOR_LOG, 'prevalenceWeight': PREVALENCE_WEIGHT}, 'excludedConditions': excluded, 'tests': tests,
        'findings': {k: {x: y for x, y in v.items() if x != 'base'} for k, v in findings.items()}, 'background': {k: round(v, 5) for k, v in background.items()},
        'unexplained': unexplained, 'implies': IMPLIES, 'sameFact': [[f for f in group if f in findings] for group in SAME_FACT], 'correlated': CORRELATED,
        'conditions': conditions}
    unknown = [f for group in CORRELATED for f in group if f not in findings]
    if unknown:
        raise SystemExit(f'CORRELATED names unknown findings: {unknown}')
    return knowledge, ddx, findings


def main():
    knowledge, ddx, findings = assemble()
    conditions = knowledge['conditions']
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(knowledge, indent=1, ensure_ascii=False), encoding='utf-8', newline='\n')
    with REVIEW.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.writer(stream)
        writer.writerow(['condition', 'icd10', 'prevalence', 'finding', 'finding_label', 'how_often', 'present_weight', 'likelihood_ratio', 'absent_weight', 'basis', 'ddxplus_rate', 'reviewer_decision', 'reviewer_note'])
        for name, condition in conditions.items():
            for finding, weight in sorted(condition['weights'].items(), key=lambda item: -item[1]['present']):
                simulated = ddx.get(name, {}).get(finding)
                writer.writerow([name, condition['icd10'], condition['prevalence'], finding, findings[finding]['label'], weight['rate'], weight['present'], round(math.exp(weight['present']), 2),
                                 weight['absent'] if weight['absent'] is not None else '', weight['basis'], round(simulated, 3) if simulated is not None else '', '', ''])
    print(f"{len(conditions)} conditions ({sum(c['origin'] == 'ddxplus' for c in conditions.values())} with DDXPlus rates), {len(findings)} findings, {sum(len(c['weights']) for c in conditions.values())} weights")
    print(f'wrote {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size // 1024} KB) and {REVIEW.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
