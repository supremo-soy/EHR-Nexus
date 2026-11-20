"""Prescribing safety screening. Absence of a listed conflict is not safety.

Layers (clinical_core/knowledge/drug_knowledge.json):
  1. Allergy and penicillin/cephalosporin cross-reactivity review.
  2. Drug-drug interactions: ONC high-priority pairs and curated rules from FDA
     labels, plus DDInter 2.0 Major/Moderate pairs (CC BY-NC-SA 4.0).
  3. Patient situations: pregnancy, kidney function (latest verified eGFR, or
     CKD-EPI 2021 from creatinine), high potassium and age.
  4. Total daily dose above the adult maximum, and daily methotrexate.

Conflicts (CRITICAL, MAJOR, allergy and duplicate-ingredient findings) each need
an explicit clinician override. MODERATE findings are returned as cautions.
"""
import difflib
import hashlib
import json
import math
import re
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from .constants import DRUG_CLASSES

RULE_VERSION = 'drug-safety-1.0.0'
KNOWLEDGE = Path(__file__).with_name('knowledge') / 'drug_knowledge.json'
BRANDS = Path(__file__).with_name('knowledge') / 'ph_brands.json'
# Spelling correction is only tried for names the screener does not recognise, and only
# when one candidate is clearly closest. Every interpretation is reported to the prescriber.
SPELLING_CUTOFF = 0.86
SPELLING_MARGIN = 0.04
BLOCKING = ('CRITICAL', 'MAJOR')
ALLERGY_CLASS_WORDS = {'penicillins': 'penicillin', 'sulfa drugs': 'sulfa', 'sulfonamides': 'sulfa', 'sulpha': 'sulfa', 'nsaid': 'nsaids',
                       'cephalosporin': 'cephalosporins', 'statin': 'statins', 'ace inhibitor': 'ace_inhibitors', 'ace inhibitors': 'ace_inhibitors',
                       'quinolones': 'fluoroquinolones', 'fluoroquinolone': 'fluoroquinolones'}
FORMS = re.compile(r'\b(tablets?|tabs?|capsules?|caps?|syrup|suspension|susp|injection|inj|vial|ampoules?|ampules?|drops|cream|ointment|gel|'
                   r'inhaler|nebules?|sachets?|film[- ]coated|extended[- ]release|modified[- ]release|er|sr|xr|mr|od|oral|solution|soln|'
                   r'powder|granules|chewable|dispersible|forte|plus)\b')
STRENGTH = re.compile(r'\b\d+(?:\.\d+)?\s*(?:mg|g|mcg|µg|ug|ml|%|iu|units?)\b(?:\s*/\s*\d+(?:\.\d+)?\s*(?:mg|g|mcg|ml|%)?)?', re.I)


@lru_cache(maxsize=1)
def knowledge():
    data = json.loads(KNOWLEDGE.read_bytes())
    names = data['drugs']
    data['known'] = set(names)
    data['pairs'] = {}
    for level in ('MODERATE', 'MAJOR'):
        for a, b in data['ddinter'][level]:
            data['pairs'][(names[a], names[b])] = level
    data['saltPattern'] = re.compile(data['salts'])
    data['brands'] = {key.lower(): value for key, value in json.loads(BRANDS.read_bytes())['brands'].items()}
    data['hash'] = hashlib.sha256(KNOWLEDGE.read_bytes() + BRANDS.read_bytes()).hexdigest()
    data['spellingNames'] = sorted(set(data['known']) | set(data['aliases']) | set(data['brands']))
    return data


def __getattr__(name):
    # Compatibility for the governance inventory, which reads these names.
    if name == 'KNOWN':
        return knowledge()['known']
    if name == 'ALIASES':
        return knowledge()['aliases']
    raise AttributeError(name)


def _members(side):
    classes = knowledge()['classes']
    out = set()
    for name in side if isinstance(side, list) else [side]:
        out |= set(classes[name]) if name in classes else {name}
    return out


def _lookup(phrase, notes, entered):
    """Exact alias, known ingredient or brand name -> list of ingredient names, else None."""
    data = knowledge()
    alias = data['aliases'].get(phrase)
    if alias:
        return alias if isinstance(alias, list) else [alias]
    if phrase in data['known']:
        return [phrase]
    brand = data['brands'].get(phrase)
    if brand:
        names = sorted({name for value in brand for name in _resolve_piece(value)})
        if notes is not None:
            notes.append({'entered': entered, 'readAs': names, 'kind': 'brand'})
        return names
    return None


