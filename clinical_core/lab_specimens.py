"""Urinalysis, fecalysis, serology and blood-typing results for the document reader.

Names that mean different things in blood, urine and stool (RBC, glucose,
pus cells, color) are resolved only under a recognized section heading such as
URINALYSIS or FECALYSIS; without one the row is held back, never guessed.
Each qualitative result has a closed vocabulary: a reading inside it can be
accepted automatically when two OCR engines agree, anything else is shown to
the clinician. Requires clinician review before release.
"""
import re

NUMBER = r'(?:\d+(?:\.\d+)?|\.\d+)'


def alias_key(text):
    """Comparison key of a printed test name: letter case, spaces and hyphens do not matter."""
    return re.sub(r'[\s\u2010-\u2015-]+', '', text).casefold()


# --- Names -------------------------------------------------------------------
# Blood-specimen tests recognized anywhere (added to the reader's main table).
SEROLOGY_PANELS = [
    ('Dengue NS1 Antigen', ['dengue ns1 antigen', 'dengue ns1 ag', 'dengue ns1', 'ns1 antigen', 'ns1 ag', 'ns1']),
    ('Dengue IgM', ['dengue igm antibody', 'dengue igm', 'anti-dengue igm']),
    ('Dengue IgG', ['dengue igg antibody', 'dengue igg', 'anti-dengue igg']),
    ('Typhoid IgM', ['typhidot igm', 'typhoid igm', 'salmonella typhi igm', 's. typhi igm']),
    ('Typhoid IgG', ['typhidot igg', 'typhoid igg', 'salmonella typhi igg', 's. typhi igg']),
    ('Widal Typhi O', ['widal test o', 'widal o', 'salmonella typhi o', 's. typhi o', 'typhi o']),
    ('Widal Typhi H', ['widal test h', 'widal h', 'salmonella typhi h', 's. typhi h', 'typhi h']),
    ('Widal Paratyphi A', ['salmonella paratyphi a', 's. paratyphi a', 'paratyphi a', 'paratyphi ah']),
    ('Widal Paratyphi B', ['salmonella paratyphi b', 's. paratyphi b', 'paratyphi b', 'paratyphi bh']),
    ('Leptospira IgM', ['leptospira igm', 'lepto igm', 'leptospirosis igm', 'anti-leptospira igm']),
    ('HBsAg', ['hbsag screening', 'hbsag', 'hbs ag', 'hepatitis b surface antigen']),
    ('Anti-HCV', ['anti-hcv', 'anti hcv', 'hcv antibody', 'hepatitis c antibody']),
    ('HIV Screening', ['anti-hiv', 'hiv 1/2', 'hiv 1 & 2', 'hiv 1 and 2', 'hiv screening', 'hiv antibody', 'hiv']),
    ('RPR/VDRL', ['rpr', 'vdrl', 'syphilis screening']),
    ('Pregnancy Test (hCG)', ['urine pregnancy test', 'serum pregnancy test', 'pregnancy test', 'urine hcg', 'serum hcg', 'hcg']),
    ('Blood Type (ABO)', ['abo blood group', 'abo group', 'abo typing', 'blood typing', 'blood type', 'blood group', 'abo']),
    ('Rh Type', ['rh (d) typing', 'rh typing', 'rh factor', 'rh(d)', 'rh']),
]

