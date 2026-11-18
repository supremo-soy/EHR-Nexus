"""Evidence engine v4: ranks conditions from note findings, vital signs and
verified laboratory results using the versioned knowledge base.

How a condition is scored
-------------------------
score = prior(prevalence tier)
      + for each present finding: its weight for that condition
      + for each finding documented absent: its absent weight (if any)

Weights are natural-log likelihood ratios from clinical_core/knowledge/
knowledge_base.json (DDXPlus rates and guideline profiles). Findings that
describe the same fact (for example a fever in the note and a measured
temperature) count once, using the strongest weight. Missing findings are
unknown and never count against a condition.

Safety rules kept from the previous engine: suggestions are ordered for
review only, never probabilities; the engine abstains when evidence is
insufficient; the clinician decides.
"""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

from .nlp import extract_findings, eligible_finding, mark_conflicts
from .measured_findings import vital_findings, lab_findings

ENGINE_V4_VERSION = '4.0.0'
KNOWLEDGE = Path(__file__).with_name('knowledge') / 'knowledge_base.json'

# Findings that describe the same underlying fact count once per condition.
SAME_FACT = [
    ('fever', 'measured fever'),
    ('confusion', 'reduced consciousness'),
    ('high cholesterol level', 'high cholesterol history'),
    ('hba1c in diabetes range', 'fasting glucose in diabetes range', 'high blood glucose', 'diabetes history'),
    ('reduced egfr', 'raised creatinine', 'kidney disease history'),
    ('hba1c in prediabetes range', 'fasting glucose in prediabetes range'),
    ('high blood pressure reading', 'severely high blood pressure', 'hypertension history'),
]
# A more specific finding also counts as its general finding (as in DDXPlus,
# where "pain located in the chest" is chest pain however it is described).
IMPLIES = {
    'heavy chest pain': 'chest pain', 'chest pain at rest': 'chest pain', 'pleuritic pain': 'chest pain',
    'one-sided headache': 'headache', 'throbbing headache': 'headache', 'band-like headache': 'headache',
    'bilateral headache': 'headache', 'recurrent headaches': 'headache',
    'epigastric pain': 'abdominal pain', 'right upper abdominal pain': 'abdominal pain', 'suprapubic pain': 'abdominal pain',
    'productive cough': 'cough', 'cough 2 weeks or more': 'cough', 'coughing fits': 'cough', 'coughing blood': 'cough',
    'big toe pain': 'joint pain', 'knee pain': 'joint pain', 'leg swelling': 'swelling', 'prolonged fever': 'fever',
    'itch worse at night': 'itching', 'positional vertigo': 'dizziness',
    'breathless on exertion': 'shortness of breath', 'breathless lying flat': 'shortness of breath',
}
MINIMUM_EVIDENCE = 1.5          # log-likelihood above the prior (likelihood ratio about 4.5)
MINIMUM_SUPPORTING_GROUPS = 2   # unless a defining finding is present
UNLISTED_FINDING_LOG = math.log(0.8)
MAXIMUM_RESULTS = 3
CANT_MISS_SEVERITY = 2


@lru_cache(maxsize=1)
def load_knowledge():
    content = KNOWLEDGE.read_bytes()
    knowledge = json.loads(content)
    if not isinstance(knowledge.get('conditions'), dict) or not isinstance(knowledge.get('findings'), dict):
        raise ValueError('Knowledge base is malformed')
    knowledge['hash'] = hashlib.sha256(content).hexdigest()
    groups = {}
    for index, members in enumerate(SAME_FACT):
        for member in members:
            groups[member] = f'fact-{index}'
    knowledge['groups'] = groups
    def variants(phrase):
        # Plural forms ("headaches", "joint pains") are recognized as the same finding.
        return [phrase, phrase + 's'] if phrase[-1:].isalpha() and phrase[-1] not in 'sy' and len(phrase) > 3 else [phrase]
    knowledge['mapping'] = {key: [v for phrase in [*spec['synonyms'], key] for v in variants(phrase)]
                            for key, spec in knowledge['findings'].items() if not spec['measured']}
    knowledge['historyKinds'] = {key for key, spec in knowledge['findings'].items() if spec['kind'] == 'history'}
    return knowledge


