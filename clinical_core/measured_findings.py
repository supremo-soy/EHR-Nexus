"""Findings derived from recorded vital signs and verified laboratory results.

Each derived finding uses the same shape as findings extracted from notes, with
the measured value and the threshold in its source text so clinicians can see
exactly why it was produced.

Abnormal results are findings (`vital_findings`, `lab_findings`). Normal and
negative results are documented absences (`vital_absences`, `lab_absences`), so a
negative NS1 or a normal troponin counts against what it argues against.

Only the newest result of each test counts, and only while it is recent enough
(RESULT_DAYS): an old abnormal result never outweighs a newer normal one.

Thresholds come from the references named in THRESHOLDS. This module is
clinical content: every threshold requires clinician review before release.
"""
from datetime import date, datetime, timedelta, timezone
import math
import re

from .risk_scores import measured, first, systolic

MEASURED_FINDINGS_VERSION = '2.0.0'

# finding id -> (label, rule summary, reference)
THRESHOLDS = {
    'measured fever': ('Fever (measured)', 'Temperature >= 38.0 C (100.4 F)', 'Standard clinical definition of fever'),
    'fast heart rate': ('Fast heart rate', 'Heart rate > 100/min', 'Adult tachycardia definition'),
    'slow heart rate': ('Slow heart rate', 'Heart rate < 50/min', 'Adult bradycardia (clinically significant)'),
    'fast breathing': ('Fast breathing', 'Respiratory rate > 20/min', 'Adult tachypnea; NEWS2 scores from 21/min'),
    'low oxygen saturation': ('Low oxygen saturation', 'SpO2 <= 94%', 'NEWS2 scale 1 scores SpO2 <= 95%; <= 94% used as abnormal'),
    'high blood pressure reading': ('High blood pressure reading', 'BP >= 140/90 mmHg', '2020 Philippine hypertension CPG (PHA/PSH)'),
    'severely high blood pressure': ('Severely high blood pressure', 'BP >= 180/110 mmHg', '2018 ESC/ESH and 2020 ISH severe hypertension threshold'),
    'low blood pressure': ('Low blood pressure', 'Systolic BP < 90 mmHg', 'Adult hypotension definition'),
    'reduced consciousness': ('Reduced consciousness or new confusion', 'ACVPU other than Alert', 'NEWS2 consciousness scale'),
    'high blood glucose': ('High blood glucose', 'Random glucose >= 200 mg/dL (11.1 mmol/L)', 'ADA Standards of Care, diagnosis with symptoms'),
    'low blood glucose': ('Low blood glucose', 'Glucose < 70 mg/dL (3.9 mmol/L)', 'ADA Standards of Care, level 1 hypoglycemia'),
    'fasting glucose in diabetes range': ('Fasting glucose in diabetes range', 'Fasting glucose >= 126 mg/dL (7.0 mmol/L)', 'ADA Standards of Care'),
    'hba1c in diabetes range': ('HbA1c in diabetes range', 'HbA1c >= 6.5%', 'ADA Standards of Care'),
    'hba1c in prediabetes range': ('HbA1c in prediabetes range', 'HbA1c 5.7-6.4%', 'ADA Standards of Care'),
    'fasting glucose in prediabetes range': ('Fasting glucose in prediabetes range', 'Fasting glucose 100-125 mg/dL (5.6-6.9 mmol/L)', 'ADA Standards of Care'),
    'high uric acid': ('High uric acid', 'Uric acid >= 6.8 mg/dL (405 umol/L)', 'Urate saturation threshold; ACR/EULAR 2015 gout criteria score urate >= 6 mg/dL'),
    'low hemoglobin': ('Low hemoglobin', 'Hb < 13 g/dL (male) or < 12 g/dL (female)', 'WHO anemia definition (non-pregnant adults)'),
    'low mcv': ('Small red cells (low MCV)', 'MCV < 80 fL', 'Microcytosis'),
    'high mcv': ('Large red cells (high MCV)', 'MCV > 100 fL', 'Macrocytosis'),
    'low platelets': ('Low platelet count', 'Platelets < 150 x10^9/L', 'Thrombocytopenia definition'),
    'high white cell count': ('High white cell count', 'WBC > 11 x10^9/L', 'Adult leukocytosis'),
    'low white cell count': ('Low white cell count', 'WBC < 4 x10^9/L', 'Adult leukopenia'),
    'raised creatinine': ('Raised creatinine', 'Above the reporting laboratory range, or > 1.3 mg/dL (115 umol/L)', 'Reporting laboratory range'),
    'reduced egfr': ('Reduced kidney function (eGFR < 60)', 'eGFR < 60 mL/min/1.73m2', 'KDIGO CKD G3a-G5'),
    'high potassium': ('High potassium', 'Potassium > 5.0 mmol/L', 'Hyperkalemia'),
    'low sodium': ('Low sodium', 'Sodium < 135 mmol/L', 'Hyponatremia'),
    'high calcium': ('High calcium', 'Above the reporting laboratory range, or > 10.5 mg/dL (2.63 mmol/L)', 'Hypercalcemia'),
    'high tsh': ('High TSH', 'Above the reporting laboratory range', 'Reporting laboratory range'),
    'low tsh': ('Low TSH', 'Below the reporting laboratory range', 'Reporting laboratory range'),
    'raised liver enzymes': ('Raised liver enzymes (ALT/AST)', 'Above the reporting laboratory range', 'Reporting laboratory range'),
    'high cholesterol level': ('High cholesterol level', 'Total cholesterol >= 240 mg/dL (6.2 mmol/L) or LDL >= 160 mg/dL (4.1 mmol/L)', 'NCEP ATP III categories'),
    'raised troponin': ('Raised troponin', 'Above the reporting laboratory range', 'Reporting laboratory range (fourth universal definition of MI uses the 99th percentile)'),
    'raised crp': ('Raised CRP', 'Above the reporting laboratory range', 'Reporting laboratory range'),
}

