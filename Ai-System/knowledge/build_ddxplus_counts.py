"""Count how often each DDXPlus evidence value occurs with each pathology.

Reads the training split only (validation and test stay unseen for evaluation)
and writes knowledge/derived/ddxplus_counts.json:

    {"patients": {pathology: n},
     "evidence": {pathology: {token: n}},
     "age": {pathology: {band: n}}, "sex": {pathology: {"M": n, "F": n}}}

Tokens are binary evidences ("E_91") or evidence-value pairs ("E_55_@_V_89").
Numeric scale answers ("E_56_@_4") are kept as given.
"""
import ast
import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'datasets' / 'sources' / 'ddxplus' / 'release_train_patients.zip'
TARGET = HERE / 'derived' / 'ddxplus_counts.json'


def age_band(age):
    age = int(age)
    return '0-15' if age < 16 else '16-39' if age < 40 else '40-64' if age < 65 else '65+'


def main():
    patients = Counter()
    evidence = defaultdict(Counter)
    ages = defaultdict(Counter)
    sexes = defaultdict(Counter)
    with zipfile.ZipFile(SOURCE) as archive:
        with io.TextIOWrapper(archive.open(archive.namelist()[0]), encoding='utf-8') as stream:
            for number, row in enumerate(csv.DictReader(stream), 1):
                pathology = row['PATHOLOGY']
                patients[pathology] += 1
                ages[pathology][age_band(row['AGE'])] += 1
                sexes[pathology][row['SEX']] += 1
                evidence[pathology].update(set(ast.literal_eval(row['EVIDENCES'])))
                if number % 200000 == 0:
                    print(f'{number:,} patients counted', flush=True)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps({
        'source': 'DDXPlus English, release_train_patients (CC BY 4.0)',
        'patients': dict(patients), 'evidence': {k: dict(v) for k, v in evidence.items()},
        'age': {k: dict(v) for k, v in ages.items()}, 'sex': {k: dict(v) for k, v in sexes.items()},
    }, indent=1, sort_keys=True), encoding='utf-8')
    print(f'{sum(patients.values()):,} patients, {len(patients)} pathologies -> {TARGET}')


if __name__ == '__main__':
    main()