@lru_cache(maxsize=2048)
def _closest_name(word):
    if len(word) < 5:
        return None
    names = knowledge()['spellingNames']
    scored = sorted(((difflib.SequenceMatcher(None, word, name).ratio(), name) for name in names
                     if abs(len(name) - len(word)) <= 3), reverse=True)
    if not scored or scored[0][0] < SPELLING_CUTOFF:
        return None
    if len(scored) > 1 and scored[0][0] - scored[1][0] < SPELLING_MARGIN and _target(scored[0][1]) != _target(scored[1][1]):
        return None
    return scored[0][1]


def _target(name):
    data = knowledge()
    value = data['aliases'].get(name) or data['brands'].get(name) or name
    return tuple(value) if isinstance(value, list) else (value,)


def _spelling(piece, notes, entered):
    """Unrecognised phrase: drop stray trailing digits, then try one clearly closest name."""
    stripped = re.sub(r'(?<=[a-z]{4})\d+\b', '', piece).strip()
    candidates = [stripped] if stripped != piece else []
    candidates += [_closest_name(stripped)] + [_closest_name(word) for word in stripped.split() if ' ' in stripped]
    for candidate in candidates:
        if not candidate:
            continue
        names = _lookup(candidate, None, entered)
        if names:
            if notes is not None:
                notes.append({'entered': entered, 'readAs': names, 'kind': 'spelling'})
            return names
    return None


def _resolve_piece(text, notes=None):
    """One ingredient phrase -> list of known ingredient names (or the cleaned phrase)."""
    data = knowledge()
    piece = STRENGTH.sub(' ', text.lower())
    piece = FORMS.sub(' ', piece)
    whole = ' '.join(re.sub(r'[^a-z0-9\- ]', ' ', re.sub(r'\([^)]*\)', ' ', piece)).split())
    # Salts can be the drug itself ("potassium chloride", "sodium bicarbonate"): match the full name first.
    if whole in data['known'] or whole in data['aliases'] or whole in data['brands']:
        return _lookup(whole, notes, text.strip())
    piece = data['saltPattern'].sub(' ', piece)
    piece = re.sub(r'\([^)]*\)', ' ', piece)
    piece = ' '.join(re.sub(r'[^a-z0-9\- ]', ' ', piece).split())
    if not piece:
        return []
    words = piece.split()
    for size in range(len(words), 0, -1):   # longest known name first ("mefenamic acid" before "mefenamic")
        for start in range(0, len(words) - size + 1):
            found = _lookup(' '.join(words[start:start + size]), notes, text.strip())
            if found:
                return found
    return _spelling(piece, notes, text.strip()) or [piece]


def normalize_medication_name(med):
    if isinstance(med, dict):
        med = med.get('genericName') or med.get('name') or med.get('substance') or ''
    resolved = _resolve_piece(str(med or ''))
    return resolved[0] if resolved else ''


def ingredients(med, notes=None):
    if isinstance(med, dict) and med.get('ingredients'):
        values = med['ingredients']
        if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
            return []
    else:
        name = (med.get('genericName') or med.get('name') or '') if isinstance(med, dict) else str(med or '')
        values = re.split(r'\s*(?:\+|\s/\s|\band\b)\s*', name)
    found = set()
    for value in values:
        found.update(_resolve_piece(value, notes))
    return sorted(found)


def interpreted_names(medications):
    """Brand names and corrected spellings the screen read as generic ingredients."""
    notes = []
    for med in medications:
        ingredients(med, notes)
    unique = {}
    for note in notes:
        unique.setdefault((note['entered'].lower(), tuple(note['readAs'])), note)
    return list(unique.values())


def rule_id(kind, values):
    return hashlib.sha256(json.dumps([RULE_VERSION, kind, sorted(values)]).encode()).hexdigest()[:24]


def _allergy_targets(substance):
    text = str(substance or '').lower().strip()
    key = ALLERGY_CLASS_WORDS.get(text, text)
    targets = set(ingredients(substance))
    for name in {key, *targets}:
        targets.update(DRUG_CLASSES.get(name, []))
        targets.update(knowledge()['classes'].get(name, []))
    return {normalize_medication_name(t) or t for t in targets}


# --- Patient context -----------------------------------------------------------

