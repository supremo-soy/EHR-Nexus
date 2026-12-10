"""Read-only doctor worklist and history filtering using synthetic records."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import test_phase1_access as fixtures


class ConsultationQueueTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.now = datetime(2026, 10, 14, 17, 0, tzinfo=timezone.utc)
        self.db.data['appointments'] = {
            'confirmed': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-15', 'time': '09:00', 'status': 'confirmed'},
            'request': {'patientId': 'record-b', 'doctorId': 'doctor-a', 'date': '2026-10-15', 'time': '13:00', 'status': 'pending'},
            'unassigned': {'patientId': 'record-a', 'date': '2026-10-15', 'status': 'approved'},
            'other': {'patientId': 'record-a', 'doctorId': 'doctor-b', 'date': '2026-10-15', 'status': 'confirmed'},
            'completed': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-15', 'status': 'completed'},
            'cancelled': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-15', 'status': 'cancelled'},
            'tomorrow': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2026-10-16', 'status': 'confirmed'},
        }
        self.db.data['clinical_drafts'] = {'own': self.draft('record-a', appointment='confirmed'),
            'other-owner': self.draft('record-b', owner='doctor-b')}

    def draft(self, patient, owner='doctor-a', appointment=None, **extra):
        return {'ownerId': owner, 'patientId': patient, 'savedAt': self.now.isoformat(),
                'expiresAt': self.now + timedelta(days=7), 'formData': {'subjective': 'Private synthetic note', 'appointmentId': appointment}, **extra}

    def queue(self, actor='doctor-a'):
        from services.consultation_queue import consultation_queue
        with patch('services.consultation_queue.datetime') as clock:
            clock.now.return_value = self.now
            clock.strptime.side_effect = datetime.strptime
            return self.fixture.call(actor, 'get', '/consultations/queue')

    def test_clinic_day_scope_and_counts_are_based_on_bookings(self):
        response = self.queue()
        self.assertEqual(response.status_code, 200, response.json)
        data = response.json
        self.assertEqual(data['clinicDate'], '2026-10-15')
        self.assertEqual({row['id'] for row in data['appointments']}, {'confirmed', 'request', 'unassigned'})
        self.assertEqual(data['completedToday'], 1)
        by_id = {row['id']: row for row in data['appointments']}
        self.assertTrue(by_id['confirmed']['canStart'])
        self.assertFalse(by_id['request']['canStart'])
        self.assertFalse(by_id['unassigned']['canStart'])
        self.assertTrue(by_id['unassigned']['needsAssignment'])
        self.assertEqual(by_id['unassigned']['status'], 'confirmed')

    def test_draft_summaries_are_owner_private_and_omit_all_note_content(self):
        data = self.queue().json
        self.assertEqual(len(data['drafts']), 1)
        self.assertEqual(data['drafts'][0]['appointmentId'], 'confirmed')
        self.assertTrue(data['drafts'][0]['canResume'])
        for hidden in ('subjective', 'formData', 'Private synthetic note', 'ownerId'):
            self.assertNotIn(hidden, str(data))
        self.assertNotIn('other-owner', str(data))

    def test_expired_cleared_archived_and_missing_patient_drafts_are_excluded(self):
        self.db.data['clinical_drafts'] = {'expired': self.draft('record-a', expiresAt=self.now-timedelta(seconds=1)),
            'cleared': self.draft('record-a', formData=None), 'missing': self.draft('missing'),
            'archived': self.draft('record-b')}
        self.db.data['patients']['record-b']['isDeleted'] = True
        self.assertEqual(self.queue().json['drafts'], [])
        self.assertNotIn('request', [row['id'] for row in self.queue().json['appointments']])

    def test_resuming_never_substitutes_a_different_appointment(self):
        for appointment in ('cancelled', 'completed', 'other', 'missing', 'request'):
            self.db.data['clinical_drafts'] = {'own': self.draft('record-a', appointment=appointment)}
            row = self.queue().json['drafts'][0]
            self.assertEqual(row['appointmentId'], appointment)
            self.assertFalse(row['canResume'])
        self.db.data['clinical_drafts'] = {'own': self.draft('record-a')}
        self.assertTrue(self.queue().json['drafts'][0]['canResume'])

    def test_production_skips_the_older_date_format_scan(self):
        # Every booking is saved as YYYY-MM-DD, so production does not scan other days (Firestore read quota).
        import os
        from services import operations
        self.db.data['appointments'].update({f'past-{i}': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': f'2026-09-{i+1:02}', 'status': 'completed'} for i in range(30)})
        counted = []
        original = operations.record_reads
        with patch.dict(os.environ, {'QUEUE_LEGACY_DATES': 'false'}), patch('services.worklist_pages.record_reads', side_effect=lambda n: (counted.append(n), original(n))):
            response = self.queue()
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual({row['id'] for row in response.json['appointments']}, {'confirmed', 'request', 'unassigned'})
        self.assertLess(sum(counted), 15)  # today's bookings and drafts only, not the 30 older visits
        self.assertFalse(response.json['hasMore'])

    def test_legacy_dates_and_case_normalization(self):
        self.db.data['appointments']['confirmed'].update(date='October 15, 2026', status=' Approved ')
        self.db.data['appointments']['request'].update(date=datetime(2026,10,14,18,tzinfo=timezone.utc), status='Pending Approval')
        result = {row['id']: row for row in self.queue().json['appointments']}
        self.assertTrue(result['confirmed']['canStart'])
        self.assertEqual(result['request']['status'], 'pending')

    def test_roles_and_explicit_page_limit(self):
        for actor in ('secretary', 'patient-a'):
            self.assertEqual(self.queue(actor).status_code, 403)
        self.assertEqual(self.fixture.call('doctor-a', 'get', '/consultations/queue?pageSize=101').status_code, 400)

    def test_admin_summaries_preserve_an_existing_doctor_assignment(self):
        rows = {row['id']: row for row in self.queue('admin').json['appointments']}
        self.assertFalse(rows['confirmed']['canStart'])
        self.assertFalse(rows['confirmed']['needsAssignment'])
        self.assertTrue(rows['confirmed']['otherDoctor'])

    def test_invalid_draft_link_is_not_converted_into_a_resumable_unscheduled_visit(self):
        self.db.data['clinical_drafts'] = {'own': self.draft('record-a', appointment={'bad': 'link'})}
        row = self.queue().json['drafts'][0]
        self.assertFalse(row['canResume'])
        self.assertIsNone(row['appointmentId'])
        self.assertNotIn('_invalidLink', row)

    def test_history_search_and_status_apply_before_pagination(self):
        self.db.data['consultations'] = {f'note-{i}': {'patientId': 'record-a', 'doctorId': 'doctor-a',
            'date': f'2026-10-{i+1:02}', 'status': 'Finalized', 'finalDiagnosis': 'Recorded finding'} for i in range(14)}
        self.db.data['consultations']['matching-draft'] = {'patientId': 'record-b', 'doctorId': 'doctor-a',
            'date': '2026-10-01', 'status': 'Draft', 'finalDiagnosis': 'Other finding'}
        response = self.fixture.call('doctor-a', 'get', '/consultations/history?search=Synthetic%20B&status=draft')
        self.assertEqual(response.json['total'], 1)
        self.assertEqual(response.json['consultations'][0]['id'], 'matching-draft')
        self.assertEqual(self.fixture.call('doctor-a', 'get', '/consultations/history?search=recorded&status=finalized').json['total'], 14)

    def test_history_filter_unknown_states_and_no_cross_doctor_matches(self):
        self.db.data['consultations'] = {'legacy': {'patientId': 'record-a', 'status': 'Legacy'},
            'other': {'patientId': 'record-b', 'doctorId': 'doctor-b', 'status': 'Finalized', 'finalDiagnosis': 'Secret match'}}
        self.assertEqual(self.fixture.call('doctor-a','get','/consultations/history?status=other').json['total'],1)
        self.assertEqual(self.fixture.call('doctor-a','get','/consultations/history?search=Secret').json['total'],0)
        for query in ('status=bogus', 'search='+'a'*121):
            self.assertEqual(self.fixture.call('doctor-a','get','/consultations/history?'+query).status_code,400)


if __name__ == '__main__':
    unittest.main()