def counts_as_present(item, knowledge=None):
    """Affirmed, about the patient, not conflicting; current, or a history item
    (exposures and risk factors are in the past by nature)."""
    knowledge = knowledge or load_knowledge()
    return eligible_finding(item) or (item['concept'] in knowledge['historyKinds'] and eligible_finding(item, historical=True))


def _add_implied(findings):
    found = {f['concept'] for f in findings}
    extra = []
    for item in findings:
        parent = IMPLIES.get(item['concept'])
        if parent and parent not in found:
            extra.append({**item, 'concept': parent, 'impliedBy': item['concept']})
            found.add(parent)
    return findings + extra


def _drop_contained_mentions(findings):
    """'swollen lymph nodes' should not also count as 'swelling'."""
    kept = []
    for item in findings:
        mention = item['mention'].casefold()
        if any(other is not item and other['sourceText'] == item['sourceText'] and other['concept'] != item['concept']
               and len(other['mention']) > len(item['mention']) and mention in other['mention'].casefold() for other in findings):
            continue
        kept.append(item)
    return kept


def note_findings(current, mapping):
    found = []
    for field in ('subjective', 'objective'):
        found.extend(extract_findings(current.get(field), mapping, source=field))
    return mark_conflicts(_add_implied(_drop_contained_mentions(found)))


def gather_findings(patient, current, labs):
    knowledge = load_knowledge()
    vitals = {**(current.get('vitals') or {}), **{k: v for k, v in current.items() if k != 'vitals' and not isinstance(v, (dict, list))}}
    findings = note_findings(current, knowledge['mapping'])
    findings += vital_findings(vitals)
    findings += lab_findings(labs, patient.get('sexAtBirth'))
    return findings


def score_conditions(findings, knowledge=None):
    """Rank conditions from finding records (note, vital or lab findings)."""
    knowledge = knowledge or load_knowledge()
    groups, prior_log = knowledge['groups'], knowledge['parameters']['priorLog']
    present = {f['concept'] for f in findings if counts_as_present(f, knowledge)}
    absent = {f['concept'] for f in findings if f['assertion'] == 'negated' and f['experiencer'] == 'patient'
              and f['temporality'] == 'current' and not f['conflicting']}
    symptom_like = {key for key, spec in knowledge['findings'].items() if spec['kind'] in ('symptom', 'sign')}
    results = []
    for name, condition in knowledge['conditions'].items():
        weights = condition['weights']
        if condition['requires_any'] and not present & set(condition['requires_any']):
            continue
        contributions = {}
        for finding in present:
            if finding in weights:
                value = weights[finding]['present']
            elif condition['origin'] == 'guideline' and finding in symptom_like:
                value = UNLISTED_FINDING_LOG
            else:
                continue
            key = groups.get(finding, finding)
            if key not in contributions or value > contributions[key][1]:
                contributions[key] = (finding, value)
        against = {finding: weights[finding]['absent'] for finding in absent
                   if finding in weights and weights[finding].get('absent') is not None and finding not in present}
        evidence = sum(value for _, value in contributions.values()) + sum(against.values())
        supporting = sorted((finding for finding, value in contributions.values() if value > 0), key=lambda f: -weights[f]['present'])
        defining = [f for f in supporting if weights[f].get('basis') == 'guideline:defining'
                    or (weights[f].get('basis') == 'guideline:key' and knowledge['findings'][f]['measured'])]
        # A condition supported only by its own documented history is already known,
        # not a suggestion for this visit.
        known_only = bool(supporting) and all(knowledge['findings'][f]['kind'] == 'history' for f in supporting)
        results.append({
            'name': name, 'knownOnly': known_only, 'evidence': round(evidence, 4), 'score': round(evidence + prior_log[condition['prevalence']], 4),
            'supporting': supporting, 'opposing': sorted(f for f, v in contributions.values() if v < 0),
            'absentAgainst': sorted(against), 'defining': defining,
            'eligible': not known_only and evidence >= MINIMUM_EVIDENCE and (len(supporting) >= MINIMUM_SUPPORTING_GROUPS or bool(defining)),
            'condition': condition,
        })
    results.sort(key=lambda row: (-row['score'], row['name']))
    return results