# Qualitative laboratory results that confirm findings already in the vocabulary.
# concept -> (label, rule, reference)
LAB_RESULT_RULES = {
    'dengue test positive': ('Positive dengue test (NS1 or IgM)', 'Dengue NS1 antigen or IgM reported positive/reactive', 'PH Dengue CPG 2023'),
    'typhoid test positive': ('Positive typhoid test', 'Typhoid (Typhidot) IgM reported positive/reactive', 'WHO typhoid guidance'),
    'leptospirosis test positive': ('Positive leptospirosis test', 'Leptospira IgM reported positive/reactive', 'PH Leptospirosis CPG 2010'),
    'hepatitis test positive': ('Positive hepatitis B or C test', 'HBsAg or anti-HCV reported positive/reactive', 'WHO hepatitis guidance'),
    'hiv test positive': ('Reactive HIV screening test', 'HIV screening reported reactive; needs confirmation', 'WHO HIV testing guidelines'),
    'syphilis test positive': ('Reactive syphilis test', 'RPR/VDRL reported reactive; needs a treponemal test', 'CDC STI guidelines 2021'),
    'positive pregnancy test': ('Positive pregnancy test', 'hCG reported positive', 'Laboratory report'),
    'pyuria': ('Pus cells or nitrite in urine', 'Urine pus cells >= 5/hpf, or nitrite or leukocyte esterase positive',
               'IDSA/ESCMID cystitis guidance; urinalysis reference 0-5 pus cells/hpf'),
    'blood in urine': ('Blood in urine', 'Urine RBC >= 3/hpf, or dipstick blood positive', 'AUA microhematuria definition (>= 3 RBC/hpf)'),
    'protein in urine': ('Protein in urine', 'Urine protein 1+ or more', 'KDIGO: dipstick proteinuria'),
    'glucose in urine': ('Glucose in urine', 'Urine glucose 1+ or more', 'Dipstick glucosuria'),
    'ketones in urine': ('Ketones in urine', 'Urine ketones 1+ or more', 'ADA 2024 hyperglycemic crises consensus'),
    'occult blood in stool': ('Hidden blood in stool', 'Stool occult blood positive', 'Laboratory report'),
    'pus cells in stool': ('Pus cells in stool', 'Stool pus cells >= 5/hpf', 'Fecalysis'),
    'parasites in stool': ('Parasites in stool', 'Ova, cysts or parasites seen', 'Fecalysis'),
    'blasts in blood': ('Blasts in the blood', 'Blasts above 0% reported', 'Peripheral blood differential'),
}

