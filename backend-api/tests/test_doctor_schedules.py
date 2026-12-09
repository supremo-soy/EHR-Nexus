"""Secretaries set the days and hours each doctor sees patients at their clinic. Synthetic records only."""
import unittest
from unittest.mock import patch
from datetime import datetime
import test_phase1_access as fixtures
from services.clinical_contract import CLINIC_TZ

WEEK = {'workingDays': ['Monday', 'Wednesday'], 'startTime': '13:00', 'endTime': '15:00', 'slotMinutes': 30, 'blockedDates': []}


class DoctorScheduleTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.db.data['users']['doctor-a'].update(name='Synthetic Doctor', role='Doctor', isActive=True)
        self.db.data.setdefault('appointments', {})
        # A fixed "now" before the test dates keeps past-time filtering out of the way.
        clock = patch('routes.doctors.datetime.datetime', wraps=datetime)
        self.now = clock.start(); self.now.now.return_value = datetime(2026, 10, 1, 8, 0, tzinfo=CLINIC_TZ)
        self.addCleanup(clock.stop)
        booking_clock = patch('services.appointment_billing.now', return_value=self.now.now.return_value)
        booking_clock.start(); self.addCleanup(booking_clock.stop)

    def save(self, body, actor='doctor-a', doctor='doctor-a'):
        body = {'clinicName': 'General Clinic', **body}
        return self.fixture.call(actor, 'put', f'/doctors/schedules/{doctor}', json=body)

    def slots(self, date):
        response = self.fixture.call('secretary', 'get', f'/doctors/availability/doctor-a?date={date}')
        self.assertEqual(response.status_code, 200, response.json)
        return response.json['slots']

    def test_saved_days_and_hours_decide_the_slots(self):
        self.assertIn('9:00 AM', self.slots('2026-11-02'))
        saved = self.save(WEEK)
        self.assertEqual(saved.status_code, 200, saved.json)
        self.assertEqual(saved.json['data']['schedule']['revision'], 1)
        self.assertEqual(self.slots('2026-11-02'), ['1:00 PM', '1:30 PM', '2:00 PM', '2:30 PM'])
        self.assertEqual(self.slots('2026-11-03'), [])
        listed = self.fixture.call('secretary', 'get', '/doctors/schedules').json['data']
        self.assertEqual([row['schedule']['startTime'] for row in listed['doctors'] if row['doctorId'] == 'doctor-a'], ['13:00'])

    def test_days_off_and_saturdays_follow_the_schedule(self):
        self.save({**WEEK, 'workingDays': ['Saturday'], 'blockedDates': ['2027-01-09']})
        self.assertEqual(self.slots('2027-01-02')[0], '1:00 PM')
        self.assertEqual(self.slots('2027-01-09'), [])

    def test_bookings_outside_the_schedule_are_refused(self):
        self.save(WEEK)
        payload = {'patientId': 'record-a', 'patientName': 'Synthetic A', 'doctorId': 'doctor-a', 'date': '2026-11-02', 'status': 'confirmed', 'durationMinutes': 30}
        self.assertEqual(self.fixture.call('secretary', 'post', '/appointments/', json={**payload, 'time': '09:00'}).status_code, 409)
        self.assertEqual(self.fixture.call('secretary', 'post', '/appointments/', json={**payload, 'date': '2026-11-03', 'time': '13:00'}).status_code, 409)

    def test_invalid_schedules_and_other_roles_are_refused(self):
        for body in ({**WEEK, 'workingDays': []}, {**WEEK, 'workingDays': ['Funday']}, {**WEEK, 'startTime': '15:00'}, {**WEEK, 'endTime': '25:00'},
                     {**WEEK, 'slotMinutes': 7}, {**WEEK, 'blockedDates': ['tomorrow']}, {**WEEK, 'extra': 1}):
            with self.subTest(body=body):
                self.assertEqual(self.save(body).status_code, 400)
        self.assertEqual(self.save(WEEK, actor='patient-a').status_code, 403)
        self.assertEqual(self.save(WEEK, doctor='doctor-b').status_code, 403)
        self.assertEqual(self.save(WEEK, actor='secretary').status_code, 409)
        self.assertEqual(self.save(WEEK, actor='secretary', doctor='missing').status_code, 404)
        self.assertFalse(self.db.data.get('doctor_schedules'))

    def test_a_stale_revision_is_refused(self):
        self.save(WEEK)
        self.assertEqual(self.save({**WEEK, 'startTime': '14:00'}).status_code, 409)
        self.assertEqual(self.save({**WEEK, 'startTime': '14:00', 'expectedRevision': 1}, actor='secretary').status_code, 200)

    def test_secretary_cannot_change_hours_over_a_confirmed_visit(self):
        self.assertEqual(self.save(WEEK).status_code, 200)
        self.db.data['appointments']['confirmed-visit'] = {
            'doctorId': 'doctor-a', 'date': '2099-11-04', 'time': '13:00',
            'status': 'confirmed', 'clinicName': 'General Clinic', 'durationMinutes': 30,
        }
        rejected = self.save({**WEEK, 'startTime': '14:00', 'expectedRevision': 1}, actor='secretary')
        self.assertEqual(rejected.status_code, 409, rejected.json)
        self.assertIn('confirmed visit', rejected.json['message'])

    def test_older_date_formats_do_not_block_saving_hours(self):
        self.assertEqual(self.save(WEEK).status_code, 200)
        start = datetime(2099, 11, 4, 13, 0, tzinfo=CLINIC_TZ)
        self.db.data['appointments'].update({
            # The day comes from startsAt when the stored date is in an older format.
            'old-format': {'doctorId': 'doctor-a', 'date': 'Nov 4, 2099', 'time': '1:00 PM', 'startsAt': start,
                           'status': 'confirmed', 'clinicName': 'General Clinic', 'durationMinutes': 30},
            'unreadable': {'doctorId': 'doctor-a', 'date': 'Some day', 'time': '??', 'status': 'confirmed', 'clinicName': 'General Clinic'}})
        rejected = self.save({**WEEK, 'startTime': '14:00', 'expectedRevision': 1})
        self.assertEqual(rejected.status_code, 409, rejected.json)
        self.assertIn('2099-11-04', rejected.json['message'])
        del self.db.data['appointments']['old-format']
        self.assertEqual(self.save({**WEEK, 'blockedDates': ['2099-12-18'], 'expectedRevision': 1}).status_code, 200)

    def test_clinic_hours_bound_the_doctor_hours(self):
        with patch('services.scheduling.clinic_hours', return_value=('08:00', '12:00')):
            self.assertEqual(self.save(WEEK).status_code, 400)
            self.assertEqual(self.save({**WEEK, 'startTime': '08:00', 'endTime': '10:00'}).status_code, 200)


if __name__ == '__main__':
    unittest.main()
