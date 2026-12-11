"""Laboratory Request PDF, in the same letterhead as the clinic's other documents.

The document is built on request from the signed lab orders of one visit (or one
independent order); nothing is stored, so it always matches the current orders.

Layout: letterhead; title with request number and date; a patient box (name, birth
date, sex and age, address); the clinical impression and recent verified results
when the doctor chose to print them; the tests grouped by laboratory section; one
patient-preparation box; the signature; a short note for the patient.
"""
from datetime import date
import hashlib
from io import BytesIO
from pathlib import Path
import re

from flask import current_app
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter as letter_size
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.clinical_contract import ClinicalError, patient_view

# Common patient preparation notes. The doctor confirms these clinically; unlisted
# tests simply have no note.
PREPARATION = [
    (r'\bogtt\b|oral glucose tolerance', '8 to 10 hours fasting required; the test takes about 2 hours'),
    (r'\bfbs\b|fasting blood sugar|fasting (plasma |blood )?glucose', '8 to 10 hours fasting required'),
    (r'lipid|cholesterol|triglyceride', '10 to 12 hours fasting required'),
    (r'urinalysis|\burine\b', 'Midstream clean-catch sample, preferably the first morning urine'),
    (r'fecalysis|\bstool\b', 'Fresh stool sample in a clean container'),
]
# Fasting tests, with the hours each needs; one combined instruction uses the longest.
FASTING = [
    (r'lipid|cholesterol|triglyceride', (10, 12)),
    (r'\bogtt\b|oral glucose tolerance', (8, 10)),
    (r'\bfbs\b|fasting blood sugar|fasting (plasma |blood )?glucose', (8, 10)),
]
# Laboratory sections, in the order a Philippine lab request lists them.
SECTIONS = [
    ('Hematology', r'\bcbc\b|complete blood|platelet|hemoglobin|hematocrit|\besr\b|blood typ|peripheral smear|'
                   r'prothrombin|\bpt\b|\baptt\b|\bptt\b|clotting|bleeding time|reticulocyte'),
    ('Clinical chemistry', r'\bfbs\b|\brbs\b|glucose|blood sugar|\bogtt\b|hba1c|\ba1c\b|lipid|cholesterol|triglyceride|'
                           r'\bhdl\b|\bldl\b|creatinine|\bbun\b|urea|uric acid|sgpt|sgot|\balt\b|\bast\b|alkaline phosphatase|'
                           r'bilirubin|albumin|protein|sodium|potassium|chloride|electrolyte|calcium|magnesium|amylase|lipase|egfr'),
    ('Clinical microscopy', r'urinalysis|\burine\b|fecalysis|\bstool\b|pregnancy test|occult blood'),
    ('Serology and immunology', r'dengue|\bns1\b|\bigg\b|\bigm\b|hbsag|anti-hbs|\bhiv\b|syphilis|\brpr\b|vdrl|typhidot|widal|'
                                r'\bcrp\b|rheumatoid|leptospir|\btsh\b|\bft4\b|\bft3\b|thyroid|\bpsa\b|troponin'),
    ('Microbiology', r'culture|gram stain|\bafb\b|sputum|genexpert|xpert|\bkoh\b'),
    ('Imaging and other tests', r'x-ray|xray|ultrasound|\butz\b|\becg\b|\bekg\b|ct scan|\bmri\b|2d echo'),
]
# Which earlier results to show for each requested test (test pattern -> result-name pattern).
RESULT_MATCH = [
    (r'\bcbc\b|complete blood', r'hemoglobin|hematocrit|\bwbc\b|white blood|platelet|\brbc\b|red blood|neutrophil|lymphocyte'),
    (r'platelet', r'platelet'),
    (r'hemoglobin', r'hemoglobin'),
    (r'\bfbs\b|\brbs\b|glucose|blood sugar|\bogtt\b', r'glucose|\bfbs\b|\brbs\b|blood sugar'),
    (r'hba1c|\ba1c\b', r'hba1c|\ba1c\b'),
    (r'lipid|cholesterol', r'cholesterol|triglyceride|\bhdl\b|\bldl\b'),
    (r'triglyceride', r'triglyceride'),
    (r'creatinine|kidney|renal', r'creatinine|egfr'),
    (r'\bbun\b|urea', r'\bbun\b|urea'),
    (r'uric acid', r'uric acid'),
    (r'sgpt|\balt\b|liver', r'sgpt|\balt\b'),
    (r'sgot|\bast\b|liver', r'sgot|\bast\b'),
    (r'sodium|electrolyte', r'sodium'),
    (r'potassium|electrolyte', r'potassium'),
]
MAX_RESULT_ROWS = 15
LINE = colors.HexColor('#9ca3af')
SHADE = colors.HexColor('#f3f4f6')


