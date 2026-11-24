"""Evidence engine v5: ranks conditions from note findings, vital signs, verified
laboratory results and the patient's recorded history, using the versioned
knowledge base.

How a condition is scored
-------------------------
score = how common it is + age and sex fit
      + for each present finding: its weight for that condition, or the small
        "unexplained" weight when the condition does not account for it
      + for each finding documented absent: its absent weight (if any)

Weights are natural-log likelihood ratios from clinical_core/knowledge/
knowledge_base.json. Findings that describe the same fact count once; findings
that usually come together count less after the first, so a long list of similar
complaints cannot outweigh a decisive one. Findings not mentioned are unknown and
never count against a condition.

What is shown: the three best-supported conditions, dangerous conditions that also
fit, and any condition a verified result already establishes (for example an HbA1c
in the diabetes range), which is never hidden by the three.

Safety rules: suggestions are ordered for review only, never probabilities; the
engine abstains when evidence is insufficient; the clinician decides.
"""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

from .nlp import extract_findings, eligible_finding, mark_conflicts, compile_vocabulary, illness_course
from .measured_findings import vital_findings, vital_absences, lab_findings, lab_absences, current_results

ENGINE_V5_VERSION = '5.0.0'
KNOWLEDGE = Path(__file__).with_name('knowledge') / 'knowledge_base.json'

MINIMUM_EVIDENCE = 1.2          # log-likelihood above the prior (likelihood ratio about 3.3)
MINIMUM_SUPPORTING_GROUPS = 2   # unless one finding is specific enough by itself
SPECIFIC_WEIGHT = 1.5           # a single finding this strong can support a suggestion alone,
COMMON_FINDING = .13            # unless it is this common across conditions (cough, shortness of breath)
SUPPORT_WEIGHT = .12            # weights below this are not listed as support
MAXIMUM_RESULTS = 3
MAXIMUM_CANT_MISS = 3
CANT_MISS_SEVERITY = 2
CANT_MISS_MARGIN = 3.0          # how far below the first suggestion a dangerous condition may score
CORRELATED_STEPS = (1.0, .7, .5, .4, .3)
UNEXPLAINED_FLOOR = -2.4        # total penalty for findings the condition does not account for
ABSENT_FLOOR = -3.0


@lru_cache(maxsize=1)
def load_knowledge():
    content = KNOWLEDGE.read_bytes().replace(b'\r\n', b'\n')
    knowledge = json.loads(content)
    if not isinstance(knowledge.get('conditions'), dict) or not isinstance(knowledge.get('findings'), dict):
        raise ValueError('Knowledge base is malformed')
    knowledge['hash'] = hashlib.sha256(content).hexdigest()
    return prepare(knowledge)


def prepare(knowledge):
    """Lookup tables derived from the knowledge file."""
    groups = {}
    for index, members in enumerate(knowledge['sameFact']):
        for member in members:
            groups[member] = f'fact-{index}'
    knowledge['groups'] = groups

    def variants(phrase):
        # Plural forms ("headaches", "joint pains") are recognized as the same finding.
        return [phrase, phrase + 's'] if phrase[-1:].isalpha() and phrase[-1] not in 'sy' and len(phrase) > 3 else [phrase]
    readable = {key: spec for key, spec in knowledge['findings'].items() if spec['kind'] != 'course' and (not spec['measured'] or spec.get('patterns'))}
    knowledge['mapping'] = {key: [v for phrase in [*spec['synonyms'], key] for v in variants(phrase)] for key, spec in readable.items()}
    knowledge['patterns'] = {key: spec['patterns'] for key, spec in readable.items() if spec.get('patterns')}
    knowledge['historyKinds'] = {key for key, spec in knowledge['findings'].items() if spec['kind'] == 'history'}
    cluster = {}
    for index, members in enumerate(knowledge['correlated']):
        for member in members:
            cluster.setdefault(member, index)
    knowledge['cluster'] = cluster
    children = {}
    for child, parents in knowledge['implies'].items():
        for parent in parents:
            children.setdefault(parent, set()).add(child)
    knowledge['children'] = children
    return knowledge


def counts_as_present(item, knowledge=None):
    """Affirmed, about the patient, not conflicting; current, or a history item
    (exposures and risk factors are in the past by nature)."""
    knowledge = knowledge or load_knowledge()
    return eligible_finding(item) or (item['concept'] in knowledge['historyKinds'] and eligible_finding(item, historical=True))


