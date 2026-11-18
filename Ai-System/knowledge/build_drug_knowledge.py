"""Build the prescribing-safety knowledge file from DDInter and the curated rules.

  python Ai-System/knowledge/build_drug_knowledge.py

Output: clinical_core/knowledge/drug_knowledge.json

DDInter data: DDInter 2.0 (Nucleic Acids Research 2025;53(D1):D1356), licensed
CC BY-NC-SA 4.0. Non-commercial use only; works derived from it must carry the
same licence. The output file therefore carries that licence notice.
"""
import csv
import glob
import hashlib
import json
import re
import sys
from pathlib import Path

from drug_rules import ALIASES, EXTRA_DRUGS, CLASSES, CURATED_PAIRS, TRIPLE_WHAMMY, PATIENT_RULES, DOSE_LIMITS, WEEKLY_ONLY

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = HERE.parent / 'datasets' / 'sources'
TARGET = ROOT / 'clinical_core' / 'knowledge' / 'drug_knowledge.json'
VERSION = 'drug-safety-1.0.0'
LEVELS = {'Major': 'MAJOR', 'Moderate': 'MODERATE'}
SALTS = re.compile(r'\b(calcium|sodium|potassium|hydrochloride|hcl|maleate|besylate|besilate|mesylate|mesilate|tartrate|succinate|fumarate|'
                   r'sulfate|sulphate|citrate|phosphate|acetate|bromide|dihydrate|monohydrate|trihydrate)\b')


def main():
    pairs, drugs = {}, set()
    files = sorted(glob.glob(str(SOURCES / 'ddinter' / '*.csv')))
    if not files:
        raise SystemExit('DDInter files are missing; run Ai-System/datasets/fetch_sources.py')
    for path in files:
        with open(path, encoding='utf-8') as stream:
            for row in csv.DictReader(stream):
                a, b = row['Drug_A'].strip().lower(), row['Drug_B'].strip().lower()
                drugs |= {a, b}
                level = LEVELS.get(row['Level'])
                if level and a != b:
                    key = tuple(sorted((a, b)))
                    if pairs.get(key) != 'MAJOR':
                        pairs[key] = level
    known = drugs | set(EXTRA_DRUGS) | {d for members in CLASSES.values() for d in members}
    # Validate curated content against known names.
    def members(side):
        names = side if isinstance(side, list) else [side]
        out = set()
        for name in names:
            out |= set(CLASSES[name]) if name in CLASSES else {name}
        return out
    referenced = set()
    for rule in CURATED_PAIRS:
        referenced |= members(rule[3]) | members(rule[4])
    for rule in PATIENT_RULES:
        referenced |= members(rule[2])
    referenced |= set(DOSE_LIMITS) | set(WEEKLY_ONLY)
    alias_targets = {t for v in ALIASES.values() for t in (v if isinstance(v, list) else [v])}
    not_in_ddinter = sorted((referenced | alias_targets) - drugs - set(EXTRA_DRUGS))
    # Coverage of the Philippine National Formulary ingredient list.
    pnf = json.loads((SOURCES / 'pnf' / 'pnf_ingredients.json').read_text(encoding='utf-8'))
    def resolve(part):
        part = SALTS.sub('', part.lower()).strip(' ,')
        part = ALIASES.get(part, part)
        return part if isinstance(part, list) else [part]
    recognized = sum(all(p in known for piece in re.split(r'\s*[+/]\s*', name) for p in resolve(piece) if p) for name in pnf)
    names = sorted(known)
    index = {name: i for i, name in enumerate(names)}
    knowledge = {
        'version': VERSION, 'status': 'draft-pending-pharmacist-physician-review',
        'license': 'Interaction pairs derived from DDInter 2.0 (CC BY-NC-SA 4.0): non-commercial use only; share alike; '
                   'credit Xiong G. et al., DDInter 2.0, Nucleic Acids Res. 2025;53(D1):D1356.',
        'sources': {'ddinter': 'DDInter 2.0 downloadable files (groups A, B, D, H, L, P, R, V)', 'onc': 'Phansalkar et al., JAMIA 2012',
                    'pnf': 'Philippine National Formulary Essential Medicines List, 8th edition (PhilHealth copy, 2 Nov 2022)'},
        'sourceHashes': {Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files + [str(HERE / 'drug_rules.py')]},
        'coverage': {'ddinterDrugs': len(drugs), 'ddinterPairs': len(pairs), 'pnfIngredients': len(pnf), 'pnfRecognized': recognized,
                     'curatedNotInDdinter': not_in_ddinter,
                     'knownGap': 'DDInter download omits pairs where both drugs are cardiovascular, nervous-system, anti-infective or '
                                 'musculoskeletal; the most dangerous of those are curated rules.'},
        'drugs': names, 'aliases': ALIASES, 'salts': SALTS.pattern, 'classes': CLASSES,
        'ddinter': {level: [[index[a], index[b]] for (a, b), lv in sorted(pairs.items()) if lv == level] for level in ('MAJOR', 'MODERATE')},
        'curatedPairs': [dict(zip(('id', 'title', 'severity', 'a', 'b', 'description', 'source'), rule)) for rule in CURATED_PAIRS],
        'tripleWhammy': dict(zip(('id', 'title', 'severity', 'description', 'source'), TRIPLE_WHAMMY)),
        'patientRules': [dict(zip(('kind', 'threshold', 'drugs', 'severity', 'title', 'description', 'source'), rule)) for rule in PATIENT_RULES],
        'doseLimits': {k: dict(zip(('maxDailyMg', 'severity', 'source'), v)) for k, v in DOSE_LIMITS.items()},
        'weeklyOnly': {k: dict(zip(('severity', 'source'), v)) for k, v in WEEKLY_ONLY.items()},
    }
    TARGET.write_text(json.dumps(knowledge, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
    print(f"{len(drugs)} DDInter drugs, {len(pairs)} Major/Moderate pairs, {len(CURATED_PAIRS)} curated pair rules, "
          f"{len(PATIENT_RULES)} patient rules, {len(DOSE_LIMITS)} dose limits")
    print(f'PNF ingredients recognized: {recognized}/{len(pnf)}')
    print(f'Curated names not in DDInter ({len(not_in_ddinter)}): {not_in_ddinter}')
    print(f'wrote {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    main()
