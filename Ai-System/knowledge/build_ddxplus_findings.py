"""Count canonical findings per DDXPlus condition (training split only).

Applies findings_vocabulary.FINDINGS to every training patient and writes
knowledge/derived/ddxplus_findings.json:

    {"conditions": {name: {"icd10": ..., "severity": ..., "patients": n,
                           "findings": {finding: n}, "age": {...}, "sex": {...}}},
     "unmapped_evidence": [...]}   # DDXPlus evidences no finding uses
"""
import ast
import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from findings_vocabulary import FINDINGS as BASE_FINDINGS, REGIONS
from findings_outpatient import all_findings

FINDINGS = all_findings(BASE_FINDINGS)

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'datasets' / 'sources' / 'ddxplus'
TARGET = HERE / 'derived' / 'ddxplus_findings.json'


def location_codes(evidences):
    names = {value['en']: code for code, value in evidences['E_55']['value_meaning'].items()}
    missing = sorted({name for region in REGIONS.values() for name in region if name not in names})
    if missing:
        raise SystemExit(f'Unknown DDXPlus body locations: {missing}')
    return {region: {names[name] for name in members} for region, members in REGIONS.items()}


def compile_rules(evidences):
    regions = location_codes(evidences)
    characters = {value['en']: code for code, value in evidences['E_54']['value_meaning'].items()}
    places = {value['en']: code for code, value in evidences['E_55']['value_meaning'].items()}

    def where(items):
        # Region names from the base vocabulary, or plain DDXPlus place names.
        codes = set()
        for item in items:
            if item in regions:
                codes |= regions[item]
            elif item in places:
                codes.add(places[item])
            else:
                raise SystemExit(f'Unknown DDXPlus body location: {item}')
        return codes
    rules = {}
    for finding, spec in FINDINGS.items():
        rule = spec.get('ddxplus') or {}
        if not rule:
            continue
        unknown = [code for code in rule.get('any', []) if code not in evidences]
        if unknown:
            raise SystemExit(f'{finding}: unknown DDXPlus evidence {unknown}')
        rules[finding] = {
            'any': set(rule.get('any', [])),
            'pain_at': where(rule.get('pain_at', [])), 'radiates': where(rule.get('radiates', [])),
            'swelling_at': where(rule.get('swelling_at', [])), 'skin_at': where(rule.get('skin_at', [])),
            'character': {characters[c] for c in rule.get('character', [])},
            'scale': rule.get('scale', {}), 'value': {code: set(values) for code, values in rule.get('value', {}).items()},
        }
    return rules


def read_tokens(tokens):
    """DDXPlus evidence tokens of one patient, grouped the way the rules need them."""
    places = {'E_55': set(), 'E_57': set(), 'E_152': set(), 'E_54': set(), 'E_133': set()}
    binary, answers = set(), {}
    for token in tokens:
        code, _, value = token.partition('_@_')
        if not value:
            binary.add(code)
        elif code in places:
            places[code].add(value)
        else:
            answers.setdefault(code, set()).add(value)
    return binary, places['E_55'], places['E_57'], places['E_152'], places['E_54'], places['E_133'], answers


def present(rule, binary, pain, radiation, swelling, character, skin=frozenset(), answers=None):
    if rule['any'] & binary:
        return True
    answers = answers or {}
    if rule['skin_at'] & skin:
        return True
    if any(value.isdigit() and int(value) >= minimum for code, minimum in rule['scale'].items() for value in answers.get(code, ())):
        return True
    if any(values & answers.get(code, set()) for code, values in rule['value'].items()):
        return True
    if rule['pain_at'] and rule['pain_at'] & pain and (not rule['character'] or rule['character'] & character):
        return True
    if rule['radiates'] and rule['radiates'] & radiation:
        return True
    return bool(rule['swelling_at'] and rule['swelling_at'] & swelling)


def main():
    evidences = json.loads((SOURCE / 'release_evidences.json').read_text(encoding='utf-8'))
    conditions = json.loads((SOURCE / 'release_conditions.json').read_text(encoding='utf-8'))
    rules = compile_rules(evidences)
    patients, counts = Counter(), defaultdict(Counter)
    ages, sexes = defaultdict(Counter), defaultdict(Counter)
    with zipfile.ZipFile(SOURCE / 'release_train_patients.zip') as archive:
        with io.TextIOWrapper(archive.open(archive.namelist()[0]), encoding='utf-8') as stream:
            for row in csv.DictReader(stream):
                tokens = ast.literal_eval(row['EVIDENCES'])
                read = read_tokens(tokens)
                name = row['PATHOLOGY']
                patients[name] += 1
                age = int(row['AGE'])
                ages[name]['0-15' if age < 16 else '16-39' if age < 40 else '40-64' if age < 65 else '65+'] += 1
                sexes[name][row['SEX']] += 1
                counts[name].update(f for f, rule in rules.items() if present(rule, *read))
    used = set().union(*(rule['any'] | set(rule['scale']) | set(rule['value']) for rule in rules.values())) | {'E_55', 'E_57', 'E_152', 'E_54', 'E_133'}
    by_name = {value['condition_name']: value for value in conditions.values()}
    output = {
        'source': 'DDXPlus English, release_train_patients (CC BY 4.0)',
        'conditions': {name: {'icd10': by_name[name].get('icd10-id'), 'severity': by_name[name].get('severity'),
                              'patients': patients[name], 'findings': dict(counts[name]),
                              'age': dict(ages[name]), 'sex': dict(sexes[name])} for name in sorted(patients)},
        'unmapped_evidence': sorted((code for code in evidences if code not in used), key=lambda c: int(c[2:])),
    }
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(output, indent=1), encoding='utf-8')
    print(f'{sum(patients.values()):,} patients, {len(patients)} conditions, {len(rules)} mapped findings -> {TARGET.name}')
    print(f"{len(output['unmapped_evidence'])} DDXPlus evidences not used by any finding")


if __name__ == '__main__':
    main()
