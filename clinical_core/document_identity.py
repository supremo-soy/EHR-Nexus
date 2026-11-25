"""Conservative source facts, never a patient assignment or interpreted date."""
import re

# Letters OCR swaps for one another. Vowels are never folded, so Maria and Mario stay two people.
_LOOKALIKE = str.maketrans({'l': 'i', '1': 'i', '|': 'i', '!': 'i', '0': 'o', '5': 's', '8': 'b', '2': 'z'})
_PATIENT_LABEL = re.compile(r'^\s*(?:pat[il1|]ent(?:\s+name)?|name\s+of\s+pat[il1|]ent)\s*[:=]\s*(.+)$', re.I)
_IDENTIFIER_LABEL = re.compile(r'^\s*(?:pat[il1|]ent\s*(?:id|number)|medical\s*record\s*(?:number|no\.?))\s*[:=]\s*(.+)$', re.I)
_DATE_LABEL = re.compile(r'^\s*(?:collected(?:\s*(?:at|date))?|reported(?:\s*(?:at|date))?|date)\s*[:=]\s*(.{1,50})$', re.I)
# The next printed field on the same line ends the name or number.
_NEXT_FIELD = re.compile(r'\t|\s{3,}|\s+(?=(?:age|sex|gender|dob|birth|date|phys[il1]c[il1]an|doctor|requesting|room|ward|mrn|case|hosp)\b)', re.I)


def _folded(value):
    return frozenset(token.translate(_LOOKALIKE) for token in re.findall(r"[^\W_]+", value.casefold()))


def _printed_identity(text):
    """Patient names and numbers by page, as sets of folded words, and date lines."""
    names, identifiers, dates, page = {}, {}, [], 1
    for line in str(text).splitlines():
        marker = re.fullmatch(r'--- Page (\d+) ---', line.strip())
        if marker:
            page = int(marker[1])
            continue
        for pattern, found in ((_PATIENT_LABEL, names), (_IDENTIFIER_LABEL, identifiers)):
            match = pattern.match(line)
            value = _folded(_NEXT_FIELD.split(match[1].strip())[0]) if match else None
            if value:
                found.setdefault(page, set()).add(value)
        match = _DATE_LABEL.match(line)
        if match:
            dates.append({'page': page, 'sourceText': match[1], 'interpretation': 'unverified-source-text'})
    return names, identifiers, dates


def _same_person(a, b):
    """Equal names, or the same names with a middle initial left out of one of them."""
    short, full = sorted((a, b), key=len)
    return a == b or (short < full and all(len(token) == 1 for token in full - short) and sum(len(token) > 1 for token in short) >= 2)


def _distinct(found, same):
    groups = []
    for value in (value for values in found.values() for value in values):
        if not any(same(value, other) for other in groups):
            groups.append(value)
    return groups


def source_identity(text, second_text=None):
    """Patient labels printed on the document, from one reading or from two independent readings of it.

    Different patients on one document must block verification, but one letter misread on one page must not. With two
    readings, a reading that found a label on every labeled page and saw a single patient settles it; otherwise any
    difference counts as several patients.
    """
    names, identifiers, dates = _printed_identity(text)
    readings = [(names, identifiers)]
    if second_text is not None:
        readings.append(_printed_identity(second_text)[:2])
    def several(kind, same):
        found = [reading[kind] for reading in readings]
        pages = set().union(*found)
        covering = [reading for reading in found if pages and pages <= set(reading)]
        if any(len(_distinct(reading, same)) <= 1 for reading in covering):
            return False
        # Also one label per reading, on different pages.
        together = {}
        for reading in found:
            for page, values in reading.items():
                together.setdefault(page, set()).update(values)
        return len(_distinct(together, same)) > 1
    exact = lambda a, b: a == b
    return {'schemaVersion':1,'automaticPatientAssignment':False,'patientLabelCount':len(_distinct(names,_same_person)),
            'patientIdentifierCount':len(_distinct(identifiers,exact)),'identityPages':sorted(set(names)|set(identifiers)),
            'multiplePatients':several(0,_same_person) or several(1,exact),'requiresSourceComparison':True,
            'dateCandidates':dates[:40], 'limitation':'Header detection is incomplete. Absence of multiple labels does not prove one patient or a matching identity.'}


_NAME_LABEL = re.compile(r'^\s*(?:patient(?:\s+name)?|name\s+of\s+patient|name)\s*[:=]\s*(.+)$', re.I)


def patient_name_labels(text):
    """Printed patient-name values, for exact matching against the assigned record."""
    labels = []
    for line in str(text).splitlines():
        match = _NAME_LABEL.match(line)
        if match:
            value = re.split(r'\t|\s{3,}', match[1].strip())[0]
            if value:
                labels.append(' '.join(value.split()))
    return labels[:20]


def name_tokens(text):
    return {token for token in re.findall(r"[^\W\d_]+(?:['-][^\W\d_]+)*", str(text).casefold()) if len(token) > 1}


def labels_match_patient(labels, patient):
    """True only when a printed name contains the record's first and last names."""
    first = name_tokens(patient.get('f_name') or '')
    last = name_tokens(patient.get('l_name') or '')
    if not first or not last:
        full = name_tokens(patient.get('name') or '')
        if len(full) < 2:
            return False
        required = full
    else:
        required = first | last
    return any(required <= name_tokens(label) for label in labels)
