"""Conservative source-linked English finding extraction; not a clinical language model."""
import html
import re
from .constants import DEFAULT_SYMPTOMS_MAP

NLP_VERSION = '2.0.0'


def clean_text(value):
    text = re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>', '', str(value or ''), flags=re.I | re.S)
    text = re.sub(r'</?(?:p|div|li|br|h[1-6])\b[^>]*>', '\n', text, flags=re.I)
    return html.unescape(re.sub(r'<[^>]*>', ' ', text)).replace('\xa0', ' ')


def finding_map(extra_keywords=()):
    # A bare temperature label is not evidence of fever; avoid partial-word aliases.
    mapping = {name: [alias for alias in aliases if alias not in ('temp', 'letharg')]
               for name, aliases in DEFAULT_SYMPTOMS_MAP.items()}
    mapping.setdefault('fatigue', []).extend(['lethargy', 'lethargic'])
    known = {alias.casefold() for aliases in mapping.values() for alias in aliases}
    for keyword in extra_keywords:
        if keyword.casefold() not in known and keyword.casefold() != 'temp':
            mapping.setdefault(keyword.casefold(), []).append(keyword)
    return mapping


def mark_conflicts(findings):
    for item in findings:
        states = {f['assertion'] for f in findings if f['concept'] == item['concept'] and f['temporality'] == item['temporality'] and f['experiencer'] == item['experiencer']}
        item['conflicting'] = 'affirmed' in states and 'negated' in states
    return findings


def extract_findings(text, symptoms_map=None, source='subjective', historical=False):
    """Retain each mention and its plain-text source clause. Lists share assertion scope.

    Contrast or a new assertion resets scope. Conflicting mentions remain visible
    but do not contribute to automatic matching. These English heuristics are limited.
    """
    text = clean_text(text)
    mapping = finding_map() if symptoms_map is None else symptoms_map
    findings = []
    boundary = r'[.!?;\n]+|\b(?:but|however|although|yet)\b|(?:,\s*|\s+and\s+)(?=(?:patient|he|she|mother|father|reports|denies|has)\b)'
    for sentence in re.split(boundary, text, flags=re.I):
        sentence = sentence.strip()
        if not sentence:
            continue
        lower = sentence.casefold()
        for concept, aliases in mapping.items():
            pattern = r'(?<!\w)(?:' + '|'.join(re.escape(a) for a in sorted(set(aliases), key=len, reverse=True) if a) + r')(?!\w)'
            for match in re.finditer(pattern, sentence, re.I):
                before, after = lower[:match.start()], lower[match.end():]
                subjects = list(re.finditer(r'\b(patient|he|she|mother|father|sister|brother|parent|parents|family history)\b', before))
                experiencer = 'family' if subjects and subjects[-1][0] not in ('patient', 'he', 'she') else 'patient'
                uncertain = bool(re.search(r'\b(possible|possibly|suspected|suspect|may have|might have|rule out|cannot rule out|concern for|if)\b', before))
                neg_scope = re.sub(r'\b(?:not only|cannot rule out)\b', '', before)
                negated = bool(re.search(r'\b(no|not|denies|denied|negative for|without|never|free of)\b', neg_scope)
                               or re.match(r'\s*(?:is |was |were )?(?:absent|denied|negative)\b', after))
                temporal = 'historical' if historical or re.search(r'\b(history of|previous|previously|prior|resolved|yesterday|last week|last month|last year|used to)\b', before) or re.match(r'\s*(?:has |had |is |was )?(?:resolved|yesterday|last week|last month|last year)\b', after) else 'current'
                findings.append({'concept': concept, 'mention': match[0], 'assertion': 'uncertain' if uncertain else 'negated' if negated else 'affirmed',
                                 'temporality': temporal, 'experiencer': experiencer, 'source': source,
                                 'sourceText': sentence, 'conflicting': False})
    return mark_conflicts(findings)


def eligible_finding(item, historical=False):
    return item['assertion'] == 'affirmed' and item['experiencer'] == 'patient' and not item['conflicting'] and (historical or item['temporality'] == 'current')


def is_negated(text, keywords):
    mentions = extract_findings(text, {'finding': keywords})
    return bool(mentions) and all(item['assertion'] == 'negated' for item in mentions)


def extract_symptoms(text, symptoms_map=None):
    mapping = finding_map() if symptoms_map is None else symptoms_map
    mentions = extract_findings(text, mapping)
    return {name.title(): int(any(item['concept'] == name and eligible_finding(item) for item in mentions)) for name in mapping}


def summarize_notes(consultations):
    summaries = []
    for consultation in consultations or []:
        soap = consultation.get('soap') or {}
        findings = mark_conflicts(extract_findings(soap.get('subjective'), source='subjective') + extract_findings(soap.get('objective'), source='objective'))
        complaints = sorted({f['concept'] for f in findings if eligible_finding(f)})
        parts = ['Documented findings: ' + ', '.join(complaints) + '.' if complaints else 'No affirmed current findings extracted.']
        assessment, plan = clean_text(soap.get('assessment')).strip(), clean_text(soap.get('plan')).strip()
        if assessment:
            parts.append('Recorded assessment: ' + assessment)
        if plan:
            parts.append('Recorded plan: ' + plan)
        summaries.append({'date': consultation.get('date', 'Unknown Date'), 'summary': ' '.join(parts),
                          'doctor': consultation.get('doctor', 'Attending Physician'), 'findings': findings})
    return summaries
