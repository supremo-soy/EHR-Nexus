"""Rule-based English clinical note reader. Source-linked; not a language model.

Version 3 reads the way clinic notes are written:
- "3-day history of fever" and "fever since yesterday" are current complaints;
  "history of asthma" and "had pneumonia last year" are past history.
- "(+) fever, (-) cough" marks findings present or absent.
- "No", "denies" and "without" reach the list that follows them and stop at a new
  clause ("no fever, with cough", "denies chest pain, complains of dizziness").
- Findings are recognized by phrases and by word patterns ("pain ... right upper
  quadrant"), so word order and small words between them do not matter.

Every mention keeps its source sentence. Uncertain, conflicting, family and past
mentions are kept and shown but do not count as current findings.
"""
import html
import re
from functools import lru_cache
from .constants import DEFAULT_SYMPTOMS_MAP

NLP_VERSION = '3.0.0'
MAXIMUM_SENTENCE = 1200


def clean_text(value):
    text = re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>', '', str(value or ''), flags=re.I | re.S)
    text = re.sub(r'</?(?:p|div|li|br|h[1-6]|tr|td)\b[^>]*>', '\n', text, flags=re.I)
    text = html.unescape(re.sub(r'<[^>]*>', ' ', text)).replace('\xa0', ' ')
    return text.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('−', '-').replace('—', ' - ')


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


_SMALL_WORDS = {'the', 'a', 'an', 'of', 'in', 'on', 'at', 'to', 'and', 'or', 'his', 'her', 'their', 'with', 'is', 'was', 'are', 'has', 'had', 'been'}


_SAME_WORD = {'febrile': 'fever', 'feverish': 'fever', 'pyrexia': 'fever', 'dyspnea': 'breath', 'dyspnoea': 'breath', 'dyspneic': 'breath', 'sob': 'breath', 'dob': 'breath',
              'breathless': 'breath', 'breathlessness': 'breath', 'emesis': 'vomit', 'vomited': 'vomit', 'cephalgia': 'headach'}


@lru_cache(maxsize=8192)
def _content_words(mention):
    """Word stems of a mention: 'Headaches' -> {'headach'}."""
    return frozenset(_SAME_WORD.get(word) or re.sub(r'(?:es|e|s|ing|ed)$', '', word) for word in re.findall(r"[a-z']+", mention.lower()) if word not in _SMALL_WORDS)


def _same_wording(first, second):
    first, second = _content_words(first or ''), _content_words(second or '')
    return first <= second or second <= first


def mark_conflicts(findings):
    """A finding conflicts when the same words are affirmed in one place and denied in another.

    "Urinary frequency" with "no urgency", or "chest discomfort" with "no chest pain", do
    not conflict. One denial does not cancel a complaint recorded in two other sentences.
    """
    groups = {}
    for item in findings:
        groups.setdefault((item['concept'], item['temporality'], item['experiencer']), []).append(item)
    for members in groups.values():
        affirmed = [f for f in members if f['assertion'] == 'affirmed']
        denied = [f for f in members if f['assertion'] == 'negated' and not f.get('qualified')]
        clashing = [f for f in denied if any(_same_wording(f.get('mention'), other.get('mention')) for other in affirmed)]
        sentences = {f.get('sourceText') for f in affirmed if any(_same_wording(f.get('mention'), other.get('mention')) for other in clashing)}
        conflict = bool(clashing) and not (len(sentences) >= 2 and len({f.get('sourceText') for f in clashing}) == 1)
        for item in members:
            item['conflicting'] = conflict
    return findings


# --- Finding patterns ---------------------------------------------------------
# A pattern is words, "|" for alternatives, a trailing "*" for any word ending,
# and "~N" (either order) or ">N" (this order) for "within N words":
#   "pain*|tender* ~6 right upper quadrant|ruq"
_STEP = re.compile(r'\s+([~>])(\d+)\s+')


def _words(text):
    """Regex for one alternative: 'short* of breath' -> short\\w* of breath."""
    parts = []
    for word in text.split():
        stem = word.endswith('*')
        ending = r'(?!less|kill)[\w]*' if word == 'pain*' else r'[\w]*' if stem else ''  # "painless" is not pain
        if word == 'back' and text == 'back':  # "came back", "back to normal" and "back of the knee" are not the back
            parts.append(r'(?<!came )(?<!come )(?<!comes )(?<!went )(?<!goes )(?<!get )(?<!gets )(?<!got )back(?!\s+(?:to|of|again|home|and forth)\b)')
            continue
        parts.append(re.escape(word[:-1] if stem else word).replace(r'\-', r'[\s\-]?') + ending)
    return r'[\s\-]+'.join(parts)


def _alternatives(text):
    options = sorted((o.strip() for o in text.split('|') if o.strip()), key=len, reverse=True)
    return r'(?<![\w])(?:' + '|'.join(_words(o) for o in options) + r')(?![\w])'


def _needles(text):
    """Lower-case word starts; one of them must appear for the alternative to match."""
    return tuple({re.split(r'[\s*\-]', o.strip())[0].lower() for o in text.split('|') if o.strip()})


