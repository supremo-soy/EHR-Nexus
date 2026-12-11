"""Source-bound document drafts and clinician-reviewed PDF generation."""
from datetime import datetime, timedelta
from pathlib import Path
from io import BytesIO
from xml.sax.saxutils import escape
import base64
import hashlib
import json
import uuid
import re
from html.parser import HTMLParser
from flask import current_app
from firebase_admin import firestore
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter as letter_size
from services.clinical_contract import ClinicalError, CLINIC_TZ, atomic, read, canonical_patient_id, object_payload, text
from services.patient_identity import record_ids
from services.operations import bounded_rows
from services.consultation_history import history_date

def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()

def profile_fingerprint(profile):
    return fingerprint({key: profile.get(key) for key in ('name', 'prcNumber', 'license', 'signatureUrl')})

def plain_notes(value):
    raw = str(value)
    if not re.search(r'</?(?:p|div|br|span|strong|em|ul|ol|li)\b', raw, re.I): return raw
    class NotesParser(HTMLParser):
        def __init__(self): super().__init__(convert_charrefs=True); self.parts = []
        def handle_data(self, data): self.parts.append(data)
        def handle_starttag(self, tag, attrs):
            if tag in ('p', 'div', 'br', 'li'): self.parts.append('\n')
        def handle_endtag(self, tag):
            if tag in ('p', 'div', 'li'): self.parts.append('\n')
    parser = NotesParser(); parser.feed(raw)
    return ''.join(parser.parts).strip()

def load_source(db, row, kind, key, tx=None):
    collection = {'consultation': 'consultations', 'lab': 'laboratory'}.get(kind)
    if not collection or not isinstance(key, str) or not key or '/' in key: raise ClinicalError('Choose a valid source record')
    snap = read(db.collection(collection).document(key), tx)
    if not snap.exists: raise ClinicalError('Source record not found', 404)
    source = snap.to_dict()
    pid, patient = canonical_patient_id(db, source.get('patientId'), tx)
    request_pid, _ = canonical_patient_id(db, row.get('patientId'), tx)
    if pid != request_pid: raise ClinicalError('The source belongs to another patient', 403)
    if row.get('type') == 'Lab Report':
        if kind != 'lab' or source.get('state') != 'verified' or not source.get('biomarkers') or not source.get('reviewedBy') or not source.get('reviewedAt'):
            raise ClinicalError('Choose a verified lab report with reviewed observations')
        observations = source['biomarkers']
        lines = [f"{item.get('name', 'Observation')}: {item.get('value', '')} {item.get('unit') or ''}; source reference range: {item.get('referenceRange') or 'not recorded'}" for item in observations]
        content = {'observations': observations, 'reviewedAt': source.get('reviewedAt'), 'revision': source.get('revision'), 'date': source.get('reportedAt') or source.get('date')}
    else:
        if kind != 'consultation' or source.get('status') != 'Finalized': raise ClinicalError('Choose a finalized consultation')
        if row.get('type') in ('Medical Certificate', 'Referral Letter') and (not source.get('finalDiagnosis') or not source.get('finalizedAt') or source.get('finalizedBy') != source.get('doctorId')):
            raise ClinicalError('The source needs verified signing metadata and a recorded assessment')
        addenda = list(db.collection('consultations').document(key).collection('addenda').limit(101).stream(transaction=tx))
        if len(addenda) > 100: raise ClinicalError('Source addenda need administrative review', 503)
        amendments = sorted([item.to_dict() for item in addenda], key=lambda item: str(item.get('created_at') or ''))
        soap = source.get('soap') or {}
        lines = [f"Recorded assessment: {source.get('finalDiagnosis') or soap.get('assessment') or 'not recorded'}", f"Recorded plan: {soap.get('plan') or 'not recorded'}"]
        if row.get('type') == 'Medical Records':
            lines = [f"{label}: {soap.get(field) or 'not recorded'}" for field, label in [('subjective', 'Subjective'), ('objective', 'Objective'), ('assessment', 'Assessment'), ('plan', 'Plan')]]
            lines.append(f"Final assessment: {source.get('finalDiagnosis') or 'not recorded'}")
        lines += [f"Recorded addendum: {item.get('text') or ''}" for item in amendments]
        content = {'soap': soap, 'finalDiagnosis': source.get('finalDiagnosis'), 'date': source.get('encounterDate') or source.get('date'), 'finalizedAt': source.get('finalizedAt'), 'finalizedBy': source.get('finalizedBy'), 'doctorId': source.get('doctorId'), 'revision': source.get('revision'), 'addenda': amendments}
    raw_date = (source.get('reportedAt') or source.get('date')) if kind == 'lab' else (source.get('encounterDate') or source.get('date'))
    parsed = history_date(raw_date)
    day = parsed.date().isoformat() if parsed else 'Date not recorded'
    patient_name = patient.get('name') or ' '.join(str(patient.get(field) or '') for field in ('firstName', 'lastName')).strip() or 'Name not recorded'
    if patient_name in (pid, patient.get('uid'), row.get('patientId')): patient_name = 'Name not recorded'
    if patient_name == 'Name not recorded' and row.get('type') in ('Medical Certificate', 'Referral Letter'):
        raise ClinicalError('Record the patient name before generating a clinical letter')
    content['patientName'] = patient_name
    letter = {}
    if kind == 'lab':
        letter = {'sex': patient.get('gender') or patient.get('sex'), 'age': patient.get('age'), 'dob': patient.get('dob'), 'civilStatus': patient.get('civilStatus')}
    if kind == 'consultation':
        soap = source.get('soap') or {}
        letter = {'complaints': plain_notes(soap.get('subjective') or ''), 'diagnosis': source.get('finalDiagnosis') or soap.get('assessment') or '',
                  'plan': plain_notes(soap.get('plan') or ''), 'sex': patient.get('gender') or patient.get('sex'), 'age': patient.get('age'), 'dob': patient.get('dob'), 'civilStatus': patient.get('civilStatus')}
    return {'fingerprint': fingerprint(content), 'date': day, 'doctorId': source.get('doctorId') or (source.get('reviewedBy') if kind == 'lab' else None), 'lines': lines, 'patientName': patient_name, 'letter': letter,
            'observations': content.get('observations') or []}