URINE = {
    'Urine Color': ['color', 'colour'],
    'Urine Transparency': ['transparency', 'clarity', 'appearance'],
    'Urine pH': ['ph', 'reaction'],
    'Urine Specific Gravity': ['specific gravity', 'sp. gravity', 'sp gravity', 'sp. gr.', 'sg'],
    'Urine Protein': ['protein', 'proteins', 'albumin'],
    'Urine Glucose': ['glucose', 'sugar'],
    'Urine Ketones': ['ketones', 'ketone', 'acetone'],
    'Urine Bilirubin': ['bilirubin'],
    'Urine Urobilinogen': ['urobilinogen'],
    'Urine Blood': ['blood'],
    'Urine Nitrite': ['nitrite', 'nitrites'],
    'Urine Leukocyte Esterase': ['leukocyte esterase', 'leukocytes', 'leucocytes'],
    'Urine Pus Cells': ['pus cells', 'pus cell', 'wbc', 'wbc/pus cells', 'white blood cells'],
    'Urine RBC': ['rbc', 'red blood cells', 'red cells'],
    'Urine Epithelial Cells': ['epithelial cells', 'epithelial cell', 'squamous epithelial cells', 'squamous cells'],
    'Urine Bacteria': ['bacteria'],
    'Urine Mucus Threads': ['mucus threads', 'mucus thread', 'mucus'],
    'Urine Amorphous Urates': ['amorphous urates', 'a. urates'],
    'Urine Amorphous Phosphates': ['amorphous phosphates', 'a. phosphates'],
    'Urine Casts': ['casts'],
    'Urine Hyaline Casts': ['hyaline casts'],
    'Urine Granular Casts': ['granular casts'],
    'Urine Crystals': ['crystals'],
    'Urine Calcium Oxalate Crystals': ['calcium oxalate', 'ca oxalate'],
    'Urine Uric Acid Crystals': ['uric acid crystals'],
    'Urine Yeast Cells': ['yeast cells', 'yeast'],
}
STOOL = {
    'Stool Color': ['color', 'colour'],
    'Stool Consistency': ['consistency'],
    'Stool Pus Cells': ['pus cells', 'pus cell', 'wbc'],
    'Stool RBC': ['rbc', 'red blood cells'],
    'Stool Ova/Parasites': ['ova/parasites', 'ova/parasite', 'ova or parasites', 'ova and parasites', 'o&p', 'intestinal parasites',
                            'parasites', 'parasite', 'ova'],
    'Stool Occult Blood': ['fecal occult blood', 'occult blood', 'fobt'],
    'Stool Fat Globules': ['fat globules'],
    'Stool Bacteria': ['bacteria'],
    'Stool Yeast Cells': ['yeast cells', 'yeast'],
    'Stool Mucus': ['mucus'],
}
# Bare IgM/IgG lines under a test heading (for example "DENGUE DUO").
HEADED = {
    'dengue': {'Dengue NS1 Antigen': ['ns1'], 'Dengue IgM': ['igm'], 'Dengue IgG': ['igg']},
    'typhoid': {'Typhoid IgM': ['igm'], 'Typhoid IgG': ['igg']},
    'leptospira': {'Leptospira IgM': ['igm']},
}
# Names specific enough to resolve without a heading.
URINE_ONLY = {'transparency', 'specific gravity', 'sp. gravity', 'sp gravity', 'urobilinogen', 'nitrite', 'nitrites',
              'leukocyte esterase', 'ketones', 'ketone', 'mucus threads', 'mucus thread', 'amorphous urates',
              'amorphous phosphates', 'hyaline casts', 'granular casts', 'squamous epithelial cells', 'uric acid crystals'}
STOOL_ONLY = {'consistency', 'ova/parasites', 'ova/parasite', 'ova or parasites', 'ova and parasites', 'o&p',
              'intestinal parasites', 'fat globules', 'fecal occult blood', 'occult blood', 'fobt'}
# Names that need a heading; without one the row is held back with a reason.
NEEDS_HEADING = {'pus cells', 'pus cell', 'wbc/pus cells', 'epithelial cells', 'epithelial cell', 'yeast cells'}

