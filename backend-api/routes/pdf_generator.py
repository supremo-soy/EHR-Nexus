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
        spaceAfter=50
    )

    med_name_style = ParagraphStyle(
        'MedNameStyle',
        parent=styles['Normal'],
        fontSize=11,
        fontName='Helvetica-Bold',
        spaceAfter=2
    )

    med_detail_style = ParagraphStyle(
        'MedDetailStyle',
        parent=styles['Normal'],
        fontSize=10,
        leftIndent=20,
        spaceAfter=6
    )

    # HEADER (Hospital Info)
    logo_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'brand', 'ehr-nexus-logo.png')
    if os.path.isfile(logo_path):
        logo = Image(logo_path, width=190, height=190 * 725 / 2170, mask='auto')
        logo.hAlign = 'CENTER'
        Story.append(logo)
        Story.append(Spacer(1, 6))
    clinic_name = hospital_info.get('name') or 'Clinic details not recorded'
    Story.append(Paragraph(f"<b>{escape(clinic_name)}</b>", title_style))
    if hospital_info.get('address'):
        Story.append(Paragraph(escape(hospital_info['address']), header_style))
    if hospital_info.get('contact'):
        Story.append(Paragraph(f"Contact: {escape(hospital_info['contact'])}", header_style))
    Story.append(Spacer(1, 15))

    # DOCTOR & PRESCRIPTION INFO
    # Create a 2-column table for Doctor Info and Prescription Info
    doc_data = [
        [Paragraph(f"<b>Doctor:</b> {doctor_info.get('name', 'N/A')}", info_style),
         Paragraph(f"<b>Date:</b> {prescription_data.get('date', datetime.datetime.now().strftime('%B %d, %Y'))}", info_style)],
        [Paragraph(f"<b>Specialty:</b> {doctor_info.get('specialty', 'General Practice')}", info_style),
         Paragraph("", info_style)],
        [Paragraph(f"<b>PRC No:</b> {escape(doctor_info.get('prcNumber') or 'Not recorded')}", info_style),
         Paragraph("", info_style)],
        [Paragraph(f"<b>PTR No:</b> {escape(doctor_info.get('ptrNumber') or 'Not recorded')}", info_style),
         Paragraph("", info_style)]
    ]
    
    doc_table = Table(doc_data, colWidths=[3*inch, 3*inch])
    doc_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    Story.append(doc_table)
    Story.append(Spacer(1, 15))
    
    # Divider
    Story.append(Table([['']], colWidths=[6.5*inch], style=[('LINEBELOW', (0,0), (-1,0), 1, colors.black)]))
    Story.append(Spacer(1, 15))

    # PATIENT INFO
    patient_mrn = patient_info.get('mrn') or ''
    if patient_mrn in (patient_info.get('id'), patient_info.get('patientId'), patient_info.get('uid')) or re.search(r'[A-Za-z0-9_-]{20,}', str(patient_mrn)):
        patient_mrn = ''
    patient_data = [
        [Paragraph(f"<b>Patient Name:</b> {patient_info.get('name', 'N/A')}", info_style),
         Paragraph(f"<b>MRN:</b> {patient_mrn}" if patient_mrn else "", info_style)],
        [Paragraph(f"<b>Age:</b> {patient_info.get('age') if patient_info.get('age') is not None else 'Unrecorded'}", info_style),
         Paragraph(f"<b>Sex:</b> {patient_info.get('gender', 'N/A')}", info_style)]
    ]
    
    pat_table = Table(patient_data, colWidths=[3*inch, 3*inch])
    pat_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    Story.append(pat_table)
    Story.append(Spacer(1, 15))
    
    # Rx Symbol
    Story.append(Paragraph("Rx", rx_style))
    Story.append(Spacer(1, 30))
    
    # MEDICATIONS
    medications = prescription_data.get('medications', [])
    details = prescription_data.get('details', '')
    
    if not medications and not details and 'name' in prescription_data:
        medications = [prescription_data]
        
    if not medications and details:
        # If the doctor typed details manually but no structured medications exist
        for line in details.split('\n'):
            line = line.strip()
            if line:
                is_medicine_name = not line.lower().startswith('sig') and not line.lower().startswith('take') and not line.lower().startswith('dispense')
                style_to_use = med_name_style if is_medicine_name else med_detail_style
                Story.append(Paragraph(line, style_to_use))
        Story.append(Spacer(1, 12))
    else:
        for med in medications:
            med_name = med.get('genericName') or med.get('name') or 'Unknown Medication'
            dosage = med.get('dosage', '')
            med_title = f"<b>{med_name}</b>"
            if dosage and dosage not in med_name:
                med_title += f" <b>{dosage}</b>"
                
            Story.append(Paragraph(med_title, med_name_style))
            
            sig_text = med.get('sig') or med.get('instructions') or f"{med.get('frequency', '')} for {med.get('duration', '')}".strip()
            if sig_text:
                if not sig_text.lower().startswith('sig'):
                    sig_text = f"Sig: {sig_text}"
                Story.append(Paragraph(sig_text, med_detail_style))
                
            Story.append(Spacer(1, 10))

    Story.append(Spacer(1, 30))

    # SIGNATURE AREA
    sig_data = []
    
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
                
    if signature_img:
        sig_data.append([signature_img])
    else:
        sig_data.append([Spacer(1, 0.6*inch)])
        
    sig_data.append([Paragraph(f"<b>{doctor_info.get('name', 'Doctor Signature')}</b>", ParagraphStyle('Center', alignment=1))])
    license_no = doctor_info.get('license') or doctor_info.get('prcNumber') or 'Not recorded'
    sig_data.append([Paragraph(f"Lic No: {escape(license_no)}", ParagraphStyle('Center', alignment=1))])
    
    # Push signature to the right
    sig_table = Table(sig_data, colWidths=[2.5*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'BOTTOM'),
        ('LINEABOVE', (0,1), (0,1), 1, colors.black) # Line for signature if image fails, or just above name
    ]))
    
    # Table to layout signature on the right
    layout_data = [['', sig_table]]
    layout_table = Table(layout_data, colWidths=[4*inch, 2.5*inch])
    Story.append(layout_table)
    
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