@lru_cache(maxsize=8192)
def compile_pattern(pattern):
    """(regex, anchor group count) for one pattern string."""
    pieces = _STEP.split(pattern.strip())
    anchors, steps = [pieces[0]], []
    for index in range(1, len(pieces), 3):
        steps.append((pieces[index], int(pieces[index + 1])))
        anchors.append(pieces[index + 2])
    body = [f'({_alternatives(a)})' for a in anchors]
    if not steps:
        return re.compile(body[0], re.I), 1

    def gap(count):
        return r'(?:[^\w]+[\w\'/%.-]+){0,' + str(count) + r'}?[^\w]+'
    forward = body[0]
    for (order, count), piece in zip(steps, body[1:]):
        forward += gap(count) + piece
    expression = forward
    if len(anchors) == 2 and steps[0][0] == '~':
        expression = f'(?:{forward}|{body[1]}{gap(steps[0][1])}{body[0]})'
    return re.compile(expression, re.I), len(anchors)


def _flexible(phrase):
    """Words of a phrase may be joined by a space or hyphen: 'light-headed' also matches "lightheaded"."""
    return r'[\s\-]+'.join(re.escape(word).replace(r'\-', r'[\s\-]?') for word in phrase.split())


@lru_cache(maxsize=16384)
def _compile_phrase(phrase):
    return re.compile(r'(?<!\w)(?:' + _flexible(phrase) + r')(?!\w)', re.I), 0


class _Vocabulary:
    """Rules indexed by the words they need, so a sentence only runs the few rules it can match."""

    def __init__(self, items):
        self.rules, self.by_needle, self.starts, self.symbols = [], {}, {}, []
        for concept, phrases, patterns in items:
            for phrase in phrases:
                if phrase:
                    self._add(concept, phrase, False, (frozenset({re.split(r'[\s\-]', phrase.strip())[0].lower()}),))
            for pattern in patterns:
                pieces = _STEP.split(pattern.strip())
                self._add(concept, pattern, True, tuple(frozenset(_needles(a)) for a in pieces[0::3]))

    def _add(self, concept, text, is_pattern, needles):
        number = len(self.rules)
        self.rules.append((concept, text, is_pattern, needles))
        for needle in needles[0]:
            self.by_needle.setdefault(needle, []).append(number)
        for group in needles:
            for needle in group:
                if len(needle) < 2 or not needle[:1].isalnum():
                    if needle not in self.symbols:
                        self.symbols.append(needle)
                else:
                    known = self.starts.setdefault(needle[:2], [])
                    if needle not in known:
                        known.append(needle)

    def candidates(self, lower):
        """Rules whose needed words all occur in the sentence, in vocabulary order."""
        present = {needle for needle in self.symbols if needle in lower}
        for start in _WORD_START.finditer(lower):
            position = start.start()
            for needle in self.starts.get(lower[position:position + 2], ()):
                if needle not in present and lower.startswith(needle, position):
                    present.add(needle)
        numbers = sorted({n for needle in present for n in self.by_needle.get(needle, ())})
        return [self.rules[n] for n in numbers if all(group & present for group in self.rules[n][3][1:])]


_WORD_START = re.compile(r'(?<!\w)\w')


@lru_cache(maxsize=64)
def _compile_vocabulary(items):
    return _Vocabulary(items)


def compile_vocabulary(mapping, patterns=None):
    patterns = patterns or {}
    keys = list(mapping) + [key for key in patterns if key not in mapping]
    return _compile_vocabulary(tuple((key, tuple(dict.fromkeys(mapping.get(key, ()))), tuple(dict.fromkeys(patterns.get(key, ())))) for key in keys))


# --- Sentences and sections -----------------------------------------------------
_SENTENCE = re.compile(r'(?<=[^\d\s])[.!?]+(?=\s|$)|(?<=\d)[.!?]+(?=\s+\D|\s*$)|[;\n]+')
_GLUED = [(re.compile(r'(?<=[a-z]{3})(?=[A-Z][a-z]{2})'), '. '),          # "cheeksBruising" (missing full stop)
          (re.compile(r'(?<=[a-z]{2})([.;,])(?=[A-Z][a-z])'), r'\1 '),        # "fever.No cough"
          (re.compile(r'\bnon[- ]insulin[- ]dependent', re.I), 'noninsulin-dependent')]
_CONTRAST = re.compile(r'\b(?:but(?!\s+(?:more|mainly|mostly|especially|particularly|also|primarily|worse|only))|however|although|though|yet|whereas)\b', re.I)
_NEW_SUBJECT = re.compile(r'(?:,\s*|\s+and\s+)(?=(?:patient|he|she|mother|father|reports|denies)\b)', re.I)
_SECTION = re.compile(
    r'^\W{0,3}(?P<name>family (?:medical )?history|family hx|fhx|fh'
    r'|past (?:medical |surgical |medical and surgical )?history|pmhx?|psh|medical history|past illnesses|comorbidit(?:y|ies)'
    r'|social history|personal(?: and social)? history|shx'
    r'|allerg(?:y|ies)|(?:current |home )?medications?|current meds|review of systems|ros'
    r'|chief complaint|cc|history of present illness|hpi|history|physical exam(?:ination)?|pe|objective|symptoms?)\s*(?P<mark>[:\-]|\bis\b|\bare\b|\bincludes?\b|\bof\b|\bwas\b)\s*', re.I)