SECTION_TABLES = {
    'urine': {alias_key(alias): name for name, aliases in URINE.items() for alias in aliases},
    'stool': {alias_key(alias): name for name, aliases in STOOL.items() for alias in aliases},
    **{key: {alias_key(alias): name for name, aliases in table.items() for alias in aliases} for key, table in HEADED.items()},
}
WITHOUT_HEADING = {alias_key(a): SECTION_TABLES[kind][alias_key(a)] for kind, names in (('urine', URINE_ONLY), ('stool', STOOL_ONLY)) for a in names}
_NEEDS_HEADING_KEYS = {alias_key(a) for a in NEEDS_HEADING}
# Blood tests that may legitimately appear under a urine/stool heading.
ALLOWED_UNDER_SPECIMEN = {'Pregnancy Test (hCG)'}
SPECIMEN_NAMES = set(SECTION_TABLES['urine'].values()) | set(SECTION_TABLES['stool'].values())
SECTION_ALIASES = {alias for table in (URINE, STOOL, *HEADED.values()) for aliases in table.values() for alias in aliases} | NEEDS_HEADING

SECTION_HEADERS = [
    ('urine', r'(?:routine\s+)?urinalysis|urine\s+(?:exam(?:ination)?|analysis|test|microscopy|chemistry)|'
              r'(?:physical|chemical|microscopic)\s+(?:exam(?:ination)?|findings)\s+of\s+urine'),
    ('stool', r'(?:routine\s+)?f(?:a)?ecalysis|(?:routine\s+)?stool\s+(?:exam(?:ination)?|analysis|test)|f(?:a)?ecal\s+(?:exam(?:ination)?|analysis)'),
    ('dengue', r'dengue\b.*'),
    ('typhoid', r'typh(?:idot|oid)\b.*'),
    ('leptospira', r'lepto(?:spira|spirosis)?\b.*'),
    ('blood', r'ha?ematology|complete\s+blood\s+count.*|cbc(?:\s+.*)?|(?:clinical|blood)\s+chemistry|chemistry|serology|immunology|'
              r'(?:special|routine)\s+chemistry|lipid\s+(?:profile|panel)|blood\s+typing\s+and\s+rh.*|(?:serum\s+)?electrolytes?|coagulation(?:\s+(?:studies|profile|tests?))?|'
              r'(?:liver|kidney|renal|thyroid)\s+function\s+tests?|(?:liver|kidney|renal|thyroid)\s+(?:profile|panel)|immunoassays?|immunochemistry|immunoserology|'
              r'tumou?r\s+markers?|cardiac\s+markers?|hormones?|endocrinology'),
]
_HEADER = [(kind, re.compile(r'^[\W_]*(?:' + pattern + r')[\W_]*$', re.I)) for kind, pattern in SECTION_HEADERS]
_SPECIMEN_LINE = re.compile(r'^\s*specimen(?:\s+type)?\s*[:=]\s*(urine|stool|feces|faeces|blood|serum|plasma)\b', re.I)
_HAS_RESULT = re.compile(r'\b(?:positive|negative|non-?reactive|reactive|detected|equivocal)\b|\(\s*[+-]\s*\)|(?<![A-Za-z])\d|\+', re.I)


def section_heading(line):
    """Section named by a heading line, or None."""
    specimen = _SPECIMEN_LINE.match(line)
    if specimen:
        word = specimen[1].lower()
        return 'urine' if word == 'urine' else 'stool' if word in ('stool', 'feces', 'faeces') else 'blood'
    if _HAS_RESULT.search(line):
        return None
    for kind, pattern in _HEADER:
        if pattern.match(line):
            return kind
    return None


def resolve(alias, section, global_names):
    """(canonical name or None, reason to hold back or None) for a matched name under a section."""
    key = alias_key(alias)
    table = SECTION_TABLES.get(section)
    if table and key in table:
        return table[key], None
    if section in ('urine', 'stool'):
        name = global_names.get(key)
        if name and name not in ALLOWED_UNDER_SPECIMEN and not name.startswith(('Urine ', '24-Hour Urine')):
            return None, f'Listed under a {section} heading; check which specimen this result is from.'
        return name, None
    if key in global_names:
        return global_names[key], None
    if key in WITHOUT_HEADING:
        return WITHOUT_HEADING[key], None
    if key in _NEEDS_HEADING_KEYS:
        return None, 'No urinalysis or fecalysis heading was found; check which specimen this result is from.'
    return None, None


