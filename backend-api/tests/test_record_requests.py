"""Synthetic patient request -> secretary queue -> protected document release."""
from unittest.mock import patch
import unittest
import test_phase1_access as access


class RecordRequestTests(unittest.TestCase):
    setUp = access.Phase1AccessTests.setUp
    call = access.Phase1AccessTests.call
    def submit(self, actor='patient-a', **fields):
        return self.call(actor, 'post', '/requests/', json={'type': 'Medical Records', 'reason': 'Synthetic copy for follow-up', 'idempotencyKey': 'synthetic-submit', **fields})

    def test_patient_submission_is_visible_to_secretary_and_only_its_patient(self):
        response = self.submit(patientId='record-b', patient='Untrusted label', status='Released')
        self.assertEqual(response.status_code, 201, response.json)
        row = response.json['request']
        self.assertEqual(row['patientId'], 'record-a')
        self.assertEqual(row['patient'], 'Synthetic A')
        self.assertEqual(row['status'], 'Pending Review')
        self.assertEqual(len(self.call('secretary', 'get', '/requests/').json), 1)
        self.assertEqual(len(self.call('patient-a', 'get', '/requests/').json), 1)
        self.assertEqual(self.call('patient-b', 'get', '/requests/').json, [])

    def test_patient_uid_link_works_without_profile_patient_id(self):
        self.db.data['users']['patient-a'].pop('patientId')
        response = self.submit()
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json['request']['patientId'], 'record-a')

    def test_unregistered_and_ambiguous_accounts_receive_actionable_conflict(self):
        self.assertEqual(self.submit('patient-b').status_code, 409)
        self.db.data['users']['patient-a'].pop('patientId')
        self.db.data['patients']['other'] = {'uid': 'patient-a', 'name': 'Synthetic duplicate'}
        self.assertEqual(self.submit().status_code, 409)
        self.assertFalse(self.db.data.get('requests'))

    def test_front_desk_create_requires_selected_existing_patient(self):
        self.assertEqual(self.submit('secretary').status_code, 400)
        self.assertEqual(self.submit('secretary', patientId='missing').status_code, 404)
        response = self.submit('secretary', patientId='record-b', patient='Forged display')
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(response.json['request']['patient'], 'Synthetic B')

    def test_same_submission_is_replayed_not_duplicated_or_changed(self):
        first = self.submit()
        replay = self.submit()
        self.assertEqual(replay.status_code, 200, replay.json)
        self.assertEqual(first.json['request']['id'], replay.json['request']['id'])
        self.assertEqual(len(self.db.data['requests']), 1)
        self.assertEqual(self.submit(reason='Changed after unknown result').status_code, 409)
        self.assertEqual(len(self.db.data['requests']), 1)

    def test_validation_and_store_failure_are_not_empty_success(self):
        self.assertEqual(self.submit(type='Unsupported').status_code, 400)
        self.assertEqual(self.submit(reason=['invalid']).status_code, 400)
        self.assertEqual(self.call('patient-a', 'post', '/requests/', json=[]).status_code, 400)
        with patch('routes.requests.bounded_rows', side_effect=RuntimeError('Synthetic outage')):
            self.assertEqual(self.call('secretary', 'get', '/requests/').status_code, 503)

    def prepared_copy(self):
        from pathlib import Path
        row = self.submit().json['request']
        (Path(self.directory.name) / 'synthetic.pdf').write_bytes(b'%PDF-synthetic')
        self.db.data['uploaded_files'] = {'synthetic.pdf': {'ownerId': 'secretary', 'state': 'unattached'}}
        path = '/requests/' + row['id'] + '/actions'
        self.assertEqual(self.call('secretary', 'post', path, json={'action': 'start', 'expectedRevision': 0}).status_code, 200)
        response = self.call('secretary', 'post', path, json={'action': 'prepare', 'expectedRevision': 1, 'fileUrl': '/api/v1/upload/synthetic.pdf'})
        self.assertEqual(response.status_code, 200, response.json)
        return row, path

    def test_release_needs_owned_attachment_and_preserves_patient_relationship(self):
        row = self.submit().json['request']
        self.assertEqual(self.call('secretary', 'post', '/requests/' + row['id'] + '/actions', json={'action': 'release', 'expectedRevision': 0}).status_code, 409)
        row, path = self.prepared_copy()
        self.assertEqual(self.call('secretary', 'post', path, json={'action': 'release', 'expectedRevision': 2}).status_code, 200)
        saved = self.db.data['requests'][row['id']]
        self.assertEqual(saved['status'], 'Released')
        self.assertEqual(self.db.data['uploaded_files']['synthetic.pdf']['patientId'], 'record-a')
        self.assertEqual(self.call('secretary', 'post', path, json={'action': 'release', 'expectedRevision': 2}).status_code, 409)

    def test_patient_download_after_release_remains_private(self):
        row, path = self.prepared_copy()
        self.assertEqual(self.call('patient-a', 'get', '/upload/synthetic.pdf').status_code, 403)
        self.call('secretary', 'post', path, json={'action': 'release', 'expectedRevision': 2})
        response = self.call('patient-a', 'get', '/upload/synthetic.pdf')
        try:
            self.assertEqual(response.status_code, 200)
        finally:
            response.close()
        self.assertEqual(self.call('patient-b', 'get', '/upload/synthetic.pdf').status_code, 403)