def source_kind(document_type):
    return 'lab' if document_type == 'Lab Report' else 'consultation'


def _person(db, uid, names):
    """Display name for a user ID, read once per request."""
    if not isinstance(uid, str) or not uid or '/' in uid:
        return None
    if uid not in names:
        snap = db.collection('users').document(uid).get()
        names[uid] = (snap.to_dict() or {}).get('name') if snap.exists else None
    return names[uid]


def source_card(db, kind, key, source, data, names):
    """What tells one record apart from another in a list: tests, who uploaded and verified it, or the doctor."""
    card = {'id': key, 'type': kind, 'date': data['date'], 'doctorId': data.get('doctorId')}
    if kind == 'lab':
        tests = []
        for marker in source.get('biomarkers') or []:
            name = str(marker.get('name') or '').strip() if isinstance(marker, dict) else ''
            if name and name not in tests:
                tests.append(name)
        attachment = source.get('attachment') if isinstance(source.get('attachment'), dict) else {}
        reviewed = source.get('reviewedAt')
        card.update(label=source.get('test') or 'Verified lab report', tests=tests[:40], moreTests=max(0, len(tests) - 40),
                    uploadedBy={'Patient': 'Patient', 'Secretary': 'Clinic', 'Doctor': 'Clinic', 'Administrator': 'Clinic'}.get(source.get('uploaderRole')),
                    verifiedBy=_person(db, source.get('reviewedBy'), names),
                    verifiedAt=(reviewed.date().isoformat() if hasattr(reviewed, 'date') and callable(reviewed.date) else str(reviewed or '')[:10]) or None,
                    fileName=attachment.get('originalFilename') or source.get('filename'), fileUrl=source.get('fileUrl'))
    else:
        card.update(label='Finalized consultation', doctorName=_person(db, source.get('doctorId'), names))
    return card


PATIENT_CARD_FIELDS = ('id', 'type', 'date', 'label', 'tests', 'moreTests', 'verifiedBy', 'verifiedAt', 'doctorName')


def patient_card(card):
    """A patient choosing their own record needs no file paths or staff IDs."""
    return {key: card[key] for key in PATIENT_CARD_FIELDS if key in card}


