"""Findings derived from recorded vital signs and verified laboratory results.

Each derived finding uses the same shape as findings extracted from notes, with
the measured value and the threshold in its source text so clinicians can see
exactly why it was produced. Only abnormal measurements create findings; a
normal or missing measurement is not treated as evidence against a condition.

Thresholds come from the references named in THRESHOLDS. This module is
clinical content: every threshold requires clinician review before release.
"""
import math
import re

from .risk_scores import measured, first, systolic

MEASURED_FINDINGS_VERSION = '1.2.0'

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
    'fasting glucose in diabetes range': ('Fasting glucose in diabetes range', 'Fasting glucose >= 126 mg/dL (7.0 mmol/L)', 'ADA Standards of Care'),
    'hba1c in diabetes range': ('HbA1c in diabetes range', 'HbA1c >= 6.5%', 'ADA Standards of Care'),
    'hba1c in prediabetes range': ('HbA1c in prediabetes range', 'HbA1c 5.7-6.4%', 'ADA Standards of Care'),
    'fasting glucose in prediabetes range': ('Fasting glucose in prediabetes range', 'Fasting glucose 100-125 mg/dL (5.6-6.9 mmol/L)', 'ADA Standards of Care'),
    'high uric acid': ('High uric acid', 'Uric acid >= 6.8 mg/dL (405 umol/L)', 'Urate saturation threshold; ACR/EULAR 2015 gout criteria score urate >= 6 mg/dL'),
    'low hemoglobin': ('Low hemoglobin', 'Hb < 13 g/dL (male) or < 12 g/dL (female)', 'WHO anemia definition (non-pregnant adults)'),
    'low platelets': ('Low platelet count', 'Platelets < 150 x10^9/L', 'Thrombocytopenia definition'),
    'high white cell count': ('High white cell count', 'WBC > 11 x10^9/L', 'Adult leukocytosis'),
    'low white cell count': ('Low white cell count', 'WBC < 4 x10^9/L', 'Adult leukopenia'),
    'raised creatinine': ('Raised creatinine', 'Above the reporting laboratory range, or > 1.3 mg/dL (115 umol/L)', 'Reporting laboratory range'),
    'reduced egfr': ('Reduced kidney function (eGFR < 60)', 'eGFR < 60 mL/min/1.73m2', 'KDIGO CKD G3a-G5'),
    'high potassium': ('High potassium', 'Potassium > 5.0 mmol/L', 'Hyperkalemia'),
    'low sodium': ('Low sodium', 'Sodium < 135 mmol/L', 'Hyponatremia'),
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
    'pyuria': ('Pus cells or nitrite in urine', 'Urine pus cells >= 5/hpf, or nitrite or leukocyte esterase positive',
               'IDSA/ESCMID cystitis guidance; urinalysis reference 0-5 pus cells/hpf'),
    'blood in urine': ('Blood in urine', 'Urine RBC >= 3/hpf, or dipstick blood positive', 'AUA microhematuria definition (>= 3 RBC/hpf)'),
}


def _lab_result_finding(concept, source, text):
    label, rule, _ = LAB_RESULT_RULES[concept]
    return {'concept': concept, 'mention': label, 'assertion': 'affirmed', 'temporality': 'current', 'experiencer': 'patient',
            'source': source, 'sourceText': f'{text} ({rule})', 'conflicting': False, 'measured': True}


def qualitative_concept(name, value):
    """Vocabulary concept confirmed by a qualitative result, or None."""
    text = ' '.join(str(value or '').split()).casefold()
    positive = text in ('positive', 'reactive', 'detected') or re.fullmatch(r'[1-4]\+', text) is not None
    count = re.fullmatch(r'(\d+)(?:-(\d+))?', text)
    lower = int(count[1]) if count else (int(text[1:]) if re.fullmatch(r'>\d+', text) else 999 if text in ('tntc', 'loaded') else None)
    if name in ('Dengue NS1 Antigen', 'Dengue IgM') and positive:
        return 'dengue test positive'
    if name == 'Typhoid IgM' and positive:
        return 'typhoid test positive'
    if name in ('Urine Nitrite', 'Urine Leukocyte Esterase') and positive:
        return 'pyuria'
    if name == 'Urine Pus Cells' and lower is not None and lower >= 5:
        return 'pyuria'
    if name == 'Urine RBC' and lower is not None and lower >= 3:
        return 'blood in urine'
    if name == 'Urine Blood' and positive:
        return 'blood in urine'
    return None


