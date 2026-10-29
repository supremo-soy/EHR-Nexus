"""Limited ingredient-based screening. Absence of a listed conflict is not safety."""
import hashlib
import json
import re
from itertools import combinations
from .constants import DRUG_CLASSES

RULE_VERSION = 'limited-screen-3.0.0'
ALIASES = {'paracetamol': 'acetaminophen', 'salbutamol': 'albuterol'}
KNOWN = {name.lower() for values in DRUG_CLASSES.values() for name in values} | {'acetaminophen', 'metformin', 'albuterol', 'clavulanate'}

def normalize_medication_name(med):
    if isinstance(med, dict):
        med = med.get('genericName') or med.get('name') or med.get('substance') or ''
    value = str(med or '').lower().strip()
    # Compatibility for legacy strings. Never guess a brand's ingredients.
    match = re.match(r'([a-z][a-z-]*)', value)
    name = match[1] if match else ''
    return ALIASES.get(name, name)

def ingredients(med):
    if isinstance(med, dict) and med.get('ingredients'):
        values = med['ingredients']
        if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
            return []
    else:
        name = (med.get('genericName') or med.get('name') or '') if isinstance(med, dict) else str(med or '')
        values = re.split(r'\s*(?:\+|/)\s*', name)
    return sorted({normalize_medication_name(value) for value in values if normalize_medication_name(value)})

def _matches_drug_or_class(drug, target):
    targets = target if isinstance(target, (list, set, tuple)) else [target]
    return bool(set(ingredients(drug)) & {normalize_medication_name(value) for value in targets})

def rule_id(kind, values):
    return hashlib.sha256(json.dumps([RULE_VERSION, kind, sorted(values)]).encode()).hexdigest()[:24]

def medication_review(new_medications, current_medications, allergies):
    conflicts = []
    new_medications = new_medications or []
    current_medications = current_medications or []
    def add(kind, title, severity, values, description):
        conflicts.append({'id': rule_id(kind, values), 'ruleId': kind, 'ruleVersion': RULE_VERSION,
                          'title': title, 'severity': severity, 'ingredients': sorted(values), 'description': description,
                          'recommendation': 'Review the original records, regimen and a current drug reference before prescribing.'})
    for med in new_medications:
        ing = set(ingredients(med))
        for allergy in allergies or []:
            substance = allergy.get('substance') if isinstance(allergy, dict) else allergy
            targets = set(ingredients(substance))
            for target in list(targets):
                targets.update(DRUG_CLASSES.get(target, []))
            if ing & targets:
                details = allergy if isinstance(allergy, dict) else {}
                add('allergy', 'Direct Allergy Conflict', 'CRITICAL', ing & targets,
                    f"Recorded allergy to {substance}; reaction: {details.get('reaction') or 'unrecorded'}, severity: {details.get('severity') or 'unrecorded'}. No reaction severity is inferred.")
            elif ('penicillin' in targets or targets & set(DRUG_CLASSES.get('penicillin', []))) and ing & set(DRUG_CLASSES.get('cephalosporins', [])):
                add('beta-lactam-review', 'Cross-Reactivity Review', 'MODERATE', ing,
                    'Recorded penicillin allergy requires reaction and ingredient-specific review. A universal cross-reactivity percentage is not assumed.')
    # Check every pair containing at least one newly proposed ingredient, including new/new.
    tagged = [(set(ingredients(med)), True) for med in new_medications] + [(set(ingredients(med)), False) for med in current_medications]
    classes = {key: set(values) for key, values in DRUG_CLASSES.items()}
    patterns = (
        ('bleeding', 'Severe Bleeding Risk', 'CRITICAL', classes.get('anticoagulants', set()), classes.get('nsaids', set()) | classes.get('antiplatelets', set())),
        ('serotonin', 'Serotonin Syndrome Risk', 'CRITICAL', classes.get('ssris', set()), {'tramadol'}),
        ('potassium', 'Hyperkalemia Review', 'MODERATE', classes.get('ace_inhibitors', set()) | classes.get('arbs', set()), classes.get('potassium_sparing', set())),
        ('dual-ras', 'Duplicate Renin-Angiotensin Therapy', 'MODERATE', classes.get('ace_inhibitors', set()), classes.get('arbs', set())),
        ('myopathy', 'Myopathy Interaction Review', 'MODERATE', classes.get('statins', set()), {'gemfibrozil', 'clarithromycin', 'erythromycin'}))
    pairs = list(combinations(tagged, 2))
    # Fixed combinations need screening between their own active ingredients too.
    pairs.extend(((set([a]), True), (set([b]), True))
                 for med in new_medications for a, b in combinations(ingredients(med), 2))
    for (left, left_new), (right, right_new) in pairs:
        if not (left_new or right_new):
            continue
        if left & right:
            add('duplicate', 'Duplicate Active Therapy', 'MODERATE', left & right, 'The same ingredient occurs in more than one current/proposed regimen.')
        for kind, title, severity, group_a, group_b in patterns:
            if (left & group_a and right & group_b) or (right & group_a and left & group_b):
                add(kind, title, severity, left | right, 'A supported ingredient-pair screening rule matched. Dose, route, timing and patient-specific risk require clinician review.')
    unique = {c['id']: c for c in conflicts}
    unsupported = sorted({name for med in new_medications + current_medications for name in ingredients(med) if name not in KNOWN})
    unsupported.extend('unresolved ingredient: ' + str(med.get('name') or 'unnamed medication' if isinstance(med, dict) else med)
                       for med in new_medications + current_medications if not ingredients(med))
    unsupported_allergies=[index+1 for index,allergy in enumerate(allergies or [])
        if not ingredients(allergy.get('substance') if isinstance(allergy,dict) else allergy) or
        any(name not in KNOWN and name not in DRUG_CLASSES for name in ingredients(allergy.get('substance') if isinstance(allergy,dict) else allergy))]
    return {'conflicts': list(unique.values()), 'ruleVersion': RULE_VERSION, 'unsupportedIngredients': unsupported,
            'unsupportedAllergyEntries':unsupported_allergies,'allergyHistoryProvided':bool(allergies),
            'coverage': 'Limited ingredient-pair and allergy screening; dosing, pregnancy, renal/hepatic adjustment and the full interaction formulary are not validated.',
            'is_safe': None, 'status': 'conflicts-detected' if unique else 'no-listed-conflicts', 'requiresClinicalReview': True}

def monitor_medications(new_medications, current_medications, allergies):
    return medication_review(new_medications, current_medications, allergies)['conflicts']

def generate_clinical_alerts(patient_data):
    from .risk_scores import calculate_news2_score
    data = patient_data or {}
    result = calculate_news2_score(data.get('vitals') or data)
    if result['score'] is None or result['score'] < 5 and not result.get('singleParameterTrigger'):
        return []
    return [{'severity': 'high', 'message': f"NEWS2 assessment trigger: {result['score']}. {result['protocol']}", 'source': result['reference']}]

