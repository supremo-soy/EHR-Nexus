"""Measure the v4 evidence engine (and compare with the current engine).

  python Ai-System/knowledge/evaluate_engines.py [--note-sample 3000]

1. structured: every adult, in-scope DDXPlus *test* patient is converted to
   findings directly (no note reading) and ranked by v4. Measures the knowledge
   and scoring. Optimistic: weights come from the same simulator's training split.
2. notes: a sample of those patients is written as a short English note and
   ranked by BOTH engines from text. Only conditions both engines know count.
3. vignettes: hand-written realistic notes with vitals and labs (vignettes.json).

Results are written to knowledge/derived/evaluation_report.json.
"""
import argparse
import ast
import csv
import io
import json
import random
import sys
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
from build_ddxplus_findings import compile_rules, present  # noqa: E402
from findings_vocabulary import FINDINGS  # noqa: E402
from clinical_core.evidence_engine import score_conditions, rank, load_knowledge  # noqa: E402

SOURCE = HERE.parent / 'datasets' / 'sources' / 'ddxplus'
REPORT = HERE / 'derived' / 'evaluation_report.json'

# Current engine name -> DDXPlus / knowledge-base name, for conditions both cover.
OLD_TO_NEW = {
    'Acute Myocardial Infarction': 'Possible NSTEMI / STEMI', 'Anemia': 'Anemia', 'Asthma': 'Bronchospasm / acute asthma exacerbation',
    'Atrial Fibrillation': 'Atrial fibrillation', 'COPD': 'Acute COPD exacerbation / infection', 'Pneumonia': 'Pneumonia',
    'Tuberculosis': 'Tuberculosis', 'Upper Respiratory Infection': 'URTI', 'Lupus (SLE)': 'SLE',
    'Congestive Heart Failure': 'Heart Failure', 'Dengue Fever': 'Dengue', 'Hypertension': 'Hypertension',
    'Type 2 Diabetes Mellitus': 'Type 2 Diabetes Mellitus', 'Chronic Kidney Disease': 'Chronic Kidney Disease',
    'Urinary Tract Infection': 'Urinary Tract Infection (cystitis)', 'Gastroenteritis': 'Acute Gastroenteritis',
    'Hypothyroidism': 'Hypothyroidism', 'Hyperthyroidism': 'Hyperthyroidism', 'Stroke (CVA)': 'Stroke',
}


def affirmed(concept, text=''):
    return {'concept': concept, 'mention': text or concept, 'assertion': 'affirmed', 'temporality': 'current', 'experiencer': 'patient',
            'source': 'ddxplus', 'sourceText': text, 'conflicting': False}


def test_patients(rules):
    with zipfile.ZipFile(SOURCE / 'release_test_patients.zip') as archive:
        with io.TextIOWrapper(archive.open(archive.namelist()[0]), encoding='utf-8') as stream:
            for row in csv.DictReader(stream):
                binary, pain, radiation, swelling, character = set(), set(), set(), set(), set()
                for token in ast.literal_eval(row['EVIDENCES']):
                    code, _, value = token.partition('_@_')
                    if not value:
                        binary.add(code)
                    else:
                        {'E_55': pain, 'E_57': radiation, 'E_152': swelling, 'E_54': character}.get(code, set()).add(value)
                found = [f for f, rule in rules.items() if present(rule, binary, pain, radiation, swelling, character)]
                yield {'age': int(row['AGE']), 'sex': 'male' if row['SEX'] == 'M' else 'female', 'truth': row['PATHOLOGY'], 'findings': found}


def topk(ranked, truth):
    names = [row['name'] for row in ranked]
    return {'top1': names[:1] == [truth], 'top3': truth in names[:3], 'abstained': not names}


def summarize(outcomes):
    total = len(outcomes)
    return {'cases': total,
            'top1': round(sum(o['top1'] for o in outcomes) / total, 4) if total else None,
            'top3': round(sum(o['top3'] for o in outcomes) / total, 4) if total else None,
            'abstained': round(sum(o['abstained'] for o in outcomes) / total, 4) if total else None}