# --- Result vocabularies -------------------------------------------------------
def _clean(text):
    return ' '.join(text.replace('–', '-').replace('—', '-').split()).casefold()


POSNEG = (r'non[\s-]?reactive|weakly\s+reactive|reactive|not\s+detected|detected|negative|positive|equivocal|indeterminate|invalid|'
          r'\(\s*-\s*\)|\(\s*\+\s*\)')
GRADE = r'trace|\+{1,4}(?![\w])|[1-4]\s*\+|\+\s*[1-4](?![\w.])|\(\s*\+{1,4}\s*\)'
COLOR = (r'(?:(?:light|pale|dark|deep|straw)\s+)?(?:yellow(?:ish)?|amber|red(?:dish)?|brown(?:ish)?|orange|green(?:ish)?|black|'
         r'yellowish\s+brown|reddish\s+brown)(?:\s+(?:yellow|brown))?|straw|colou?rless')
CLARITY = r'(?:(?:slightly|very|sl\.?)\s+)?(?:clear|hazy|turbid|cloudy)'
CONSISTENCY = r'(?:semi[\s-]?)?(?:formed|soft|loose|watery|mushy|mucoid|hard)'
AMOUNT = r'rare|few|moderate|many|abundant|occasional|plenty|none\s+seen|not\s+seen|none|tntc|too\s+numerous\s+to\s+count|loaded'
COUNT = r'\d+\s*[-–]\s*\d+|>\s*\d+|\d+(?![.\d])'
TITER = r'1\s*:\s*\d+'
NO_PARASITE = (r'no\s+(?:intestinal\s+)?(?:ova\s*(?:or|and|/)\s*parasites?|ova|parasites?|ova/parasites?)(?:\s+(?:seen|found|noted|observed))?|'
               r'none\s+seen|not\s+seen|none|negative')
BLOOD_TYPE = r'(?:AB|A|B|O)(?![\w])(?:\s*\(?\s*(?:rh\s*)?(?:positive|negative|pos|neg|\+|-)\s*\)?)?'


def _normal_posneg(text):
    text = _clean(text)
    return {'(-)': 'negative', '( - )': 'negative', '(+)': 'positive', '( + )': 'positive', 'nonreactive': 'non-reactive',
            'non reactive': 'non-reactive'}.get(text.replace(' ', '') if text.startswith('(') else text, text)


def _normal_grade(text):
    text = _clean(text).replace(' ', '').strip('()')
    if text == 'trace':
        return 'trace'
    if set(text) == {'+'}:
        return f'{len(text)}+'
    if re.fullmatch(r'\+[1-4]', text):
        return text[1] + '+'
    return text


def _normal_count(text):
    text = _clean(text).replace(' ', '')
    return {'toonumeroustocount': 'TNTC', 'tntc': 'TNTC', 'noneseen': 'none seen', 'notseen': 'none seen'}.get(text, text)


def _normal_type(text):
    match = re.match(r'(AB|A|B|O)(.*)', text.strip(), re.I)
    group, rh = match[1].upper(), match[2].lower()
    if re.search(r'pos|\+', rh):
        return f'{group} positive'
    if re.search(r'neg|-', rh):
        return f'{group} negative'
    return group


def _normal_rh(text):
    text = _clean(text)
    return 'positive' if text in ('+', 'pos', 'positive', '(+)') else 'negative' if text in ('-', 'neg', 'negative', '(-)') else text


ACCEPTED_POSNEG = {'negative', 'positive', 'non-reactive', 'reactive', 'not detected', 'detected'}
ACCEPTED_GRADE = ACCEPTED_POSNEG | {'trace', '1+', '2+', '3+', '4+'}
ACCEPTED_AMOUNT = {'rare', 'few', 'moderate', 'many', 'abundant', 'occasional', 'plenty', 'none', 'none seen', 'tntc', 'loaded'}