def _number(value):
    try:
        number = float(str(value).replace(',', ''))
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def ckd_epi_2021(creatinine_mg_dl, age, female):
    kappa, alpha = (0.7, -0.241) if female else (0.9, -0.302)
    ratio = creatinine_mg_dl / kappa
    value = 142 * min(ratio, 1) ** alpha * max(ratio, 1) ** -1.200 * 0.9938 ** age
    return value * 1.012 if female else value


def patient_context(patient=None, labs=None):
    """Age, pregnancy, latest verified eGFR (reported or calculated) and potassium."""
    from .measured_findings import _lab_name
    patient = patient or {}
    age = patient.get('age') if isinstance(patient.get('age'), (int, float)) and not isinstance(patient.get('age'), bool) else None
    sex = str(patient.get('sexAtBirth') or '').lower()
    latest = {}
    ordered = sorted(labs or [], key=lambda lab: str(lab.get('collectedAt') or lab.get('reportedAt') or lab.get('date') or ''))
    for lab in ordered:
        if lab.get('state') not in (None, 'verified'):
            continue
        for marker in lab.get('biomarkers') or []:
            if not isinstance(marker, dict):
                continue
            name, value = _lab_name(marker.get('name')), _number(marker.get('value'))
            if name and value is not None:
                latest[name] = (value, str(marker.get('unit') or '').lower().replace(' ', ''), lab.get('id'))
    egfr, egfr_source = None, None
    if 'Estimated GFR (eGFR)' in latest:
        egfr, _, report = latest['Estimated GFR (eGFR)']
        egfr_source = f'reported eGFR [report {report}]'
    elif 'Serum Creatinine' in latest and age is not None and sex in ('male', 'female'):
        value, unit, report = latest['Serum Creatinine']
        mg = value / 88.4 if unit in ('umol/l', 'µmol/l') else value if unit == 'mg/dl' else None
        if mg and mg > 0:
            egfr = round(ckd_epi_2021(mg, age, sex == 'female'), 1)
            egfr_source = f'calculated with CKD-EPI 2021 from creatinine [report {report}]'
    potassium = latest.get('Potassium (K+)', (None,))[0]
    return {'age': age, 'pregnant': patient.get('isPregnant') is True, 'sex': sex or None,
            'egfr': egfr, 'egfrSource': egfr_source, 'potassium': potassium}


# --- Dose parsing -------------------------------------------------------------

FREQUENCY = [(r'\b(q4h|every 4 hours)\b', 6), (r'\b(q6h|every 6 hours|qid|q\.i\.d|four times)\b', 4),
             (r'\b(q8h|every 8 hours|tid|t\.i\.d|thrice|three times)\b', 3), (r'\b(q12h|every 12 hours|bid|b\.i\.d|twice)\b', 2),
             (r'\b(od|qd|once daily|once a day|daily|hs|at bedtime|qam|qpm|every 24 hours|q24h)\b', 1)]


def doses_per_day(frequency):
    text = str(frequency or '').lower()
    if 'week' in text:
        return 'weekly'
    match = re.search(r'every\s+(\d+)\s*(?:hours|hrs|h)\b', text) or re.search(r'\bq(\d+)h\b', text)
    if match and 0 < int(match[1]) <= 24:
        return 24 / int(match[1])
    for pattern, count in FREQUENCY:
        if re.search(pattern, text):
            return count
    return None


def dose_mg(med):
    """Single-dose amount in mg when the record states it unambiguously."""
    dosage = str(med.get('dosage') or '') if isinstance(med, dict) else ''
    match = re.search(r'(\d+(?:\.\d+)?)\s*(mg|g|mcg)\b', dosage.lower())
    if match:
        value = float(match[1])
        return value * 1000 if match[2] == 'g' else value / 1000 if match[2] == 'mcg' else value
    count = re.match(r'\s*(\d+(?:\.\d+)?)\s*(?:tabs?|tablets?|caps?|capsules?)\b', dosage.lower())
    strength = re.search(r'(\d+(?:\.\d+)?)\s*(mg|g)\b', str(med.get('name') or med.get('genericName') or '').lower()) if isinstance(med, dict) else None
    if count and strength and '/' not in str(med.get('name')):
        value = float(strength[1]) * (1000 if strength[2] == 'g' else 1)
        return value * float(count[1])
    return None


# --- Review --------------------------------------------------------------------