def note_text(findings):
    symptoms = [FINDINGS[f]['synonyms'][0] for f in findings if FINDINGS[f]['kind'] in ('symptom',)]
    signs = [FINDINGS[f]['synonyms'][0] for f in findings if FINDINGS[f]['kind'] == 'sign']
    history = [FINDINGS[f]['synonyms'][0] for f in findings if FINDINGS[f]['kind'] == 'history']
    subjective = ('Patient reports ' + ', '.join(symptoms) + '.') if symptoms else ''
    if history:
        subjective += ' History: ' + ', '.join(history) + '.'
    objective = ('On examination: ' + ', '.join(signs) + '.') if signs else ''
    return subjective.strip(), objective


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--note-sample', type=int, default=3000)
    args = parser.parse_args()
    knowledge = load_knowledge()
    rules = compile_rules(json.loads((SOURCE / 'release_evidences.json').read_text(encoding='utf-8')))
    in_scope = set(knowledge['conditions'])
    report = {'knowledgeVersion': knowledge['version'], 'knowledgeHash': knowledge['hash']}

    started, structured, per_condition, adults = time.time(), [], defaultdict(list), []
    for patient in test_patients(rules):
        if patient['age'] < 16 or patient['truth'] not in in_scope:
            continue
        adults.append(patient)
        ranked = [row for row in score_conditions([affirmed(f) for f in patient['findings']], knowledge) if row['eligible']]
        outcome = topk(ranked, patient['truth'])
        structured.append(outcome)
        per_condition[patient['truth']].append(outcome)
    report['structured'] = {**summarize(structured), 'seconds': round(time.time() - started),
                            'perCondition': {k: summarize(v) for k, v in sorted(per_condition.items())}}
    print('structured', {k: v for k, v in report['structured'].items() if k != 'perCondition'})

    # Notes: both engines, conditions both know.
    from clinical_core.correlator import correlate_diagnostics
    shared = set(OLD_TO_NEW.values())
    pool = [p for p in adults if p['truth'] in shared]
    random.Random(17).shuffle(pool)
    old_outcomes, new_outcomes = [], []
    for patient in pool[:args.note_sample]:
        subjective, objective = note_text(patient['findings'])
        current = {'subjective': subjective, 'objective': objective}
        info = {'id': 'synthetic', 'age': patient['age'], 'sexAtBirth': patient['sex'], 'isPregnant': False}
        old = previous_engine(info, current)
        old_outcomes.append({'top1': old[:1] == [patient['truth']], 'top3': patient['truth'] in old[:3], 'abstained': not old})
        new = [s['name'] for s in rank(info, current, [])['suggestions'] if not s['cantMiss']]
        new_outcomes.append({'top1': new[:1] == [patient['truth']], 'top3': patient['truth'] in new[:3], 'abstained': not new})
    report['notes'] = {'sharedConditions': sorted(shared & {p['truth'] for p in pool}), 'current': summarize(old_outcomes),
                       'v4': summarize(new_outcomes)}
    print('notes   current', report['notes']['current'], '\n        v4     ', report['notes']['v4'])

    for key, filename in (('vignettes', 'vignettes.json'), ('holdout', 'vignettes_holdout.json'), ('research', 'vignettes_research.json')):
        report[key] = run_vignettes(json.loads((HERE / filename).read_text(encoding='utf-8')))
        print(key, {k: v for k, v in report[key].items() if k != 'rows'})
    REPORT.write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('wrote', REPORT.relative_to(ROOT))


def previous_engine(info, current):
    """The pre-v4 keyword engine's suggestions (recorded by correlate_diagnostics for comparison)."""
    from clinical_core.correlator import correlate_diagnostics
    output = correlate_diagnostics(info, [], current)
    names = (output[0].get('provenance') or {}).get('previousEngine', {}).get('suggestions', [])
    return [OLD_TO_NEW.get(name, name) for name in names]


def run_vignettes(vignettes):
    from clinical_core.correlator import correlate_diagnostics
    rows = []
    for case in vignettes:
        info = {'id': 'vignette', 'age': case.get('age', 40), 'sexAtBirth': case.get('sex', 'female'), 'isPregnant': False}
        current = {'subjective': case['subjective'], 'objective': case.get('objective', ''), 'vitals': case.get('vitals', {})}
        labs = [{'id': 'vignette-lab', 'state': 'verified', 'patientId': 'vignette', 'biomarkers': case['labs']}] if case.get('labs') else []
        try:
            old = previous_engine(info, {**current, 'clinicalContext': {'patientIds': ['vignette'], 'laboratories': labs}})
        except Exception as error:
            old = [f'error: {type(error).__name__}']
        new = [s['name'] for s in rank(info, current, labs)['suggestions'] if not s['cantMiss']]
        rows.append({'id': case['id'], 'expected': case['expected'], 'current': old[:3], 'v4': new[:3],
                     'currentTop1': old[:1] == [case['expected']], 'currentTop3': case['expected'] in old[:3],
                     'v4Top1': new[:1] == [case['expected']], 'v4Top3': case['expected'] in new[:3]})
    return {'cases': len(rows), 'current': {'top1': sum(r['currentTop1'] for r in rows), 'top3': sum(r['currentTop3'] for r in rows)},
            'v4': {'top1': sum(r['v4Top1'] for r in rows), 'top3': sum(r['v4Top3'] for r in rows)}, 'rows': rows}


if __name__ == '__main__':
    main()