_PRESENT_AGAIN = re.compile(r'\b(?:today|on (?:physical )?exam(?:ination)?|examination|vital signs?|temperature|presents?|presented|complain\w*|laboratory|x-?ray|ct scan|mri|ecg|ekg|ultrasound'
                            r'|(?:he|she|patient) (?:is|appears|reports|states|now|has had)|this (?:morning|evening|visit)|currently|now)\b', re.I)
_SECTION_KIND = [('family', re.compile(r'^(family|fhx|fh$)', re.I)), ('past', re.compile(r'^(past|pmh|psh|medical history|comorbid)', re.I)),
                 ('allergy', re.compile(r'^allerg', re.I)), ('medication', re.compile(r'(medications?|meds)$', re.I))]


def _section_kind(name):
    for kind, pattern in _SECTION_KIND:
        if pattern.search(name.strip()):
            return kind
    return 'present'


def _sentences(text):
    """(sentence, section) pairs. A section label covers the rest of its line."""
    for pattern, replacement in _GLUED:
        text = pattern.sub(replacement, text)
    for line in re.split(r'\n+', text):
        lasting = 'present'
        for piece in _SENTENCE.split(line):
            piece = piece.strip(' \t-•*') if piece.strip().startswith(('- ', '• ', '* ')) else piece.strip()
            if not piece:
                continue
            label = _SECTION.match(piece)
            if label:
                section = _section_kind(label['name'])
                lasting = section if label['mark'] in (':', '-') else 'present'
            else:
                if lasting != 'present' and _PRESENT_AGAIN.search(piece):
                    lasting = 'present'
                section = lasting
            for clause in _CONTRAST.split(piece):
                for part in _NEW_SUBJECT.split(clause):
                    part = part.strip()
                    if part:
                        yield part[:MAXIMUM_SENTENCE], section


# --- Negation ---------------------------------------------------------------------
_NEGATION = re.compile(
    r"\b(?:no|not|nor|denies|denied|deny|denying|negative for|negative|without|w/o|never|free of|absence of|lack of|lacks|absent|nil"
    r"|none of|unremarkable for|rules? out|ruled out|(?:did|does|do|has|have|had|is|was|were|are)n't|neither)"
    # Verbs that belong to the denial: "does not have", "not associated with", "denies having".
    r"(?:\s+(?:any|longer|been|have|had|having|has|reports?|reported|experienc\w*|develop\w*|notic\w*|noted?|complain\w*(?:\s+of)?"
    r"|associated(?:\s+with)?|accompanied(?:\s+by)?|accompanying|present(?:s|ed)?(?:\s+with)?|feel\w*|felt|shows?|reveals?|demonstrates?|with|known|obvious|apparent|significant|current|recent))*\b", re.I)
# Phrases that contain a negation word but do not deny the findings that follow.
_PSEUDO = re.compile(
    r"\b(?:not only|not just|not necessarily|not certain|cannot rule out|can't rule out|could not rule out|no doubt|no (?:feeling|sensation)(?! of)|no relief|no improvement|no change(?: in)?|no significant change|not from|(?:gram|coagulase|catalase|oxidase|rh|culture)[\s-]+negative"
    r"|not (?:been )?(?:relieved|improv\w*|respond\w*|resolv\w*|help\w*|better|compliant|adherent|taking|able)|did(?: not|n't) (?:improve|help|relieve|resolve|respond|work|seek|take|change|go away|get better|tolerate)"
    r"|(?:do|does)(?: not|n't) (?:improve|help|relieve|resolve|respond|change|go away|get better|radiate)"
    r"|no longer able|unable|no known(?: drug| food)? allerg\w*|no (?:drug |food )?allerg\w*|nkda|nka|not in (?:acute |cardiorespiratory |respiratory |any )?distress|no (?:acute |cardiorespiratory |respiratory )?distress"
    r"|no (?:other |significant |known |remarkable |contributory )?(?:past |previous |prior )?(?:medical|surgical|family) (?:history|problems|illness\w*)|no (?:known |other )?comorbidit\w*"
    r"|no (?:other )?(?:medications?|meds)|no (?:prior|previous) (?:consult\w*|treatment|episodes?|history)|not (?:sexually active|pregnant|married|working|sure)|no (?:recent )?travel|never (?:had|experienced) (?:this|similar|anything)(?: \w+){0,3}? before|never (?:had|experienced) (?:similar|such) \w+"
    r"|non[- ]?(?:smoker|alcoholic|drinker)|without (?:any )?(?:relief|improvement|help|warning|difficulty)|no (?:trauma|injury))\b", re.I)