def _add_implied(findings, knowledge):
    """A specific finding also counts as its general finding, with the same wording and timing."""
    seen = {(f['concept'], f['assertion'], f['temporality'], f['experiencer']) for f in findings}
    extra = []
    for item in findings:
        if item['assertion'] == 'negated':
            continue  # "no right lower pain" does not mean no abdominal pain
        for parent in knowledge['implies'].get(item['concept'], ()):
            key = (parent, item['assertion'], item['temporality'], item['experiencer'])
            if key not in seen:
                seen.add(key)
                extra.append({**item, 'concept': parent, 'impliedBy': item['concept']})
    return findings + extra


def _course_finding(current):
    course = illness_course(current.get('subjective'))
    if not course:
        return []
    kind, sentence = course
    return [{'concept': f'{kind} course', 'mention': kind, 'assertion': 'affirmed', 'temporality': 'current', 'experiencer': 'patient',
             'source': 'subjective', 'sourceText': sentence, 'conflicting': False}]


def _long_cough(findings, course, knowledge):
    """A cough with a stated course of more than two weeks is a long-standing cough."""
    if not course or course[0]['concept'] == 'acute course' or any(f['concept'] == 'cough 2 weeks or more' for f in findings):
        return []
    sentence = course[0]['sourceText']
    cough = next((f for f in findings if f['concept'] == 'cough' and f['sourceText'] == sentence and counts_as_present(f, knowledge)), None)
    return [{**cough, 'concept': 'cough 2 weeks or more', 'impliedBy': course[0]['concept']}] if cough else []


PAIN_REGIONS = ('neck pain', 'back pain', 'shoulder pain', 'hip pain', 'knee pain', 'leg pain', 'elbow pain', 'small joint pain')


def _widespread(findings, course, knowledge):
    """Pain in four or more regions (three when long-standing) is widespread pain."""
    regions = {f['concept']: f for f in findings if f['concept'] in PAIN_REGIONS and counts_as_present(f, knowledge)}
    if len(regions) < (3 if course and course[0]['concept'] == 'chronic course' else 4) or any(f['concept'] == 'widespread pain' for f in findings):
        return []
    first = next(iter(regions.values()))
    return [{**first, 'concept': 'widespread pain', 'mention': ', '.join(regions), 'impliedBy': 'several regions'}]


def note_findings(current, mapping=None):
    """Findings read from the Subjective and Objective notes."""
    knowledge = load_knowledge()
    found = []
    for field in ('subjective', 'objective'):
        found.extend(extract_findings(current.get(field), knowledge['mapping'] if mapping is None else mapping, source=field,
                                      patterns=knowledge['patterns'], drop_contained=True))
    found = _add_implied(found, knowledge)
    course = _course_finding(current)
    return mark_conflicts(found + _long_cough(found, course, knowledge) + _widespread(mark_conflicts(found), course, knowledge) + course)


def record_findings(patient):
    """Long-term conditions and risk factors recorded on the patient's chart."""
    knowledge = load_knowledge()
    texts = []
    for field in ('chronicConditions', 'activeProblems', 'medicalHistory'):
        value = (patient or {}).get(field)
        values = value if isinstance(value, (list, tuple)) else value.values() if isinstance(value, dict) else [value]
        for item in values:
            if isinstance(item, dict):
                item = item.get('name') or item.get('condition') or item.get('description')
            if isinstance(item, (list, tuple)):
                texts.extend(str(x) for x in item if isinstance(x, str))
            elif isinstance(item, str) and item.strip():
                texts.append(item)
    mapping = {key: phrases for key, phrases in knowledge['mapping'].items() if key in knowledge['historyKinds']}
    patterns = {key: rules for key, rules in knowledge['patterns'].items() if key in knowledge['historyKinds']}
    found, seen = [], set()
    for text in texts[:60]:
        for item in extract_findings(text[:600], mapping, source='record', historical=True, patterns=patterns, drop_contained=True):
            if item['concept'] not in seen and item['assertion'] == 'affirmed' and item['experiencer'] == 'patient':
                seen.add(item['concept'])
                found.append(item)
    return found


def _vitals(current):
    return {**(current.get('vitals') or {}), **{k: v for k, v in current.items() if k != 'vitals' and not isinstance(v, (dict, list))}}


def measured_items(patient, current, labs, today=None):
    """Abnormal measurements and documented normal ones."""
    vitals, sex = _vitals(current), (patient or {}).get('sexAtBirth')
    return vital_findings(vitals) + lab_findings(labs, sex, today) + vital_absences(vitals) + lab_absences(labs, sex, today)


