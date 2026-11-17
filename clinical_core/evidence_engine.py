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
    ('high blood pressure reading', 'severely high blood pressure', 'hypertension history'),
]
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
    knowledge['mapping'] = {key: [*spec['synonyms'], key] for key, spec in knowledge['findings'].items() if not spec['measured']}
    return knowledge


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
    return mark_conflicts(_drop_contained_mentions(found))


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
    present = {f['concept'] for f in findings if eligible_finding(f)}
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
    present = {f['concept'] for f in findings if eligible_finding(f)}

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
        }

    unmatched = sorted({f['concept'] for f in findings if eligible_finding(f)} - {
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


def rank_in_legacy_shape(findings, historical, knowledge=None):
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
    present = {f['concept'] for f in findings if eligible_finding(f)}
    ranked = []
    for position, row in enumerate(chosen):
        condition, weights = row['condition'], row['condition']['weights']
        supporting = [f for f in findings if f['concept'] in row['supporting'] and eligible_finding(f)]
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