_ALLERGY_STATEMENT = re.compile(r'\ballergic to\b', re.I)
# A denial does not reach past these.
_STOP = re.compile(
    r",\s*(?:the|his|her|this|it|he|she|patient)\b|\(\s*\+\s*\)|(?<!\w)\+(?=\s*\w)|:(?!\s*(?:no|none|negative|denies))|\b(?:except(?: for)?|aside from|apart from|other than|besides|only|with(?!out)|w/(?!o)|has(?! not|n't)|have(?! not|n't)|had(?! not|n't)|having|reports?|reported|reporting|complain(?:s|ed|ing|ts?)?|c/o|"
    r"presents?|presented|presenting|positive for|noted|notes|noticed|noticing|experienc\w+|developed|develops|developing|associated|accompanied|came in|comes in|admits?|feels?|felt|feeling|started|began|begins|"
    r"until|unless|beyond|and that|and (?:his|her|the|he|she|it|has|is|was)|that (?:could|would|might|may|can)|reveals?|revealed|shows?|showed|showing|demonstrates?|demonstrated|examination|now|today|currently|then|later|followed by|is (?:noted|found|present|seen|tender|swollen|elevated|positive)|are (?:noted|found|present|seen|positive)|"
    r"there (?:is|are|was|were)|who|which|because|since|due to|after|while|when)\b", re.I)
_AFTER_NEGATIVE = re.compile(r"^\s*(?:\(\s*-\s*\)|-(?=\s*(?:,|;|$))|[:=]\s*(?:no|none|negative|absent|denied|nil|\(-\))\b|\(\s*(?:negative|absent|none)\s*\)"
                             r"|(?:is |was |were |are |has been |have been )?(?:absent|denied|negative|not present|not noted|not seen|not appreciated|not elicited|not palpable|ruled out)\b)", re.I)
_AFTER_POSITIVE = re.compile(r'^\s*(?:\(\s*\+\s*\)|\+(?=\s*(?:,|;|$)))')
_SIGN = re.compile(r'\(\s*([+-])\s*\)|\[\s*([+-])\s*\]|(?<![\w)])(\+)(?=\s*[A-Za-z])')
_UNCERTAIN = re.compile(r"\b(?:possible|possibly|probable|probably|suspected|suspect|may have|might have|rule out|cannot rule out|r/o|t/c|to consider|concern for|concerning for|questionable|unsure|unclear whether)\b|\?(?=\w)", re.I)
_UNCERTAIN_STOP = re.compile(r'\b(?:with(?!out)|has|have|had|reports?|complains?|presents?|denies|no|because|since|as (?:he|she|the|his|her))\b|;', re.I)


# "No radiation of chest pain", "no blood in stool": the first noun is denied, not the second.
_TOPIC_ONLY = re.compile(r"^\s*(?:any |other |recent |significant |apparent |clear )*(?:radiation|relation(?:ship)?|association|correlation|changes?|alteration|variation|fluctuation|improvement|relief|worsening|aggravation|exacerbation"
                         r"|increase|decrease|limitation|recurrence|(?:blood|mucus|pus|bile)(?: (?:or|and) \w+)?|related|attribut\w+)\s+(?:of|in|between|with|to|from|on|over)\s+(?:the |his |her |this |these )?$", re.I)
_UNABLE_WITHOUT = re.compile(r"\b(?:unable|inability|cannot|can't|can not|could not|couldn't|not able)\b[^.;]*\bwithout\b[^.;]*$", re.I)
# Findings that describe what changes a complaint: "no change in the pain with respiration" denies them.
_MODIFIERS = {'pleuritic pain', 'pain worse with movement', 'pain worse on exertion', 'worse after eating', 'worse lying down', 'pain relieved by eating', 'pain relieved by defecation',
              'eased by antacids', 'pain relieved leaning forward', 'worse on coughing or straining', 'weakness worse with use', 'itch worse at night', 'pain after fatty meals', 'positional vertigo'}
_UNCHANGED = re.compile(r"\b(?:no|not|nor|without|never)\b[^.;,]{0,20}\b(?:change[sd]?|relat\w+|affected|alter\w*|vary|varies|variation|associat\w+|worse\w*|aggravat\w*|exacerbat\w*|reproduc\w*|increas\w*|depend\w*|influenced|triggered|provoked)\b[^.;]{0,60}$", re.I)
_REGION = r"(?:abdominal|chest|back|joint|pelvic|flank|epigastric|testicular|scrotal|perineal|calf|leg|arm|shoulder|neck|throat|ear|eye|facial|muscle|body|knee|hip|wrist|elbow|ankle|foot|hand|breast|anal|rectal|vaginal|retro-orbital|orbital|suprapubic|groin|jaw|gum|sinus|lumbar|thoracic)"
_LIST_DENIAL = re.compile(r"(?:^|[,;]|\s)\s*(?:no|denies|denied|without|negative for)\s+(?P<rest>.*)$", re.I)
_PLAIN_ADJECTIVE = re.compile(r"^(?:(?:any|obvious|significant|other|palpable|visible|associated|acute|marked|gross|focal|signs? of|evidence of|or|and|the)\s*)*$", re.I)


_PAIN_WORD = re.compile(r"pain|ache|aching|discomfort|cramp|tender|swell|swollen", re.I)
_REGION_LAST = re.compile(_REGION + r"\s*$", re.I)
_SEPARATOR = re.compile(r"[,;]|\b(?:and|or|no|with)\b", re.I)


_ADJECTIVE_OF_NEXT = re.compile(r"(?:swollen|tender|painful|sore|red|enlarged|inflamed)$", re.I)
_NEXT_PART = re.compile(r"\s+(?:glands?|nodes?|lymph|tonsils?|joints?|knees?|fingers?|ankles?|eyes?|throat|feet|foot|hands?|breasts?|liver|spleen|abdomen)\b", re.I)


