"""A doctor booking an appointment chooses among colleagues at their own clinics only."""
import unittest

import test_phase1_access as fixtures


class DoctorListScopeTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        users = self.fixture.db.data['users']
        users['doctor-a'].update(affiliations=[{'name': 'Shared Clinic'}])
        users['doctor-b'].update(affiliations=[{'name': 'Other Clinic'}], isActive=True)
        users['colleague'] = {'role': 'Doctor', 'name': 'Dr. Colleague', 'isActive': True, 'affiliations': [{'name': 'Shared Clinic'}, {'name': 'Elsewhere'}]}

    def test_a_doctor_sees_only_doctors_who_share_a_clinic(self):
        response = self.fixture.call('doctor-a', 'get', '/doctors/')
        self.assertEqual(response.status_code, 200, response.json)
        ids = {row['id'] for row in response.json['data']}
        self.assertIn('colleague', ids); self.assertIn('doctor-a', ids)
        self.assertNotIn('doctor-b', ids)


if __name__ == '__main__':
    unittest.main()