def gather_findings(patient, current, labs, today=None):
    return note_findings(current) + record_findings(patient) + measured_items(patient, current, labs, today)


def _demographics(condition, age, sex):
    """(adjustment, excluded). Outside the usual age range is less likely, not impossible."""
    adjustment = 0.0
    if condition.get('sex') in ('F', 'M') and sex in ('male', 'female') and (condition['sex'] == 'F') != (sex == 'female'):
        return 0.0, True
    if condition.get('sex') in ('f', 'm') and sex in ('male', 'female'):
        adjustment += .15 if (condition['sex'] == 'f') == (sex == 'female') else -.35
    if condition.get('age') and isinstance(age, (int, float)) and not isinstance(age, bool) and math.isfinite(age):
        low, high = condition['age']
        outside = max(low - age, age - high, 0)
        adjustment -= min(1.8, outside * .09)
    return adjustment, False


def _stepped(values, knowledge):
    """Sum of weights in which findings that come together count less and less."""
    clusters, total = {}, 0.0
    for finding, value in values:
        index = knowledge['cluster'].get(finding)
        if index is None:
            total += value
        else:
            clusters.setdefault(index, []).append(value)
    for members in clusters.values():
        members.sort(key=lambda v: -abs(v))
        total += sum(v * CORRELATED_STEPS[min(i, len(CORRELATED_STEPS) - 1)] for i, v in enumerate(members))
    return total


def score_conditions(findings, knowledge=None, age=None, sex=None):
    """Rank conditions from finding records (note, record, vital or lab findings)."""
    knowledge = knowledge or load_knowledge()
    groups, prior_log, specs = knowledge['groups'], knowledge['parameters']['priorLog'], knowledge['findings']
    implies, children, unexplained = knowledge['implies'], knowledge['children'], knowledge['unexplained']
    present = {f['concept'] for f in findings if counts_as_present(f, knowledge)}
    absent = {f['concept'] for f in findings if f['assertion'] == 'negated' and f['experiencer'] == 'patient'
              and f['temporality'] == 'current' and not f['conflicting']} - present
    present_facts = {groups[f] for f in present if f in groups}
    absent = {f for f in absent if groups.get(f) not in present_facts}
    results = []
    for name, condition in knowledge['conditions'].items():
        weights = condition['weights']
        if condition['requires_any'] and not present & set(condition['requires_any']):
            continue
        adjustment, excluded = _demographics(condition, age, sex)
        if excluded:
            continue
        explained, unexplained_here = {}, {}
        for finding in present:
            if finding in weights:
                value = weights[finding]['present']
                key = groups.get(finding, finding)
                if key not in explained or value > explained[key][1]:
                    explained[key] = (finding, value)
            elif finding in unexplained and unexplained[finding] < 0:
                # A general finding is accounted for when the condition lists one of its specific forms
                # that is present, and is not counted twice beside its own unexplained specific form.
                specific = children.get(finding, set()) & present
                if any(c in weights or c in unexplained for c in specific):
                    continue
                if groups.get(finding) in {groups.get(f) for f in present if f in weights and f in groups}:
                    continue
                unexplained_here[finding] = unexplained[finding]
        against = {}
        for finding in absent:
            if finding in weights and weights[finding].get('absent') is not None:
                key = groups.get(finding, finding)
                if key not in explained:
                    against[finding] = min(weights[finding]['absent'], against.get(finding, 0))
        support_total = _stepped(list(explained.values()), knowledge)
        loose_total = max(UNEXPLAINED_FLOOR, _stepped(list(unexplained_here.items()), knowledge))
        absent_total = max(ABSENT_FLOOR, _stepped(list(against.items()), knowledge))
        evidence = support_total + loose_total + absent_total
        # An unusual course lowers the rank but does not by itself take a condition off the list.
        unusual_course = min(0.0, sum(value for finding, value in explained.values() if specs[finding]['kind'] == 'course'))
        supporting = sorted((f for f, value in explained.values() if value > SUPPORT_WEIGHT and specs[f]['kind'] != 'course'), key=lambda f: -weights[f]['present'])
        defining = [f for f in supporting if weights[f].get('basis') == 'guideline:defining']
        independent = [f for f in supporting if not any(f in implies.get(other, ()) for other in supporting)]
        # A condition supported only by its own documented history is already known,
        # not a suggestion for this visit.
        known_only = bool(supporting) and all(specs[f]['kind'] == 'history' for f in supporting)
        strong = any(weights[f]['present'] >= SPECIFIC_WEIGHT and specs[f]['kind'] != 'history' and knowledge['background'][f] < COMMON_FINDING for f in supporting)
        results.append({
            'name': name, 'knownOnly': known_only, 'evidence': round(evidence, 4),
            'score': round(evidence + adjustment + prior_log[condition['prevalence']], 4), 'support': round(support_total, 4),
            'supporting': supporting, 'opposing': sorted(f for f, v in explained.values() if v < -SUPPORT_WEIGHT),
            'unexplained': sorted(unexplained_here, key=lambda f: unexplained_here[f]),
            'absentAgainst': sorted(against), 'defining': defining,
            'eligible': not known_only and bool(defining or (evidence - unusual_course >= MINIMUM_EVIDENCE and (len(independent) >= MINIMUM_SUPPORTING_GROUPS or strong))),
            'condition': condition,
        })
    results.sort(key=lambda row: (-row['score'], row['name']))
    return results