def _crosses_items(sentence, start, between, spans):
    """True when a word pattern joined two separate items: "no trauma to the chest, no abdominal pain"."""
    if len(spans) < 2:
        return False
    # "pressure in the chest and abdominal pain": the pain belongs to the nearer region.
    if _PAIN_WORD.match(sentence, spans[-1][0]) and _REGION_LAST.search(between) and _SEPARATOR.search(between):
        return True
    # "bumps on the shins and swollen glands": the adjective belongs to the next part.
    if _ADJECTIVE_OF_NEXT.search(sentence[spans[-1][0]:spans[-1][1]]) and _NEXT_PART.match(sentence, spans[-1][1]) and _SEPARATOR.search(between):
        return True
    denial = _LIST_DENIAL.search(between)
    if not denial or not (re.search(r"[,;]", between[:denial.start('rest')]) or re.search(r"\bno\s", between, re.I)):
        return False
    if not _PLAIN_ADJECTIVE.match(denial['rest']):
        return True
    # "Abdomen soft, no tenderness" is one statement; "no chest trauma, no pain" is two.
    denials = list(_NEGATION.finditer(_PSEUDO.sub(lambda m: ' ' * len(m[0]), sentence[:start])))
    return bool(denials) and not _STOP.search(sentence[denials[-1].end():start])


_STOP_INSIDE = re.compile(r"\b(?:reveals?|revealed|shows?|showed|showing|demonstrates?|complains?|reports?|presents?|noted|but|however|there (?:is|are))\b", re.I)
_NEGATIVE_WORD = re.compile(r'(?:afebrile|anicteric|nonicteric|non-icteric|acyanotic)', re.I)  # words that deny by themselves


def _negated(sentence, start, end, between=''):
    before, after = sentence[:start], sentence[end:]
    if _NEGATIVE_WORD.match(sentence[start:end]):
        return True
    if _AFTER_NEGATIVE.match(after):
        return True
    if _AFTER_POSITIVE.match(after):
        return False
    if re.search(r'\b(?:non|un)[\s-]*$', before, re.I):
        return True
    signs = list(_SIGN.finditer(before))
    denials = list(_NEGATION.finditer(_PSEUDO.sub(lambda m: ' ' * len(m[0]), before)))
    if signs and (not denials or signs[-1].start() > denials[-1].start()):
        # A sign covers the list that follows it, until a new clause starts.
        if not re.search(r'\b(?:with(?!out)|but|reports?|complain\w*|denies|no)\b', before[signs[-1].end():], re.I):
            return (signs[-1][1] or signs[-1][2]) == '-'
    inside = list(_NEGATION.finditer(_PSEUDO.sub(lambda m: ' ' * len(m[0]), between))) if between else []
    if inside and not _STOP.search(between[inside[-1].end():]) and not _UNABLE_WITHOUT.search(before + between):
        return True
    if not denials:
        return False
    if _STOP_INSIDE.search(between) or _UNABLE_WITHOUT.search(before):
        return False
    return not _STOP.search(before[denials[-1].end():])


def _topic_of_denial(before):
    """"No blood in diarrhea" says nothing against the diarrhea."""
    denials = list(_NEGATION.finditer(before))
    return bool(denials) and bool(_TOPIC_ONLY.match(before[denials[-1].end():]))


_QUALIFIED_BEFORE = re.compile(r"\b(?:any other|other|further|additional|similar|current|new|more|associated|significant|radiating|recurrent|rebound|periodic|intermittent|persistent|constant|continuous|frequent|repeated|projectile|severe|massive|excessive|bilious|prolonged|chronic|sudden|localized|focal|generalized)\s+(?:\w+\s+)?$", re.I)
_QUALIFIED_AFTER = re.compile(r"^\s*(?:,?\s*(?:now|today|at present|presently|currently|at this time|at the moment|anymore|any more|elsewhere|otherwise|this time)\b|(?:at rest|on exertion|with|when|while|during|on|over|(?:in|from|of|at) (?:the |his |her |any )?(?:other|left|right|opposite)|radiat\w*|that|to liquids|to solids)\b)", re.I)


def _qualified(sentence, start, end):
    """'No other joint pain', 'no fever now', 'non-tender' narrow a finding; they do not contradict it."""
    return bool(_QUALIFIED_BEFORE.search(sentence[:start]) or _QUALIFIED_AFTER.match(sentence[end:]) or re.search(r"tender|\bother\b|elsewhere", sentence[start:end], re.I))


_ADVICE = re.compile(r"\b(?:return|come back|follow[- ]?up|consult|seek\w*|go to)\b[^.;]{0,40}\b(?:if|when|once|should)\b|\b(?:watch(?:ing)?(?: out)?|monitor(?:ing)?|observe|look out|screen(?:ed|ing)?) for\b"
                     r"|\bin case of\b|\badvised (?:about|on|regarding)\b|\bwarned (?:about|of)\b|\bvaccinated (?:against|for)\b|\bto (?:prevent|rule out)\b|\bprophylaxis (?:for|against)\b", re.I)


def _uncertain(before):
    if _ADVICE.search(before):
        return True
    hits = list(_UNCERTAIN.finditer(before))
    return bool(hits) and not _UNCERTAIN_STOP.search(before[hits[-1].end():])