def preparation(test):
    name = str(test or '').lower()
    return next((note for pattern, note in PREPARATION if re.search(pattern, name)), '')


def preparation_notes(tests):
    """One list of instructions for the whole request; fasting is merged into one line."""
    names = [str(test or '') for test in tests]
    notes = []
    fasting = [(name, hours) for name in names for pattern, hours in FASTING if re.search(pattern, name.lower())]
    if fasting:
        low, high = max(hours for _, hours in fasting)
        covered = list(dict.fromkeys(name for name, _ in fasting))
        notes.append(f'Fast {low} to {high} hours before the blood test (for: {", ".join(covered)}).')
        if any(re.search(r'\bogtt\b|oral glucose tolerance', name.lower()) for name in names):
            notes.append('The oral glucose tolerance test takes about 2 hours.')
    for pattern, note in PREPARATION[3:]:
        matched = [name for name in names if re.search(pattern, name.lower())]
        if matched:
            notes.append(f'{note} (for: {", ".join(dict.fromkeys(matched))}).')
    return notes


def lab_section(test):
    name = str(test or '').lower()
    return next((section for section, pattern in SECTIONS if re.search(pattern, name)), 'Other tests')


def grouped(tests):
    order = [section for section, _ in SECTIONS] + ['Other tests']
    groups = {}
    for row in tests:
        groups.setdefault(lab_section(row.get('details')), []).append(row)
    return [(section, groups[section]) for section in order if section in groups]


def request_number(order):
    """A short, stable reference for the request (one per visit)."""
    source = order.get('consultationId') or order.get('id') or order.get('details') or ''
    return 'LR-' + hashlib.sha256(str(source).encode()).hexdigest()[:8].upper()


def long_date(value):
    try:
        return date.fromisoformat(str(value or '')[:10]).strftime('%B %d, %Y').replace(' 0', ' ')
    except ValueError:
        return str(value or '')


def impression_text(value):
    """The signed final diagnosis, with '[ICD-10: X]' shown as '(ICD-10 X)'."""
    text = re.sub(r'\[ICD-10:\s*([^\]]+)\]', r'(ICD-10 \1)', str(value or '')).strip()
    return re.sub(r'\s+', ' ', text)


def parse_range(value):
    """(low, high) from a printed range such as '12.0-16.0', '150 to 400', '<200' or '>40'."""
    text = str(value or '').replace(',', '').replace('–', '-').replace('—', '-')
    match = re.search(r'(-?\d+(?:\.\d+)?)\s*(?:-|to)\s*(-?\d+(?:\.\d+)?)', text)
    if match:
        low, high = float(match.group(1)), float(match.group(2))
        return (low, high) if low <= high else None
    match = re.search(r'(<=?|>=?)\s*(\d+(?:\.\d+)?)', text)
    if match:
        bound = float(match.group(2))
        return (None, bound) if match.group(1).startswith('<') else (bound, None)
    return None


def number(value):
    try:
        return float(str(value).replace(',', '').strip())
    except (TypeError, ValueError):
        return None


def flag_for(name, value, reference, age=None, sex=None, unit=None):
    """('H' | 'L' | '', reference shown). The lab's own printed range comes first;
    the system's standard range is used only when the report had none."""
    amount = number(value)
    shown = str(reference or '').strip()
    if len(re.findall(r'\d+(?:\.\d+)?\s*(?:-|–|—|to)\s*\d', shown)) > 1:
        return '', shown  # several ranges (e.g. one for men, one for women): no guessing
    comparison = shown.replace('\u2264', '<=').replace('\u2265', '>=')
    if '<' in comparison or '>' in comparison:
        limit = re.fullmatch(r'\s*(<=?|>=?)\s*(-?\d+(?:\.\d+)?)\s*', comparison)
        if not limit or amount is None:
            return '', shown
        op, bound = limit[1], float(limit[2])
        if op.startswith('<') and (amount > bound or (op == '<' and amount == bound)):
            return 'H', shown
        if op.startswith('>') and (amount < bound or (op == '>' and amount == bound)):
            return 'L', shown
        return '', shown
    bounds = parse_range(reference)
    if bounds is None and shown:
        return '', shown  # the report printed a non-numeric range, such as 'Negative'
    if bounds is None:
        from utils.lab_ranges import analyze_biomarker
        status, standard = analyze_biomarker(name, value, age, sex)
        if standard == 'N/A' or standard.rsplit(' ', 1)[-1] != str(unit or '').strip():
            return '', shown
        bounds = parse_range(standard)
        if bounds and re.search(r'\bhdl\b', str(name).lower()):
            bounds = (bounds[0], None)  # a high HDL is not abnormal
            shown = f'{bounds[0]:g} or more (standard)'
        else:
            shown = f'{bounds[0]:g}-{bounds[1]:g} (standard)' if bounds and None not in bounds else standard
    if amount is None or bounds is None:
        return '', shown
    low, high = bounds
    if high is not None and amount > high:
        return 'H', shown
    if low is not None and amount < low:
        return 'L', shown
    return '', shown


