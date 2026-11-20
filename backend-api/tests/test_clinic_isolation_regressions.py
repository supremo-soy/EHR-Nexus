"""Regression coverage for clinic boundaries using synthetic records only."""
import unittest
from unittest.mock import patch

import test_phase1_access as fixtures
from services.clinic_registration import patient_clinics, patient_reference_visible


class ClinicIsolationRegressionTests(unittest.TestCase):
    setUp = fixtures.Phase1AccessTests.setUp
    call = fixtures.Phase1AccessTests.call

    def test_only_assigned_doctor_can_update_own_clinic(self):
        key_a, key_b = 'a' * 64, 'b' * 64
        self.db.data['clinics'] = {
            key_a: {'name': 'Clinic A', 'address': 'Address A', 'contact': 'Phone A', 'administratorDoctorId': 'doctor-a'},
            key_b: {'name': 'Clinic B', 'address': 'Address B', 'contact': 'Phone B', 'administratorDoctorId': 'doctor-b'},
        }
        self.db.data['users']['doctor-a'].update(managedClinicIds=[key_a], affiliations=[{'id': key_a, 'name': 'Clinic A'}])
        data = {'address': 'Updated A', 'contact': 'New phone', 'expectedRevision': 0}
        with patch('services.clinic_registration.atomic', side_effect=fixtures.memory_atomic):
            response = self.call('doctor-a', 'put', '/profile/clinic-details/' + key_b, json=data)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(self.db.data['clinics'][key_b]['address'], 'Address B')
            response = self.call('doctor-a', 'put', '/profile/clinic-details/' + key_a, json=data)
            self.assertEqual(response.status_code, 200, response.json)
            self.assertEqual(self.db.data['clinics'][key_a]['address'], 'Updated A')
            self.assertEqual(self.call('doctor-a', 'put', '/profile/clinic-details/' + key_a, json=data).status_code, 409)
            self.db.data['clinics'][key_a]['administratorDoctorId'] = 'doctor-b'
            self.assertEqual(self.call('doctor-a', 'put', '/profile/clinic-details/' + key_a, json={**data, 'expectedRevision': 1}).status_code, 403)

    def test_clinic_phone_and_email_are_stored_separately(self):
        from services.clinic_registration import split_contact
        key = 'a' * 64
        self.db.data['clinics'] = {key: {'name': 'Clinic A', 'address': 'Address A', 'contact': '0917 000 0000 / clinic@example.test', 'administratorDoctorId': 'doctor-a'}}
        self.db.data['users']['doctor-a'].update(managedClinicIds=[key], affiliations=[{'id': key, 'name': 'Clinic A'}])
        with patch('services.clinic_registration.atomic', side_effect=fixtures.memory_atomic):
            listed = self.call('doctor-a', 'get', '/profile/clinic-details').json['data'][0]
            # Older combined contact is split for the form.
            self.assertEqual((listed['phone'], listed['email']), ('0917 000 0000', 'clinic@example.test'))
            bad = self.call('doctor-a', 'put', '/profile/clinic-details/' + key, json={'address': 'A', 'phone': '', 'email': 'not-an-email', 'expectedRevision': 0})
            self.assertEqual(bad.status_code, 400)
            empty = self.call('doctor-a', 'put', '/profile/clinic-details/' + key, json={'address': 'A', 'phone': '', 'email': '', 'expectedRevision': 0})
            self.assertEqual(empty.status_code, 400)
            saved = self.call('doctor-a', 'put', '/profile/clinic-details/' + key, json={'address': 'A', 'phone': '032 123 4567', 'email': 'front@example.test', 'expectedRevision': 0})
            self.assertEqual(saved.status_code, 200, saved.json)
        row = self.db.data['clinics'][key]
        self.assertEqual((row['phone'], row['email'], row['contact']), ('032 123 4567', 'front@example.test', '032 123 4567 / front@example.test'))
        self.assertEqual(split_contact({'contact': 'clinic@example.test'}), ('', 'clinic@example.test'))

    def test_consultation_history_excludes_foreign_merged_identity(self):
        self.db.data['users']['doctor-a'].update(managedClinicIds=['clinic-a'], affiliations=[{'id': 'clinic-a', 'name': 'Clinic A'}])
        self.db.data['patients']['record-a']['clinic'] = 'Clinic A'
        self.db.data['patients']['record-b'].update(clinic='Clinic B', mergedInto='record-a')
        self.db.data['patients']['same-clinic'] = {'clinic': 'Clinic A', 'mergedInto': 'record-a'}
        self.db.data['consultations'] = {
            'foreign': {'patientId': 'record-b', 'doctorId': 'doctor-a', 'status': 'Finalized', 'soap': {'subjective': 'foreign'}},
            'local': {'patientId': 'same-clinic', 'doctorId': 'doctor-a', 'status': 'Finalized', 'soap': {'subjective': 'local'}},
        }
        response = self.call('doctor-a', 'get', '/consultations/record-a')
        self.assertEqual(response.status_code, 200)
        self.assertEqual({record['id'] for record in response.json}, {'local'})

    def test_legacy_doctor_cannot_see_unassigned_patients_in_multiclinic_setup(self):
        self.db.data['users']['doctor-a'] = {'role': 'Doctor'}
        self.db.data['clinics'] = {'clinic-b': {'name': 'Clinic B'}}
        self.db.data['patients']['unassigned'] = {'name': 'Synthetic'}
        actor = {'uid': 'doctor-a', 'role': 'Doctor'}
        self.assertFalse(patient_reference_visible(self.db, 'unassigned', patient_clinics(self.db, actor)))
        self.db.data['clinics'] = {}
        self.assertTrue(patient_reference_visible(self.db, 'unassigned', patient_clinics(self.db, actor)))

    def test_merge_rejects_different_clinics(self):
        self.db.data['patients']['record-a']['clinic'] = 'Clinic A'
        self.db.data['patients']['record-b']['clinic'] = 'Clinic B'
        source = self.call('admin', 'get', '/patients/record-b').json
        target = self.call('admin', 'get', '/patients/record-a').json
        response = self.call('admin', 'post', '/patients/record-b/merge/record-a', json={
            'reason': 'Synthetic duplicate review', 'expectedSourceVersion': source['version'],
            'expectedTargetVersion': target['version'], 'reviewedPatient': {},
        })
        self.assertEqual(response.status_code, 409)
        self.assertNotIn('mergedInto', self.db.data['patients']['record-b'])


if __name__ == '__main__':
    unittest.main()
