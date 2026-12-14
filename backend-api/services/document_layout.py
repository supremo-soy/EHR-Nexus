"""Shared letterhead layout for clinical documents (prescription, medical certificate, referral).

Layout: doctor name and specialty, clinic name and address, PRC/PTR numbers, a divider,
the patient (name, sex and age) opposite the date, a document title, then labelled sections.
"""
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

WIDTH = 6.5 * inch
INK = colors.HexColor('#1f2937')
MUTED = colors.HexColor('#4b5563')

STYLES = {
    'doctor': ParagraphStyle('LhDoctor', fontName='Helvetica-Bold', fontSize=15, leading=19, alignment=1, textColor=INK),
    'line': ParagraphStyle('LhLine', fontName='Helvetica', fontSize=10, leading=13, alignment=1, textColor=MUTED),
    'clinic': ParagraphStyle('LhClinic', fontName='Helvetica-Bold', fontSize=11.5, leading=15, alignment=1, textColor=INK, spaceBefore=6),
    'title': ParagraphStyle('LhTitle', fontName='Helvetica-Bold', fontSize=17, leading=22, alignment=1, textColor=INK, spaceBefore=4, spaceAfter=4),
    'patient': ParagraphStyle('LhPatient', fontName='Helvetica-Bold', fontSize=12, leading=15, textColor=INK),
    'meta': ParagraphStyle('LhMeta', fontName='Helvetica', fontSize=10, leading=13, textColor=MUTED),
    'date': ParagraphStyle('LhDate', fontName='Helvetica', fontSize=10, leading=13, alignment=2, textColor=MUTED),
    'heading': ParagraphStyle('LhHeading', fontName='Helvetica-Bold', fontSize=11.5, leading=15, textColor=INK, spaceBefore=10, spaceAfter=3),
    'body': ParagraphStyle('LhBody', fontName='Helvetica', fontSize=10.5, leading=14.5, textColor=INK),
    'note': ParagraphStyle('LhNote', fontName='Helvetica-Oblique', fontSize=9, leading=12, alignment=1, textColor=MUTED),
    'center': ParagraphStyle('LhCenter', fontName='Helvetica', fontSize=10, leading=13, alignment=1, textColor=INK),
}


def safe(value):
    return escape(str(value)).replace('\n', '<br/>')


def doctor_title(name, credentials=''):
    """Printed doctor name: the doctor's own credentials (e.g. 'MD, FPCP') when set, else ', MD'."""
    name = str(name or '').strip()
    if not name:
        return 'Doctor name not recorded'
    credentials = str(credentials or '').strip().strip(',').strip()
    if credentials:
        return name if name.casefold().endswith(credentials.casefold()) else f'{name}, {credentials}'
    return name if name.upper().endswith(('MD', 'M.D.', 'DPSP')) or name.lower().startswith(('dr.', 'dr ')) else name + ', MD'


def divider(story, space=8):
    story.append(Spacer(1, space))
    story.append(Table([['']], colWidths=[WIDTH], style=[('LINEBELOW', (0, 0), (-1, 0), 0.8, colors.HexColor('#9ca3af'))]))
    story.append(Spacer(1, space))


def letterhead(story, doctor, clinic):
    """Doctor, clinic and license block, centred, followed by a divider."""
    doctor = doctor or {}
    clinic = clinic or {}
    story.append(Paragraph(safe(doctor_title(doctor.get('name'), doctor.get('credentials'))), STYLES['doctor']))
    story.append(Paragraph(safe(doctor.get('specialty') or 'General Practice'), STYLES['line']))
    if clinic.get('name'):
        story.append(Paragraph(safe(clinic['name']), STYLES['clinic']))
    if clinic.get('address'):
        story.append(Paragraph(safe(clinic['address']), STYLES['line']))
    from services.clinic_registration import split_contact
    phone, email = split_contact(clinic)
    if phone:
        story.append(Paragraph('Tel No.: ' + safe(phone), STYLES['line']))
    if email:
        story.append(Paragraph('Email: ' + safe(email), STYLES['line']))
    prc = doctor.get('prcNumber') or doctor.get('license')
    story.append(Spacer(1, 4))
    story.append(Paragraph('PRC No.: ' + safe(prc or 'Not recorded'), STYLES['line']))
    if doctor.get('ptrNumber'):
        story.append(Paragraph('PTR No.: ' + safe(doctor['ptrNumber']), STYLES['line']))
    divider(story)


def patient_line(story, name, details, date_text, extra=()):
    """Patient name (bold) and 'Sex, age' on the left; the date on the right."""
    left = [Paragraph(safe(name or 'Name not recorded'), STYLES['patient'])]
    if details:
        left.append(Paragraph(safe(details), STYLES['meta']))
    for line in extra:
        left.append(Paragraph(safe(line), STYLES['meta']))
    table = Table([[left, Paragraph(safe(date_text or ''), STYLES['date'])]], colWidths=[WIDTH * 0.62, WIDTH * 0.38])
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 0)]))
    story.append(table)


def patient_details(sex=None, age=None, civil_status=None):
    parts = []
    if sex and str(sex).strip() and str(sex).strip().lower() not in ('n/a', 'not recorded'):
        parts.append(str(sex).strip().capitalize())
    if age not in (None, '', 'Unrecorded'):
        parts.append(f'{age} years old' if str(age).strip().isdigit() else str(age))
    if civil_status and str(civil_status).strip().lower() not in ('unknown', 'not recorded'):
        parts.append(str(civil_status).strip().capitalize())
    return ', '.join(parts)


def section(story, heading, body):
    story.append(Paragraph(safe(heading), STYLES['heading']))
    story.append(Paragraph(safe(body if str(body or '').strip() else 'Not recorded'), STYLES['body']))


def signature_block(story, signature_image, doctor, *, spacing=28):
    """Signature over a line, 'Physician's Signature', then the doctor's name and PRC number, on the right."""
    doctor = doctor or {}
    rows = [[signature_image if signature_image is not None else Spacer(1, 0.55 * inch)],
            [Paragraph("Physician's Signature", STYLES['center'])],
            [Paragraph('<b>' + safe(doctor_title(doctor.get('name'), doctor.get('credentials'))) + '</b>', STYLES['center'])],
            [Paragraph('PRC No.: ' + safe(doctor.get('prcNumber') or doctor.get('license') or 'Not recorded'), STYLES['center'])]]
    block = Table(rows, colWidths=[2.6 * inch])
    block.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
                               ('LINEABOVE', (0, 1), (0, 1), 0.8, INK), ('TOPPADDING', (0, 1), (-1, -1), 2)]))
    story.append(Spacer(1, spacing))
    story.append(Table([['', block]], colWidths=[WIDTH - 2.6 * inch, 2.6 * inch]))
