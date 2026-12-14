"""Medical certificates and referrals keep the doctor's history whole."""
import base64
import tempfile
import unittest
from pathlib import Path

import fitz
from flask import Flask

import test_phase1_access  # noqa: F401  (sets up the backend import path)
from services.request_drafts import render_pdf, ClinicalError


class CertificateTextTests(unittest.TestCase):
    def test_signed_and_draft_letters_fit_one_page(self):
        app = Flask(__name__)
        app.config['CLINIC_DOCUMENT_INFO'] = {'name': 'Example Clinic', 'address': 'Example Street'}
        signature = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 120, 40), False)
        signature.clear_with(80)
        doctor = {'name': 'Example Doctor', 'prcNumber': '12345', 'ptrNumber': '67890',
                  'signatureUrl': 'data:image/png;base64,' + base64.b64encode(signature.tobytes('png')).decode()}
        with tempfile.TemporaryDirectory() as folder, app.app_context():
            app.config['UPLOAD_FOLDER'] = folder
            for kind in ('Medical Certificate', 'Referral Letter'):
                for signer in (None, doctor):
                    for count in (6, 11):
                        with self.subTest(kind=kind, signed=bool(signer), count=count):
                            history = '\r\n  \r\n\r\n\r\n'.join(
                                f'Entry {i}: ' + 'Example consultation history. ' * 6 for i in range(count))
                            source = {'patientName': 'Example Patient', 'date': '2026-12-14',
                                      'letter': {'complaints': history, 'diagnosis': 'Example diagnosis', 'age': 30}}
                            name = render_pdf({'type': kind}, source, 'Reviewed statement', signer, {'specialty': 'Example specialty'})
                            with fitz.open(Path(folder) / name) as pdf:
                                self.assertEqual(len(pdf), 1)
                                page = pdf[0]
                                text = ' '.join(page.get_text().split())
                                self.assertIn(' '.join(history.split()), text)
                                self.assertIn('Consultation date: 2026-12-14', text)
                                if signer:
                                    self.assertIn('Reviewed statement', text)
                                    self.assertIn("Physician's Signature", text)
                                    self.assertTrue(page.get_images())
                                else:
                                    self.assertIn('DRAFT', text)
                                for block in page.get_text('blocks'):
                                    self.assertTrue(page.rect.contains(fitz.Rect(block[:4])))
                symbols = 'SpO\u2082 \u2265 95%, \u2264 38\u00b0C, \u03bcg, \u00b5g, CO\u2082, m\u00b2, \u00b1, \u2191, \u2193'
                source['letter']['complaints'] = symbols
                args = ({'type': kind}, source, 'Reviewed', doctor, {'specialty': 'Example'})
                preview = render_pdf(*args, preview=True)
                signed = Path(folder) / render_pdf(*args)
                for raw in (base64.b64decode(preview['pdf']), signed.read_bytes()):
                    with fitz.open(stream=raw, filetype='pdf') as pdf:
                        self.assertEqual(len(pdf), 1)
                        self.assertIn(symbols, pdf[0].get_text())
            with self.assertRaisesRegex(ClinicalError, 'too long'):
                render_pdf({'type': 'Medical Certificate'}, source, 'Line.\n' * 500, doctor)

if __name__ == '__main__':
    unittest.main()