def medication_review(new_medications, current_medications, allergies, patient=None, labs=None):
    data = knowledge()
    findings = []
    new_medications = new_medications or []
    current_medications = current_medications or []
    context = patient_context(patient, labs)

    def add(kind, title, severity, values, description, source=None):
        findings.append({'id': rule_id(kind, values), 'ruleId': kind, 'ruleVersion': RULE_VERSION, 'title': title, 'severity': severity,
                         'ingredients': sorted(values), 'description': description, 'source': source,
                         'recommendation': 'Review the original records, regimen and a current drug reference before prescribing.'})

    # 1. Allergies.
    for med in new_medications:
        ing = set(ingredients(med))
        for allergy in allergies or []:
            substance = allergy.get('substance') if isinstance(allergy, dict) else allergy
            targets = _allergy_targets(substance)
            if ing & targets:
                details = allergy if isinstance(allergy, dict) else {}
                add('allergy', 'Direct Allergy Conflict', 'CRITICAL', ing & targets,
                    f"Recorded allergy to {substance}; reaction: {details.get('reaction') or 'unrecorded'}, severity: {details.get('severity') or 'unrecorded'}. No reaction severity is inferred.")
            elif ('penicillin' in targets or targets & set(DRUG_CLASSES.get('penicillin', []))) and ing & set(DRUG_CLASSES.get('cephalosporins', [])):
                add('beta-lactam-review', 'Cross-Reactivity Review', 'MODERATE', ing,
                    'Recorded penicillin allergy requires reaction and ingredient-specific review. A universal cross-reactivity percentage is not assumed.')

    # 2. Interactions: every pair with at least one newly proposed ingredient.
    tagged = [(set(ingredients(med)), True) for med in new_medications] + [(set(ingredients(med)), False) for med in current_medications]
    pairs = list(combinations(tagged, 2))
    pairs.extend(((set([a]), True), (set([b]), True)) for med in new_medications for a, b in combinations(ingredients(med), 2))
    curated = [(rule, _members(rule['a']), _members(rule['b'])) for rule in data['curatedPairs']]
    for (left, left_new), (right, right_new) in pairs:
        if not (left_new or right_new):
            continue
        if left & right:
            add('duplicate', 'Duplicate Active Therapy', 'MODERATE', left & right, 'The same ingredient occurs in more than one current/proposed regimen.')
        covered = set()
        for rule, side_a, side_b in curated:
            for a in left:
                for b in right:
                    if a != b and frozenset((a, b)) not in covered and ((a in side_a and b in side_b) or (a in side_b and b in side_a)):
                        add(rule['id'], rule['title'], rule['severity'], {a, b}, rule['description'], rule['source'])
                        covered.add(frozenset((a, b)))
        for a in left:
            for b in right:
                if a == b or frozenset((a, b)) in covered:
                    continue
                level = data['pairs'].get(tuple(sorted((a, b))))
                if level:
                    add('ddinter', f"{level.title()} interaction: {a} + {b}", level, {a, b},
                        f'DDInter 2.0 lists this as a {level.lower()} interaction. Check a current drug reference for the mechanism and management.',
                        'DDInter 2.0 (CC BY-NC-SA 4.0)')
    every = set().union(*(s for s, _ in tagged)) if tagged else set()
    newly = set().union(*(s for s, is_new in tagged if is_new)) if tagged else set()
    triple = data['tripleWhammy']
    groups = (_members('nsaids'), _members(['ace_inhibitors', 'arbs']), _members('diuretics'))
    if all(every & group for group in groups) and any(newly & group for group in groups):
        add(triple['id'], triple['title'], triple['severity'], set().union(*(every & group for group in groups)), triple['description'], triple['source'])

    # 3. Patient situations (newly proposed medicines).
    for rule in data['patientRules']:
        drugs = _members(rule['drugs']) & newly
        if not drugs:
            continue
        kind, threshold = rule['kind'], rule['threshold']
        if kind == 'pregnancy' and context['pregnant']:
            add(f"pregnancy-{rule['severity'].lower()}", rule['title'], rule['severity'], drugs, rule['description'], rule['source'])
        elif kind == 'egfr_below' and context['egfr'] is not None and context['egfr'] < threshold:
            stronger = [r for r in data['patientRules'] if r['kind'] == 'egfr_below' and drugs & _members(r['drugs'])
                        and context['egfr'] < r['threshold'] < threshold]
            if not stronger:   # report only the most specific kidney threshold
                add(f'egfr-{threshold}', rule['title'], rule['severity'], drugs,
                    f"{rule['description']} eGFR {context['egfr']:g} ({context['egfrSource']}).", rule['source'])
        elif kind == 'potassium_above' and context['potassium'] is not None and context['potassium'] > threshold:
            add('potassium-high', rule['title'], rule['severity'], drugs, f"{rule['description']} Latest potassium {context['potassium']:g}.", rule['source'])
        elif kind == 'age_below' and context['age'] is not None and context['age'] < threshold:
            add(f'age-{threshold}', rule['title'], rule['severity'], drugs, f"{rule['description']} Age {context['age']:g}.", rule['source'])

    # 4. Dose checks for newly proposed single-ingredient medicines.
    for med in new_medications:
        names = ingredients(med)
        if len(names) != 1 or not isinstance(med, dict):
            continue
        name, frequency = names[0], doses_per_day(med.get('frequency') or med.get('sig'))
        if name in data['weeklyOnly'] and frequency not in (None, 'weekly'):
            rule = data['weeklyOnly'][name]
            add('weekly-only', f'{name.title()} prescribed daily', rule['severity'], {name},
                f'{name.title()} for non-cancer use is dosed once weekly; daily dosing is a known fatal error.', rule['source'])
        limit, single = data['doseLimits'].get(name), dose_mg(med)
        if limit and single and isinstance(frequency, (int, float)):
            total = single * frequency
            if total > limit['maxDailyMg'] + 1e-9:
                add('max-dose', f'{name.title()} above the maximum daily dose', limit['severity'], {name},
                    f"{single:g} mg x {frequency:g}/day = {total:g} mg/day; adult maximum {limit['maxDailyMg']:g} mg/day.", limit['source'])

    unique = {f['id']: f for f in findings}
    blocking = [f for f in unique.values() if f['severity'] in BLOCKING or f['ruleId'] in ('allergy', 'beta-lactam-review', 'duplicate')]
    cautions = [f for f in unique.values() if f not in blocking]
    known = data['known']
    unsupported = sorted({name for med in new_medications + current_medications for name in ingredients(med) if name not in known})
    unsupported.extend('unresolved ingredient: ' + str(med.get('name') or 'unnamed medication' if isinstance(med, dict) else med)
                       for med in new_medications + current_medications if not ingredients(med))
    unsupported_allergies = [index + 1 for index, allergy in enumerate(allergies or [])
                             if not _allergy_targets(allergy.get('substance') if isinstance(allergy, dict) else allergy) & known]
    return {'conflicts': sorted(blocking, key=lambda f: (BLOCKING.index(f['severity']) if f['severity'] in BLOCKING else 2, f['title'])),
            'cautions': sorted(cautions, key=lambda f: f['title']),
            'ruleVersion': RULE_VERSION, 'knowledgeHash': data['hash'], 'patientContext': context,
            'unsupportedIngredients': unsupported, 'interpretedNames': interpreted_names(new_medications + current_medications),
            'unsupportedAllergyEntries': unsupported_allergies, 'allergyHistoryProvided': bool(allergies),
            'coverage': ('Screening covers allergies, ONC high-priority and curated interactions, DDInter 2.0 major/moderate interactions '
                         f"({len(data['pairs'])} pairs; groups A, B, D, H, L, P, R, V), pregnancy, kidney function, potassium, age and "
                         'maximum daily doses for common drugs. It is not a complete drug reference: absence of an alert is not proof of safety. '
                         'DDInter data: CC BY-NC-SA 4.0, non-commercial use.'),
            'is_safe': None, 'status': 'conflicts-detected' if blocking else 'cautions-only' if cautions else 'no-listed-conflicts',
            'requiresClinicalReview': True}


def monitor_medications(new_medications, current_medications, allergies):
    return medication_review(new_medications, current_medications, allergies)['conflicts']


def generate_clinical_alerts(patient_data):
    from .risk_scores import calculate_news2_score
    data = patient_data or {}
    result = calculate_news2_score(data.get('vitals') or data)
    if result['score'] is None or result['score'] < 5 and not result.get('singleParameterTrigger'):
        return []
    return [{'severity': 'high', 'message': f"NEWS2 assessment trigger: {result['score']}. {result['protocol']}", 'source': result['reference']}]
