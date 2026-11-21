"""Prescriptions and doctor settings require the prescriber's PRC number (registration identity on documents)."""
import unittest
from unittest.mock import patch

import test_phase2_workflows as workflows
from services.clinical_contract import ClinicalError
from services.encounters import prescriber_registration


class PrescriberRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.flow = workflows.Phase2WorkflowTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        self.doctor = self.flow.db.data['users']['doctor-a']

    def sign(self, command=None):
        with patch('routes.pdf_generator.generate_prescription_pdf'):
            return self.flow.call('doctor-a', 'post', '/consultations/complete', json=command or self.flow.command)

    def test_registration_is_the_prc_number_or_license(self):
        self.assertEqual(prescriber_registration({'prcNumber': ' 0012345 '}), '0012345')
        self.assertEqual(prescriber_registration({'prcNumber': '', 'license': 'LIC-9'}), 'LIC-9')
        self.assertEqual(prescriber_registration({'prcNumber': '   '}), '')
        self.assertEqual(prescriber_registration({}), '')

    def test_a_prescription_cannot_be_signed_without_a_prc_number(self):
        self.doctor.pop('prcNumber', None)
        before = {name: dict(self.flow.db.data.get(name, {})) for name in ('orders', 'consultations', 'medications')}
        result = self.sign()
        self.assertEqual(result.status_code, 409, result.json)
        self.assertIn('PRC number', result.json['message'])
        for name, rows in before.items():  # nothing was signed or issued
            self.assertEqual(self.flow.db.data.get(name, {}), rows)

    def test_a_prescription_cannot_be_signed_without_a_ptr_number(self):
        self.doctor.pop('ptrNumber', None)
        result = self.sign()
        self.assertEqual(result.status_code, 409, result.json)
        self.assertIn('PTR number', result.json['message'])
        self.assertNotIn('PRC number', result.json['message'])

    def test_both_missing_numbers_are_named_together(self):
        self.doctor.pop('ptrNumber', None)
        self.doctor.pop('prcNumber', None)
        self.assertIn('PRC number and PTR number', self.sign().json['message'])

    def test_a_visit_without_a_prescription_does_not_need_a_ptr_number(self):
        self.doctor.pop('ptrNumber', None)
        command = {key: value for key, value in self.flow.command.items() if key not in ('medications', 'medicationReview')}
        self.assertEqual(self.sign(command).status_code, 200)

    def test_a_license_number_also_identifies_the_prescriber(self):
        self.doctor.pop('prcNumber', None)
        self.doctor['license'] = 'SYN-LICENSE-1'
        self.assertEqual(self.sign().status_code, 200)

    def test_a_visit_without_a_prescription_does_not_need_a_prc_number(self):
        self.doctor.pop('prcNumber', None)
        command = {key: value for key, value in self.flow.command.items() if key not in ('medications', 'medicationReview')}
        result = self.sign(command)
        self.assertEqual(result.status_code, 200, result.json)

    def test_signed_prescriptions_carry_the_prc_number(self):
        result = self.sign()
        self.assertEqual(result.status_code, 200, result.json)
        order = self.flow.db.data['orders'][result.json['completion']['orderIds'][0]]
        self.assertEqual(order['prescriptionSnapshot']['doctor']['prcNumber'], 'SYN-PRC-0001')


class DoctorSettingsRequiredFieldsTests(unittest.TestCase):
    def changes(self, data, row=None):
        from services import doctor_settings
        row = row or {'specialty': 'Internal Medicine', 'prcNumber': '0012345'}
        return doctor_settings.changes({**data, 'expectedVersion': doctor_settings.version(row)}, row)

    def test_specialty_and_prc_number_cannot_be_cleared(self):
        for key, label in (('specialty', 'Specialty'), ('prcNumber', 'PRC number')):
            with self.assertRaises(ClinicalError) as raised:
                self.changes({key: '   '})
            self.assertIn(label, str(raised.exception))

    def test_optional_professional_details_can_be_blank(self):
        result = self.changes({'license': '', 'ptrNumber': '', 'extension': '', 'specialty': 'Family Medicine', 'prcNumber': '0012345'})
        self.assertEqual((result['specialty'], result['ptrNumber']), ('Family Medicine', ''))


if __name__ == '__main__':
    unittest.main()