def rank(patient, current, labs, findings=None):
    """Top suggestions plus can't-miss conditions, with source-linked evidence."""
    knowledge = load_knowledge()
    findings = gather_findings(patient, current, labs) if findings is None else findings
    scored = score_conditions(findings, knowledge)
    eligible = [row for row in scored if row['eligible']]
    top = eligible[:MAXIMUM_RESULTS]
    cant_miss = [row for row in eligible[MAXIMUM_RESULTS:] if row['condition']['severity'] <= CANT_MISS_SEVERITY]
    by_concept = {}
    for item in findings:
        by_concept.setdefault(item['concept'], []).append(item)
    present = {f['concept'] for f in findings if counts_as_present(f, knowledge)}

    def describe(row, flagged=False):
        condition, labels = row['condition'], knowledge['findings']
        warning = [f for f in condition.get('warning_signs', []) if f in present]
        return {
            'name': row['name'], 'icd10': condition['icd10'], 'severity': condition['severity'], 'cantMiss': flagged,
            'evidenceScore': row['evidence'],
            'supporting': [{'finding': f, 'label': labels[f]['label'], 'weight': condition['weights'][f]['present'],
                            'basis': condition['weights'][f]['basis'], 'sources': by_concept.get(f, [])} for f in row['supporting']],
            'opposing': [{'finding': f, 'label': labels[f]['label']} for f in row['opposing']],
            'documentedAbsent': [{'finding': f, 'label': labels[f]['label']} for f in row['absentAgainst']],
            'keyFindingsNotRecorded': [labels[f]['label'] for f, w in sorted(condition['weights'].items(), key=lambda kv: -kv[1]['present'])
                                       if w['present'] >= math.log(4) and f not in present and f not in row['absentAgainst']][:6],
            'warningSigns': [labels[f]['label'] for f in warning],
            'warningNote': condition.get('warning_note') if warning else None,
            'note': condition.get('note'), 'sources': condition['sources'],
            'recommendedTests': recommended_tests(condition, labs, present, knowledge),
            'testsSource': condition.get('testsSource'), 'testsNote': condition.get('testsNote'),
        }

    unmatched = sorted({f['concept'] for f in findings if counts_as_present(f, knowledge)} - {
        f for condition in knowledge['conditions'].values() for f in condition['weights']})
    return {
        'engineVersion': ENGINE_V4_VERSION, 'knowledgeVersion': knowledge['version'], 'knowledgeHash': knowledge['hash'],
        'knowledgeStatus': knowledge['status'],
        'suggestions': [describe(row) for row in top] + [describe(row, True) for row in cant_miss],
        'abstained': not top,
        'knownConditions': sorted(row['name'] for row in scored if row['knownOnly'] and row['defining']),
        'findings': findings, 'unweightedFindings': unmatched,
        'limitation': ('Ordering aid only, not a probability or diagnosis. Weights come from simulated DDXPlus cases and '
                       'clinical guidelines and are pending physician review. Missing findings are unknown.'),
    }


