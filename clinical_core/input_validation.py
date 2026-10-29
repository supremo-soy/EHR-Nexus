"""Input acceptance limits, not diagnostic thresholds. Missing fields stay missing."""
from .risk_scores import measured, first, systolic


class ClinicalInputError(ValueError):
    """Only sanitized, actionable input errors may cross the service boundary."""


def vital_issues(vitals):
    if not isinstance(vitals, dict):
        return [{'field': 'vitals', 'message': 'Vitals must be an object.'}]
    issues = []

    def check(field, label, hint, operation):
        try:
            operation()
        except (ValueError, TypeError):
            issues.append({'field': field, 'message': f'{label}: {hint}'})

    for keys, units, low, high, label in (
        (('hr', 'heart_rate'), ('bpm', '/min', 'beats/min'), 1, 300, 'Heart rate'),
        (('rr', 'respiration_rate', 'respiration'), ('bpm', '/min', 'breaths/min'), 1, 100, 'Respiratory rate'),
        (('spo2', 'oxygen_saturation'), ('%',), 1, 100, 'Oxygen saturation'),
        (('weight',), ('kg',), .1, 500, 'Weight'),
        (('height',), ('cm',), 20, 250, 'Height'),
    ):
        value = first(vitals, *keys)
        if value is not None:
            check(keys[0], label, f'Enter a number from {low} to {high} {units[-1]}; leave blank if not measured.',
                  lambda: measured(value, units, low, high))
    if first(vitals, 'bp', 'systolic', 'blood_pressure') is not None:
        check('bp', 'Blood pressure', 'Use systolic/diastolic in mmHg (for example 120/80); systolic 1–350 and diastolic 1–250.', lambda: systolic(vitals))
    temperature = first(vitals, 'temp', 'temperature')
    if temperature is not None:
        def temperature_check():
            unit = vitals.get('temperatureUnit') or 'C'
            if isinstance(temperature, dict):
                unit = temperature.get('unit')
            elif isinstance(temperature, str) and temperature.strip()[-1:].upper() in ('C', 'F'):
                unit = temperature.strip()[-1].upper()
            value = measured(temperature, ('C', 'F', 'c', 'f', '°C', '°F'), 1, 150)
            if str(unit).upper() in ('F', '°F'):
                value = (value - 32) * 5 / 9
            elif str(unit).upper() not in ('C', '°C'):
                raise ValueError('unit')
            measured(value, (), 25, 45)
        check('temp', 'Temperature', 'Enter 25–45 °C or 77–113 °F and select the matching unit; leave blank if not measured.', temperature_check)
    sugar = first(vitals, 'blood_sugar', 'sugar')
    if sugar is not None:
        def sugar_check():
            unit = sugar.get('unit', 'mg/dL') if isinstance(sugar, dict) else 'mmol/L' if 'mmol/l' in str(sugar).lower() else 'mg/dL'
            value = measured(sugar, ('mg/dL', 'mmol/L', 'mg/dl', 'mmol/l'), .1, 800)
            measured(value * 18.018 if str(unit).lower() == 'mmol/l' else value, (), .1, 800)
        check('blood_sugar', 'Blood glucose', 'Use mg/dL or mmol/L; accepted range is 0.1–800 mg/dL after conversion.', sugar_check)
    for key in ('supplementalOxygen', 'scale2Authorized', 'hypercapnicRespiratoryFailure', 'isPregnant'):
        if vitals.get(key) is not None and type(vitals[key]) is not bool:
            issues.append({'field': key, 'message': f'{key}: choose Yes, No, or Not recorded.'})
    if vitals.get('spo2Scale') is not None and (type(vitals['spo2Scale']) is not int or vitals['spo2Scale'] not in (1, 2)):
        issues.append({'field': 'spo2Scale', 'message': 'SpO2 scale: choose 1, 2, or Not recorded.'})
    if vitals.get('consciousness') not in (None, '', 'A', 'C', 'V', 'P', 'U', 'alert', 'new confusion', 'voice', 'pain', 'unresponsive'):
        issues.append({'field': 'consciousness', 'message': 'Consciousness: choose an ACVPU value or Not recorded.'})
    return issues
