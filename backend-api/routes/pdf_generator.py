import logging
import os
import datetime
import base64
import uuid
import re
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from xml.sax.saxutils import escape


def signature_flowable(data):
    from PIL import Image as PillowImage

    with PillowImage.open(BytesIO(data)) as source:
        signature = source.convert('RGBA')
    background = PillowImage.new('RGBA', signature.size, 'white')
    background.alpha_composite(signature)
    bounds = background.convert('L').point(lambda pixel: 255 if pixel < 245 else 0).getbbox()
    if bounds is None:
        return None
    signature = signature.crop(bounds)
    width, height = signature.size
    scale = min(2 * inch / width, 0.6 * inch / height)
    buffer = BytesIO()
    signature.save(buffer, format='PNG')
    buffer.seek(0)
    return Image(buffer, width=width * scale, height=height * scale, mask='auto')

def generate_prescription_pdf(prescription_data, hospital_info, doctor_info, patient_info, filename=None, upload_dir=None,
                              *, preview_output=None):
    """
    Generates a PDF for a prescription.
    Returns the file path of the generated PDF.
    """
    from services.prescription_contract import validate_frozen
    validate_frozen(prescription_data)
    # Create uploads directory if it doesn't exist
    upload_dir = upload_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads')
    if preview_output is None and not os.path.exists(upload_dir):
        os.makedirs(upload_dir)

    # Unique filename
    filename = filename or f"prescription_{uuid.uuid4().hex}.pdf"
    filepath = os.path.join(upload_dir, filename)

    doc = SimpleDocTemplate(preview_output if preview_output is not None else filepath, pagesize=letter,
                            rightMargin=40, leftMargin=40,
                            topMargin=40, bottomMargin=40)
    
    Story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=2,
        alignment=1 # Center
    )
    
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=12,
        alignment=1 # Center
    )

    info_style = ParagraphStyle(
        'InfoStyle',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=2
    )

    rx_style = ParagraphStyle(
        'RxStyle',
        parent=styles['Heading1'],
        fontSize=36,
        leading=44,
        fontName='Times-BoldItalic',
        spaceAfter=8
    )

    med_name_style = ParagraphStyle(
        'MedNameStyle',
        parent=styles['Normal'],
        fontSize=11,
        fontName='Helvetica-Bold',
        leftIndent=12,
        spaceAfter=1
    )

    med_line_style = ParagraphStyle(
        'MedLineStyle',
        parent=styles['Normal'],
        fontSize=10,
        leftIndent=12,
        spaceAfter=1
    )

    med_detail_style = ParagraphStyle(
        'MedDetailStyle',
        parent=styles['Normal'],
        fontSize=10,
        leftIndent=30,
        spaceAfter=4
    )

    from services.document_layout import letterhead, patient_line, patient_details, divider, safe, STYLES
    letterhead(Story, doctor_info, hospital_info)

    # PATIENT (left) and prescription date (right)
    patient_mrn = patient_info.get('mrn') or ''
    if patient_mrn in (patient_info.get('id'), patient_info.get('patientId'), patient_info.get('uid')) or re.search(r'[A-Za-z0-9_-]{20,}', str(patient_mrn)):
        patient_mrn = ''
    details = patient_details(patient_info.get('gender') or patient_info.get('sex'), patient_info.get('age'))
    if patient_mrn:
        details = (details + ' · ' if details else '') + f'MRN: {patient_mrn}'
    prescribed = prescription_data.get('date', datetime.datetime.now().strftime('%B %d, %Y'))
    patient_line(Story, patient_info.get('name') or prescription_data.get('patient') or prescription_data.get('patientName'), details, f'Prescribed on: {prescribed}')
    Story.append(Spacer(1, 10))

    # Rx Symbol
    Story.append(Paragraph("Rx", rx_style))

    # MEDICATIONS: generic name (bold), brand in brackets, strength and quantity, then the Sig indented
    medications = prescription_data.get('medications', [])
    details_text = prescription_data.get('details', '')

    if not medications and not details_text and 'name' in prescription_data:
        medications = [prescription_data]

    if not medications and details_text:
        for line in details_text.split('\n'):
            line = line.strip()
            if line:
                is_medicine_name = not line.lower().startswith('sig') and not line.lower().startswith('take') and not line.lower().startswith('dispense')
                Story.append(Paragraph(safe(line), med_name_style if is_medicine_name else med_detail_style))
        Story.append(Spacer(1, 12))
    else:
        for med in medications:
            generic = med.get('genericName') or med.get('name') or 'Unknown Medication'
            brand = med.get('name') if med.get('genericName') and med.get('name') and med.get('name') != med.get('genericName') else ''
            Story.append(Paragraph(f"<b>{safe(generic)}</b>", med_name_style))
            if brand:
                Story.append(Paragraph(f"({safe(brand)})", med_line_style))
            strength = str(med.get('dosage') or '').strip()
            quantity = med.get('quantity')
            if quantity is not None:
                quantity = int(quantity) if float(quantity).is_integer() else quantity
                strength = (strength + ' ' if strength else '') + f'#{quantity}'
            if strength:
                Story.append(Paragraph(safe(strength), med_line_style))
            sig_text = med.get('sig') or med.get('instructions') or f"{med.get('frequency', '')} for {med.get('duration', '')}".strip()
            if sig_text and sig_text != 'for':
                if not sig_text.lower().startswith('sig'):
                    sig_text = f"Sig. {sig_text}"
                Story.append(Paragraph(safe(sig_text), med_detail_style))
            Story.append(Spacer(1, 10))

    Story.append(Spacer(1, 20))

    # SIGNATURE AREA
    
    # Try to load doctor signature if provided and exists
    signature_img = None
    if doctor_info.get('signatureUrl'):
        sig_path = doctor_info.get('signatureUrl')
        if sig_path.startswith('data:image/'):
            try:
                # Base64 data URL
                header, encoded = sig_path.split(',', 1)
                sig_bytes = base64.b64decode(encoded)
                signature_img = signature_flowable(sig_bytes)
            except Exception as e:
                logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
        else:
            if sig_path.startswith('/api/v1/upload/'):
                sig_filename = sig_path.replace('/api/v1/upload/', '')
                sig_full_path = os.path.join(upload_dir, sig_filename)
            else:
                sig_full_path = os.path.join(upload_dir, os.path.basename(sig_path))
                
            if os.path.exists(sig_full_path):
                try:
                    from firebase_admin import firestore
                    from services.upload_clearance import require_clean
                    signature_bytes=require_clean(firestore.client(),os.path.basename(sig_full_path),root=upload_dir)
                    signature_img = signature_flowable(signature_bytes)
                except Exception as e:
                    logging.getLogger('operations').error('operation_failed exception_type=%s', type(e).__name__)
                
    from services.document_layout import signature_block
    signature_block(Story, signature_img, doctor_info)
    Story.append(Spacer(1, 18))
    Story.append(Paragraph('(End of Prescription)', STYLES['note']))

    # Generate the PDF
    if preview_output is None:
        doc.build(Story)
    else:
        def preview_footer(canvas, document):
            canvas.saveState()
            canvas.setFont('Helvetica', 9)
            canvas.drawCentredString(letter[0] / 2, 24, 'Preview copy - see the original issued PDF for the signing record.')
            canvas.restoreState()
        doc.build(Story, onFirstPage=preview_footer, onLaterPages=preview_footer)
    
    return filename