def eligible_sources(db, row, requested_id=None):
    """Records this document type can be made from. The one the patient chose comes first."""
    aliases = record_ids(db, row['patientId'])
    kind = source_kind(row.get('type'))
    collection = 'laboratory' if kind == 'lab' else 'consultations'
    result, names, read_count = [], {}, 0
    for pid in sorted(aliases):
        for source in bounded_rows(db.collection(collection).where('patientId', '==', pid), 500):
            read_count += 1
            if read_count > 500: raise ClinicalError('Source history is too large for this selector. Use a manually reviewed document.', 503)
            try:
                data = load_source(db, row, kind, source.id)
            except ClinicalError as exc:
                if exc.status == 400: continue
                raise
            result.append(source_card(db, kind, source.id, source.to_dict(), data, names))
    result.sort(key=lambda item: (item['date'], item['id']), reverse=True)
    for item in result:
        item['requested'] = bool(requested_id) and item['id'] == requested_id
    result.sort(key=lambda item: not item['requested'])
    return result[:100]


def sources(db, actor, key):
    snap = db.collection('requests').document(key).get()
    if not snap.exists: raise ClinicalError('Request not found', 404)
    row = snap.to_dict()
    from services.clinic_registration import require_patient_reference
    require_patient_reference(db, actor, row.get('patientId'))
    if row.get('type') not in ('Medical Certificate', 'Referral Letter', 'Medical Records', 'Lab Report'):
        return []
    if actor['role'] not in ('Secretary', 'Administrator') and not (actor['role'] == 'Doctor' and row.get('assignedDoctorId') == actor['uid']):
        raise ClinicalError('You cannot prepare this request', 403)
    return eligible_sources(db, row, (row.get('requestedSource') or {}).get('id'))

def _age(letter):
    if letter.get('age') not in (None, ''):
        return letter['age']
    born = history_date(letter.get('dob')) if letter.get('dob') else None
    if not born:
        return None
    today = datetime.now(CLINIC_TZ).date(); born = born.date()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

def _short(value, limit=3000):
    """The doctor's own words, in full. A history longer than the limit ends at its last complete
    sentence, never mid-sentence: a signed certificate must not leave a phrase hanging."""
    value = str(value or '').strip()
    if len(value) <= limit:
        return value
    cut = value[:limit]
    end = max(cut.rfind('. '), cut.rfind('.' + chr(10)), cut.rfind('.' + chr(13)))
    return cut[:end + 1] if end > limit // 2 else cut.rsplit(' ', 1)[0] + '...'

def _signature_image(doctor, folder):
    signature = doctor.get('signatureUrl') or ''
    try:
        if signature.startswith('data:image/'):
            data = BytesIO(base64.b64decode(signature.split(',', 1)[1], validate=True))
        else:
            from services.uploads import filename_from_url
            path = folder / filename_from_url(signature)
            if path.is_symlink() or path.resolve().parent != folder: raise ValueError()
            data = str(path)
        return Image(data, width=130, height=45, kind='proportional')
    except Exception:
        raise ClinicalError('Your saved signature cannot be rendered. Update it in your profile.', 409)

def _flag(value, reference):
    """H or L when a number lies outside a "low - high", "<x" or ">x" range; blank when either cannot be read."""
    try:
        number = float(str(value).replace(',', '').strip())
    except ValueError:
        return ''
    limit = re.fullmatch(r'\s*([<>]=?|≤|≥)\s*(\d+(?:\.\d+)?)\s*', str(reference or ''))
    if limit:
        sign, bound = limit.group(1), float(limit.group(2))
        if sign in ('<', '<=', '≤'):
            return 'H' if number > bound or (sign == '<' and number == bound) else ''
        return 'L' if number < bound or (sign == '>' and number == bound) else ''
    found = re.fullmatch(r'\s*(-?\d+(?:\.\d+)?)\s*[-–]\s*(-?\d+(?:\.\d+)?)\s*', str(reference or ''))
    if not found: return ''
    low, high = float(found.group(1)), float(found.group(2))
    return 'H' if number > high else 'L' if number < low else ''

LAB_ROWS_PER_PAGE = 18
LAB_SECTIONS = [
    ('Hematology', re.compile(r'white blood|\bwbc\b|neutro|lympho|monocyte|eosino|basophil|red blood|\brbc\b|hemoglobin(?!\s*a1c)|\bhgb\b|hematocrit|\bhct\b|\bmcv\b|\bmchc?\b|\brdw\b|platelet|\bplt\b|\bmpv\b|segmenter|band cells|blood type|\besr\b', re.I)),
    ('Urinalysis', re.compile(r'urin|pus cells|epithelial|\bcasts?\b|crystals|specific gravity|bacteria|mucus threads|amorphous', re.I)),
]


