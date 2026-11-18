"""Compare the previous and current prescribing-safety screens on reference cases.

  python Ai-System/knowledge/evaluate_prescribing.py

Reference cases are known dangerous combinations (should block), common safe
combinations (should not block) and patient situations. They were written from
the ONC high-priority list, FDA warnings and common Philippine prescribing; they
are engineering test cases, not a validated clinical benchmark.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from clinical_core.safety import medication_review  # noqa: E402

DANGEROUS = [
    ('warfarin', 'ibuprofen'), ('warfarin', 'aspirin'), ('warfarin', 'clopidogrel'), ('apixaban', 'naproxen'), ('sertraline', 'tramadol'),
    ('fluoxetine', 'tramadol'), ('escitalopram', 'tramadol'), ('sildenafil', 'nitroglycerin'), ('tadalafil', 'isosorbide mononitrate'),
    ('simvastatin', 'clarithromycin'), ('lovastatin', 'erythromycin'), ('simvastatin', 'itraconazole'), ('atorvastatin', 'gemfibrozil'),
    ('losartan', 'spironolactone'), ('enalapril', 'potassium chloride'), ('lisinopril', 'losartan'), ('digoxin', 'amiodarone'),
    ('digoxin', 'verapamil'), ('metoprolol', 'verapamil'), ('colchicine', 'clarithromycin'), ('lithium', 'ibuprofen'),
    ('lithium', 'hydrochlorothiazide'), ('carbamazepine', 'clarithromycin'), ('tizanidine', 'ciprofloxacin'), ('tramadol', 'diazepam'),
    ('morphine', 'alprazolam'), ('azithromycin', 'haloperidol'), ('methotrexate', 'trimethoprim'), ('clopidogrel', 'omeprazole'),
    ('allopurinol', 'azathioprine'), ('ibuprofen', 'naproxen'), ('sertraline', 'phenelzine'), ('sumatriptan', 'phenelzine'),
    ('ondansetron', 'citalopram'), ('mefenamic acid', 'warfarin'),
]
SAFE = [
    ('amlodipine', 'atorvastatin'), ('paracetamol', 'amoxicillin'), ('metformin', 'atorvastatin'), ('losartan', 'amlodipine'),
    ('salbutamol', 'budesonide'), ('cetirizine', 'paracetamol'), ('metformin', 'losartan'), ('aspirin', 'atorvastatin'),
    ('metoprolol', 'amlodipine'), ('losartan', 'hydrochlorothiazide'), ('co-amoxiclav', 'paracetamol'), ('ferrous sulfate', 'folic acid'),
    ('oral rehydration salts', 'zinc'), ('loratadine', 'salbutamol'), ('paracetamol', 'mefenamic acid'), ('metformin', 'gliclazide'),
    ('insulin glargine', 'metformin'), ('omeprazole', 'amoxicillin'), ('cefuroxime', 'paracetamol'), ('vitamin b complex', 'paracetamol'),
]
FEMALE_PREGNANT = {'age': 28, 'sexAtBirth': 'female', 'isPregnant': True}
ADULT = {'age': 60, 'sexAtBirth': 'male', 'isPregnant': False}


def lab(name, value, unit):
    return [{'id': 'ref', 'state': 'verified', 'biomarkers': [{'name': name, 'value': value, 'unit': unit}]}]


SCENARIOS = [
    ('Pregnancy + losartan', [{'name': 'Losartan 50 mg'}], FEMALE_PREGNANT, None, True),
    ('Pregnancy + atorvastatin', [{'name': 'Atorvastatin 20 mg'}], FEMALE_PREGNANT, None, True),
    ('Pregnancy + methotrexate', [{'name': 'Methotrexate 2.5 mg'}], FEMALE_PREGNANT, None, True),
    ('eGFR 25 + metformin', [{'name': 'Metformin 500 mg'}], ADULT, lab('Estimated GFR (eGFR)', 25, 'mL/min/1.73m2'), True),
    ('eGFR 20 + ibuprofen', [{'name': 'Ibuprofen 400 mg'}], ADULT, lab('Estimated GFR (eGFR)', 20, 'mL/min/1.73m2'), True),
    ('Potassium 5.6 + spironolactone', [{'name': 'Spironolactone 25 mg'}], ADULT, lab('Potassium (K+)', 5.6, 'mmol/L'), True),
    ('Child aged 10 + aspirin', [{'name': 'Aspirin 300 mg'}], {'age': 10, 'sexAtBirth': 'male'}, None, True),
    ('Paracetamol 1 g every 4 hours', [{'name': 'Paracetamol 500 mg', 'dosage': '1 g', 'frequency': 'every 4 hours'}], ADULT, None, True),
    ('Methotrexate once daily', [{'name': 'Methotrexate 2.5 mg', 'dosage': '7.5 mg', 'frequency': 'once daily'}], ADULT, None, True),
    ('Colchicine 0.6 mg QID', [{'name': 'Colchicine 0.6 mg', 'dosage': '0.6 mg', 'frequency': 'QID'}], ADULT, None, True),
    ('Not pregnant + losartan (should not block)', [{'name': 'Losartan 50 mg'}], ADULT, None, False),
    ('eGFR 80 + metformin (should not block)', [{'name': 'Metformin 500 mg', 'dosage': '500 mg', 'frequency': 'BID'}], ADULT,
     lab('Estimated GFR (eGFR)', 80, 'mL/min/1.73m2'), False),
]


def previous_review():
    source = subprocess.run(['git', 'show', '2d648d4:clinical_core/safety.py'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    namespace = {'__name__': 'previous_safety'}
    exec(source.replace('from .constants import DRUG_CLASSES', 'from clinical_core.constants import DRUG_CLASSES'), namespace)
    return lambda new, current, patient, labs: namespace['medication_review'](new, current, [])


def blocks(review, new, current, patient=None, labs=None):
    return bool(review(new, current, patient, labs)['conflicts'])


def main():
    current_review = lambda new, cur, patient, labs: medication_review(new, cur, [], patient, labs)
    engines = {'previous': previous_review(), 'current': current_review}
    report = {}
    for name, review in engines.items():
        dangerous = [blocks(review, [{'name': a}], [{'name': b}]) for a, b in DANGEROUS]
        safe = [blocks(review, [{'name': a}], [{'name': b}]) for a, b in SAFE]
        scenarios = [blocks(review, new, [], patient, labs) == expected for _, new, patient, labs, expected in SCENARIOS]
        report[name] = {'dangerousBlocked': f'{sum(dangerous)}/{len(DANGEROUS)}', 'safeWronglyBlocked': f'{sum(safe)}/{len(SAFE)}',
                        'scenariosCorrect': f'{sum(scenarios)}/{len(SCENARIOS)}',
                        'missedDangerous': [f'{a} + {b}' for (a, b), hit in zip(DANGEROUS, dangerous) if not hit],
                        'safeBlocked': [f'{a} + {b}' for (a, b), hit in zip(SAFE, safe) if hit],
                        'scenarioErrors': [s[0] for s, ok in zip(SCENARIOS, scenarios) if not ok]}
    (HERE / 'derived' / 'prescribing_evaluation.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    for name, row in report.items():
        print(f"{name:9s} dangerous blocked {row['dangerousBlocked']:6s} safe wrongly blocked {row['safeWronglyBlocked']:6s} "
              f"scenarios correct {row['scenariosCorrect']}")
        for key in ('missedDangerous', 'safeBlocked', 'scenarioErrors'):
            if row[key]:
                print(f'    {key}: {row[key]}')


if __name__ == '__main__':
    main()