def _count_ok(value):
    value = str(value)
    if value.casefold() in ACCEPTED_AMOUNT or re.fullmatch(r'>\d+|\d+', value):
        return True
    bounds = re.fullmatch(r'(\d+)-(\d+)', value)
    return bool(bounds) and int(bounds[1]) <= int(bounds[2])


def _number_between(low, high):
    def check(value):
        return isinstance(value, (int, float)) and low <= value <= high
    return check


class Spec:
    def __init__(self, pattern, normal, accept, numeric=False):
        self.pattern = re.compile(r'^\s*(?P<value>' + pattern + r')(?![\w])', re.I)
        self.normal, self.accept, self.numeric = normal, accept, numeric

    def read(self, text):
        """(normalized value, characters consumed) or None."""
        match = self.pattern.match(text)
        if not match:
            return None
        raw = match['value']
        value = float(raw) if self.numeric else self.normal(raw)
        return value, match.end()


def _in(values):
    return lambda value: str(value).casefold() in values


SERO = Spec(POSNEG, _normal_posneg, _in(ACCEPTED_POSNEG))
DIPSTICK = Spec(POSNEG + '|' + GRADE, lambda t: _normal_grade(t) if re.fullmatch(GRADE, t.strip(), re.I) else _normal_posneg(t),
                _in(ACCEPTED_GRADE))
MICROSCOPY = Spec(COUNT + '|' + AMOUNT + '|' + GRADE, _normal_count, _count_ok)
AMOUNT_SPEC = Spec(AMOUNT + '|' + GRADE + '|' + COUNT,
                   lambda t: _normal_grade(t) if re.fullmatch(GRADE, t.strip(), re.I) else _normal_count(t),
                   lambda v: _count_ok(v) or str(v) in ('1+', '2+', '3+', '4+'))
TITER_SPEC = Spec(TITER + '|' + POSNEG, lambda t: re.sub(r'\s+', '', t) if ':' in t else _normal_posneg(t),
                  lambda v: bool(re.fullmatch(r'1:\d+', str(v))) or str(v).casefold() in ACCEPTED_POSNEG)
