"""Async workflow notifications: core writes, permission rechecks and atomic pages."""
import copy
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
import test_phase2_workflows as base
import test_phase1_access as storage
from test_worklist_pages import Query
from services import workflow_notifications as notices
from services import appointment_notification_outbox as appointments


class WideNotificationTests(unittest.TestCase):
    def setUp(self):
        self.flow = base.Phase2WorkflowTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        self.flow.deliver_workflow_notifications = False
        self.db = self.flow.db
        original = self.db.collection
        dependency = patch.object(self.db, 'collection', side_effect=lambda name: Query(self.db, name, original))
        dependency.start()
        self.addCleanup(dependency.stop)

    def request(self, key='wide-request'):
        response = self.flow.call('patient-a', 'post', '/requests/', json={'type': 'Medical Records', 'reason': 'Synthetic', 'idempotencyKey': key})
        self.assertEqual(response.status_code, 201, response.json)
        return response.json['request']

    def drain(self, module=notices):
        for _ in range(100):
            pending = [key for key, row in self.db.data.get(module.COLLECTION, {}).items() if row['state'] == 'pending']
            if not pending:
                return
            for key in pending:
                module.deliver_page(self.db, key, page_size=10)
        self.fail('Notification pages did not finish')

    def test_overflow_cannot_block_requests_booking_followup_or_document_intake(self):
        for i in range(140):
            self.db.data['users'][f'inactive-{i:03}'] = {'role': 'Secretary', 'isActive': False, 'clinic': 'General Clinic'}
        for i in range(35):
            self.db.data['users'][f'active-{i:03}'] = {'role': 'Secretary', 'isActive': True, 'clinic': 'General Clinic'}
        with patch.object(notices, 'context', side_effect=RuntimeError('Recipient lookup unavailable')) as lookup:
            self.request()
            booking = self.flow.call('secretary', 'post', '/appointments/', json={'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2099-11-03', 'time': '10:00'})
            self.assertEqual(booking.status_code, 201, booking.json)
            command = {**self.flow.command, 'followUp': {'date': '2099-11-04', 'time': '10:00'}}
            signed = self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
            self.assertEqual(signed.status_code, 200, signed.json)
            name = 'wide-submission.pdf'
            (Path(self.flow.directory.name) / name).write_bytes(b'%PDF-synthetic source')
            self.db.data.setdefault('uploaded_files', {})[name] = {'state': 'unattached', 'ownerId': 'secretary'}
            submission = self.flow.call('secretary', 'post', '/laboratory/submissions', json={'patientId': 'record-a', 'filename': name, 'fileUrl': '/api/v1/upload/' + name, 'documentCategory': 'other'})
            self.assertEqual(submission.status_code, 201, submission.json)
            lookup.assert_not_called()
        self.assertFalse(self.db.data.get('notifications'))
        self.drain()
        self.drain(appointments)
        self.assertFalse(any(row['recipientId'].startswith('inactive-') for row in self.db.data['notifications'].values()))
        recipients = {row['recipientId'] for row in self.db.data['notifications'].values() if row.get('requestId')}
        self.assertTrue({f'active-{i:03}' for i in range(35)} <= recipients)
        self.assertTrue(all('nextAttemptAt' not in row for row in self.db.data[notices.COLLECTION].values()))
        frozen = copy.deepcopy(self.db.data['notifications'])
        self.flow.call('doctor-a', 'post', '/consultations/complete', json=command)
        self.drain()
        self.drain(appointments)
        self.assertEqual(self.db.data['notifications'], frozen)

    def test_delivery_page_rollback_and_replay_preserve_read_notices(self):
        self.request()
        key = next(iter(self.db.data[notices.COLLECTION]))
        before = copy.deepcopy(self.db.data)
        original = storage.Document.set
        def failure(ref, data, **kwargs):
            if ref.collection_name == notices.COLLECTION:
                raise RuntimeError('Synthetic page commit failure')
            return original(ref, data, **kwargs)
        with patch.object(storage.Document, 'set', failure), self.assertRaises(RuntimeError):
            notices.deliver_page(self.db, key)
        self.assertEqual(self.db.data, before)
        self.drain()
        notice = next(row for row in self.db.data['notifications'].values() if row['recipientId'] == 'patient-a')
        notice['read'] = True
        self.db.data[notices.COLLECTION][key].update(state='pending', stage=0, cursor=None, nextAttemptAt=datetime.now(timezone.utc))
        frozen = copy.deepcopy(self.db.data['notifications'])
        self.drain()
        self.assertEqual(self.db.data['notifications'], frozen)

    def test_account_disabled_after_enqueue_gets_no_late_notice(self):
        self.request()
        self.db.data['users']['patient-a']['isActive'] = False
        self.db.data['users']['secretary']['isActive'] = False
        self.drain()
        self.assertEqual({row['recipientId'] for row in self.db.data['notifications'].values()}, {'admin'})

    def test_failed_job_backs_off_and_does_not_starve_the_next_request(self):
        first = self.request('wide-first')
        second = self.request('wide-second')
        real = notices.context
        def unavailable(db, tx, job):
            if job['resourceId'] == first['id']:
                raise RuntimeError('Synthetic private failure detail')
            return real(db, tx, job)
        with patch.object(notices, 'context', side_effect=unavailable):
            for _ in range(10):
                notices.process_pending_notifications(self.db)
        jobs = {row['resourceId']: row for row in self.db.data[notices.COLLECTION].values()}
        self.assertEqual(jobs[second['id']]['state'], 'complete')
        self.assertEqual(jobs[first['id']]['state'], 'pending')
        self.assertGreater(jobs[first['id']]['nextAttemptAt'], datetime.now(timezone.utc))
        self.assertNotIn('private', jobs[first['id']]['lastError'])
        self.assertTrue(any(row.get('requestId') == second['id'] for row in self.db.data['notifications'].values()))

    def test_enqueue_failure_rolls_back_authoritative_creation(self):
        before = copy.deepcopy(self.db.data.get('requests', {}))
        create = storage.Document.create
        def fail(ref, data):
            if ref.collection_name == notices.COLLECTION:
                raise RuntimeError('Synthetic job persistence failure')
            return create(ref, data)
        with patch.object(storage.Document, 'create', fail):
            result = self.flow.call('patient-a', 'post', '/requests/', json={'type': 'Medical Records', 'reason': 'Synthetic', 'idempotencyKey': 'wide-failed-enqueue'})
        self.assertEqual(result.status_code, 503)
        self.assertEqual(self.db.data.get('requests', {}), before)


if __name__ == '__main__':
    unittest.main()