# How long a result still describes the patient (days). Anything older is not used.
RESULT_DAYS = {
    'Hemoglobin (Hgb)': 60, 'Mean Corpuscular Volume (MCV)': 180, 'Platelets (PLT)': 14, 'White Blood Cell (WBC)': 14, 'Blasts': 30,
    'Hemoglobin A1c (HbA1c)': 180, 'Fasting Blood Glucose': 90, 'Glucose': 14, 'Serum Creatinine': 90, 'Estimated GFR (eGFR)': 180,
    'Uric Acid': 180, 'Potassium (K+)': 14, 'Sodium (Na+)': 14, 'Calcium': 60, 'Thyroid Stimulating Hormone (TSH)': 180,
    'Alanine Aminotransferase (ALT)': 60, 'Aspartate Aminotransferase (AST)': 60, 'Total Cholesterol': 365, 'Low-Density Lipoprotein (LDL)': 365,
    'Cardiac Troponin I': 7, 'C-Reactive Protein (CRP)': 14, 'Dengue NS1 Antigen': 14, 'Dengue IgM': 30, 'Typhoid IgM': 30, 'Leptospira IgM': 30,
    'HBsAg': 1825, 'Anti-HCV': 1825, 'HIV Screening': 1825, 'RPR/VDRL': 365, 'Pregnancy Test (hCG)': 14,
    'Urine Nitrite': 14, 'Urine Leukocyte Esterase': 14, 'Urine Pus Cells': 14, 'Urine RBC': 14, 'Urine Blood': 14, 'Urine Protein': 60, 'Urine Glucose': 30, 'Urine Ketones': 7,
    'Stool Occult Blood': 60, 'Stool Pus Cells': 14, 'Stool Ova/Parasites': 30,
}
CLINIC_TIMEZONE = timezone(timedelta(hours=8))


def _lab_result_finding(concept, source, text, assertion='affirmed'):
    label, rule, _ = LAB_RESULT_RULES[concept]
    return {'concept': concept, 'mention': label, 'assertion': assertion, 'temporality': 'current', 'experiencer': 'patient',
            'source': source, 'sourceText': f'{text} ({rule})', 'conflicting': False, 'measured': True}


def qualitative_concept(name, value):
    """Vocabulary concept confirmed by a qualitative result, or None."""
    found = qualitative_result(name, value)
    return found[0] if found and found[1] else None


_QUALITATIVE = {'Dengue NS1 Antigen': 'dengue test positive', 'Dengue IgM': 'dengue test positive', 'Typhoid IgM': 'typhoid test positive',
                'Leptospira IgM': 'leptospirosis test positive', 'HBsAg': 'hepatitis test positive', 'Anti-HCV': 'hepatitis test positive',
                'HIV Screening': 'hiv test positive', 'RPR/VDRL': 'syphilis test positive', 'Pregnancy Test (hCG)': 'positive pregnancy test',
                'Urine Nitrite': 'pyuria', 'Urine Leukocyte Esterase': 'pyuria', 'Urine Pus Cells': 'pyuria', 'Urine RBC': 'blood in urine', 'Urine Blood': 'blood in urine',
                'Urine Protein': 'protein in urine', 'Urine Glucose': 'glucose in urine', 'Urine Ketones': 'ketones in urine',
                'Stool Occult Blood': 'occult blood in stool', 'Stool Pus Cells': 'pus cells in stool', 'Stool Ova/Parasites': 'parasites in stool'}
_COUNT_LIMIT = {'Urine Pus Cells': 5, 'Urine RBC': 3, 'Stool Pus Cells': 5}
QUALITATIVE_TESTS = set(_QUALITATIVE)


def qualitative_result(name, value):
    """(concept, is positive) for a qualitative or microscopy result, or None when unclear."""
    concept = _QUALITATIVE.get(name)
    if not concept:
        return None
    text = ' '.join(str(value or '').split()).casefold()
    if name in _COUNT_LIMIT:
        count = re.fullmatch(r'(\d+)(?:\s*-\s*(\d+))?', text)
        lower = int(count[1]) if count else (int(text[1:]) if re.fullmatch(r'>\d+', text) else 999 if text in ('tntc', 'loaded', 'many', 'plenty', 'numerous') else None)
        if lower is None:
            return (concept, False) if text in ('none', 'none seen', 'negative', 'rare', 'occasional') else None
        return concept, lower >= _COUNT_LIMIT[name]
    if text in ('positive', 'reactive', 'detected', 'present', 'seen', 'trace positive', 'positive (+)') or re.fullmatch(r'[1-4]\+|\+{1,4}', text):
        return concept, True
    if text in ('negative', 'non-reactive', 'nonreactive', 'non reactive', 'not detected', 'none', 'none seen', 'nil', 'absent', 'normal', 'no ova or parasite seen', 'no parasite seen', 'not seen'):
        return concept, False
    if name == 'Stool Ova/Parasites' and re.search(r'\b(?:entamoeba|ascaris|trichuris|hookworm|giardia|cyst|trophozoite|ova)\b', text) and not re.search(r'\bno\b|\bnot\b|none', text):
        return concept, True
    return None


