"""Versioned evidence ranking. No trained probabilities or invented clinical weights."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from .nlp import eligible_finding


def load_policy():
    content = Path(__file__).with_name('ranking_policy.json').read_bytes()
    policy = json.loads(content)
    for key in ('minimumCurrentGroups', 'maximumResults'):
        if type(policy.get(key)) is not int or not 1 <= policy[key] <= 10:
            raise ValueError('Invalid ranking policy limits')
    for key in ('minimumNetScore', 'absencePenalty', 'historyWeight', 'maximumHistoryBonus'):
        if type(policy.get(key)) not in (int, float) or not math.isfinite(policy[key]) or not 0 <= policy[key] <= 10:
            raise ValueError('Invalid ranking policy weights')
    if not isinstance(policy.get('version'), str) or not policy['version']:
        raise ValueError('Ranking policy version is required')
    if not isinstance(policy.get('relatedGroups'), dict) or any(not isinstance(values, list) or any(not isinstance(v, str) for v in values) for values in policy['relatedGroups'].values()):
        raise ValueError('Invalid related finding groups')
    policy['hash'] = hashlib.sha256(content).hexdigest()
    return policy


def rank_evidence(rules, mapping, findings, history, policy):
    aliases = {}
    for concept, words in mapping.items():
        for word in words:
            aliases.setdefault(word.casefold(), set()).add(concept)
    groups = {concept: group for group, concepts in policy['relatedGroups'].items() for concept in concepts}
    group = lambda concept: groups.get(concept, concept)
    concepts_by_condition = {disease: set().union(*(aliases.get(word.casefold(), set()) for word in words)) for disease, words in rules.items()}
    rule_groups = {disease: {group(c) for c in concepts} for disease, concepts in concepts_by_condition.items()}
    frequency = Counter(g for values in rule_groups.values() for g in values)
    weights = {g: 1 + math.log((1 + len(rules)) / (1 + count)) for g, count in frequency.items()}
    covered = set().union(*concepts_by_condition.values()) if rules else set()
    candidates, withheld = [], []
    for disease, concepts in concepts_by_condition.items():
        relevant = [f for f in findings if f['concept'] in concepts]
        supporting = [f for f in relevant if eligible_finding(f)]
        against = [f for f in relevant if f['experiencer'] == 'patient' and f['temporality'] == 'current' and (f['assertion'] == 'negated' or f['conflicting'])]
        historical = [f for f in history if f['concept'] in concepts and eligible_finding(f, historical=True)]
        supporting_groups = {group(f['concept']) for f in supporting}
        # A related synonym that conflicts cannot add independent support.
        conflicting_groups = {group(f['concept']) for f in against}
        supporting_groups -= conflicting_groups
        supporting = [f for f in supporting if group(f['concept']) in supporting_groups]
        known = {f['concept'] for f in relevant if f['experiencer'] == 'patient' and f['temporality'] == 'current' and f['assertion'] in ('affirmed', 'negated') and not f['conflicting']}
        missing = sorted(concepts - known)
        support_points = sum(weights[g] for g in supporting_groups)
        penalty = sum(weights[g] for g in conflicting_groups) * policy['absencePenalty']
        history_bonus = min(policy['maximumHistoryBonus'], len({group(f['concept']) for f in historical} - supporting_groups - conflicting_groups) * policy['historyWeight'])
        score = round(support_points - penalty + history_bonus, 4)
        reasons = []
        if len(supporting_groups) < policy['minimumCurrentGroups']:
            reasons.append(f"Fewer than {policy['minimumCurrentGroups']} independent current finding groups")
        if score < policy['minimumNetScore']:
            reasons.append('Supporting evidence does not meet the configured net-score threshold')
        evidence = {'supporting': supporting, 'conflicting': against, 'historical': historical,
                    'uncertain': [f for f in relevant if f['assertion'] == 'uncertain'], 'missingFindings': missing,
                    'independentGroups': sorted(supporting_groups),
                    'ruleGroupCount': len(rule_groups[disease]),
                    'scoreBreakdown': {'support': round(support_points, 4), 'absencePenalty': round(penalty, 4), 'historyBonus': round(history_bonus, 4)},
                    'limitation': policy['limitation']}
        if reasons:
            if relevant:
                withheld.append({'condition': disease, 'reasons': reasons, 'missingFindings': missing})
            continue
        candidates.append({'name': disease, 'rankingScore': score, 'evidence': evidence,
                           'matches': sorted({f['concept'] for f in supporting}),
                           'historicalMatches': sorted({f['concept'] for f in historical})})
    candidates.sort(key=lambda row: (-row['rankingScore'], row['name']))
    coverage = {'conditionCount': len(rules), 'supportedConditions': sorted(rules),
                'unmappedFindings': sorted({f['concept'] for f in findings if f['concept'] not in covered}),
                'withheldCandidates': withheld, 'minimumCurrentGroups': policy['minimumCurrentGroups'],
                'abstained': not candidates, 'policyVersion': policy['version'],
                'scope': 'Only conditions and English findings in the local rule library are covered. No match does not exclude disease.'}
    return candidates[:policy['maximumResults']], coverage