# --- Timing -----------------------------------------------------------------------
_NUMBER = (r'(?:\d+(?:\.\d+)?(?:\s*(?:-|to|or)\s*\d+(?:\.\d+)?)?|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|several|few|a few|couple(?: of)?|a couple of|many|past|last)')
_UNIT = r'(?:minute|min|hour|hr|day|week|wk|month|mo|year|yr)s?'
_DURATION_HISTORY = re.compile(rf"\b(?:{_NUMBER}[\s-]*(?:{_UNIT})(?:'s?)?[\s-]*|long(?:-?standing)?\s+|short\s+|brief\s+)(?:long\s+)?(?:duration\s+)?(?:history|hx|h/o)\s*(?:of|with)?\b", re.I)
_ONGOING_AFTER = re.compile(rf'^[^.;]{{0,140}}?\b(?:for|x|since|over|during|lasting|of)\s+(?:about |almost |nearly |around |more than |the (?:past|last) )*{_NUMBER}\s*{_UNIT}\b|^[^.;]{{0,80}}?\bsince\b', re.I)
_PAST = re.compile(r'\b(?P<word>(?:past |previous |prior |remote |known )?(?:medical |surgical )?history of|hx of|h/o|previous(?:ly)?|prior|used to|in the past(?! (?:few|couple|several|many|\d|two|three|four|five|six|24|48|day|days|week|weeks|month|months|hour|hours|year))|years? ago|as a child|in childhood|during childhood|last year|resolved|childhood)\b', re.I)
_NEW_EVENT = re.compile(r'\b(?:presents?|presented|presenting|complain\w*|now|today|currently|came in|comes in|comes to|brought|admitted|this time|reports?|developed|develops|started|began|who has had|has had|have had|and has|and now)\b|;', re.I)
_PAST_AFTER = re.compile(r'^\s*(?:(?:has|have|had|which|that|is|was|were|already|completely|spontaneously|then|has since|have since)\s+)*(?:resolved|subsided|disappeared|went away|gone)\b'
                         r'|^\s*(?:last year|years? ago|\(resolved\)|in the past(?! (?:few|couple|several|many|\d|two|three|four|five|six|24|48|day|week|month|hour|year))|as a child|in childhood)', re.I)
_ENDED = re.compile(r'\b(?:resolved|subsided|disappeared|went away)\b', re.I)
_LONG_AGO = re.compile(rf'\b(?:{_NUMBER}\s*years?\s+(?:ago|back|prior)|in (?:19|20)\d\d|last year|as a child|in childhood|during childhood|in the past(?! (?:few|couple|several|many|\d|two|three|four|five|six|24|48|day|week|month|hour|year)))\b', re.I)
_STARTED = re.compile(r'\b(?:started|starting|began|beginning|onset|since|first noticed|for the past|for the last|over the past|over the last|progressive\w*|worsening|continu\w*|persist\w*|still)\b', re.I)


def _historical(sentence, start, end, section):
    if section == 'past':
        return True
    before, after = sentence[:start], sentence[end:]
    if _PAST_AFTER.match(after) and not _STARTED.search(before):
        return True
    masked = _DURATION_HISTORY.sub(lambda m: ' ' * len(m[0]), before)
    hits = [m for m in _PAST.finditer(masked)]
    while hits:
        hit = hits.pop()
        word, between = hit['word'].lower(), masked[hit.end():]
        if _NEW_EVENT.search(between):
            return False
        if word in ('previous', 'previously', 'prior'):
            if re.match(r'\s*(?:well|healthy|asymptomatic|normal|good|in good|to|and after)\b', between, re.I):
                continue
            return True
        if word == 'resolved':
            return bool(re.fullmatch(r'\s*', between))
        if word in ('years ago', 'year ago', 'last year', 'in the past', 'as a child', 'in childhood', 'during childhood', 'childhood'):
            if _STARTED.search(before) or re.search(r'[,;]', between):
                continue
            return True
        if 'history of' in word or word in ('hx of', 'h/o'):
            if re.match(r'\s*(?:chronic|recurrent|progressive|intermittent|worsening|episodic|increasing|persistent|repeated|frequent|on and off)\b', between, re.I) and not word.startswith(('past', 'previous', 'prior', 'remote', 'known')):
                continue
            if _ONGOING_AFTER.match(after) and not word.startswith(('past', 'previous', 'prior', 'remote', 'known')):
                continue
            # Reaches the list right after it: "history of asthma and hypertension, with fever" stops at "with".
            if re.search(r'\b(?:with(?!out)|and (?:has|is|presents|complains))\b', between, re.I) and not re.match(r'\s*(?:smoking|alcohol)', between, re.I):
                continue
            return True
        return True
    if _LONG_AGO.search(after[:40]) and not _STARTED.search(before) and not re.match(r'[^,.;]*,', after[:40]):
        return True
    return False