def recent_results(db, patient_id, tests, age=None, sex=None):
    """The latest doctor-verified value of each result that matches a requested test."""
    from services.lab_results import lab_view
    from services.operations import bounded_rows
    wanted = [result for test_pattern, result in RESULT_MATCH
              for test in tests if re.search(test_pattern, str(test.get('details') or '').lower())]
    if not wanted or not patient_id:
        return []
    labs = []
    for snap in bounded_rows(db.collection('laboratory').where('patientId', '==', patient_id)):
        row = lab_view(snap.to_dict() or {}, snap.id)
        if row.get('state') == 'verified' and not row.get('replacedBy'):
            labs.append(row)
    labs.sort(key=lambda row: str(row.get('reportedAt') or row.get('collectedAt') or ''), reverse=True)
    rows, seen = [], set()
    for lab in labs:
        when = long_date(lab.get('reportedAt') or lab.get('collectedAt'))
        for marker in lab.get('biomarkers') or []:
            name = str(marker.get('name') or '').strip()
            key = re.sub(r'\s+', ' ', name.lower())
            if not name or key in seen or marker.get('value') in (None, ''):
                continue
            if not any(re.search(pattern, key) for pattern in wanted):
                continue
            seen.add(key)
            flag, reference = flag_for(name, marker['value'], marker.get('referenceRange'), age, sex, marker.get('unit'))
            rows.append({'name': name, 'value': str(marker['value']), 'unit': str(marker.get('unit') or ''),
                         'reference': reference, 'flag': flag, 'date': when})
            if len(rows) >= MAX_RESULT_ROWS:
                return rows
    return rows


def lab_orders(db, order):
    """All lab orders signed in the same visit, in their original order."""
    visit = order.get('consultationId')
    if not visit:
        return [order]
    rows = []
    for index in range(100):
        snap = db.collection('orders').document(f'{visit}-lab-{index}').get()
        if not snap.exists:
            break
        row = snap.to_dict() or {}
        if row.get('patientId') == order.get('patientId') and row.get('type') == 'Laboratory Request' and row.get('status') != 'cancelled':
            rows.append(row)
    return rows or [order]


def clinic_for(db, doctor):
    from services.clinic_registration import clinic_ref
    for key in doctor.get('managedClinicIds') or []:
        snap = clinic_ref(db, key).get()
        row = snap.to_dict() if snap.exists else {}
        if row and not row.get('pendingDoctorInvitation'):
            return {field: row.get(field, '') for field in ('name', 'address', 'contact', 'phone', 'email')}
    return dict(current_app.config.get('CLINIC_DOCUMENT_INFO') or {})


def signature_column(signature_image, doctor, width):
    """Signature over a line, 'Physician's Signature', the doctor's name and PRC number."""
    from services.document_layout import STYLES, INK, doctor_title, safe
    doctor = doctor or {}
    rows = [[signature_image if signature_image is not None else Spacer(1, 30)],
            [Paragraph("Physician's Signature", STYLES['center'])],
            [Paragraph('<b>' + safe(doctor_title(doctor.get('name'), doctor.get('credentials'))) + '</b>', STYLES['center'])],
            [Paragraph('PRC No.: ' + safe(doctor.get('prcNumber') or doctor.get('license') or 'Not recorded'), STYLES['center'])]]
    block = Table(rows, colWidths=[width])
    block.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
                               ('LINEABOVE', (0, 1), (0, 1), 0.8, INK), ('TOPPADDING', (0, 1), (-1, -1), 2)]))
    return block


def checked_box(size=9):
    """A ticked checkbox drawn with lines, so every PDF viewer shows it the same.
    (A symbol font such as ZapfDingbats is not embedded and some phones replace it.)"""
    from reportlab.graphics.shapes import Drawing, PolyLine, Rect
    from services.document_layout import INK
    box = Drawing(size, size)
    box.add(Rect(0, 0, size, size, strokeColor=INK, strokeWidth=0.8, fillColor=None))
    box.add(PolyLine([1.8, size * 0.5, size * 0.42, 1.8, size - 1.4, size - 1.4], strokeColor=INK, strokeWidth=1.3))
    return box