def choose(scored):
    """(top three, dangerous conditions that also fit, conditions established by a result)."""
    eligible = [row for row in scored if row['eligible']]
    top = eligible[:MAXIMUM_RESULTS]
    rest = eligible[MAXIMUM_RESULTS:]
    confirmed = [row for row in rest if row['defining']]
    best = top[0]['score'] if top else 0
    danger = [row for row in rest if row not in confirmed and row['condition']['severity'] <= CANT_MISS_SEVERITY and row['score'] >= best - CANT_MISS_MARGIN][:MAXIMUM_CANT_MISS]
    return top, danger, confirmed


def rank(patient, current, labs, findings=None, today=None):
    """Top suggestions plus can't-miss and result-established conditions, with source-linked evidence."""
    knowledge = load_knowledge()
    findings = gather_findings(patient, current, labs, today) if findings is None else findings
    scored = score_conditions(findings, knowledge, (patient or {}).get('age'), (patient or {}).get('sexAtBirth'))
    top, danger, confirmed = choose(scored)
    by_concept = {}
    for item in findings:
        if counts_as_present(item, knowledge):
            by_concept.setdefault(item['concept'], []).append(item)
    present = set(by_concept)

    def describe(row, flagged=False, established=False):
        condition, labels = row['condition'], knowledge['findings']
        warning = [f for f in condition.get('warning_signs', []) if f in present]
        return {
            'name': row['name'], 'icd10': condition['icd10'], 'severity': condition['severity'], 'cantMiss': flagged, 'resultEstablished': established or bool(row['defining']),
            'evidenceScore': row['evidence'],
            'supporting': [{'finding': f, 'label': labels[f]['label'], 'weight': condition['weights'][f]['present'],
                            'basis': condition['weights'][f]['basis'], 'sources': by_concept.get(f, [])} for f in row['supporting']],
            'opposing': [{'finding': f, 'label': labels[f]['label']} for f in row['opposing']],
            'unexplained': [{'finding': f, 'label': labels[f]['label']} for f in row['unexplained']],
            'documentedAbsent': [{'finding': f, 'label': labels[f]['label']} for f in row['absentAgainst']],
            'keyFindingsNotRecorded': missing_findings(condition, present, row['absentAgainst'], knowledge),
            'warningSigns': [labels[f]['label'] for f in warning],
            'warningNote': condition.get('warning_note') if warning else None,
            'note': condition.get('note'), 'sources': condition['sources'],
            'recommendedTests': recommended_tests(condition, labs, present, knowledge),
            'testsSource': condition.get('testsSource'), 'testsNote': condition.get('testsNote'),
        }
    used = {f for condition in knowledge['conditions'].values() for f in condition['weights']}
    return {
        'engineVersion': ENGINE_V5_VERSION, 'knowledgeVersion': knowledge['version'], 'knowledgeHash': knowledge['hash'],
        'knowledgeStatus': knowledge['status'],
        'suggestions': [describe(row) for row in top] + [describe(row, True) for row in danger] + [describe(row, True, True) for row in confirmed],
        'abstained': not top,
        'knownConditions': sorted(row['name'] for row in scored if row['knownOnly']),
        'findings': findings, 'unweightedFindings': sorted(present - used),
        'limitation': ('Ordering aid only, not a probability or diagnosis. Weights come from clinical descriptions, guidelines and DDXPlus cases '
                       'and are pending physician review. Findings that are not mentioned are unknown.'),
    }


