"""Laboratory Request PDF, in the same layout as the clinic's other documents.

The document is built on request from the signed lab orders of one visit (or one
independent order); nothing is stored, so it always matches the current orders.
"""
from io import BytesIO
from pathlib import Path
import re

from flask import current_app
from reportlab.lib.pagesizes import letter as letter_size
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from services.clinical_contract import ClinicalError, patient_view

# Common patient preparation notes, shown under the matching test. The doctor
# confirms these clinically; unlisted tests simply show no note.
PREPARATION = [
    (r'\bogtt\b|oral glucose tolerance', '8 to 10 hours fasting required; the test takes about 2 hours'),
    (r'\bfbs\b|fasting blood sugar|fasting (plasma |blood )?glucose', '8 to 10 hours fasting required'),
    (r'lipid|cholesterol|triglyceride', '10 to 12 hours fasting required'),
    (r'urinalysis|\burine\b', 'Midstream clean-catch sample, preferably the first morning urine'),
    (r'fecalysis|\bstool\b', 'Fresh stool sample in a clean container'),
]


def preparation(test):
    name = str(test or '').lower()
    return next((note for pattern, note in PREPARATION if re.search(pattern, name)), '')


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


def render(db, order):
    from services.document_layout import letterhead, patient_line, patient_details, signature_block, safe, STYLES
    from services.request_drafts import _signature_image
    if order.get('type') != 'Laboratory Request':
        raise ClinicalError('Laboratory request not found', 404)
    doctor = db.collection('users').document(order.get('doctorId') or '-').get().to_dict() or {}
    if not doctor:
        doctor = {'name': order.get('doctorName', '')}
    patient_id = order.get('patientId')
    patient = db.collection('patients').document(patient_id).get().to_dict() or {}
    view = patient_view(patient, patient_id) if patient else {}
    tests = lab_orders(db, order)

    story = []
    letterhead(story, doctor, clinic_for(db, doctor))
    details = patient_details(patient.get('gender') or patient.get('sex'), view.get('age'))
    when = str(order.get('date') or '')
    try:
        from datetime import date
        shown = date.fromisoformat(when[:10]).strftime('%B %d, %Y').replace(' 0', ' ')
    except ValueError:
        shown = when
    extra = ['Address: ' + str(patient['address'])] if patient.get('address') else []
    patient_line(story, patient.get('name') or order.get('patient'), details, shown, extra)
    story.append(Spacer(1, 10))
    story.append(Paragraph('Laboratory Request', STYLES['title']))
    story.append(Spacer(1, 4))
    story.append(Paragraph('Requested Tests', STYLES['heading']))
    for row in tests:
        name = safe(row.get('details') or 'Laboratory test')
        if str(row.get('priority') or '').lower() in ('urgent', 'stat'):
            name += ' <b>(' + safe(row['priority'].upper()) + ')</b>'
        note = preparation(row.get('details'))
        line = '&bull;&nbsp;&nbsp;' + name + (' &mdash; <i>' + safe(note) + '</i>' if note else '')
        story.append(Paragraph(line, STYLES['body']))
        story.append(Spacer(1, 3))
    if order.get('consultationId'):
        story.append(Spacer(1, 12))
        story.append(Paragraph('Consultation date: ' + safe(shown), STYLES['meta']))
    folder = Path(current_app.config['UPLOAD_FOLDER']).resolve()
    try:
        signature = _signature_image(doctor, folder)
    except ClinicalError:
        signature = None  # leave the line blank for a handwritten signature
    signature_block(story, signature, doctor)

    output = BytesIO()
    try:
        SimpleDocTemplate(output, pagesize=letter_size, leftMargin=54, rightMargin=54, topMargin=48, bottomMargin=48).build(story)
    except Exception:
        raise ClinicalError('The laboratory request could not be prepared. Try again.', 503)
    output.seek(0)
    return output