QUALITATIVE = {
    **{name: SERO for name in ('Dengue NS1 Antigen', 'Dengue IgM', 'Dengue IgG', 'Typhoid IgM', 'Typhoid IgG', 'Leptospira IgM',
                               'HBsAg', 'Anti-HCV', 'HIV Screening', 'Pregnancy Test (hCG)', 'Stool Occult Blood', 'Anti-HBs', 'HBeAg', 'Anti-HBe',
                               'Anti-HBc', 'Anti-HBc IgM', 'Anti-HAV IgM', 'SARS-CoV-2 Antigen', 'H. pylori Antigen')},
    **{name: TITER_SPEC for name in ('Widal Typhi O', 'Widal Typhi H', 'Widal Paratyphi A', 'Widal Paratyphi B', 'RPR/VDRL',
                                     'Antinuclear Antibody (ANA)')},
    'Blood Type (ABO)': Spec(BLOOD_TYPE, _normal_type, lambda v: bool(re.fullmatch(r'(AB|A|B|O)( positive| negative)?', str(v)))),
    'Rh Type': Spec(r'positive|negative|pos|neg|\(\s*[+-]\s*\)|\+|-', _normal_rh, _in({'positive', 'negative'})),
    'Urine Color': Spec(COLOR, _clean, lambda v: True), 'Stool Color': Spec(COLOR, _clean, lambda v: True),
    'Urine Transparency': Spec(CLARITY, lambda t: _clean(t).replace('sl.', 'slightly').replace('sl ', 'slightly '), lambda v: True),
    'Stool Consistency': Spec(CONSISTENCY, _clean, lambda v: True),
    'Urine pH': Spec(NUMBER, None, _number_between(4.5, 9.0), numeric=True),
    'Urine Specific Gravity': Spec(r'1\.0[0-4]\d{0,2}', None, _number_between(1.000, 1.040), numeric=True),
    **{name: DIPSTICK for name in ('Urine Protein', 'Urine Glucose', 'Urine Ketones', 'Urine Bilirubin', 'Urine Blood', 'Urine Nitrite',
                                   'Urine Leukocyte Esterase')},
    'Urine Urobilinogen': Spec(r'normal|' + POSNEG + '|' + GRADE + '|' + NUMBER, lambda t: _normal_grade(t) if re.fullmatch(GRADE, t.strip(), re.I) else _clean(t),
                               lambda v: str(v).casefold() in ACCEPTED_GRADE | {'normal'} or bool(re.fullmatch(NUMBER, str(v)))),
    **{name: MICROSCOPY for name in ('Urine Pus Cells', 'Urine RBC', 'Stool Pus Cells', 'Stool RBC', 'Urine Casts', 'Urine Hyaline Casts',
                                     'Urine Granular Casts')},
    **{name: AMOUNT_SPEC for name in ('Urine Epithelial Cells', 'Urine Bacteria', 'Urine Mucus Threads', 'Urine Amorphous Urates',
                                      'Urine Amorphous Phosphates', 'Urine Crystals', 'Urine Calcium Oxalate Crystals',
                                      'Urine Uric Acid Crystals', 'Urine Yeast Cells', 'Stool Bacteria', 'Stool Yeast Cells',
                                      'Stool Mucus', 'Stool Fat Globules')},
    'Stool Ova/Parasites': Spec(NO_PARASITE, lambda t: 'none seen' if not re.fullmatch(r'negative', t.strip(), re.I) else 'negative',
                                _in({'none seen', 'negative'})),
}
# Results always shown to a clinician, whatever the reading.
ALWAYS_REVIEW = {'HIV Screening': 'HIV results are always reviewed by the doctor (confirmatory testing and counselling).'}
MICROSCOPY_UNITS = {'/hpf', '/lpf'}

# CBC differential printed as a fraction of 1 with no unit (for example 0.65 with range 0.50-0.70).
DIFFERENTIAL = {'Neutrophils', 'Lymphocytes', 'Monocytes', 'Eosinophils', 'Basophils', 'Stabs', 'Blasts', 'Promyelocytes',
                'Myelocytes', 'Metamyelocytes', 'Atypical Mononuclear Cells'}

# --- Conventional and SI results printed on one row --------------------------
# value_in_second_unit = value_in_first_unit * factor; both directions are checked.
CONVERSIONS = {
    ('Glucose', 'mg/dl', 'mmol/l'): 1 / 18.016, ('Fasting Blood Glucose', 'mg/dl', 'mmol/l'): 1 / 18.016,
    ('Total Cholesterol', 'mg/dl', 'mmol/l'): 1 / 38.67, ('High-Density Lipoprotein (HDL)', 'mg/dl', 'mmol/l'): 1 / 38.67,
    ('Low-Density Lipoprotein (LDL)', 'mg/dl', 'mmol/l'): 1 / 38.67, ('Triglycerides', 'mg/dl', 'mmol/l'): 1 / 88.57,
    ('Serum Creatinine', 'mg/dl', 'umol/l'): 88.4, ('Uric Acid', 'mg/dl', 'umol/l'): 59.48,
    ('Blood Urea Nitrogen (BUN)', 'mg/dl', 'mmol/l'): 0.357, ('Calcium', 'mg/dl', 'mmol/l'): 1 / 4.008,
    ('Hemoglobin (Hgb)', 'g/dl', 'g/l'): 10.0, ('Sodium (Na+)', 'meq/l', 'mmol/l'): 1.0, ('Potassium (K+)', 'meq/l', 'mmol/l'): 1.0,
    ('Chloride', 'meq/l', 'mmol/l'): 1.0,
    ('VLDL Cholesterol', 'mg/dl', 'mmol/l'): 1 / 38.67, ('Non-HDL Cholesterol', 'mg/dl', 'mmol/l'): 1 / 38.67, ('2-Hour Glucose', 'mg/dl', 'mmol/l'): 1 / 18.016,
    ('Total Bilirubin', 'mg/dl', 'umol/l'): 17.1, ('Direct Bilirubin', 'mg/dl', 'umol/l'): 17.1, ('Indirect Bilirubin', 'mg/dl', 'umol/l'): 17.1,
    ('Total Protein', 'g/dl', 'g/l'): 10.0, ('Albumin', 'g/dl', 'g/l'): 10.0, ('Globulin', 'g/dl', 'g/l'): 10.0,
    ('Phosphorus', 'mg/dl', 'mmol/l'): 1 / 3.097, ('Magnesium', 'mg/dl', 'mmol/l'): 1 / 2.431, ('Ionized Calcium', 'mg/dl', 'mmol/l'): 1 / 4.008,
    ('Mean Corpuscular Hemoglobin Concentration (MCHC)', 'g/dl', 'g/l'): 10.0,
}


