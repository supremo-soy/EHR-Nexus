"""Patient registration uses synthetic identities and an in-memory database."""
import unittest
import test_phase1_access as fixtures


class PatientRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db

    def create(self, changes=None, actor='secretary'):
        return self.fixture.call(actor, 'post', '/patients/', json={'id': 'registration-synthetic-stable-id',
            'f_name': 'Alex', 'm_name': 'Sample', 'l_name': 'Rivera', 'suffixName': 'Jr.', 'dob': None,
            'gender': 'unknown', 'contactNumber': '0917 000 0001', 'email': '', **(changes or {})})

    def test_registration_keeps_name_parts_suffix_and_unknown_demographics(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.json)
        row = response.json['patient']
        self.assertEqual(row['id'], 'registration-synthetic-stable-id')
        self.assertEqual(row['name'], 'Alex Sample Rivera Jr.')
        self.assertEqual(row['name_lowercase'], 'alex sample rivera jr.')
        self.assertIsNone(row['age'])
        self.assertIsNone(row['dob'])
        self.assertEqual(row['gender'], 'unknown')
        self.assertEqual(row['allergyStatus'], 'unknown')

    def test_a_duplicate_email_is_refused_with_a_plain_message(self):
        from unittest.mock import patch
        clinic = self.fixture.db.data['users']['secretary'].get('clinic') or 'General Clinic'
        self.fixture.db.data['patients']['existing-email'] = {'name': 'Other Person', 'email': 'shared@example.test', 'clinic': clinic}
        with patch('firebase_admin.auth.get_user_by_email', side_effect=__import__('firebase_admin').auth.UserNotFoundError('none')):
            response = self.create({'email': 'Shared@Example.test'})
        self.assertEqual(response.status_code, 409, response.json)
        self.assertIn('already uses this email', response.json['message'])
        self.assertNotIn('registration-synthetic-stable-id', self.fixture.db.data['patients'])

    def test_a_staff_sign_in_email_is_refused(self):
        from unittest.mock import patch, MagicMock
        with patch('firebase_admin.auth.get_user_by_email', return_value=MagicMock(uid='doctor-a')):
            response = self.create({'email': 'doctor@example.test'})
        self.assertEqual(response.status_code, 409, response.json)
        self.assertIn('staff account', response.json['message'])

    def test_editing_an_email_to_another_patients_is_refused_regardless_of_capitals(self):
        from unittest.mock import patch
        import firebase_admin
        with patch('firebase_admin.auth.get_user_by_email', side_effect=firebase_admin.auth.UserNotFoundError('none')):
            first = self.create({'email': 'Juan@Mail.com'})
            self.assertEqual(first.status_code, 201, first.json)
            second = self.create({'id': 'registration-second-id', 'f_name': 'Other', 'contactNumber': '0917 000 0002'})
            self.assertEqual(second.status_code, 201, second.json)
            row = self.fixture.db.data['patients']['registration-second-id']
            from services.clinical_contract import patient_version
            edit = self.fixture.call('secretary', 'put', '/patients/registration-second-id', json={'email': 'JUAN@mail.com', 'expectedVersion': patient_version(row)})
        self.assertEqual(edit.status_code, 409, edit.json)
        self.assertIn('already uses this email', edit.json['message'])

    def test_same_creation_reference_cannot_create_a_second_record(self):
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 409)
        self.assertEqual(sum(key.startswith('registration-') for key in self.db.data['patients']), 1)
        fetched = self.fixture.call('secretary', 'get', '/patients/registration-synthetic-stable-id')
        self.assertEqual(fetched.status_code, 200, fetched.json)
        self.assertEqual(fetched.json['name'], 'Alex Sample Rivera Jr.')

    def test_missing_middle_name_and_suffix_do_not_insert_empty_name_segments(self):
        response = self.create({'m_name': '', 'suffixName': ''})
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json['patient']['name'], 'Alex Rivera')

    def test_supported_optional_details_are_preserved_without_creating_an_account(self):
        response = self.create({'dob': '2000-02-29', 'contactNumber': '+63 917 123 4567', 'address': 'Synthetic address',
            'guardianName': 'Sample Guardian', 'insuranceProvider': 'Sample HMO', 'policyNumber': 'SYNTHETIC-001',
            'emergencyContact': {'name': 'Jamie Cruz', 'phone': '09170000000', 'relationship': 'Sibling'}})
        self.assertEqual(response.status_code, 201, response.json)
        row = response.json['patient']
        self.assertEqual(row['emergencyContact']['name'], 'Jamie Cruz')
        self.assertEqual(row['policyNumber'], 'SYNTHETIC-001')
        self.assertEqual(row['ageProvenance'], 'derived-from-dob')
        self.assertNotIn('uid', row)
        self.assertNotIn('registration-synthetic-stable-id', self.db.data['users'])

    def test_doctor_and_secretary_share_registration_contract_but_patients_cannot_create_records(self):
        self.assertEqual(self.create(actor='doctor-a').status_code, 201)
        self.assertEqual(self.create({'id': 'denied-registration'}, actor='patient-a').status_code, 403)

    def test_suffix_updates_keep_structured_names_consistent_and_do_not_guess_legacy_name_parts(self):
        self.create()
        version = self.fixture.call('secretary', 'get', '/patients/registration-synthetic-stable-id').json['version']
        response = self.fixture.call('secretary', 'put', '/patients/registration-synthetic-stable-id', json={'suffixName': 'III', 'expectedVersion': version})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['patients']['registration-synthetic-stable-id']['name'], 'Alex Sample Rivera III')
        version = self.fixture.call('secretary', 'get', '/patients/record-a').json['version']
        self.fixture.call('secretary', 'put', '/patients/record-a', json={'suffixName': 'Jr.', 'expectedVersion': version})
        self.assertEqual(self.db.data['patients']['record-a']['name'], 'Synthetic A')

    def test_invalid_birth_dates_and_identity_fields_are_rejected_without_partial_creates(self):
        for change in ({'dob': '2099-01-01'}, {'dob': '2026-02-30'}, {'dob': '1800-01-01'}, {'uid': 'spoofed-login-link'}):
            response = self.create(change)
            self.assertEqual(response.status_code, 400, response.json)
            self.assertNotIn('registration-synthetic-stable-id', self.db.data['patients'])


if __name__ == '__main__':
    unittest.main()
