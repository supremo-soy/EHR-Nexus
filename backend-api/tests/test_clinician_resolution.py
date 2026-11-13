"""Patient clinician labels and secretary clinic boundaries with synthetic data."""
import unittest
import test_phase1_access as fixtures
from services.clinician_names import fill_missing_clinician_names


class ClinicianResolutionTests(unittest.TestCase):
    setUp = fixtures.Phase1AccessTests.setUp
    call = fixtures.Phase1AccessTests.call

    def test_only_verified_doctor_profiles_resolve_missing_labels(self):
        self.db.data['users']['doctor-a'].update(f_name='Synthetic', l_name='Clinician')
        rows = [{'doctorId': 'doctor-a'}, {'doctorId': 'doctor-a', 'doctorName': 'Recorded doctor'},
                {'doctorId': 'missing'}, {'doctorId': 'patient-a'}]
        fill_missing_clinician_names(self.db, rows)
        self.assertEqual(rows[0]['doctorName'], 'Synthetic Clinician')
        self.assertEqual(rows[0]['doctorNameSource'], 'current-profile')
        self.assertEqual(rows[1]['doctorName'], 'Recorded doctor')
        self.assertNotIn('doctorName', rows[2])
        self.assertNotIn('doctorName', rows[3])

    def test_patient_appointment_and_consultation_fill_matching_profile_only(self):
        self.db.data['users']['doctor-a']['name'] = 'Synthetic Doctor'
        self.db.data['appointments']['a']['doctorId'] = 'doctor-a'
        self.db.data['consultations']['a']['doctorId'] = 'doctor-a'
        for path in ('/appointments/', '/consultations/record-a'):
            response = self.call('patient-a', 'get', path)
            self.assertEqual(response.status_code, 200, response.json)
            row = next(item for item in response.json if item['id'] == 'a')
            self.assertEqual(row['doctorName'], 'Synthetic Doctor')
            self.assertEqual(row['doctorNameSource'], 'current-profile')
        self.assertNotIn('doctorName', self.db.data['appointments']['a'])
        self.assertNotIn('doctorName', self.db.data['consultations']['a'])

    def test_secretary_doctor_directory_only_contains_own_clinic(self):
        self.db.data['users']['secretary']['clinic'] = 'Clinic A'
        self.db.data['users']['doctor-a'].update(clinic='Clinic A', f_name='Alex', l_name='Doctor')
        self.db.data['users']['doctor-b'].update(clinic='Clinic B', name='Foreign Doctor')
        response = self.call('secretary', 'get', '/doctors/')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual([(r['id'], r['name']) for r in response.json['data']], [('doctor-a', 'Alex Doctor')])

    def test_new_booking_uses_doctor_profile_instead_of_client_supplied_name(self):
        from services.scheduling import normalize, prepare_booking
        self.db.data['users']['doctor-a']['name'] = 'Synthetic Doctor'
        row = normalize({'patientId': 'record-a', 'doctorId': 'doctor-a', 'doctorName': 'Incorrect name',
                         'date': fixtures.future_booking_day(), 'time': '09:00', 'status': 'confirmed'})
        prepare_booking(self.db, fixtures.BufferedTransaction(), row, 'new-booking')
        self.assertEqual(row['doctorName'], 'Synthetic Doctor')


if __name__ == '__main__':
    unittest.main()