def missing_findings(condition, present, absent, knowledge):
    """Up to six telling findings of the condition that the note does not mention."""
    labels = knowledge['findings']
    rows = [(f, w) for f, w in condition['weights'].items() if w['present'] >= 1.0 and w.get('rate', 0) >= .4 and labels[f]['kind'] not in ('course', 'history')
            and f not in present and f not in absent]
    rows.sort(key=lambda kv: -(kv[1]['present'] * kv[1].get('rate', .5)))
    return [labels[f]['label'] for f, _ in rows[:6]]


def measured_findings_for(patient, current, labs, today=None):
    """Record, vital-sign and lab findings with stable review identifiers."""
    items = record_findings(patient) + measured_items(patient, current, labs, today)
    digest = hashlib.sha256(json.dumps([current.get('subjective') or '', current.get('objective') or '']).encode()).hexdigest()
    for index, item in enumerate(items):
        item['findingId'] = hashlib.sha256(json.dumps([digest, 'measured', index, item['concept'], item['source'], item['sourceText']]).encode()).hexdigest()
    return items


def rank_in_legacy_shape(findings, historical, knowledge=None, labs=None, patient=None, active_medications=None):
    """v5 ranking in the record shape the clinical workflow already consumes.

    Returns (ranked, coverage): ranked items carry name, rankingScore, evidence,
    matches and historicalMatches.
    """
    knowledge = knowledge or load_knowledge()
    labels = knowledge['findings']
    prior_log = knowledge['parameters']['priorLog']
    patient = patient or {}
    scored = score_conditions(findings, knowledge, patient.get('age'), patient.get('sexAtBirth'))
    top, danger, confirmed = choose(scored)
    present = {f['concept'] for f in findings if counts_as_present(f, knowledge)}
    ranked = []
    for row, flagged, established in ([(r, False, bool(r['defining'])) for r in top] + [(r, True, False) for r in danger] + [(r, False, True) for r in confirmed]):
        condition, weights = row['condition'], row['condition']['weights']
        supporting = [f for f in findings if f['concept'] in row['supporting'] and counts_as_present(f, knowledge)]
        conflicting = [f for f in findings if f['concept'] in weights and f['experiencer'] == 'patient' and f['temporality'] == 'current'
                       and (f['concept'] in row['absentAgainst'] or f.get('conflicting'))]
        uncertain = [f for f in findings if f['concept'] in weights and f['assertion'] == 'uncertain']
        history = [f for f in historical if f['concept'] in weights and weights[f['concept']]['present'] > 0 and eligible_finding(f, historical=True)]
        positive = sum(weights[f]['present'] for f in row['supporting'])
        warning = [labels[f]['label'] for f in condition.get('warning_signs', []) if f in present]
        ranked.append({
            'name': row['name'], 'rankingScore': round(row['evidence'], 2), 'cantMiss': flagged, 'resultEstablished': established, 'beyondTop': flagged or row in confirmed,
            'matches': [labels[f]['label'] for f in row['supporting']],
            'unexplained': [labels[f]['label'] for f in row['unexplained']][:6],
            'historicalMatches': sorted({labels[f['concept']]['label'] for f in history}),
            'warningSigns': warning, 'warningNote': condition.get('warning_note') if warning else None,
            'conditionNote': condition.get('note'), 'sources': condition['sources'], 'icd10': condition['icd10'],
            'definingFindings': [labels[f]['label'] for f in row['defining']],
            'recommendedTests': recommended_tests(condition, labs, present, knowledge),
            'testsSource': condition.get('testsSource'), 'testsNote': condition.get('testsNote'),
            'treatmentReference': treatment_reference(condition, patient, labs, active_medications),
            'evidence': {
                'supporting': supporting, 'conflicting': conflicting, 'historical': history, 'uncertain': uncertain,
                'missingFindings': missing_findings(condition, present, row['absentAgainst'], knowledge), 'independentGroups': row['supporting'],
                'unexplainedFindings': [labels[f]['label'] for f in row['unexplained']][:6],
                'ruleGroupCount': sum(1 for w in weights.values() if w['present'] > 0),
                'scoreBreakdown': {'support': round(positive, 4), 'absencePenalty': round(positive - row['evidence'], 4),
                                   'historyBonus': 0, 'prevalencePrior': prior_log[condition['prevalence']]},
                'limitation': ('Ordering aid, not a probability. Weights come from clinical descriptions, guidelines and DDXPlus cases '
                               'and are pending physician review. Findings that are not recorded are unknown, not absent.'),
            },
        })
    withheld = [{'condition': row['name'], 'missingFindings': [], 'reasons': [
        'Known condition from history only; not suggested for this visit' if row['knownOnly'] else
        'Evidence is below the suggestion threshold']}
        for row in scored if not row['eligible'] and row['supporting']][:10]
    weighted = {f for c in knowledge['conditions'].values() for f in c['weights']}
    coverage = {'conditionCount': len(knowledge['conditions']), 'supportedConditions': sorted(knowledge['conditions']),
                'unmappedFindings': sorted({f['concept'] for f in findings if f['concept'] not in weighted}),
                'withheldCandidates': withheld, 'minimumCurrentGroups': MINIMUM_SUPPORTING_GROUPS,
                'abstained': not top, 'policyVersion': knowledge['version'],
                'knownConditions': sorted(row['name'] for row in scored if row['knownOnly']),
                'resultsNotUsed': current_results(labs, patient.get('sexAtBirth'))[1][:20],
                'scope': ('English notes, recorded vital signs, recorded history and recent verified laboratory results for adult outpatients. '
                          'Conditions outside the knowledge base are not covered; no suggestion does not exclude disease.')}
    return ranked, coverage