QUALITATIVE_TESTS = {'Dengue NS1 Antigen', 'Dengue IgM', 'Typhoid IgM', 'Urine Nitrite', 'Urine Leukocyte Esterase',
                     'Urine Pus Cells', 'Urine RBC', 'Urine Blood'}

GLUCOSE_MMOL = 18.016
CREATININE_UMOL = 88.4
CHOLESTEROL_MMOL = 38.67


def _finding(concept, source, text):
    return {'concept': concept, 'mention': THRESHOLDS[concept][0], 'assertion': 'affirmed', 'temporality': 'current',
            'experiencer': 'patient', 'source': source, 'sourceText': f'{text} ({THRESHOLDS[concept][1]})',
            'conflicting': False, 'measured': True}


def _safe(callable_):
    try:
        return callable_()
    except (ValueError, TypeError):
        return None


def vital_findings(vitals):
    """Abnormal vital signs as findings. Invalid entries are skipped, never guessed."""
    vitals = vitals if isinstance(vitals, dict) else {}
    found = []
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
        if value is not None and value >= 38.0:
            found.append(_finding('measured fever', 'vitals', f'Temperature {value:.1f} C'))
    pulse = _safe(lambda: measured(first(vitals, 'hr', 'heart_rate'), ('bpm', '/min', 'beats/min'), 1, 300))
    if pulse is not None:
        if pulse > 100:
            found.append(_finding('fast heart rate', 'vitals', f'Heart rate {pulse:g}/min'))
        elif pulse < 50:
            found.append(_finding('slow heart rate', 'vitals', f'Heart rate {pulse:g}/min'))
    rate = _safe(lambda: measured(first(vitals, 'rr', 'respiration_rate', 'respiration'), ('bpm', '/min', 'breaths/min'), 1, 100))
    if rate is not None and rate > 20:
        found.append(_finding('fast breathing', 'vitals', f'Respiratory rate {rate:g}/min'))
    oxygen = _safe(lambda: measured(first(vitals, 'spo2', 'oxygen_saturation'), ('%',), 1, 100))
    if oxygen is not None and oxygen <= 94:
        found.append(_finding('low oxygen saturation', 'vitals', f'SpO2 {oxygen:g}%'))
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
            found.append(_finding('severely high blood pressure', 'vitals', reading))
            found.append(_finding('high blood pressure reading', 'vitals', reading))
        elif sbp >= 140 or (dbp is not None and dbp >= 90):
            found.append(_finding('high blood pressure reading', 'vitals', reading))
        elif sbp < 90:
            found.append(_finding('low blood pressure', 'vitals', reading))
    consciousness = str(vitals.get('consciousness') or '').strip().lower()
    if consciousness and consciousness not in ('a', 'alert'):
        found.append(_finding('reduced consciousness', 'vitals', f'Consciousness: {vitals["consciousness"]}'))
    sugar = vitals.get('blood_sugar')
    if sugar not in (None, ''):
        def mg_dl():
            unit = vitals.get('bloodSugarUnit') or 'mg/dL'
            if isinstance(sugar, dict):
                unit = sugar.get('unit')
            value = measured(sugar, ('mg/dL', 'mmol/L'), 0.1, 800)
            return value * GLUCOSE_MMOL if str(unit).lower() == 'mmol/l' else value
        value = _safe(mg_dl)
        if value is not None and value >= 200:
            found.append(_finding('high blood glucose', 'vitals', f'Blood glucose {value:.0f} mg/dL'))
    return found


def _lab_name(name):
    """Canonical analyte name using the document reader's alias table."""
    from .ocr import NAMES, NAME_PATTERN, LAB_NAMES
    text = str(name or '').strip()
    if text in LAB_NAMES:
        return text
    match = NAME_PATTERN.fullmatch(text)
    return NAMES[match[0].casefold()] if match else None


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


