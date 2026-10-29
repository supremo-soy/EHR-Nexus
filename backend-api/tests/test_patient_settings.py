import copy
import unittest
from test_phase1_access import Phase1AccessTests


class PatientSettingsTests(unittest.TestCase):
    setUp = Phase1AccessTests.setUp
    call = Phase1AccessTests.call

    def details(self):
        response = self.call('patient-a', 'get', '/profile/patient-details')
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def save(self, **changes):
        return self.call('patient-a', 'put', '/profile/patient-details', json={'expectedVersion': self.details()['version'], **changes})

    def test_reads_only_canonical_own_record_without_database_keys(self):
        self.db.data['users']['patient-a']['name'] = 'Account display'
        row = self.db.data['patients']['record-a']
        row.update(dob='1990-04-12', allergies=['Penicillin'], medicalHistory={'private': 'not in this DTO'})
        view = self.details()
        self.assertEqual(view['registeredName'], 'Synthetic A')
        self.assertEqual(view['dob'], '1990-04-12')
        self.assertEqual(view['health']['allergies'], ['Penicillin'])
        self.assertNotIn('record-a', str(view))
        self.assertNotIn('patient-a', str(view))
        self.assertNotIn('medicalHistory', view)

    def test_patient_details_are_exclusive_to_patients_and_require_a_real_link(self):
        for actor in ('doctor-a', 'secretary', 'admin', 'hcw'):
            self.assertEqual(self.call(actor, 'get', '/profile/patient-details').status_code, 403)
        self.assertEqual(self.call('patient-b', 'get', '/profile/patient-details').status_code, 404)
        self.assertNotIn('patient-b', self.db.data['patients'])

    def test_small_patch_syncs_demographics_and_preserves_health_and_other_patients(self):
        before_b = copy.deepcopy(self.db.data['patients']['record-b'])
        self.db.data['patients']['record-a'].update(allergies=['Penicillin'], occupation='Existing work', isPregnant=None)
        response = self.save(dob='1990-04-12', sexAtBirth='female', address='Synthetic address',
                             emergencyContact={'name': 'Sample Contact', 'phone': '0900 000 0000', 'relationship': 'Sibling'})
        self.assertEqual(response.status_code, 200, response.json)
        row = self.db.data['patients']['record-a']
        self.assertEqual(row['dob'], '1990-04-12')
        self.assertEqual(row['allergies'], ['Penicillin'])
        self.assertEqual(row['occupation'], 'Existing work')
        self.assertIsNone(row['isPregnant'])
        self.assertEqual(self.db.data['users']['patient-a']['birthdate'], '1990-04-12')
        self.assertEqual(self.db.data['patients']['record-b'], before_b)
        # The returned version is usable for the next save after timestamps resolve.
        again = self.call('patient-a', 'put', '/profile/patient-details',
                          json={'expectedVersion': response.json['details']['version'], 'address': 'Second address'})
        self.assertEqual(again.status_code, 200, again.json)

    def test_stale_version_cannot_overwrite_new_clinic_data(self):
        token = self.details()['version']
        self.db.data['patients']['record-a']['dob'] = '1985-01-01'
        result = self.call('patient-a', 'put', '/profile/patient-details', json={'expectedVersion': token, 'dob': '1990-04-12'})
        self.assertEqual(result.status_code, 409)
        self.assertEqual(self.db.data['patients']['record-a']['dob'], '1985-01-01')

    def test_account_phone_save_does_not_invalidate_personal_details_in_same_view(self):
        token = self.details()['version']
        account = self.call('patient-a', 'put', '/account', json={'name': 'Display name', 'phone': '0900 000 0000', 'expectedRevision': 0})
        self.assertEqual(account.status_code, 200, account.json)
        result = self.call('patient-a', 'put', '/profile/patient-details', json={'expectedVersion': token, 'dob': '1990-04-12'})
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.db.data['patients']['record-a']['contactNumber'], '0900 000 0000')

    def test_read_only_health_name_and_patient_identity_cannot_be_written(self):
        for changes in ({'allergies': []}, {'name': 'Changed'}, {'patientId': 'record-b'}, {'role': 'Administrator'}):
            result = self.save(**changes)
            self.assertEqual(result.status_code, 400, result.json)
        self.assertEqual(self.db.data['patients']['record-a']['name'], 'Synthetic A')

    def test_future_dates_and_invalid_or_incomplete_contacts_fail_atomically(self):
        for changes in ({'dob': '2099-01-01'}, {'sexAtBirth': 'invalid'},
                        {'emergencyContact': {'name': 'Missing phone'}},
                        {'emergencyContact': {'name': 'Contact', 'phone': 123}},
                        {'emergencyContact': {'name': 'Contact', 'phone': '123', 'patientId': 'record-b'}}):
            original = copy.deepcopy(self.db.data)
            result = self.save(**changes)
            self.assertEqual(result.status_code, 400, result.json)
            self.assertEqual(self.db.data, original)


if __name__ == '__main__':
    unittest.main()