# --- Who --------------------------------------------------------------------------
_FAMILY = re.compile(r"\b(?:mother|father|sister|brother|siblings?|parents?|uncles?|aunts?|grandmother|grandfather|grandparents?|cousins?|family history|fhx|family member\w*|maternal|paternal)(?:'s)?\b", re.I)
_FAMILY_HAS = re.compile(r"^(?:'s)?\s*(?:\([^)]*\)\s*)?(?:and \w+ )?(?:also |both |all |at home |who |had a |has a )*(?:has|have|had|with|suffers?|suffered|died|deceased|diagnosed|developed|is(?: an?)?(?: known)?|was|were|takes|:|-|history|,? (?:at age|age)|positive for)\b", re.I)
_INFORMANT = re.compile(r'\b(?:noticed|noticing|noted|notes|observed|reports?|reported|says?|said|states?|stated|brought|found|thinks?|mentions?|mentioned|told|describes?|concerned|worried|witnessed|saw|complains? that)\b', re.I)
_PRONOUN = re.compile(r'\b(?:patient|pt|px|he|she|i)\b', re.I)
_FAMILY_BEFORE = re.compile(r'\b(?:family history|family hx|fhx|runs in (?:the|his|her) family)\b', re.I)
_FAMILY_AFTER = re.compile(r"^[^,.;]{0,25}\b(?:in|of) (?:his|her|the|their|my) (?:mother|father|sister|brother|siblings?|parents?|uncle|aunt|grandmother|grandfather|family|maternal \w+|paternal \w+)\b", re.I)


def _family(before, section, after=''):
    if section == 'family' or _FAMILY_BEFORE.search(before) or _FAMILY_AFTER.match(after):
        return not _NEW_EVENT.search(before[_FAMILY_BEFORE.search(before).end():]) if _FAMILY_BEFORE.search(before) and section != 'family' else True
    relatives = list(_FAMILY.finditer(before))
    if not relatives:
        return False
    last = relatives[-1]
    rest = before[last.end():]
    if re.search(r'\b(?:by|with|accompanied by|from|to)\s+(?:his|her|the|their|my|a)?\s*$', before[:last.start()], re.I):
        return False
    if not _FAMILY_HAS.match(rest) or _INFORMANT.search(rest[:30]) or re.match(r'\s*of (?:a |\d|two|three|four|five)', rest, re.I):
        return False
    return not _PRONOUN.search(rest)


# --- Extraction -------------------------------------------------------------------
def _mentions(sentence, vocabulary):
    """(concept, start, end, anchor spans) for every rule hit in one sentence."""
    by_concept = {}
    for concept, text, is_pattern, _ in vocabulary.candidates(sentence.lower()):
        regex, anchors = compile_pattern(text) if is_pattern else _compile_phrase(text)
        for match in regex.finditer(sentence):
            spans = [match.span(i) for i in range(1, (match.lastindex or 0) + 1) if match.group(i) is not None] if anchors else [match.span()]
            by_concept.setdefault(concept, []).append((match.start(), match.end(), tuple(sorted(spans or [match.span()]))))
    found = []
    for concept, hits in by_concept.items():
        hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
        kept = []
        for hit in hits:
            if not any(hit[0] < other[1] and other[0] < hit[1] for other in kept):
                kept.append(hit)
        found.extend((concept, *hit) for hit in kept)
    return found


TRIGGERS = {'worse on coughing or straining', 'leakage with cough or strain'}  # "when she coughs or sneezes" is not a cough
GENERIC_WORDS = {'pallor', 'swelling', 'rash', 'bleeding', 'itching', 'numbness', 'tremor', 'skin redness', 'skin warmth and tenderness', 'pus or abscess', 'dizziness', 'recurrent episodes', 'sudden onset', 'limb weakness', 'swollen lymph nodes', 'seizure'}


_TRIGGER_LIST = re.compile(r"(?:\s*(?:,\s*(?:and|or)?|and|or)\s*(?:\w+\s+){0,2}?(?:cough\w*|sneez\w*|laugh\w*|strain\w*|lifting|bending|bowel movements?|defecat\w*|movement|sitting|exercise|deep breath\w*))+", re.I)


def _trigger_spans(mentions, sentence):
    """The whole list after "when": "with coughing, laughing or sneezing"."""
    spans = []
    for concept, start, end, _ in mentions:
        if concept in TRIGGERS:
            more = _TRIGGER_LIST.match(sentence, end)
            spans.append((start, more.end() if more else end))
    return spans


def _drop_contained(mentions, sentence=''):
    """'swollen lymph nodes' should not also count as 'swelling'."""
    kept, triggers = [], _trigger_spans(mentions, sentence)
    for item in mentions:
        concept, start, end, spans = item
        inside = any(other is not item and other[0] != concept and (other[2] - other[1]) > (end - start)
                     and any(a <= start and end <= b and ((b - a) > (end - start) or (concept in GENERIC_WORDS and other[0] not in GENERIC_WORDS and concept not in ('recurrent episodes', 'sudden onset', 'seizure', 'swollen lymph nodes')))
                             for a, b in other[3]) for other in mentions)
        if not inside and concept not in TRIGGERS:
            inside = any(a <= start and end <= b for a, b in triggers)
        if not inside:
            kept.append(item)
    return kept