GLUCOSE_MMOL = 18.016
CREATININE_UMOL = 88.4
CHOLESTEROL_MMOL = 38.67
CALCIUM_MMOL = 4.008


def _finding(concept, source, text, assertion='affirmed'):
    return {'concept': concept, 'mention': THRESHOLDS[concept][0], 'assertion': assertion, 'temporality': 'current',
            'experiencer': 'patient', 'source': source, 'sourceText': f'{text} ({THRESHOLDS[concept][1]})',
            'conflicting': False, 'measured': True}


def _safe(callable_):
    try:
        return callable_()
    except (ValueError, TypeError):
        return None


def _vital_readings(vitals):
    """(abnormal concepts, normal concepts), each with its reading text. Invalid entries are skipped, never guessed."""
    vitals = vitals if isinstance(vitals, dict) else {}
    high, normal = [], []
    temperature = first(vitals, 'temp', 'temperature')
    if temperature is not None:
        def celsius():
            unit = vitals.get('temperatureUnit') or 'C'
            if isinstance(temperature, dict):
                unit = temperature.get('unit')
            elif isinstance(temperature, str) and re.search(r'[CFcf]$', temperature.strip()):
                unit = temperature.strip()[-1]
            value = measured(temperature, ('C', 'F', '°C', '°F', 'c', 'f'), 1, 150)
            unit = str(unit).upper().replace('°', '')
            if unit == 'F':
                value = (value - 32) * 5 / 9
            elif unit != 'C':
                raise ValueError('Temperature unit')
            if not 25 <= value <= 45:
                raise ValueError('Temperature range')
            return value
        value = _safe(celsius)
        if value is not None:
            if value >= 38.0:
                high.append(('measured fever', f'Temperature {value:.1f} C'))
            elif value < 37.5:
                normal.append(('measured fever', f'Temperature {value:.1f} C'))
    pulse = _safe(lambda: measured(first(vitals, 'hr', 'heart_rate'), ('bpm', '/min', 'beats/min'), 1, 300))
    if pulse is not None:
        if pulse > 100:
            high.append(('fast heart rate', f'Heart rate {pulse:g}/min'))
        elif pulse < 50:
            high.append(('slow heart rate', f'Heart rate {pulse:g}/min'))
        else:
            normal += [('fast heart rate', f'Heart rate {pulse:g}/min'), ('slow heart rate', f'Heart rate {pulse:g}/min')]
    rate = _safe(lambda: measured(first(vitals, 'rr', 'respiration_rate', 'respiration'), ('bpm', '/min', 'breaths/min'), 1, 100))
    if rate is not None:
        (high if rate > 20 else normal).append(('fast breathing', f'Respiratory rate {rate:g}/min'))
    oxygen = _safe(lambda: measured(first(vitals, 'spo2', 'oxygen_saturation'), ('%',), 1, 100))
    if oxygen is not None:
        if oxygen <= 94:
            high.append(('low oxygen saturation', f'SpO2 {oxygen:g}%'))
        elif oxygen >= 96:
            normal.append(('low oxygen saturation', f'SpO2 {oxygen:g}%'))
    sbp = _safe(lambda: systolic(vitals))
    dbp = None
    raw_bp = first(vitals, 'bp', 'blood_pressure')
    if isinstance(raw_bp, str) and raw_bp.count('/') == 1:
        dbp = _safe(lambda: measured(raw_bp.split('/')[1], ('mmHg',), 1, 250))
    elif vitals.get('diastolic') not in (None, ''):
        dbp = _safe(lambda: measured(vitals['diastolic'], ('mmHg',), 1, 250))
    if sbp is not None:
        reading = f'BP {sbp:g}/{dbp:g} mmHg' if dbp is not None else f'Systolic BP {sbp:g} mmHg'
        if sbp >= 180 or (dbp is not None and dbp >= 110):
            high += [('severely high blood pressure', reading), ('high blood pressure reading', reading)]
        elif sbp >= 140 or (dbp is not None and dbp >= 90):
            high.append(('high blood pressure reading', reading))
        elif sbp < 90:
            high.append(('low blood pressure', reading))
        else:
            normal += [('high blood pressure reading', reading), ('severely high blood pressure', reading), ('low blood pressure', reading)]
    consciousness = str(vitals.get('consciousness') or '').strip().lower()
    if consciousness:
        (normal if consciousness in ('a', 'alert') else high).append(('reduced consciousness', f'Consciousness: {vitals["consciousness"]}'))
    sugar = vitals.get('blood_sugar')
    if sugar not in (None, ''):
        def mg_dl():
            unit = vitals.get('bloodSugarUnit') or 'mg/dL'
            if isinstance(sugar, dict):
                unit = sugar.get('unit')
            value = measured(sugar, ('mg/dL', 'mmol/L'), 0.1, 800)
            return value * GLUCOSE_MMOL if str(unit).lower() == 'mmol/l' else value
        value = _safe(mg_dl)
        if value is not None:
            if value >= 200:
                high.append(('high blood glucose', f'Blood glucose {value:.0f} mg/dL'))
            elif value < 70:
                high.append(('low blood glucose', f'Blood glucose {value:.0f} mg/dL'))
            else:
                normal += [('high blood glucose', f'Blood glucose {value:.0f} mg/dL'), ('low blood glucose', f'Blood glucose {value:.0f} mg/dL')]
    return high, normal