def measured_findings_for(patient, current, labs):
    """Vital-sign and lab findings with stable review identifiers."""
    vitals = {**(current.get('vitals') or {}), **{k: v for k, v in current.items() if k != 'vitals' and not isinstance(v, (dict, list))}}
    measured = vital_findings(vitals) + lab_findings(labs, patient.get('sexAtBirth'))
    digest = hashlib.sha256(json.dumps([current.get('subjective') or '', current.get('objective') or '']).encode()).hexdigest()
    for index, item in enumerate(measured):
        item['findingId'] = hashlib.sha256(json.dumps([digest, 'measured', index, item['concept'], item['source'], item['sourceText']]).encode()).hexdigest()
    return measured


def rank_in_legacy_shape(findings, historical, knowledge=None, labs=None, patient=None, active_medications=None):
    """v4 ranking in the record shape the clinical workflow already consumes.

    Returns (ranked, coverage) like evidence_ranking.rank_evidence: ranked items
    carry name, rankingScore, evidence, matches and historicalMatches.
    """
    knowledge = knowledge or load_knowledge()
    labels = knowledge['findings']
    prior_log = knowledge['parameters']['priorLog']
    scored = score_conditions(findings, knowledge)
    eligible = [row for row in scored if row['eligible']]
    chosen = eligible[:MAXIMUM_RESULTS] + [row for row in eligible[MAXIMUM_RESULTS:] if row['condition']['severity'] <= CANT_MISS_SEVERITY]
    present = {f['concept'] for f in findings if counts_as_present(f, knowledge)}
    ranked = []
    for position, row in enumerate(chosen):
        condition, weights = row['condition'], row['condition']['weights']
        supporting = [f for f in findings if f['concept'] in row['supporting'] and counts_as_present(f, knowledge)]
        conflicting = [f for f in findings if f['concept'] in weights and f['experiencer'] == 'patient' and f['temporality'] == 'current'
                       and (f['concept'] in row['absentAgainst'] or f.get('conflicting'))]
        uncertain = [f for f in findings if f['concept'] in weights and f['assertion'] == 'uncertain']
        history = [f for f in historical if f['concept'] in weights and weights[f['concept']]['present'] > 0 and eligible_finding(f, historical=True)]
        missing = [labels[f]['label'] for f, w in sorted(weights.items(), key=lambda kv: -kv[1]['present'])
                   if w['present'] >= math.log(4) and f not in present and f not in row['absentAgainst']][:6]
        positive = sum(weights[f]['present'] for f in row['supporting'])
        warning = [labels[f]['label'] for f in condition.get('warning_signs', []) if f in present]
        ranked.append({
            'name': row['name'], 'rankingScore': round(row['evidence'], 2), 'cantMiss': position >= MAXIMUM_RESULTS,
            'matches': [labels[f]['label'] for f in row['supporting']],
            'historicalMatches': sorted({labels[f['concept']]['label'] for f in history}),
            'warningSigns': warning, 'warningNote': condition.get('warning_note') if warning else None,
            'conditionNote': condition.get('note'), 'sources': condition['sources'], 'icd10': condition['icd10'],
            'recommendedTests': recommended_tests(condition, labs, present, knowledge),
            'testsSource': condition.get('testsSource'), 'testsNote': condition.get('testsNote'),
            'treatmentReference': treatment_reference(condition, patient, labs, active_medications),
            'evidence': {
                'supporting': supporting, 'conflicting': conflicting, 'historical': history, 'uncertain': uncertain,
                'missingFindings': missing, 'independentGroups': row['supporting'],
                'ruleGroupCount': sum(1 for w in weights.values() if w['present'] > 0),
                'scoreBreakdown': {'support': round(positive, 4), 'absencePenalty': round(positive - row['evidence'], 4),
                                   'historyBonus': 0, 'prevalencePrior': prior_log[condition['prevalence']]},
                'limitation': ('Ordering aid, not a probability. Weights come from simulated DDXPlus cases and clinical guidelines '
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
                'abstained': not ranked, 'policyVersion': knowledge['version'],
                'knownConditions': sorted(row['name'] for row in scored if row['knownOnly'] and row['defining']),
                'scope': ('English notes, recorded vital signs and verified laboratory results for adult outpatients. '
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