def _lab_sections(observations):
    """[(heading, rows)] in report order: Hematology, Urinalysis, then Clinical chemistry for everything else."""
    groups = {}
    for item in observations:
        name = str(item.get('name') or '')
        heading = next((label for label, pattern in LAB_SECTIONS if pattern.search(name)), 'Clinical chemistry')
        groups.setdefault(heading, []).append(item)
    order = [label for label, _ in LAB_SECTIONS] + ['Clinical chemistry']
    return [(label, groups[label]) for label in order if label in groups]


def _lab_table(story, observations, legend=True):
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib import colors
    styles = getSampleStyleSheet()
    cell = styles['BodyText'].clone('labcell', fontSize=9, leading=11)
    bold = cell.clone('labbold', fontName='Helvetica-Bold')
    def p(value, style=cell): return Paragraph(escape(str(value if value not in (None, '') else '-')), style)
    rows = [[p(head, bold) for head in ('Test', 'Result', 'Flag', 'Unit', 'Reference range')]]
    flagged = []
    for item in observations:
        flag = _flag(item.get('value'), item.get('referenceRange'))
        if flag: flagged.append(len(rows))
        rows.append([p(plain_notes(item.get('name') or 'Observation')), p(item.get('value'), bold if flag else cell), Paragraph(flag, bold),
                     p(item.get('unit')), p(item.get('referenceRange') or 'Not recorded')])
    table = Table(rows, colWidths=[196, 64, 36, 84, 88], repeatRows=1)
    style = [('LINEBELOW', (0, 0), (-1, 0), 1, colors.black), ('LINEBELOW', (0, 1), (-1, -1), 0.25, colors.HexColor('#cbd5e1')),
             ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
             ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]
    story.append(table)
    table.setStyle(TableStyle(style))
    if legend:
        story.append(Spacer(1, 8))
        story.append(Paragraph('H = above the reference range, L = below it. Ranges are those printed on the source report.', cell))

