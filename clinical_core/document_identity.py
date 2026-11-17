"""Conservative source facts, never a patient assignment or interpreted date."""
import re

def source_identity(text):
    names,identifiers,dates=set(),set(),[]
    page=1;identity_pages=set()
    for line in str(text).splitlines():
        marker=re.fullmatch(r'--- Page (\d+) ---',line.strip())
        if marker:page=int(marker[1]);continue
        match=re.match(r'^\s*(?:patient(?:\s+name)?|name\s+of\s+patient)\s*[:=]\s*(.+)$',line,re.I)
        if match:
            names.add(' '.join(match[1].casefold().split()));identity_pages.add(page)
        match=re.match(r'^\s*(?:patient\s*(?:id|number)|medical\s*record\s*(?:number|no\.?))\s*[:=]\s*(.+)$',line,re.I)
        if match:identifiers.add(' '.join(match[1].casefold().split()));identity_pages.add(page)
        match=re.match(r'^\s*(?:collected(?:\s*(?:at|date))?|reported(?:\s*(?:at|date))?|date)\s*[:=]\s*(.{1,50})$',line,re.I)
        if match:dates.append({'page':page,'sourceText':match[1],'interpretation':'unverified-source-text'})
    return {'schemaVersion':1,'automaticPatientAssignment':False,'patientLabelCount':len(names),
            'patientIdentifierCount':len(identifiers),'identityPages':sorted(identity_pages),
            'multiplePatients':len(names)>1 or len(identifiers)>1,'requiresSourceComparison':True,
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
