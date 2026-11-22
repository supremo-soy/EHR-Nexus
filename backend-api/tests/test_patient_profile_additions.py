"""Privacy consent at registration, blood type, civil status, occupation and doctor credentials."""
import unittest
from unittest.mock import patch

import test_patient_registration as registration
import test_phase2_workflows as workflows
from services.clinical_contract import ClinicalError, patient_input
from services.clinical_permissions import enforce_patient_changes
from services.document_layout import doctor_title, patient_details
from services.patient_settings import settings_changes, settings_version, settings_view


class RegistrationConsentTests(unittest.TestCase):
    def setUp(self):
        base = registration.PatientRegistrationTests()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.create, self.db, self.fixture = base.create, base.db, base.fixture

    def test_consent_is_recorded_with_who_recorded_it(self):
        response = self.create({'privacyConsent': True, 'civilStatus': 'married', 'occupation': 'Teacher'})
        self.assertEqual(response.status_code, 201, response.json)
        stored = self.db.data['patients']['registration-synthetic-stable-id']
        self.assertEqual(stored['privacyConsent']['recordedBy'], 'secretary')
        self.assertEqual(stored['privacyConsent']['recordedByRole'], 'Secretary')
        self.assertEqual(stored['privacyConsent']['notice'], 'clinic-privacy-notice-v1')
        self.assertIn('recordedAt', stored['privacyConsent'])
        self.assertEqual((stored['civilStatus'], stored['occupation']), ('married', 'Teacher'))
        self.assertNotIn('privacyConsent', response.json['patient'])

    def test_consent_must_be_true_when_sent(self):
        for value in (False, 'yes', 1):
            response = self.create({'id': f'consent-{value}', 'privacyConsent': value})
            self.assertEqual(response.status_code, 400, (value, response.json))
        self.assertFalse(any(key.startswith('consent-') for key in self.db.data['patients']))

    def test_older_app_versions_without_consent_still_register(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.json)
        self.assertNotIn('privacyConsent', self.db.data['patients']['registration-synthetic-stable-id'])

    def test_consent_cannot_be_written_by_a_later_edit(self):
        self.create({'privacyConsent': True})
        row = self.fixture.call('secretary', 'get', '/patients/registration-synthetic-stable-id').json
        response = self.fixture.call('secretary', 'put', '/patients/registration-synthetic-stable-id',
                                     json={'expectedVersion': row['version'], 'privacyConsent': False})
        self.assertEqual(response.status_code, 400, response.json)


    def test_registration_needs_a_phone_for_the_patient_or_an_emergency_contact(self):
        response = self.create({'id': 'no-phone', 'contactNumber': ''})
        self.assertEqual(response.status_code, 400, response.json)
        self.assertIn('phone', response.json['message'])
        self.assertNotIn('no-phone', self.db.data['patients'])
        response = self.create({'id': 'emergency-only', 'contactNumber': '',
                                'emergencyContact': {'name': 'Jamie Cruz', 'phone': '09170000000', 'relationship': 'Mother'}})
        self.assertEqual(response.status_code, 201, response.json)


