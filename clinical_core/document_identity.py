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