def extract_findings(text, symptoms_map=None, source='subjective', historical=False, patterns=None, drop_contained=False):
    """Retain each mention with its plain-text source sentence.

    Conflicting mentions remain visible but do not contribute to automatic
    matching. These English rules are limited; the clinician can correct them.
    """
    text = clean_text(text)
    vocabulary = compile_vocabulary(finding_map() if symptoms_map is None else symptoms_map, patterns)
    findings = []
    for sentence, section in _sentences(text):
        if section == 'allergy':
            continue
        mentions = _mentions(sentence, vocabulary)
        if drop_contained:
            mentions = _drop_contained(mentions, sentence)
        allergy = _ALLERGY_STATEMENT.search(sentence)
        read = []
        for concept, start, end, spans in mentions:
            if allergy and start > allergy.end():
                continue
            between = sentence[spans[0][1]:spans[-1][0]] if len(spans) > 1 else ''
            before = sentence[:start]
            if _crosses_items(sentence, start, between, spans):
                continue
            negated = _negated(sentence, start, end, between) or (concept in _MODIFIERS and bool(_UNCHANGED.search(sentence[:spans[-1][0]])))
            if negated and _topic_of_denial(before):
                continue
            read.append((concept, start, end, spans, between, before, 'uncertain' if _uncertain(before) else 'negated' if negated else 'affirmed'))
        for concept, start, end, spans, between, before, assertion in read:
            # "No blood in diarrhea": the inner word is part of what is denied, not denied itself.
            if assertion == 'negated' and any(other[6] == 'negated' and other[0] != concept and other[1] < start and end <= other[2] and not re.search(r'[,;]|\b(?:or|nor)\b', other[4]) for other in read):
                continue
            findings.append({
                'concept': concept, 'mention': sentence[start:end], 'assertion': assertion,
                **({'qualified': True} if assertion == 'negated' and _qualified(sentence, start, end) else {}),
                'temporality': 'historical' if historical or _ENDED.search(between) or _historical(sentence, start, end, section) else 'current',
                'experiencer': 'family' if _family(before, section, sentence[end:]) else 'patient',
                'source': source, 'sourceText': sentence, 'conflicting': False})
    return mark_conflicts(findings)


# --- Course of the illness -----------------------------------------------------------
_COURSE = re.compile(r"\b(?P<number>\d+(?:\.\d+)?|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|several|few|couple(?: of)?)"
                     r"(?:\s*(?:-|to|or)\s*(?P<upper>\d+|two|three|four|five|six))?[\s-]*(?P<unit>hour|hr|day|week|wk|month|mo|year|yr)s?\b", re.I)
_WORD_NUMBER = {'a': 1, 'an': 1, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'several': 4, 'few': 3, 'couple': 2, 'couple of': 2}
_UNIT_DAYS = {'hour': 1 / 24, 'hr': 1 / 24, 'day': 1, 'week': 7, 'wk': 7, 'month': 30, 'mo': 30, 'year': 365, 'yr': 365}
_NOT_COURSE = re.compile(r"\b(?:smok\w*|pack|cigarette\w*|drink\w*|alcohol|diagnos\w*|medicat\w*|taking|takes|took|treated|works?|worked|married|surgery|operation|menstru\w*|period|lmp|pregnan\w*|menopaus\w*|every|each|per|times|lasts?|lasted|lasting|apart|hypertens\w*|diabet\w*|widow\w*|retired|immigrat\w*|vaccin\w*|hospitali[sz]\w*|next|within|after)\b", re.I)
_ONSET = re.compile(r"\b(?:history|hx|duration|for|x|since|over|past|last|ago|started|began|onset|prior to (?:consult|admission|presentation)|ptc|pta|now|complain\w*|present\w*|progress\w*|worsen\w*|persistent|has had|have had|had been|has been)\b", re.I)


def illness_course(text):
    """('acute' | 'subacute' | 'chronic', source sentence) for the present complaint, or None.

    Uses the first stated duration of the complaint; durations of habits, treatments
    and past illnesses are ignored.
    """
    for sentence, section in _sentences(clean_text(text)):
        if section in ('past', 'family', 'allergy', 'medication'):
            continue
        if re.search(r'\b(?:this morning|last night|yesterday|today|tonight)\b', sentence, re.I) and re.search(r'\b(?:since|started|began|onset|sudden\w*|woke|awoke)\b', sentence, re.I):
            return 'acute', sentence
        for match in _COURSE.finditer(sentence):
            lead, tail = sentence[max(0, match.start() - 45):match.start()], sentence[match.end():match.end() + 60]
            if (_NOT_COURSE.search(lead[-28:]) or re.match(r'\s*(?:of age)\b|[\s-]*old\b', tail, re.I)
                    or re.search(r'\b(?:smok\w*|pack|cigarette\w*|alcohol|diagnos\w*|hypertens\w*|diabet\w*|apart|old)\b', tail[:28], re.I)):
                continue
            if not (_ONSET.search(lead) or _ONSET.search(tail[:40]) or re.match(r'\s+of\b', tail, re.I)):
                continue
            raw = (match['upper'] or match['number']).lower()
            number = _WORD_NUMBER.get(raw)
            if number is None:
                try:
                    number = float(raw)
                except ValueError:
                    continue
            days = number * _UNIT_DAYS[match['unit'].lower()]
            if days > 365 * 60:
                continue
            return ('acute' if days <= 14 else 'subacute' if days <= 60 else 'chronic'), sentence
    return None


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
