"""Payment receipt PDF for a verified consultation payment."""
from io import BytesIO
from xml.sax.saxutils import escape
from services.clinical_contract import ClinicalError, CLINIC_TZ
from services.appointment_billing import instant, reference

METHODS = {'gcash': 'GCash', 'paymaya': 'Maya', 'card': 'Debit or credit card'}


def _booking(db, actor, appointment_id):
    from services.appointment_payments import owned_booking
    if actor.get('role') == 'Patient':
        return owned_booking(db, actor, appointment_id)[1]
    if actor.get('role') not in ('Secretary', 'Administrator', 'Doctor'):
        raise ClinicalError('Access denied', 403)
    from services.payment_operations import booking
    row = booking(db, appointment_id, actor=actor if actor['role'] != 'Doctor' else None)[1]
    if actor['role'] == 'Doctor' and row.get('doctorId') != actor['uid']:
        raise ClinicalError('Access denied to another doctor booking', 403)
    return row


def receipt_pdf(db, actor, appointment_id):
    """PDF bytes and a file name. Only payments PayMongo verified are listed."""
    from services.payment_operations import records
    appointment_id = reference(appointment_id, 'appointment')
    row = _booking(db, actor, appointment_id)
    payments = [value for _, value in records(db, appointment_id) if value.get('status') == 'paid']
    if not payments:
        raise ClinicalError('There is no verified payment for this appointment yet.', 409)
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    styles = getSampleStyleSheet()
    quote = row.get('feeQuote') or {}
    clinic = quote.get('clinicName') or row.get('clinicName') or 'Clinic'
    number = 'EN-' + appointment_id[:8].upper()
    def when(value):
        moment = instant(value)
        return moment.astimezone(CLINIC_TZ).strftime('%B %d, %Y %I:%M %p').replace(' 0', ' ') if moment else '-'
    peso = lambda minor: f"PHP {minor / 100:,.2f}"
    story = [Paragraph(escape(clinic), styles['Title']), Paragraph('Payment Receipt', styles['Heading2']), Spacer(1, 6)]
    details = [('Receipt number', number), ('Patient', row.get('patientName') or '-'), ('Doctor', row.get('doctorName') or '-'),
               ('Visit', f"{row.get('date') or '-'} {row.get('time') or ''}".strip()), ('Service', (quote.get('service') or {}).get('label') or 'Consultation')]
    rows = [[Paragraph(f'<b>{escape(label)}</b>', styles['BodyText']), Paragraph(escape(str(value)), styles['BodyText'])] for label, value in details]
    story += [Table(rows, colWidths=[130, 374]), Spacer(1, 14)]
    lines = [['Paid on', 'Method', 'PayMongo reference', 'Amount']]
    for payment in payments:
        lines.append([when(payment.get('paidAt')), METHODS.get(payment.get('sourceMethod'), 'Online payment'), payment.get('providerPaymentId', '-'), peso(payment['amountMinor'])])
    lines.append(['', '', 'Total paid', peso(sum(payment['amountMinor'] for payment in payments))])
    table = Table(lines, colWidths=[150, 110, 150, 94])
    table.setStyle(TableStyle([('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                               ('LINEBELOW', (0, 0), (-1, 0), 1, colors.black), ('LINEABOVE', (0, -1), (-1, -1), 0.5, colors.black),
                               ('ALIGN', (-1, 0), (-1, -1), 'RIGHT'), ('FONTSIZE', (0, 0), (-1, -1), 9)]))
    story += [table, Spacer(1, 14)]
    if row.get('paymentMode', 'sandbox') == 'sandbox' or any(payment.get('mode') == 'sandbox' for payment in payments):
        story.append(Paragraph('Test payment: no money was transferred.', styles['Italic']))
    story.append(Paragraph('Proof of online payment through PayMongo. For a BIR official receipt, ask the clinic.', styles['BodyText']))
    buffer = BytesIO()
    SimpleDocTemplate(buffer, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=48, bottomMargin=48).build(story)
    return buffer.getvalue(), f'receipt-{number}.pdf'