def vital_findings(vitals):
    """Abnormal vital signs as findings."""
    return [_finding(concept, 'vitals', text) for concept, text in _vital_readings(vitals)[0]]


def vital_absences(vitals):
    """Normal vital signs as documented absences."""
    return [_finding(concept, 'vitals', text, 'negated') for concept, text in _vital_readings(vitals)[1]]


def _lab_name(name):
    """Canonical analyte name using the document reader's alias table."""
    from .ocr import LAB_NAMES, canonical_lab_name
    text = str(name or '').strip()
    if text in LAB_NAMES:
        return text
    return canonical_lab_name(text)


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(str(value).replace(',', '').strip())
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _unit(unit):
    from .ocr import unit_key
    return unit_key(unit) or ''


def report_date(lab):
    """Collection (or report) date of a laboratory report, or None."""
    for field in ('collectedAt', 'reportedAt', 'date'):
        value = lab.get(field)
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        match = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(value or ''))
        if match:
            try:
                return date(int(match[1]), int(match[2]), int(match[3]))
            except ValueError:
                continue
    return None


_COUNTS = ('k/ul', 'x10^9/l', '10^9/l', 'x10^3/ul', '10^3/ul')
# Thousands groups ("150,000") are accepted; a decimal comma is not, because it cannot be told apart safely.
_BOUND = r'(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|\.\d+)'
_TWO_SIDED = re.compile(_BOUND + r'\s*(?:[-–—−~]|to)\s*' + _BOUND)
_ONE_SIDED = re.compile(r'(<=|>=|<|>|≤|≥|up\s+to|less\s+than|greater\s+than)\s*' + _BOUND)


def _range_status(marker, value):
    """high / low / normal / not high / not low from the laboratory's own flag or printed range, or None.

    A range with one limit ("<41", "Up to 41", ">60") says nothing about the other side, so a value
    inside it is "not high" or "not low" rather than normal.
    """
    status = str(marker.get('status') or '').lower()
    if status in ('high', 'low', 'normal'):
        return status
    if value is None:
        return None
    printed = ' '.join(str(marker.get('referenceRange') or '').split()).casefold()
    number = lambda text: float(text.replace(',', ''))
    bounds = _TWO_SIDED.fullmatch(printed)
    if bounds:
        low, up = number(bounds[1]), number(bounds[2])
        return 'high' if value > up else 'low' if value < low else 'normal'
    limit = _ONE_SIDED.fullmatch(printed)
    if limit:
        bound = number(limit[2])
        if limit[1] in ('<', 'less than'):
            return 'high' if value >= bound else 'not high'
        if limit[1] in ('<=', '≤', 'up to'):
            return 'high' if value > bound else 'not high'
        if limit[1] in ('>', 'greater than'):
            return 'low' if value <= bound else 'not low'
        return 'low' if value < bound else 'not low'
    return None


def _thousands(value, unit):
    """A cell count in thousands per microlitre, or None when the unit does not say.

    A whole count below 1,000 may be a misprinted thousands unit, so it is left to the printed range.
    """
    from .ocr import WHOLE_COUNT_UNITS
    if unit in _COUNTS:
        return value
    return value / 1000 if unit in WHOLE_COUNT_UNITS and value >= 1000 else None


def interpret_result(name, marker, sex=None):
    """(abnormal concepts, normal concepts) for one result, or None when it cannot be interpreted."""
    if name in QUALITATIVE_TESTS:
        found = qualitative_result(name, marker.get('value'))
        return None if found is None else (([found[0]], []) if found[1] else ([], [found[0]]))
    value, unit = _number(marker.get('value')), _unit(marker.get('unit'))
    if value is None:
        return None
    status = _range_status(marker, value)
    sex = str(sex or '').strip().lower()

    def flagged(high=None, low=None):
        if status is None:
            return None
        return ([high] if status == 'high' and high else [low] if status == 'low' and low else [],
                [c for c, ruled_out in ((high, status in ('normal', 'low', 'not high')), (low, status in ('normal', 'high', 'not low'))) if c and ruled_out])
    if name == 'Hemoglobin (Hgb)':
        grams = value / 10 if unit == 'g/l' else value if unit == 'g/dl' else None
        if grams is not None:
            return (['low hemoglobin'], []) if grams < (13 if sex == 'male' else 12) else ([], ['low hemoglobin'])
        return flagged(low='low hemoglobin')
    if name == 'Mean Corpuscular Volume (MCV)':
        return ((['low mcv'] if value < 80 else ['high mcv'] if value > 100 else []), [c for c, bad in (('low mcv', value < 80), ('high mcv', value > 100)) if not bad]) if 40 <= value <= 160 else None
    if name == 'Platelets (PLT)':
        count = _thousands(value, unit)
        if count is not None:
            return (['low platelets'], []) if count < 150 else ([], ['low platelets'])
        return flagged(low='low platelets')
    if name == 'White Blood Cell (WBC)':
        count = _thousands(value, unit)
        if count is not None:
            return (['high white cell count'] if count > 11 else ['low white cell count'] if count < 4 else [],
                    [c for c, bad in (('high white cell count', count > 11), ('low white cell count', count < 4)) if not bad])
        return flagged('high white cell count', 'low white cell count')
    if name == 'Blasts':
        return (['blasts in blood'], []) if value > 0 else ([], ['blasts in blood'])
    if name == 'Hemoglobin A1c (HbA1c)' and unit == '%':
        if value >= 6.5:
            return ['hba1c in diabetes range'], []
        return (['hba1c in prediabetes range'], ['hba1c in diabetes range']) if value >= 5.7 else ([], ['hba1c in diabetes range', 'hba1c in prediabetes range'])
    if name in ('Fasting Blood Glucose', 'Glucose'):
        mg = value * GLUCOSE_MMOL if unit == 'mmol/l' else value if unit == 'mg/dl' else None
        if mg is None:
            return None
        if mg < 70:
            return ['low blood glucose'], ['high blood glucose']
        if name == 'Fasting Blood Glucose':
            if mg >= 126:
                return ['fasting glucose in diabetes range'] + (['high blood glucose'] if mg >= 200 else []), []
            return (['fasting glucose in prediabetes range'], ['fasting glucose in diabetes range']) if mg >= 100 else ([], ['fasting glucose in diabetes range', 'fasting glucose in prediabetes range', 'high blood glucose'])
        return (['high blood glucose'], ['low blood glucose']) if mg >= 200 else ([], ['high blood glucose', 'low blood glucose'])
    if name == 'Serum Creatinine':
        mg = value / CREATININE_UMOL if unit == 'umol/l' else value if unit == 'mg/dl' else None
        if status == 'high' or (mg is not None and mg > 1.3):
            return ['raised creatinine'], []
        return ([], ['raised creatinine']) if mg is not None or status in ('normal', 'not high') else None
    if name == 'Uric Acid':
        mg = value / 59.48 if unit == 'umol/l' else value if unit == 'mg/dl' else None
        if mg is not None:
            return (['high uric acid'], []) if mg >= 6.8 else ([], ['high uric acid'])
        return flagged(high='high uric acid')
    if name == 'Estimated GFR (eGFR)':
        return (['reduced egfr'], []) if value < 60 else ([], ['reduced egfr'])
    if name == 'Potassium (K+)' and unit in ('mmol/l', 'meq/l'):
        return (['high potassium'], []) if value > 5.0 else ([], ['high potassium'])
    if name == 'Sodium (Na+)' and unit in ('mmol/l', 'meq/l'):
        return (['low sodium'], []) if value < 135 else ([], ['low sodium'])
    if name == 'Calcium':
        mg = value * CALCIUM_MMOL if unit == 'mmol/l' else value if unit == 'mg/dl' else None
        if status == 'high' or (mg is not None and mg > 10.5):
            return ['high calcium'], []
        return ([], ['high calcium']) if mg is not None or status in ('normal', 'not high') else None
    if name == 'Thyroid Stimulating Hormone (TSH)':
        return flagged('high tsh', 'low tsh')
    if name in ('Alanine Aminotransferase (ALT)', 'Aspartate Aminotransferase (AST)'):
        return flagged(high='raised liver enzymes')
    if name in ('Total Cholesterol', 'Low-Density Lipoprotein (LDL)'):
        mg = value * CHOLESTEROL_MMOL if unit == 'mmol/l' else value if unit == 'mg/dl' else None
        if mg is None:
            return None
        return (['high cholesterol level'], []) if mg >= (240 if name == 'Total Cholesterol' else 160) else ([], ['high cholesterol level'])
    if name == 'Cardiac Troponin I':
        return flagged(high='raised troponin')
    if name == 'C-Reactive Protein (CRP)':
        return flagged(high='raised crp')
    return None


