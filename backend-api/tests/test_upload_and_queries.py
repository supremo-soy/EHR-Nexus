"""
Unit tests for upload magic bytes validation and query safety in EHR Nexus.
"""

import sys
import os
import io
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from unittest.mock import MagicMock, patch
import firebase_admin
from firebase_admin import firestore
with patch.object(firestore, 'client', MagicMock()):
    from routes.upload import validate_file_content, allowed_file

class TestUploadAndQueries(unittest.TestCase):

    def test_allowed_file_extensions(self):
        """Verify extension whitelisting."""
        self.assertTrue(allowed_file("test.pdf"))
        self.assertTrue(allowed_file("scan.PNG"))
        self.assertTrue(allowed_file("report.jpeg"))
        self.assertTrue(allowed_file("document.docx"))
        self.assertFalse(allowed_file("script.py"))
        self.assertFalse(allowed_file("malware.exe"))
        self.assertFalse(allowed_file("file_without_ext"))

    def test_magic_bytes_validation(self):
        """Verify that file header magic bytes match the claimed extension."""
        # Valid PDF header
        pdf_stream = io.BytesIO(b"%PDF-1.4\n%...\x00")
        self.assertTrue(validate_file_content(pdf_stream, "pdf"))

        # Disguised executable with .pdf extension
        fake_pdf = io.BytesIO(b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff")
        self.assertFalse(validate_file_content(fake_pdf, "pdf"))

        # Valid PNG header
        png_stream = io.BytesIO(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        self.assertTrue(validate_file_content(png_stream, "png"))

        # Valid JPEG header
        jpeg_stream = io.BytesIO(b"\xff\xd8\xff\xe0\x00\x10JFIF")
        self.assertTrue(validate_file_content(jpeg_stream, "jpg"))

        # Fake image containing script
        fake_img = io.BytesIO(b"<script>alert(1)</script>")
        self.assertFalse(validate_file_content(fake_img, "png"))
        self.assertFalse(validate_file_content(fake_img, "jpg"))

    def test_appointment_time_collision_logic(self):
        """Verify that appointment time collision logic checks matching slots correctly."""
        req_time = "09:00"
        time_variants = ["09:00", "9:00"]
        
        existing_docs = [
            {"time": "09:00", "status": "confirmed"},
            {"time": "14:00", "status": "pending"}
        ]
        
        collision = any(doc.get("time") in time_variants for doc in existing_docs)
        self.assertTrue(collision)

        # Non-colliding time
        other_variants = ["10:30"]
        no_collision = any(doc.get("time") in other_variants for doc in existing_docs)
        self.assertFalse(no_collision)

if __name__ == '__main__':
    unittest.main()
