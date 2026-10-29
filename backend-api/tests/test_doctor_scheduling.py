"""Scheduling regressions use in-memory synthetic records, never live patients."""
import copy
import unittest
import test_phase1_access as fixtures


class DoctorSchedulingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.db.data['users']['doctor-a']['name'] = 'Synthetic Doctor'
        self.db.data['appointments'] = {'a': self.booking()}

    def booking(self, **extra):
        return {'patientId': 'record-a', 'patientName': 'Synthetic A', 'doctorId': 'doctor-a',
                'date': '2026-11-02', 'time': '09:00', 'status': 'pending', 'durationMinutes': 30,
                'revision': 2, 'reason': 'Synthetic request notes', **extra}

    def update(self, values, actor='doctor-a', appointment='a'):
        return self.fixture.call(actor, 'put', f'/appointments/{appointment}', json=values)

    def slots(self, query='', actor='doctor-a', doctor='doctor-a'):
        return self.fixture.call(actor, 'get', f'/doctors/availability/{doctor}?date=2026-11-02{query}')

    def test_reschedule_preserves_notes_and_uses_canonical_clinician_name(self):
        response = self.update({'date': '2026-11-03', 'time': '1:30 PM', 'durationMinutes': 60,
                                'doctorName': 'Spoofed label', 'expectedRevision': 2})
        self.assertEqual(response.status_code, 200, response.json)
        row = response.json['appointment']
        self.assertEqual((row['date'], row['time'], row['durationMinutes']), ('2026-11-03', '13:30', 60))
        self.assertEqual(row['reason'], 'Synthetic request notes')
        self.assertEqual(row['status'], 'pending')
        self.assertEqual(row['doctorName'], 'Synthetic Doctor')
        self.assertEqual(row['revision'], 3)

    def test_legacy_unassigned_requests_can_be_assigned_and_confirmed(self):
        self.db.data['appointments']['a'].update(doctorId='unknown', status='Pending Approval', revision=None)
        response = self.update({'doctorId': 'doctor-a', 'status': 'confirmed', 'expectedRevision': 0})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['doctorId'], 'doctor-a')
        self.assertEqual(response.json['appointment']['revision'], 1)

    def test_decline_is_a_versioned_status_update_not_a_delete(self):
        self.assertEqual(self.fixture.call('doctor-a', 'delete', '/appointments/a').status_code, 403)
        response = self.update({'status': 'declined', 'expectedRevision': 2})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertIn('a', self.db.data['appointments'])
        self.assertEqual(response.json['appointment']['status'], 'declined')
        self.assertEqual(self.update({'time': '10:00', 'expectedRevision': 3}).status_code, 409)

    def test_malformed_historical_requests_can_still_be_closed(self):
        self.db.data['appointments']['a'].update(date=None, time='unreadable')
        response = self.update({'status': 'declined', 'expectedRevision': 2})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['time'], 'unreadable')

    def test_conflicts_and_stale_revisions_leave_original_unchanged(self):
        self.db.data['appointments']['other'] = self.booking(time='10:00', durationMinutes=60, patientId='record-b')
        before = copy.deepcopy(self.db.data['appointments']['a'])
        for payload in ({'time': '10:30', 'expectedRevision': 2}, {'time': '09:30', 'expectedRevision': 1},
                        {'time': '08:30', 'expectedRevision': 2}, {'date': '2026-11-01', 'expectedRevision': 2}):
            response = self.update(payload)
            self.assertEqual(response.status_code, 409, response.json)
            self.assertEqual(before, self.db.data['appointments']['a'])

    def test_cross_doctor_and_completed_mutations_are_rejected(self):
        self.assertEqual(self.update({'time': '10:00'}, actor='doctor-b').status_code, 403)
        self.db.data['appointments']['a']['status'] = 'Completed'
        self.assertEqual(self.update({'time': '10:00', 'expectedRevision': 2}).status_code, 409)

    def test_invalid_revision_and_manual_completion_are_rejected(self):
        self.assertEqual(self.update([]).status_code, 400)
        for value in (True, -1, '2', 2.5):
            self.assertEqual(self.update({'status': 'confirmed', 'expectedRevision': value}).status_code, 400)
        self.assertEqual(self.update({'status': ' Completed ', 'expectedRevision': 2}).status_code, 400)
        self.assertEqual(self.fixture.call('doctor-a', 'post', '/appointments/', json=self.booking(status='Completed')).status_code, 400)

    def test_rescheduling_availability_excludes_only_the_authorized_original(self):
        self.db.data['appointments']['other'] = self.booking(time='10:00', patientId='record-b')
        normal = self.slots().json['slots']
        reschedule = self.slots('&excludeAppointmentId=a').json['slots']
        self.assertNotIn('9:00 AM', normal)
        self.assertIn('9:00 AM', reschedule)
        self.assertNotIn('10:00 AM', reschedule)

    def test_availability_duration_covers_the_entire_interval(self):
        self.db.data['appointments']['other'] = self.booking(time='10:00')
        slots = self.slots('&excludeAppointmentId=a&durationMinutes=60').json['slots']
        self.assertIn('9:00 AM', slots)
        self.assertNotIn('9:30 AM', slots)
        self.assertIn('4:00 PM', slots)
        self.assertNotIn('4:30 PM', slots)

    def test_original_off_grid_start_is_preserved_only_if_still_available(self):
        self.db.data['appointments']['a']['time'] = '09:45'
        self.assertIn('9:45 AM', self.slots('&excludeAppointmentId=a').json['slots'])
        self.db.data['appointments']['other'] = self.booking(time='10:00')
        self.assertNotIn('9:45 AM', self.slots('&excludeAppointmentId=a').json['slots'])

    def test_availability_exclusion_enforces_patient_and_doctor_ownership(self):
        self.assertEqual(self.slots('&excludeAppointmentId=a', actor='doctor-b').status_code, 403)
        self.assertEqual(self.slots('&excludeAppointmentId=a', actor='patient-b').status_code, 403)
        self.assertEqual(self.slots('&excludeAppointmentId=a', actor='patient-a').status_code, 200)
        self.assertEqual(self.slots('&excludeAppointmentId=missing').status_code, 404)
        self.assertEqual(self.slots('&excludeAppointmentId=bad/reference').status_code, 400)
        self.db.data['appointments']['a']['status'] = 'completed'
        self.assertEqual(self.slots('&excludeAppointmentId=a').status_code, 409)

    def test_legacy_pending_approval_reserves_availability_and_conflicts(self):
        self.db.data['appointments']['a']['status'] = ' Pending Approval '
        self.assertNotIn('9:00 AM', self.slots().json['slots'])
        self.db.data['appointments']['other'] = self.booking(time='10:00', status='Confirmed')
        response = self.update({'time': '10:00', 'expectedRevision': 2})
        self.assertEqual(response.status_code, 409, response.json)

    def test_bad_availability_inputs_and_blocked_dates_are_explicit(self):
        for duration in ('0', '241', 'text', '30.5'):
            self.assertEqual(self.slots('&durationMinutes=' + duration).status_code, 400)
        self.db.data['users']['doctor-a']['availability'] = {'blockedDates': ['2026-11-02']}
        self.assertEqual(self.slots('&excludeAppointmentId=a').json['slots'], [])

    def test_booking_notifications_are_private_atomic_and_versioned(self):
        self.db.data['users']['patient-a']['patientId'] = 'record-a'
        response = self.update({'status':'confirmed','expectedRevision':2})
        self.assertEqual(response.status_code,200,response.json)
        notices = self.db.data.get('notifications',{})
        patient = [row for row in notices.values() if row['recipientId']=='patient-a']
        self.assertEqual(len(patient),1)
        self.assertEqual(patient[0]['href'],'/patient/appointments')
        self.assertEqual(patient[0]['category'],'appointments')
        self.assertNotIn('Synthetic request notes',str(notices))
        self.assertFalse(any(row['recipientId']=='patient-b' for row in notices.values()))
        before = copy.deepcopy(notices)
        self.assertEqual(self.update({'time':'11:00','expectedRevision':2}).status_code,409)
        self.assertEqual(before,self.db.data['notifications'])

    def test_note_only_change_does_not_send_booking_notice(self):
        response = self.update({'notes':'Administrative correction','expectedRevision':2})
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.db.data.get('notifications',{}),{})

    def test_booking_notices_only_reach_current_and_previous_booking_clinics(self):
        from services.appointment_notifications import notification_plan
        self.db.data['users']['doctor-a'].update(clinic='Clinic A',affiliations=[{'name':'Clinic A'},{'name':'Clinic B'},{'name':'Clinic C'}])
        for suffix in ('A','B','C'):
            self.db.data['users']['secretary-'+suffix]={'role':'Secretary','clinic':'Clinic '+suffix,'isActive':True}
        row=self.booking(clinicName='Clinic A')
        def recipients(plan):
            from services.workflow_notifications import write_plan
            from test_phase1_access import memory_atomic
            from workflow_notice_support import drain
            self.db.data['notifications'] = {}
            self.db.data['appointment_notification_jobs'] = {}
            memory_atomic(self.db, lambda tx: write_plan(self.db, tx, plan))
            drain(self.db)
            return {notice['recipientId'] for notice in self.db.data['notifications'].values() if notice['recipientId'].startswith('secretary-')}
        self.assertEqual(recipients(notification_plan(self.db,None,row,'a','doctor-a')),{'secretary-A'})
        moved={**row,'clinicName':'Clinic B','revision':3}
        self.assertEqual(recipients(notification_plan(self.db,None,moved,'a','doctor-a',row)),{'secretary-A','secretary-B'})
        legacy=self.booking()
        self.assertEqual(recipients(notification_plan(self.db,None,legacy,'a','doctor-a')),{'secretary-A'})
        quoted={**row,'feeQuote':{'clinicName':'Clinic B'}}
        self.assertEqual(recipients(notification_plan(self.db,None,quoted,'a','doctor-a')),{'secretary-B'})

    def test_server_rejects_impossible_body_measurements(self):
        from utils.validators import validate_vitals
        for sample in ({'weight':-2},{'height':-1},{'weight':'not a number'},{'height':251}):
            self.assertFalse(validate_vitals(sample)[0],sample)
        self.assertTrue(validate_vitals({'weight':68.5,'height':170,'temp':98.6,'temperatureUnit':'F'})[0])

    def test_missing_or_stale_revision_cannot_overwrite_or_cancel_booking(self):
        self.assertEqual(self.update({'notes':'Fresh edit','expectedRevision':2}).status_code,200)
        for method,payload in [('put',{'notes':'Stale overwrite'}),('delete',{}),('delete',{'expectedRevision':2})]:
            response=self.fixture.call('secretary',method,'/appointments/a',json=payload)
            self.assertEqual(response.status_code,409,response.json)
        self.assertEqual(self.db.data['appointments']['a']['notes'],'Fresh edit')
        self.assertEqual(self.fixture.call('secretary','delete','/appointments/a',json={'expectedRevision':3}).status_code,200)

    def test_clinic_hours_constrain_availability_and_final_booking(self):
        self.db.data['users']['doctor-a']['affiliations']=[{'name':'Afternoon Clinic','startTime':'14:00','endTime':'17:00'}, {'name':'Morning Clinic','startTime':'09:00','endTime':'12:00'}]
        afternoon=self.slots('&excludeAppointmentId=a&clinicName=Afternoon%20Clinic')
        self.assertEqual(afternoon.status_code,200,afternoon.json)
        self.assertIn('2:00 PM',afternoon.json['slots']);self.assertNotIn('9:00 AM',afternoon.json['slots'])
        morning=self.slots('&excludeAppointmentId=a&clinicName=Morning%20Clinic')
        self.assertIn('9:00 AM',morning.json['slots']);self.assertNotIn('2:00 PM',morning.json['slots'])
        self.assertEqual(self.update({'time':'10:00','clinicName':'Afternoon Clinic','expectedRevision':2}).status_code,409)
        saved=self.update({'time':'14:00','clinicName':'Afternoon Clinic','expectedRevision':2})
        self.assertEqual(saved.status_code,200,saved.json)
        self.assertEqual(saved.json['appointment']['clinicName'],'Afternoon Clinic')


if __name__ == '__main__':
    unittest.main()
