"""Invitation emails list everything the setup page will ask for, and the password rules."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services import invitation_mail  # noqa: E402


class InvitationChecklistTests(unittest.TestCase):
    def sent(self, kind, solo=False):
        captured = []
        with patch.object(invitation_mail, 'configuration', return_value={'sender': 'clinic@example.test'}), \
                patch.object(invitation_mail, 'deliver_message', side_effect=lambda message, config: captured.append(message)):
            invitation_mail.send_invitation('person@example.test', 'https://example.test/reset', 'https://example.test/setup', kind, solo=solo)
        message = captured[0]
        text = message.get_body(preferencelist=('plain',)).get_content()
        html = message.get_body(preferencelist=('html',)).get_content()
        return text, html

    def test_doctor_email_lists_professional_details_signature_and_password_rules(self):
        text, html = self.sent('doctor')
        for item in ('Your specialty', 'Your PRC number', 'Your PTR number', 'Your mobile number', 'A way to sign on screen'):
            self.assertIn(item, text)
            self.assertIn(item, html)
        self.assertIn('at least 8 characters, with a letter and a number', text)
        self.assertIn('EHR Nexus app if installed', text)
        self.assertNotIn('practice name', text)

    def test_solo_doctor_email_also_lists_the_practice_details(self):
        text, _ = self.sent('doctor', solo=True)
        self.assertIn('Your practice name and address', text)
        self.assertIn('Your practice phone number or email address', text)

    def test_secretary_email_lists_the_mobile_number_and_points_to_the_browser(self):
        text, html = self.sent('secretary')
        self.assertIn('- Your mobile number', text)
        self.assertNotIn('PRC', text)
        self.assertIn("phone's web browser", text)
        self.assertIn('Your new password needs', html)

    def test_patient_email_asks_for_the_birth_date_on_record(self):
        text, _ = self.sent('patient')
        self.assertIn('- Your date of birth, as recorded by the clinic', text)
        self.assertNotIn('mobile number', text)

    def test_the_checklist_matches_what_each_setup_page_asks_for(self):
        self.assertEqual(invitation_mail.setup_checklist('secretary'), ['Your mobile number'])
        self.assertEqual(len(invitation_mail.setup_checklist('doctor')), 5)
        self.assertEqual(len(invitation_mail.setup_checklist('doctor', solo=True)), 7)


if __name__ == '__main__':
    unittest.main()