def render_pdf(row, source, statement='', doctor=None, referred=None):
    from services.document_layout import letterhead, patient_line, patient_details, section, signature_block, divider, safe, STYLES
    name = f'document_{uuid.uuid4().hex}.pdf'
    folder = Path(current_app.config['UPLOAD_FOLDER']).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    clinic = current_app.config.get('CLINIC_DOCUMENT_INFO', {}) or {}
    clinical = row.get('type') in ('Medical Certificate', 'Referral Letter', 'Lab Report') and (row.get('type') != 'Lab Report' or bool(source.get('observations')))
    story = []
    today = datetime.now(CLINIC_TZ).strftime('%B %d, %Y').replace(' 0', ' ')
    if clinical:
        letter = source.get('letter') or {}
        author = doctor
        if author is None and source.get('doctorId'):
            try:
                author = firestore.client().collection('users').document(source['doctorId']).get().to_dict() or {}
            except Exception:
                author = {}
        letterhead(story, author or {}, clinic)
        if not doctor:
            story.append(Paragraph("DRAFT — for the doctor's review. Not valid until signed.", STYLES['note'])); story.append(Spacer(1, 6))
        referral = row['type'] == 'Referral Letter'
        details = patient_details(letter.get('sex'), _age(letter), letter.get('civilStatus'))
        if row['type'] == 'Lab Report':
            # A long report becomes one page per section, each a complete signed page.
            sections = _lab_sections(source['observations'])
            pages = [sections] if sum(len(rows) for _, rows in sections) <= LAB_ROWS_PER_PAGE else [[part] for part in sections]
            signature = _signature_image(doctor, folder) if doctor else None
            for number, page in enumerate(pages):
                if number:
                    from reportlab.platypus import PageBreak
                    story.append(PageBreak()); letterhead(story, author or {}, clinic)
                    if not doctor:
                        story.append(Paragraph("DRAFT — for the doctor's review. Not valid until signed.", STYLES['note'])); story.append(Spacer(1, 6))
                title = 'LABORATORY RESULTS' + (f' ({number + 1} of {len(pages)})' if len(pages) > 1 else '')
                story.append(Paragraph(title, STYLES['title'])); story.append(Spacer(1, 8))
                patient_line(story, source['patientName'], details, today, (f"Date of test: {source['date']}",))
                for heading, rows in page:
                    story.append(Spacer(1, 10)); story.append(Paragraph(safe(heading), STYLES['heading'])); story.append(Spacer(1, 4))
                    _lab_table(story, rows, legend=False)
                story.append(Spacer(1, 6)); story.append(Paragraph('H = above the reference range, L = below it. Ranges are those printed on the source report.', STYLES['meta']))
                if doctor and statement and number == len(pages) - 1:
                    story.append(Spacer(1, 6)); section(story, 'Remarks', statement)
                if doctor:
                    signature_block(story, _signature_image(doctor, folder) if number else signature, doctor)
            return _build(story, folder, name)
        if not referral:
            story.append(Paragraph('MEDICAL CERTIFICATE', STYLES['title'])); story.append(Spacer(1, 8))
        patient_line(story, source['patientName'], details, today)
        if referral:
            story.append(Spacer(1, 10)); story.append(Paragraph('Doctor Referral Form', STYLES['title']))
        story.append(Spacer(1, 4))
        if referral:
            # Referral form: Referred Doctor (name, specialty), Reason for Referring, optional Remarks.
            referred = referred or {}
            if doctor:
                lines = ([referred['doctor']] if referred.get('doctor') else []) + ['Specialty : ' + referred.get('specialty', '')]
                section(story, 'Referred Doctor', chr(10).join(lines))
            else:
                section(story, 'Referred Doctor', 'To be completed by the reviewing doctor.')
            section(story, 'Reason for Referring', _short(letter.get('complaints')))
            if doctor and statement:
                section(story, 'Remarks', statement)
        else:
            section(story, 'Complaints', _short(letter.get('complaints')))
            section(story, 'Diagnosis', _short(letter.get('diagnosis'), 300))
            if doctor:
                section(story, 'Recommendation', statement)
            else:
                section(story, 'Recorded Plan', _short(letter.get('plan')))
                section(story, 'Recommendation', 'To be completed by the reviewing doctor: certification wording, dates and instructions are not inferred from the record.')
        story.append(Spacer(1, 12)); story.append(Paragraph(f"Consultation date: {safe(source['date'])}", STYLES['meta']))
        if doctor:
            signature_block(story, _signature_image(doctor, folder), doctor)
    else:
        styles = getSampleStyleSheet()
        def paragraph(value, style='Normal'):
            story.append(Paragraph(escape(str(value)).replace('\n', '<br/>'), styles[style])); story.append(Spacer(1, 10))
        paragraph(clinic.get('name') or 'EHR Nexus', 'Title')
        paragraph(row['type'], 'Heading1')
        paragraph('Copy of verified/finalized records')
        paragraph(f"Patient: {source['patientName']}")
        paragraph(f"Source record date: {source['date']}")
        paragraph(f"Prepared: {datetime.now(CLINIC_TZ).strftime('%Y-%m-%d %H:%M')} (Asia/Manila)")
        if row['type'] == 'Lab Report' and source.get('observations'):
            _lab_table(story, source['observations'])
        else:
            for line in source['lines']: paragraph(plain_notes(line))
    return _build(story, folder, name)


def _build(story, folder, name):
    try:
        SimpleDocTemplate(str(folder / name), pagesize=letter_size, leftMargin=54, rightMargin=54, topMargin=48, bottomMargin=48).build(story)
    except Exception:
        (folder / name).unlink(missing_ok=True)
        raise ClinicalError('The document could not be rendered. No request state was changed.', 503)
    return name

