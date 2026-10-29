"""Deterministic reference calculators. No assumed patient facts or treatment orders.

NEWS2: Royal College of Physicians 2017, charts 1 and 4.
PCE: 2013 ACC/AHA cardiovascular risk guideline, Table A.
qSOFA: Sepsis-3 (JAMA 2016); a score is not a sepsis diagnosis.
"""
import math
import re

NEWS_REFERENCE = 'https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/'
PCE_REFERENCE = 'https://www.ahajournals.org/doi/10.1161/01.cir.0000437741.48606.98'

def measured(value, units=(), low=0, high=1000):
    if isinstance(value, bool) or value is None:
        raise ValueError('Measured value required')
    if isinstance(value, dict):
        unit = value.get('unit')
        if unit not in units:
            raise ValueError('Unsupported measurement unit')
        value = value.get('value')
    if isinstance(value, str):
        match = re.fullmatch(r'\s*([+-]?\d+(?:\.\d+)?)\s*([^\d]*)', value)
        if not match or match[2].strip() not in ('', *units):
            raise ValueError('Invalid measurement or unit')
        value = float(match[1])
    if not isinstance(value, (float, int)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Invalid measured range')
    return float(value)

def first(data, *keys):
    return next((data[k] for k in keys if data.get(k) not in (None, '')), None)

def systolic(data):
    value = first(data, 'systolic', 'bp', 'blood_pressure')
    if isinstance(value, str) and '/' in value:
        parts = value.split('/')
        if len(parts) != 2:
            raise ValueError('Invalid blood pressure')
        measured(parts[1], ('mmHg',), 1, 250)
        value = parts[0]
    return measured(value, ('mmHg',), 1, 350)

def incomplete(missing, invalid=(), category='Incomplete', reference=None):
    return {'score': None, 'category': category, 'color': 'gray', 'breakdown': {},
            'missingInputs': list(missing), 'invalidInputs': list(invalid), 'reference': reference,
            'protocol': 'Record and review the required inputs. Clinical concern requires assessment regardless of the score.'}

def calculate_news2_score(vitals):
    v = vitals or {}
    required = {'respiration': first(v, 'rr', 'respiration_rate', 'respiration'),
                'oxygen saturation': first(v, 'spo2', 'oxygen_saturation'),
                'blood pressure': first(v, 'systolic', 'bp', 'blood_pressure'),
                'pulse': first(v, 'hr', 'heart_rate'), 'temperature': first(v, 'temp', 'temperature'),
                'supplemental oxygen': v.get('supplementalOxygen'), 'consciousness': v.get('consciousness'),
                'SpO2 scale': v.get('spo2Scale'), 'age': v.get('age'), 'pregnancy status': v.get('isPregnant')}
    missing = [k for k, value in required.items() if value in (None, '')]
    if missing:
        return incomplete(missing, reference=NEWS_REFERENCE)
    if v.get('age') is not None and (isinstance(v['age'], bool) or not isinstance(v['age'], (int, float)) or not math.isfinite(v['age']) or v['age'] < 16):
        return incomplete([], ['age'], 'Ineligible: NEWS2 is for adults aged 16 or more', NEWS_REFERENCE)
    if v.get('isPregnant') is True:
        return incomplete([], ['pregnancy'], 'Ineligible: NEWS2 is not for pregnancy', NEWS_REFERENCE)
    try:
        rr = measured(required['respiration'], ('bpm', '/min', 'breaths/min'), 1, 100)
        oxygen = measured(required['oxygen saturation'], ('%',), 1, 100)
        bp = systolic(v)
        pulse = measured(required['pulse'], ('bpm', '/min', 'beats/min'), 1, 300)
        temperature = required['temperature']
        temp_unit = v.get('temperatureUnit', 'C')
        if isinstance(temperature, dict):
            temp_unit = temperature.get('unit')
        elif isinstance(temperature, str) and re.search(r'[CFcf]$', temperature.strip()):
            temp_unit = temperature.strip()[-1].upper()
        temp = measured(temperature, ('C', 'F', '\u00b0C', '\u00b0F', 'c', 'f'), 1, 150)
        temp_unit = str(temp_unit).upper()
        if temp_unit in ('F', '\u00b0F'):
            temp = (temp - 32) * 5 / 9
        elif temp_unit not in ('C', '\u00b0C'):
            raise ValueError('Temperature unit')
        if not 25 <= temp <= 45 or type(v['isPregnant']) is not bool or type(v['supplementalOxygen']) is not bool or type(v['spo2Scale']) is not int or v['spo2Scale'] not in (1, 2):
            raise ValueError('Temperature, oxygen or scale')
        consciousness = str(v['consciousness']).lower()
        states = {'a': 0, 'alert': 0, 'c': 3, 'new confusion': 3, 'v': 3, 'voice': 3, 'p': 3, 'pain': 3, 'u': 3, 'unresponsive': 3}
        if consciousness not in states:
            raise ValueError('Record ACVPU explicitly')
        if v['spo2Scale'] == 2 and (v.get('hypercapnicRespiratoryFailure') is not True or v.get('scale2Authorized') is not True):
            return incomplete(['confirmed hypercapnic respiratory failure', 'clinician authorization for scale 2'], reference=NEWS_REFERENCE)
    except (ValueError, TypeError, KeyError):
        return incomplete([], ['measurement, unit or categorical input'], reference=NEWS_REFERENCE)
    # Continuous comparisons avoid gaps between chart boundaries.
    rr_pts = 3 if rr <= 8 or rr > 24 else 1 if rr <= 11 else 0 if rr <= 20 else 2
    if v['spo2Scale'] == 1:
        o_pts = 3 if oxygen <= 91 else 2 if oxygen <= 93 else 1 if oxygen <= 95 else 0
    else:
        o_pts = 3 if oxygen <= 83 else 2 if oxygen <= 85 else 1 if oxygen <= 87 else 0
        if oxygen > 92 and v['supplementalOxygen']:
            o_pts = 1 if oxygen <= 94 else 2 if oxygen <= 96 else 3
    bp_pts = 3 if bp <= 90 or bp >= 220 else 2 if bp <= 100 else 1 if bp <= 110 else 0
    hr_pts = 3 if pulse <= 40 or pulse > 130 else 1 if pulse <= 50 else 0 if pulse <= 90 else 1 if pulse <= 110 else 2
    temp_pts = 3 if temp <= 35 else 1 if temp <= 36 else 0 if temp <= 38 else 1 if temp <= 39 else 2
    breakdown = {label: {'value': value, 'points': points} for label, value, points in (
        ('Respiration Rate', rr, rr_pts), ('SpO2', oxygen, o_pts), ('Systolic BP', bp, bp_pts),
        ('Heart Rate', pulse, hr_pts), ('Temperature', round(temp, 2), temp_pts),
        ('Consciousness', consciousness, states[consciousness]), ('Supplemental Oxygen', v['supplementalOxygen'], 2 if v['supplementalOxygen'] else 0))}
    score = sum(item['points'] for item in breakdown.values())
    single_red = any(item['points'] == 3 for item in breakdown.values())
    if score >= 7:
        category, color, protocol = 'High', 'red', 'Emergency assessment by a team with critical-care competencies; continuous monitoring according to local policy.'
    elif score >= 5:
        category, color, protocol = 'Medium', 'orange', 'Urgent assessment by a clinician with acute-illness competencies; at least hourly observations pending a documented plan.'
    elif single_red:
        category, color, protocol = 'Single parameter score of 3', 'orange', 'Urgent clinician review; at least hourly observations pending a documented plan.'
    else:
        category, color, protocol = 'Low', 'green', ('Minimum 12-hourly observations for score 0.' if score == 0 else 'Minimum 4-6-hourly observations; assess whether escalation is required.')
    return {'score': score, 'category': category, 'color': color, 'protocol': protocol,
            'breakdown': breakdown, 'singleParameterTrigger': single_red, 'spo2Scale': v['spo2Scale'],
            'missingInputs': [], 'reference': NEWS_REFERENCE, 'specificationVersion': 'RCP-NEWS2-2017',
            'applicability': 'Adults >=16, excluding pregnancy; assess clinical eligibility before use.'}

def calculate_qsofa_score(vitals, mental_status=None):
    try:
        rr = measured(first(vitals or {}, 'rr', 'respiration_rate'), ('bpm', '/min', 'breaths/min'), 1, 100)
        bp = systolic(vitals or {})
        if type(mental_status) is bool:
            altered = mental_status
        elif str(mental_status).lower() in ('alert', 'normal', 'a'):
            altered = False
        elif str(mental_status).lower() in ('altered', 'new confusion', 'confused', 'drowsy', 'unresponsive', 'c', 'v', 'p', 'u'):
            altered = True
        else:
            raise ValueError('Unknown mental status')
    except (ValueError, TypeError):
        return {**incomplete(['respiration, systolic BP and explicit mental status']), 'maxScore': 3, 'isSepsisRisk': None, 'criteriaMet': []}
    criteria = [label for label, present in (('Respiration >=22/min', rr >= 22), ('Systolic BP <=100 mmHg', bp <= 100), ('Altered mental status', altered)) if present]
    return {'score': len(criteria), 'maxScore': 3, 'criteriaMet': criteria, 'isSepsisRisk': len(criteria) >= 2,
            'category': 'Assessment prompt' if len(criteria) >= 2 else 'Below qSOFA threshold; sepsis is not excluded',
            'protocol': 'Evaluate suspected infection and organ dysfunction using clinical judgment. qSOFA alone does not diagnose or exclude sepsis.'}

def calculate_ascvd_risk(age, gender, systolic, total_chol, hdl_chol, is_smoker=None, has_diabetes=None, on_bp_meds=None,
                         population=None, has_ascvd=None, cholesterol_unit='mg/dL', **kwargs):
    if any(v is None for v in (age, gender, systolic, total_chol, hdl_chol, population, has_ascvd)) or any(type(v) is not bool for v in (is_smoker, has_diabetes, on_bp_meds, has_ascvd)):
        return None, 'Incomplete: measured values, recorded sex, PCE cohort, primary-prevention history and risk factors required'
    if population not in ('white', 'black') or has_ascvd:
        return None, 'Ineligible: no supported PCE cohort or established ASCVD'
    sex = str(gender).lower()
    if sex not in ('male', 'female'):
        return None, 'Ineligible: recorded sex is outside supported PCE coefficients'
    try:
        if cholesterol_unit == 'mmol/L':
            total_chol, hdl_chol = total_chol * 38.67, hdl_chol * 38.67
        elif cholesterol_unit != 'mg/dL':
            raise ValueError('Unknown cholesterol unit')
        age = measured(age, (), 40, 79)
        sbp = measured(systolic, ('mmHg',), 90, 200)
        tc = measured(total_chol, ('mg/dL',), 130, 320)
        hdl = measured(hdl_chol, ('mg/dL',), 20, 100)
    except (ValueError, TypeError):
        return None, 'Ineligible or invalid PCE inputs (age 40-79); no clamping applied'
    a, t, h, b = map(math.log, (age, tc, hdl, sbp))
    if population == 'white' and sex == 'female':
        terms = -29.799*a + 4.884*a*a + 13.540*t - 3.114*a*t - 13.578*h + 3.149*a*h + (2.019 if on_bp_meds else 1.957)*b + (7.574-1.665*a)*is_smoker + .661*has_diabetes
        baseline, mean = .9665, -29.18
    elif population == 'white':
        terms = 12.344*a + 11.853*t - 2.664*a*t - 7.990*h + 1.769*a*h + (1.797 if on_bp_meds else 1.764)*b + (7.837-1.795*a)*is_smoker + .658*has_diabetes
        baseline, mean = .9144, 61.18
    elif sex == 'female':
        terms = 17.114*a + .940*t - 18.920*h + 4.475*a*h + (29.291-6.432*a if on_bp_meds else 27.820-6.087*a)*b + .691*is_smoker + .874*has_diabetes
        baseline, mean = .9533, 86.61
    else:
        terms = 2.469*a + .302*t - .307*h + (1.916 if on_bp_meds else 1.809)*b + .549*is_smoker + .645*has_diabetes
        baseline, mean = .8954, 19.54
    risk = round(100 * (1 - baseline ** math.exp(terms - mean)), 2)
    return risk, 'Historical 2013 PCE reference; current 2026 ACC/AHA lipid guidance uses PREVENT-ASCVD. Not locally validated or a treatment recommendation'