def current_results(labs, sex=None, today=None):
    """Newest interpretable, in-date result of each test.

    Returns (used, not used): `used` rows are (name, abnormal, normal, source, shown text);
    `not used` explains results that were superseded or are too old.
    """
    today = today or datetime.now(CLINIC_TIMEZONE).date()
    by_test, skipped = {}, []
    for order, lab in enumerate(labs or []):
        taken = report_date(lab)
        for marker in lab.get('biomarkers') or []:
            if not isinstance(marker, dict):
                continue
            name = _lab_name(marker.get('name'))
            reading = interpret_result(name, marker, sex) if name else None
            if reading is None or not (reading[0] or reading[1]):
                continue
            shown = f"{marker.get('name')} {marker.get('value')} {marker.get('unit') or ''}".strip() + f" [report {lab.get('id', 'unknown')}]"
            by_test.setdefault(name, []).append((taken or date.min, order, taken, reading, f"lab:{lab.get('id', 'unknown')}", shown))
    used = []
    for name, rows in by_test.items():
        rows.sort(key=lambda row: (row[0], row[1]))
        newest = rows[-1]
        limit = RESULT_DAYS.get(name, 90)
        for row in rows[:-1]:
            skipped.append({'test': name, 'result': row[5], 'date': row[2].isoformat() if row[2] else None, 'reason': 'A newer result is on file'})
        if newest[2] is not None and (today - newest[2]).days > limit:
            skipped.append({'test': name, 'result': newest[5], 'date': newest[2].isoformat(), 'reason': f'Older than {limit} days'})
            continue
        used.append((name, newest[3][0], newest[3][1], newest[4], newest[5]))
    return used, skipped


def _make(concept, source, shown, assertion='affirmed'):
    return (_finding if concept in THRESHOLDS else _lab_result_finding)(concept, source, shown, assertion)


def lab_findings(labs, sex=None, today=None):
    """Abnormal results from verified reports as findings.

    Absolute guideline thresholds apply when the unit is recognized; otherwise
    the reporting laboratory's own high/low flag is used for range-based items.
    """
    unique, seen = [], set()
    for _, abnormal, _, source, shown in current_results(labs, sex, today)[0]:
        for concept in abnormal:
            if (concept, source) not in seen:
                seen.add((concept, source))
                unique.append(_make(concept, source, shown))
    return unique


def lab_absences(labs, sex=None, today=None):
    """Normal and negative results as documented absences (never when another result is abnormal)."""
    used = current_results(labs, sex, today)[0]
    abnormal = {concept for row in used for concept in row[1]}
    unique, seen = [], set()
    for _, _, normal, source, shown in used:
        for concept in normal:
            if concept not in abnormal and concept not in seen:
                seen.add(concept)
                unique.append(_make(concept, source, shown, 'negated'))
    return unique