def generate(db, actor, key, payload, final=False):
    data = object_payload(payload, {'expectedRevision', 'sourceType', 'sourceId', 'doctorId', 'statement', 'signedAcknowledged', 'expectedDraftDigest', 'expectedProfileFingerprint', 'referredSpecialty', 'referredDoctor'})
    snap = db.collection('requests').document(key).get()
    if not snap.exists: raise ClinicalError('Request not found', 404)
    row = snap.to_dict()
    from services.clinic_registration import require_patient_reference
    require_patient_reference(db, actor, row.get('patientId'))
    if row.get('type') not in ('Medical Certificate', 'Referral Letter', 'Medical Records', 'Lab Report'):
        raise ClinicalError('Use a manually reviewed document for this legacy request type')
    if isinstance(data.get('expectedRevision'), bool) or not isinstance(data.get('expectedRevision'), int) or data['expectedRevision'] != (row.get('revision') or 0):
        raise ClinicalError('Request changed. Reload before generating a document.', 409)
    source_ref = row.get('draftSource') or {}
    if final and 'expectedDraftDigest' in data and data['expectedDraftDigest']!=row.get('draftDigest'):
        raise ClinicalError('Prepared document changed. Reload and review it again.',409)
    if final:
        if actor['role'] != 'Doctor' or row.get('assignedDoctorId') != actor['uid'] or row.get('status') != 'Awaiting Doctor Approval':
            raise ClinicalError('Only the assigned doctor can finalize this draft', 403)
        kind, source_id = source_ref.get('type'), source_ref.get('id')
        if not source_id: raise ClinicalError('This request has no generated draft. Upload a signed final PDF instead.')
        referred = None
        if row.get('type') == 'Referral Letter':
            referred = {'specialty': text(data.get('referredSpecialty'), 'Referred specialty', True),
                        'doctor': text(data.get('referredDoctor') or '', 'Referred doctor', False)}
            if len(referred['specialty']) > 120 or len(referred['doctor']) > 150:
                raise ClinicalError('Referred doctor or specialty is too long')
            statement = text(data.get('statement') or '', 'Remarks', False)
        elif row.get('type') == 'Lab Report':
            statement = text(data.get('statement') or '', 'Remarks', False)
        else:
            statement = text(data.get('statement'), 'Clinician statement', True)
        if len(statement) > 6000: raise ClinicalError('Clinician statement must be 6,000 characters or fewer')
        if data.get('signedAcknowledged') is not True: raise ClinicalError('Confirm your clinical review before signing')
        profile = db.collection('users').document(actor['uid']).get().to_dict() or {}
        if 'expectedProfileFingerprint' in data and data['expectedProfileFingerprint']!=profile_fingerprint(profile):
            raise ClinicalError('Your signing profile changed. Reload before signing.',409)
        if profile.get('role') != 'Doctor' or not profile.get('name') or not profile.get('signatureUrl') or not (profile.get('prcNumber') or profile.get('license')):
            raise ClinicalError('Complete your doctor profile and saved signature first', 409)
        if not profile['signatureUrl'].startswith('data:image/'):
            from services.uploads import filename_from_url
            signature = db.collection('uploaded_files').document(filename_from_url(profile['signatureUrl'])).get()
            if not signature.exists or signature.to_dict().get('ownerId') != actor['uid']:
                raise ClinicalError('Update your saved signature with an image owned by your account.', 403)
            from services.upload_clearance import require_clean
            require_clean(db,filename_from_url(profile['signatureUrl']),metadata=signature.to_dict())
    else:
        if actor['role'] not in ('Secretary', 'Administrator') or row.get('status') != 'Processing':
            raise ClinicalError('Start processing before generating a draft', 403)
        kind, source_id, statement, profile, referred = data.get('sourceType'), data.get('sourceId'), '', None, None
    source = load_source(db, row, kind, source_id)
    if final and source['fingerprint'] != source_ref.get('fingerprint'):
        raise ClinicalError('Source record changed. Return the request for a new draft.', 409)
    if not final and row.get('type') in ('Medical Certificate', 'Referral Letter') and source.get('doctorId') != data.get('doctorId'):
        raise ClinicalError('Choose the doctor who finalized this consultation')
    filename = render_pdf(row, source, statement, profile, referred)
    url = '/api/v1/upload/' + filename
    from services.record_request_workflow import transition
    from services.upload_clearance import trusted_generated,bytes_at,folder,safe_path
    clearance=trusted_generated(bytes_at(safe_path(folder(),filename)),'requests/'+key)
    try:
        atomic(db, lambda tx: tx.create(db.collection('uploaded_files').document(filename), {
            'ownerId': actor['uid'], 'ownerRole': actor['role'], 'state': 'unattached', 'originalFilename': f'{row["type"]}.pdf',
            'created_at': firestore.SERVER_TIMESTAMP, 'expiresAt': datetime.now(CLINIC_TZ) + timedelta(days=7), 'contentType': 'application/pdf',**clearance}))
    except Exception:
        (Path(current_app.config['UPLOAD_FOLDER']).resolve() / filename).unlink(missing_ok=True)
        raise
    command = {'action': 'approve' if final else 'prepare', 'expectedRevision': data['expectedRevision'], 'fileUrl': url, 'fileName': f'{row["type"]}.pdf'}
    if final: command.update(signedAcknowledged=True, profileFingerprint=profile_fingerprint(profile), clinicianStatement=statement)
    else: command.update(doctorId=data.get('doctorId'), sourceType=kind, sourceId=source_id, sourceFingerprint=source['fingerprint'])
    if final and 'expectedDraftDigest' in data:command['expectedDraftDigest']=data['expectedDraftDigest']
    # A failed/stale transition leaves a protected unattached upload for normal expiry cleanup.
    return transition(db, actor, key, command)