def conversion_agrees(name, first, first_unit, second, second_unit, unit_key):
    """True if the two printed results are the same measurement in two units; None if no factor is known."""
    a, b = unit_key(first_unit), unit_key(second_unit)
    factor = CONVERSIONS.get((name, a, b))
    if factor is None and CONVERSIONS.get((name, b, a)):
        factor = 1 / CONVERSIONS[(name, b, a)]
    if factor is None:
        return None
    decimals = len(str(second).split('.')[1]) if '.' in str(second) else 0
    tolerance = max(abs(second) * 0.025, 0.6 * 10 ** -decimals)
    return abs(first * factor - second) <= tolerance


# --- Reports with previous results in dated columns ---------------------------
_MONTHS = {m: i for i, m in enumerate(('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'), 1)}
DATE = re.compile(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b|\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b|'
                  r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2}),?\s+(\d{2,4})\b', re.I)
_COLUMN_WORDS = re.compile(r'\b(?:tests?|examinations?|parameters?|analytes?|reference|normal\s+values?|units?|results?)\b', re.I)
_NOT_COLUMNS = re.compile(r'collect|releas|receiv|birth|request|print|admi|date\s+of|dob\b', re.I)


def _valid(y, m, d):
    import datetime
    try:
        return datetime.date(y if y > 99 else 2000 + y, m, d)
    except ValueError:
        return None


def dated_columns(line):
    """For a table header with result columns per date: (count, index of the latest or None, start of the columns)."""
    if not _COLUMN_WORDS.search(line) or _NOT_COLUMNS.search(line):
        return None
    previous = re.search(r'\b(?:previous|prev\.?|old)\b', line, re.I)
    current = re.search(r'\b(?:current|present|latest|recent|today)\b', line, re.I)
    if previous and current:
        return 2, 0 if current.start() < previous.start() else 1, min(current.start(), previous.start())
    dates = list(DATE.finditer(line))
    if len(dates) < 2:
        return None
    readings = {'mdy': [], 'dmy': []}
    for match in dates:
        if match[1]:
            value = _valid(int(match[1]), int(match[2]), int(match[3]))
            readings['mdy'].append(value); readings['dmy'].append(value)
        elif match[4]:
            readings['mdy'].append(_valid(int(match[6]), int(match[4]), int(match[5])))
            readings['dmy'].append(_valid(int(match[6]), int(match[5]), int(match[4])))
        else:
            value = _valid(int(match[9]), _MONTHS[match[7][:3].lower()], int(match[8]))
            readings['mdy'].append(value); readings['dmy'].append(value)
    latest = {max(range(len(values)), key=lambda i: values[i]) for values in readings.values()
              if all(values) and len(set(values)) == len(values)}
    return len(dates), (latest.pop() if len(latest) == 1 else None), dates[0].start()
