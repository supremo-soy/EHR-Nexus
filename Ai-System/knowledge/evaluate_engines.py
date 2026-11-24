"""Measure the evidence engine on simulated patients and in-house notes.

  python Ai-System/knowledge/evaluate_engines.py [--note-sample 3000]

1. structured: every adult, in-scope DDXPlus *test* patient is converted to
   findings directly (no note reading) and ranked. Simulated patients differ from
   real ones (for example a rash in most pneumonia patients), and from version 5 the
   weights follow clinical descriptions instead of the simulator, so this is a
   regression check, not an accuracy claim. See evaluate_external.py for outside cases.
2. notes: a sample of those patients is written as a short English note and ranked
   by this engine ("engine") and the old keyword engine ("keyword"). Only conditions
   both know count.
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
from build_ddxplus_findings import FINDINGS, compile_rules, present, read_tokens  # noqa: E402
from clinical_core.evidence_engine import ENGINE_V5_VERSION, score_conditions, choose, rank, load_knowledge  # noqa: E402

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
                read = read_tokens(ast.literal_eval(row['EVIDENCES']))
                found = [f for f, rule in rules.items() if present(rule, *read)]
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
    def words(kind):
        return [(FINDINGS[f]['synonyms'] or [f])[0] for f in findings if FINDINGS[f]['kind'] == kind]
    symptoms, signs, history = words('symptom'), words('sign'), words('history')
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
    report = {'engineVersion': ENGINE_V5_VERSION, 'knowledgeVersion': knowledge['version'], 'knowledgeHash': knowledge['hash']}

    started, structured, per_condition, adults = time.time(), [], defaultdict(list), []
    for patient in test_patients(rules):
        if patient['age'] < 16 or patient['truth'] not in in_scope:
            continue
        adults.append(patient)
        ranked = choose(score_conditions([affirmed(f) for f in patient['findings']], knowledge, patient['age'], patient['sex']))[0]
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
    report['notes'] = {'sharedConditions': sorted(shared & {p['truth'] for p in pool}), 'keyword': summarize(old_outcomes),
                       'engine': summarize(new_outcomes)}
    print('notes   keyword', report['notes']['keyword'])
    print('notes   engine ', report['notes']['engine'])

    for key, filename in (('vignettes', 'vignettes.json'), ('holdout', 'vignettes_holdout.json'), ('research', 'vignettes_research.json')):
        report[key] = run_vignettes(json.loads((HERE / filename).read_text(encoding='utf-8')))
        print(key, {k: v for k, v in report[key].items() if k != 'rows'})
    REPORT.write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('wrote', REPORT.relative_to(ROOT))


def previous_engine(info, current):
    """The old keyword engine's suggestions (recorded by correlate_diagnostics for comparison)."""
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
        rows.append({'id': case['id'], 'expected': case['expected'], 'keyword': old[:3], 'engine': new[:3],
                     'keywordTop1': old[:1] == [case['expected']], 'keywordTop3': case['expected'] in old[:3],
                     'engineTop1': new[:1] == [case['expected']], 'engineTop3': case['expected'] in new[:3]})
    return {'cases': len(rows), 'keyword': {'top1': sum(r['keywordTop1'] for r in rows), 'top3': sum(r['keywordTop3'] for r in rows)},
            'engine': {'top1': sum(r['engineTop1'] for r in rows), 'top3': sum(r['engineTop3'] for r in rows)}, 'rows': rows}


if __name__ == '__main__':
    main()