def lab_findings(labs, sex=None):
    """Abnormal results from verified reports as findings.

    Absolute guideline thresholds apply when the unit is recognized; otherwise
    the reporting laboratory's own high/low flag is used for range-based items.
    """
    found = []
    sex = str(sex or '').strip().lower()
    for lab in labs or []:
        report = lab.get('id', 'unknown')
        for marker in lab.get('biomarkers') or []:
            if not isinstance(marker, dict):
                continue
            name = _lab_name(marker.get('name'))
            if name in QUALITATIVE_TESTS:
                concept = qualitative_concept(name, marker.get('value'))
                if concept:
                    found.append(_lab_result_finding(concept, f'lab:{report}',
                                                     f"{marker.get('name')} {marker.get('value')} {marker.get('unit') or ''}".strip() + f' [report {report}]'))
                continue
            value, unit = _number(marker.get('value')), _unit(marker.get('unit'))
            status = str(marker.get('status') or '').lower()
            if name is None or value is None:
                continue
            shown = f"{marker.get('name')} {marker.get('value')} {marker.get('unit') or ''}".strip() + f' [report {report}]'
            source = f'lab:{report}'

            def add(concept):
                found.append(_finding(concept, source, shown))

            if name == 'Hemoglobin (Hgb)':
                grams = value / 10 if unit == 'g/l' else value if unit == 'g/dl' else None
                limit = 13 if sex == 'male' else 12
                if (grams is not None and grams < limit) or (grams is None and status == 'low'):
                    add('low hemoglobin')
            elif name == 'Platelets (PLT)':
                count = value if unit in ('k/ul', 'x10^9/l', '10^9/l', 'x10^3/ul', '10^3/ul') else None
                if (count is not None and count < 150) or (count is None and status == 'low'):
                    add('low platelets')
            elif name == 'White Blood Cell (WBC)':
                count = value if unit in ('k/ul', 'x10^9/l', '10^9/l', 'x10^3/ul', '10^3/ul') else None
                if (count is not None and count > 11) or (count is None and status == 'high'):
                    add('high white cell count')
                elif (count is not None and count < 4) or (count is None and status == 'low'):
                    add('low white cell count')
            elif name == 'Hemoglobin A1c (HbA1c)' and unit == '%':
                if value >= 6.5:
                    add('hba1c in diabetes range')
                elif value >= 5.7:
                    add('hba1c in prediabetes range')
            elif name in ('Fasting Blood Glucose', 'Glucose'):
                mg = value * GLUCOSE_MMOL if unit == 'mmol/l' else value if unit == 'mg/dl' else None
                if mg is not None and name == 'Fasting Blood Glucose' and mg >= 126:
                    add('fasting glucose in diabetes range')
                elif mg is not None and name == 'Fasting Blood Glucose' and mg >= 100:
                    add('fasting glucose in prediabetes range')
                elif mg is not None and mg >= 200:
                    add('high blood glucose')
            elif name == 'Serum Creatinine':
                mg = value / CREATININE_UMOL if unit == 'umol/l' else value if unit == 'mg/dl' else None
                if status == 'high' or (mg is not None and mg > 1.3):
                    add('raised creatinine')
            elif name == 'Uric Acid':
                mg = value / 59.48 if unit == 'umol/l' else value if unit == 'mg/dl' else None
                if (mg is not None and mg >= 6.8) or (mg is None and status == 'high'):
                    add('high uric acid')
            elif name == 'Estimated GFR (eGFR)' and value < 60:
                add('reduced egfr')
            elif name == 'Potassium (K+)' and unit in ('mmol/l', 'meq/l') and value > 5.0:
                add('high potassium')
            elif name == 'Sodium (Na+)' and unit in ('mmol/l', 'meq/l') and value < 135:
                add('low sodium')
            elif name == 'Thyroid Stimulating Hormone (TSH)':
                if status == 'high':
                    add('high tsh')
                elif status == 'low':
                    add('low tsh')
            elif name in ('Alanine Aminotransferase (ALT)', 'Aspartate Aminotransferase (AST)') and status == 'high':
                add('raised liver enzymes')
            elif name in ('Total Cholesterol', 'Low-Density Lipoprotein (LDL)'):
                mg = value * CHOLESTEROL_MMOL if unit == 'mmol/l' else value if unit == 'mg/dl' else None
                limit = 240 if name == 'Total Cholesterol' else 160
                if mg is not None and mg >= limit:
                    add('high cholesterol level')
            elif name == 'Cardiac Troponin I' and status == 'high':
                add('raised troponin')
            elif name == 'C-Reactive Protein (CRP)' and status == 'high':
                add('raised crp')
    # One finding per concept and report is enough; keep the first source line.
    unique, seen = [], set()
    for item in found:
        key = (item['concept'], item['source'])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique
