"""Printed records must not expose internal database identifiers."""
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table
from routes.pdf_generator import generate_prescription_pdf, signature_flowable


class DocumentPresentationTests(unittest.TestCase):
    def test_signature_crops_blank_margins_and_preserves_ink_aspect_ratio(self):
        from PIL import Image, ImageDraw
        image = Image.new('RGBA', (400, 200))
        ImageDraw.Draw(image).rectangle((230, 80, 309, 99), fill='black')
        buffer = BytesIO()
        image.save(buffer, format='PNG')
        flowable = signature_flowable(buffer.getvalue())
        self.assertAlmostEqual(flowable.drawWidth / flowable.drawHeight, 4)
        self.assertLessEqual(flowable.drawWidth, 144)
        self.assertLessEqual(flowable.drawHeight, 43.2)

    def generate(self, patient):
        paragraphs = []
        def collect(value):
            if isinstance(value, Paragraph):
                paragraphs.append(value.getPlainText())
            elif isinstance(value, Table):
                collect(value._cellvalues)
            elif isinstance(value, (list, tuple)):
                for child in value:
                    collect(child)
        original = SimpleDocTemplate.build
        def build(doc, story, *args, **kwargs):
            collect(story)
            return original(doc, story, *args, **kwargs)
        scratch = Path(__file__).resolve().parents[2] / '.cache'
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as directory, patch.object(SimpleDocTemplate, 'build', build):
            filename = generate_prescription_pdf(
                {'prescriptionId': 'RX-sAJteNsRp0ZHRWcagdBqw0TRJri2', 'medications': []},
                {'name': 'Synthetic Clinic'}, {'name': 'Synthetic Clinician'}, patient, upload_dir=directory)
            self.assertTrue((Path(directory) / filename).read_bytes().startswith(b'%PDF'))
        return filename, '\n'.join(paragraphs)

    def test_pdf_and_filename_exclude_database_keys(self):
        uid = 'sAJteNsRp0ZHRWcagdBqw0TRJri2'
        filename, text = self.generate({'id': uid, 'patientId': uid, 'name': 'Synthetic Patient'})
        self.assertNotIn(uid, text + filename)
        self.assertNotIn('Patient ID', text)
        self.assertNotIn('Prescription ID', text)
        self.assertIn('Synthetic Patient', text)

    def test_real_mrn_prints_but_copied_database_key_does_not(self):
        _, text = self.generate({'id': 'legacy-key', 'mrn': 'MRN-0042'})
        self.assertIn('MRN-0042', text)
        _, text = self.generate({'id': 'legacy-key', 'mrn': 'legacy-key'})
        self.assertNotIn('legacy-key', text)