def _styles():
    from services.document_layout import STYLES, INK, MUTED
    return {
        **STYLES,
        'doctitle': ParagraphStyle('LrTitle', fontName='Helvetica-Bold', fontSize=15, leading=19, textColor=INK),
        'right': ParagraphStyle('LrRight', fontName='Helvetica', fontSize=10, leading=13, alignment=2, textColor=MUTED),
        'label': ParagraphStyle('LrLabel', fontName='Helvetica-Bold', fontSize=8, leading=10, textColor=MUTED),
        'value': ParagraphStyle('LrValue', fontName='Helvetica', fontSize=10.5, leading=13.5, textColor=INK),
        'section': ParagraphStyle('LrSection', fontName='Helvetica-Bold', fontSize=9, leading=12, textColor=MUTED,
                                  spaceBefore=6, spaceAfter=1),
        'test': ParagraphStyle('LrTest', fontName='Helvetica', fontSize=10.5, leading=14, textColor=INK),
        'cell': ParagraphStyle('LrCell', fontName='Helvetica', fontSize=9, leading=11.5, textColor=INK),
        'cellhead': ParagraphStyle('LrCellHead', fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=INK),
        'small': ParagraphStyle('LrSmall', fontName='Helvetica', fontSize=8.5, leading=11, textColor=MUTED),
        'prep': ParagraphStyle('LrPrep', fontName='Helvetica', fontSize=10, leading=13.5, textColor=INK),
    }


def _labelled(label, value, styles):
    from services.document_layout import safe
    return [Paragraph(safe(label.upper()), styles['label']), Paragraph(safe(value or 'Not recorded'), styles['value'])]