def ranking_policy_hash():
    """Fingerprint of the active ranking knowledge; results and finding reviews bind to it."""
    return load_knowledge()['hash']


def recommended_tests(condition, labs, present, knowledge=None):
    """Tests that help confirm the condition; ones with a verified result are marked on file."""
    from .measured_findings import _lab_name
    knowledge = knowledge or load_knowledge()
    on_file = {}
    for lab in labs or []:
        for marker in lab.get('biomarkers') or []:
            if isinstance(marker, dict) and marker.get('value') not in (None, ''):
                name = _lab_name(marker.get('name'))
                if name:
                    on_file.setdefault(name, lab.get('id'))
    tests = []
    for key in condition.get('recommendedTests') or []:
        test = knowledge['tests'][key]
        report = next((on_file[n] for n in test.get('on_file', []) if n in on_file), None)
        finding = next((f for f in test.get('on_file_findings', []) if f in present), None)
        status = 'on-file' if report or finding else 'suggested'
        tests.append({'test': key, 'name': test['name'], 'status': status, 'reportId': report,
                      'evidence': 'Recorded in the notes' if finding and not report else None})
    return tests


def treatment_reference(condition, patient, labs, active_medications):
    """Guideline treatment options for the condition, each screened for this patient.

    Reference only: names, no doses, never entered into a prescription.
    """
    reference = condition.get('treatmentReference')
    if not reference:
        return None
    from .safety import medication_review
    patient = patient or {}
    allergies = list(patient.get('allergies') or []) + list(patient.get('allergyDetails') or [])
    context = {'age': patient.get('age'), 'sexAtBirth': patient.get('sexAtBirth'), 'isPregnant': patient.get('isPregnant')}
    options = []
    for item in reference['options']:
        screening = {'status': 'not-screened', 'alternatives': []}
        if item['line'] != 'avoid' and item['screen']:
            for alternative in item['screen']:
                drugs = alternative if isinstance(alternative, list) else [alternative]
                report = medication_review([{'name': ' + '.join(drugs), 'ingredients': drugs}], active_medications or [],
                                           allergies, context, labs)
                screening['alternatives'].append({
                    'drug': ' + '.join(drugs),
                    'status': 'conflict' if report['conflicts'] else 'caution' if report['cautions'] else 'no-listed-conflict',
                    'findings': [{'severity': f['severity'], 'title': f['title']} for f in report['conflicts'] + report['cautions']]})
            statuses = {alt['status'] for alt in screening['alternatives']}
            screening['status'] = ('conflict' if statuses == {'conflict'} else 'some-conflict' if 'conflict' in statuses
                                   else 'caution' if 'caution' in statuses else 'no-listed-conflict')
        options.append({'label': item['label'], 'line': item['line'], 'note': item['note'], 'screening': screening})
    return {'source': reference['source'], 'note': reference.get('note'), 'options': options,
            'disclaimer': ('Guideline reference only, not a treatment decision. Choose the medicine, dose and duration; '
                           'the full prescribing safety check runs when you prescribe.')}


# Earlier name kept for callers and saved evaluation scripts.
ENGINE_V4_VERSION = ENGINE_V5_VERSION
