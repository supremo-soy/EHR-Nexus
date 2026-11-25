"""Test the live engine on published outside cases (see external_cases.py).

  python Ai-System/knowledge/evaluate_external.py

Runs the same function the clinic uses (correlate_diagnostics) and writes totals only to
knowledge/derived/external_evaluation.json. Case texts are not stored.

What it measures: is the reference diagnosis first, or among the three shown? Only cases whose disease is
in the library count toward those figures; the share of other cases that still get a suggestion is reported
separately. These are published teaching cases, not clinic patients.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
from external_cases import build_cases  # noqa: E402
from clinical_core import ENGINE_VERSION  # noqa: E402
from clinical_core.correlator import correlate_diagnostics  # noqa: E402
from clinical_core.evidence_engine import load_knowledge  # noqa: E402
from clinical_core.nlp import NLP_VERSION  # noqa: E402

REPORT = HERE / 'derived' / 'external_evaluation.json'


def interval(successes, total):
    if not total:
        return None
    z, p = 1.959963984540054, successes / total
    d = 1 + z * z / total
    centre, half = (p + z * z / (2 * total)) / d, z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return [round(max(0, centre - half), 4), round(min(1, centre + half), 4)]


def suggestions(case):
    current = {'subjective': case['subjective'], 'objective': case['objective'], 'vitals': case['vitals']}
    if case['labs']:
        current['clinicalContext'] = {'patientIds': ['case'], 'laboratories': [{'id': 'lab', 'state': 'verified', 'patientId': 'case', 'biomarkers': case['labs']}]}
    patient = {'id': 'case', 'age': case['age'] if case['age'] is not None else 40, 'sexAtBirth': case['sex'], 'isPregnant': False}
    try:
        rows = correlate_diagnostics(patient, [], current)
    except ValueError:
        # A vital sign in the case text is outside the range the clinic accepts; run without vitals.
        rows = correlate_diagnostics(patient, [], {**current, 'vitals': {}})
    shown = [row for row in rows if row['rankingScore'] is not None]
    name = lambda row: row['condition'].replace('Consider: ', '')
    return [name(row) for row in shown if not row.get('beyondTop')][:3], [name(row) for row in shown]


def summary(rows):
    covered, other = [r for r in rows if r['covered']], [r for r in rows if not r['covered']]
    first, third = sum(r['first'] for r in covered), sum(r['inTopThree'] for r in covered)
    n = len(covered)
    return {'cases': len(rows), 'diseaseInLibrary': n,
            'first': first, 'firstShare': round(first / n, 4) if n else None, 'first95CI': interval(first, n),
            'topThree': third, 'topThreeShare': round(third / n, 4) if n else None, 'topThree95CI': interval(third, n),
            'noSuggestion': sum(not r['top'] for r in covered), 'meanShown': round(sum(r['shown'] for r in covered) / n, 2) if n else None,
            'diseaseNotInLibrary': len(other), 'stillSuggested': sum(bool(r['top']) for r in other)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=REPORT)
    args = parser.parse_args()
    knowledge = load_knowledge()
    library = set(knowledge['conditions'])
    rows = []
    for case in build_cases():
        top, shown = suggestions(case)
        truth = set(case['truth']) & library
        rows.append({'set': case['set'], 'part': case['part'], 'truth': case['truth'][0] if truth else None, 'covered': bool(truth), 'top': top, 'shown': len(shown),
                     'first': bool(top) and top[0] in truth, 'inTopThree': bool(truth & set(top))})
    groups = defaultdict(list)
    for row in rows:
        groups[f"{row['part']}/{row['set']}"].append(row)
        groups[f"{row['part']}/all"].append(row)
    per_condition = defaultdict(lambda: [0, 0, 0])
    for row in rows:
        if row['covered']:
            counts = per_condition[row['truth']]
            counts[0] += 1
            counts[1] += row['first']
            counts[2] += row['inTopThree']
    report = {'engineVersion': ENGINE_VERSION, 'nlpVersion': NLP_VERSION, 'knowledgeVersion': knowledge['version'], 'knowledgeHash': knowledge['hash'], 'libraryConditions': len(library),
              'parts': {'development': 'read while building the engine; optimistic', 'sealed': 'held out; not used to set the weights'},
              'results': {key: summary(value) for key, value in sorted(groups.items())},
              'perCondition': {name: {'cases': c[0], 'first': c[1], 'topThree': c[2]} for name, c in sorted(per_condition.items())},
              'conditionsWithAnOutsideCase': len(per_condition),
              'limitations': ['Published teaching and exam cases, not clinic patients; most have little or no examination, vital signs or laboratory data',
                              'Diagnosis names were matched to library names by the engineering team', 'Not evidence of clinical safety or of accuracy in this clinic']}
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding='utf-8', newline='\n')
    for key, value in report['results'].items():
        if value['diseaseInLibrary']:
            print(f"{key:20s} covered {value['diseaseInLibrary']:4d}: first {100*value['firstShare']:.1f}%  top three {100*value['topThreeShare']:.1f}% {value['topThree95CI']}  |  other {value['diseaseNotInLibrary']}: suggested {value['stillSuggested']}")
    print('wrote', args.output)


if __name__ == '__main__':
    main()