class PatientFieldValidationTests(unittest.TestCase):
    def test_blood_type_accepts_only_listed_types(self):
        for value in ('A+', 'AB-', 'O+', 'unknown', ''):
            self.assertEqual(patient_input({'bloodType': value})['bloodType'], value)
        for value in ('O positive', 'C+', 'a+'):
            with self.assertRaises(ClinicalError):
                patient_input({'bloodType': value})

    def test_civil_status_and_occupation_rules(self):
        for value in ('single', 'married', 'widowed', 'separated', 'unknown'):
            self.assertEqual(patient_input({'civilStatus': value})['civilStatus'], value)
        with self.assertRaises(ClinicalError):
            patient_input({'civilStatus': 'complicated'})
        self.assertEqual(patient_input({'occupation': ' Driver '})['occupation'], 'Driver')
        with self.assertRaises(ClinicalError):
            patient_input({'occupation': 'x' * 101})

    def test_older_capitalised_civil_status_is_read_and_stored_in_lowercase(self):
        for value, stored in (('Single', 'single'), ('Married', 'married'), ('Divorced', 'divorced'), (' widowed ', 'widowed')):
            self.assertEqual(patient_input({'civilStatus': value})['civilStatus'], stored)

    def test_staff_mobile_number_accepts_the_same_formats_as_the_website(self):
        from services.secretary_invitations import phone_input
        for value in ('0917 123 4567', '+63 917 123 4567', '(02) 8123-4567 ext. 12', '0917-123-4567 x3'):
            self.assertEqual(phone_input(value), value)
        for value in ('', '123', 'call me', '0917 123 4567 ext. 1234567', None):
            with self.assertRaises(ClinicalError):
                phone_input(value)

    def test_guardian_phone_is_validated(self):
        self.assertEqual(patient_input({'guardianPhone': '0917 222 3333'})['guardianPhone'], '0917 222 3333')
        for value in ('abc', '123'):
            with self.assertRaises(ClinicalError):
                patient_input({'guardianPhone': value})

    def test_only_a_doctor_changes_blood_type(self):
        old = {'bloodType': 'unknown'}
        with self.assertRaises(ClinicalError) as raised:
            enforce_patient_changes('Secretary', old, {'bloodType': 'O+'})
        self.assertEqual(raised.exception.status, 403)
        enforce_patient_changes('Doctor', old, {'bloodType': 'O+'})
        enforce_patient_changes('Secretary', old, {'civilStatus': 'married', 'occupation': 'Nurse'})

    def test_patient_can_update_own_civil_status_and_occupation(self):
        row = {'name': 'Sample Patient', 'civilStatus': 'single'}
        self.assertEqual(settings_view(row)['civilStatus'], 'single')
        self.assertEqual(settings_view({})['civilStatus'], 'unknown')
        changes = settings_changes({'civilStatus': 'married', 'occupation': ' Engineer ', 'expectedVersion': settings_version(row)}, row)
        self.assertEqual((changes['civilStatus'], changes['occupation']), ('married', 'Engineer'))
        with self.assertRaises(ClinicalError):
            settings_changes({'civilStatus': 'other', 'expectedVersion': settings_version(row)}, row)


class BloodTypeAtSigningTests(unittest.TestCase):
    def setUp(self):
        self.flow = workflows.Phase2WorkflowTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)

    def test_signing_saves_the_blood_type_to_the_patient_record(self):
        command = {**self.flow.command, 'patientUpdate': {**self.flow.command.get('patientUpdate', {}), 'bloodType': 'B+'}}
        with patch('routes.pdf_generator.generate_prescription_pdf'):
            result = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(result.status_code, 200, result.json)
        patient_id = command['patientId']
        self.assertEqual(self.flow.db.data['patients'][patient_id]['bloodType'], 'B+')

    def test_an_unlisted_blood_type_is_refused_at_signing(self):
        command = {**self.flow.command, 'patientUpdate': {**self.flow.command.get('patientUpdate', {}), 'bloodType': 'Z'}}
        with patch('routes.pdf_generator.generate_prescription_pdf'):
            result = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.assertEqual(result.status_code, 400, result.json)


class DoctorCredentialsTests(unittest.TestCase):
    def changes(self, data):
        from services import doctor_settings
        row = {'specialty': 'Internal Medicine', 'prcNumber': '0012345'}
        return doctor_settings.changes({**data, 'expectedVersion': doctor_settings.version(row)}, row)

    def test_credentials_are_printed_after_the_name(self):
        self.assertEqual(doctor_title('Juan Dela Cruz', 'MD, FPCP'), 'Juan Dela Cruz, MD, FPCP')
        self.assertEqual(doctor_title('Juan Dela Cruz', ''), 'Juan Dela Cruz, MD')
        self.assertEqual(doctor_title('Juan Dela Cruz, MD', 'MD'), 'Juan Dela Cruz, MD')
        self.assertEqual(doctor_title('Dr. Ana Reyes'), 'Dr. Ana Reyes')

    def test_credentials_setting_accepts_letters_and_refuses_markup(self):
        self.assertEqual(self.changes({'credentials': ' MD, FPCP '})['credentials'], 'MD, FPCP')
        self.assertEqual(self.changes({'credentials': ''})['credentials'], '')
        for value in ('<b>MD</b>', '123', 'MD; DROP'):
            with self.assertRaises(ClinicalError):
                self.changes({'credentials': value})

    def test_certificates_show_civil_status_when_recorded(self):
        self.assertEqual(patient_details('female', 34, 'married'), 'Female, 34 years old, Married')
        self.assertEqual(patient_details('female', 34, 'unknown'), 'Female, 34 years old')
        self.assertEqual(patient_details('female', 34), 'Female, 34 years old')


if __name__ == '__main__':
    unittest.main()