def render(db, order):
    from services.document_layout import letterhead, patient_details, safe, WIDTH
    from services.request_drafts import _signature_image
    imaging = order.get('type') == 'Imaging'
    if order.get('type') != 'Laboratory Request' and not imaging:
        raise ClinicalError('Laboratory request not found', 404)
    doctor = db.collection('users').document(order.get('doctorId') or '-').get().to_dict() or {}
    if not doctor:
        doctor = {'name': order.get('doctorName', '')}
    patient_id = order.get('patientId')
    patient = db.collection('patients').document(patient_id).get().to_dict() or {}
    view = patient_view(patient, patient_id) if patient else {}
    # An imaging request prints its own study; a lab request prints every test of the visit.
    tests = [order] if imaging else lab_orders(db, order)
    styles = _styles()
    sex = patient.get('gender') or patient.get('sex')

    story = []
    letterhead(story, doctor, clinic_for(db, doctor))

    # Title, request number and the one date.
    title = Table([[Paragraph('IMAGING REQUEST' if imaging else 'LABORATORY REQUEST', styles['doctitle']),
                    Paragraph('Request No. ' + safe(request_number(order)) + '<br/>' + safe(long_date(order.get('date'))), styles['right'])]],
                  colWidths=[WIDTH * 0.6, WIDTH * 0.4], hAlign='LEFT')
    title.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'BOTTOM'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                               ('RIGHTPADDING', (0, 0), (-1, -1), 0)]))
    story.append(title)
    story.append(Spacer(1, 8))

    # Patient box: what the laboratory needs to match the right person.
    half = WIDTH / 2
    box = Table([[_labelled('Patient', patient.get('name') or order.get('patient'), styles),
                  _labelled('Birth date', long_date(patient.get('dob')) if patient.get('dob') else '', styles)],
                 [_labelled('Sex, age', patient_details(sex, view.get('age')), styles),
                  _labelled('Address', patient.get('address'), styles)]],
                colWidths=[half, half], hAlign='LEFT')
    box.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 0.8, LINE), ('INNERGRID', (0, 0), (-1, -1), 0.4, LINE),
                             ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 4),
                             ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LEFTPADDING', (0, 0), (-1, -1), 8)]))
    story.append(box)

    # Clinical impression, when the doctor chose to print it.
    if order.get('consultationId') and any(row.get('printImpression') is True for row in tests):
        visit = db.collection('consultations').document(order['consultationId']).get().to_dict() or {}
        impression = impression_text(visit.get('finalDiagnosis')) if visit.get('status') == 'Finalized' else ''
        if impression:
            story.append(Spacer(1, 8))
            story.append(Paragraph('<b>Clinical impression:</b> ' + safe(impression), styles['value']))

    # Tests, grouped by laboratory section.
    story.append(Spacer(1, 6))
    for section, rows in ([('Imaging', tests)] if imaging else grouped(tests)):
        story.append(Paragraph(safe(section.upper()), styles['section']))
        for row in rows:
            line = safe(row.get('details') or ('Imaging study' if imaging else 'Laboratory test'))
            if str(row.get('priority') or '').lower() in ('urgent', 'stat'):
                line += '&nbsp;&nbsp;<b>' + safe(str(row['priority']).upper()) + '</b>'
            item = Table([[checked_box(), Paragraph(line, styles['test'])]], colWidths=[18, WIDTH - 18], hAlign='LEFT')
            item.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (0, 0), 8),
                                      ('LEFTPADDING', (1, 0), (1, 0), 4), ('TOPPADDING', (0, 0), (-1, -1), 0),
                                      ('BOTTOMPADDING', (0, 0), (-1, -1), 0)]))
            story.append(item)

    # Recent verified results, when the doctor chose to print them.
    if not imaging and any(row.get('printRecentResults') is True for row in tests):
        try:
            results = recent_results(db, patient_id, tests, view.get('age'), sex)
        except ClinicalError:
            results = []
        if results:
            story.append(Spacer(1, 6))
            story.append(Paragraph('RECENT RESULTS (FOR COMPARISON)', styles['section']))
            head = [Paragraph(text, styles['cellhead']) for text in ('Test', 'Result', 'Unit', 'Reference', 'Flag', 'Date')]
            body = [[Paragraph(safe(r['name']), styles['cell']), Paragraph(safe(r['value']), styles['cell']),
                     Paragraph(safe(r['unit']), styles['cell']), Paragraph(safe(r['reference']), styles['cell']),
                     Paragraph('<b>' + r['flag'] + '</b>' if r['flag'] else '', styles['cell']),
                     Paragraph(safe(r['date']), styles['cell'])] for r in results]
            table = Table([head] + body, colWidths=[WIDTH * w for w in (0.27, 0.11, 0.13, 0.22, 0.07, 0.20)],
                          hAlign='LEFT', repeatRows=1)
            table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), SHADE), ('LINEBELOW', (0, 0), (-1, -1), 0.4, LINE),
                                       ('BOX', (0, 0), (-1, -1), 0.8, LINE), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                       ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
            story.append(table)
            story.append(Spacer(1, 2))
            story.append(Paragraph('Doctor-verified results. H / L = above / below the reference range; '
                                   '(standard) = general range, the report had none.', styles['small']))

    # Patient preparation on the left and the signature on the right, kept on one page.
    sign_width = 2.6 * 72
    left_width = WIDTH - sign_width - 14
    notes = [] if imaging else preparation_notes([row.get('details') for row in tests])
    prep = ''
    if notes:
        inner = [[Paragraph('<b>Patient preparation</b>', styles['prep'])]] +                 [[Paragraph('&bull;&nbsp;&nbsp;' + safe(note), styles['prep'])] for note in notes]
        prep = Table(inner, colWidths=[left_width], hAlign='LEFT')
        prep.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 0.8, LINE), ('BACKGROUND', (0, 0), (-1, -1), SHADE),
                                  ('LEFTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 3),
                                  ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    folder = Path(current_app.config['UPLOAD_FOLDER']).resolve()
    try:
        signature = _signature_image(doctor, folder)
    except ClinicalError:
        signature = None  # leave the line blank for a handwritten signature
    closing = Table([[prep, signature_column(signature, doctor, sign_width)]],
                    colWidths=[left_width + 14, sign_width], hAlign='LEFT')
    closing.setStyle(TableStyle([('VALIGN', (0, 0), (0, 0), 'TOP'), ('VALIGN', (1, 0), (1, 0), 'BOTTOM'),
                                 ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0)]))
    story.append(KeepTogether([Spacer(1, 8), closing, Spacer(1, 6),
                               Paragraph('Please bring this request and a valid ID to the ' + ('imaging center.' if imaging else 'laboratory.'), styles['note'])]))

    output = BytesIO()
    # Margins match the letterhead width so every block lines up on the left.
    margin = (letter_size[0] - WIDTH) / 2
    try:
        SimpleDocTemplate(output, pagesize=letter_size, leftMargin=margin, rightMargin=margin, topMargin=36, bottomMargin=36,
                          title='Imaging Request' if imaging else 'Laboratory Request').build(story)
    except Exception:
        raise ClinicalError('The laboratory request could not be prepared. Try again.', 503)
    output.seek(0)
    return output
