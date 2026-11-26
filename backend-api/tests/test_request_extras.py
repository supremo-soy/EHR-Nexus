from datetime import datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import base64
import unittest
from PIL import Image
import test_phase1_access as fixture
from services.clinical_contract import CLINIC_TZ
from services.request_tracking import default_due, tracking

class RequestExtrasTests(unittest.TestCase):
    setUp = fixture.Phase1AccessTests.setUp
    call = fixture.Phase1AccessTests.call
    def create(self, kind='Medical Certificate'):
        response = self.call('patient-a', 'post', '/requests/', json={'type': kind, 'reason': 'Synthetic', 'idempotencyKey': 'extras'})
        self.assertEqual(response.status_code, 201, response.json)
        self.key = response.json['request']['id']; self.path = '/requests/' + self.key
        return response.json['request']
    def action(self, name, actor='secretary', **fields):
        revision = self.db.data['requests'][self.key]['revision']
        return self.call(actor, 'post', self.path + '/actions', json={'action': name, 'expectedRevision': revision, **fields})
    def source(self):
        self.db.data['consultations']['signed'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'status': 'Finalized', 'finalizedBy': 'doctor-a', 'finalizedAt': datetime.now(CLINIC_TZ), 'date': '2026-10-13', 'revision': 1, 'finalDiagnosis': 'Synthetic documented assessment', 'soap': {'plan': 'Synthetic recorded plan'}}
        stream = BytesIO(); Image.new('RGB', (30, 10), 'white').save(stream, format='PNG')
        self.db.data['users']['doctor-a'].update(name='Synthetic Doctor', prcNumber='TEST-LICENSE', signatureUrl='data:image/png;base64,' + base64.b64encode(stream.getvalue()).decode())
    def draft(self):
        self.create(); self.source(); self.assertEqual(self.action('start').status_code, 200)
        response = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'})
        self.assertEqual(response.status_code, 200, response.json)
        return response.json['request']
    def test_notifications_are_scoped_atomic_and_replays_do_not_duplicate(self):
        self.create()
        first_count = len(self.db.data['notifications'])
        self.assertGreater(first_count, 0)
        self.assertTrue(self.call('patient-a', 'get', '/notifications').json)
        self.assertEqual(self.call('patient-b', 'get', '/notifications').json, [])
        self.call('patient-a', 'post', '/requests/', json={'type': 'Medical Certificate', 'reason': 'Synthetic', 'idempotencyKey': 'extras'})
        self.assertEqual(len(self.db.data['notifications']), first_count)
        self.assertEqual(self.call('patient-a', 'put', '/notifications/read-all').status_code, 200)
        self.assertTrue(all(row['read'] for row in self.call('patient-a', 'get', '/notifications').json))
        before = len(self.db.data['notifications'])
        self.assertEqual(self.action('decline').status_code, 400)
        self.assertEqual(len(self.db.data['notifications']), before)
        self.assertEqual(self.action('decline', reason='Synthetic decline').status_code, 200)
        self.assertGreater(len(self.db.data['notifications']), before)
    def test_deadlines_use_weekdays_and_tracking_preserves_unknown_legacy_times(self):
        self.assertEqual(default_due(datetime(2026, 10, 9, 10, tzinfo=CLINIC_TZ)), '2026-10-14')
        self.assertEqual(tracking({'status': 'Released'}, datetime(2026, 10, 13, tzinfo=CLINIC_TZ))['turnaroundHours'], None)
        result = tracking({'status': 'Processing', 'created_at': '2026-10-10T12:00:00+08:00', 'dueDate': '2026-10-12'}, datetime(2026, 10, 13, 12, tzinfo=CLINIC_TZ))
        self.assertTrue(result['overdue']); self.assertEqual(result['elapsedHours'], 72)
        self.create()
        self.assertEqual(self.action('due', dueDate='2026-12-01').status_code, 400)
        self.assertEqual(self.action('due', 'doctor-a', dueDate='2026-12-01', reason='Synthetic extension').status_code, 403)
        response = self.action('due', dueDate='2026-12-01', reason='Synthetic extension')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['request']['history'][-1]['event'], 'Target date changed')
    def test_generated_draft_and_signed_final_are_bound_to_record_and_profile(self):
        row = self.draft()
        self.assertEqual(row['status'], 'Awaiting Doctor Approval')
        self.assertTrue(row['draftSource']['fingerprint'])
        self.assertEqual(self.call('patient-a', 'get', row['draftFileUrl'].replace('/api/v1', '')).status_code, 403)
        response = self.call('doctor-a', 'post', self.path + '/finalize-draft', json={'expectedRevision': 2, 'statement': 'Synthetic clinician-confirmed statement.', 'signedAcknowledged': True})
        self.assertEqual(response.status_code, 200, response.json)
        final = response.json['request']
        self.assertEqual(final['status'], 'Approved')
        self.assertEqual(final['approval']['clinicianStatement'], 'Synthetic clinician-confirmed statement.')
        name = final['finalFileUrl'].split('/')[-1]
        self.assertTrue((Path(self.directory.name) / name).read_bytes().startswith(b'%PDF'))
        self.assertNotIn(self.key, name)
        self.assertEqual(self.action('release').status_code, 200)
        patient = self.call('patient-a', 'get', '/requests/').json[0]
        self.assertEqual(patient['fileUrl'], final['finalFileUrl'])
        self.assertNotIn('draftSource', patient)
        self.assertGreater(len(self.db.data['notifications']), 3)
    def test_wrong_patient_unfinalized_or_changed_sources_are_rejected(self):
        self.create(); self.source(); self.action('start')
        self.db.data['consultations']['signed']['status'] = 'Draft'
        payload = {'expectedRevision': 1, 'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'}
        self.assertEqual(self.call('secretary', 'post', self.path + '/draft', json=payload).status_code, 400)
        self.db.data['consultations']['signed'].update(status='Finalized', patientId='record-b')
        self.assertEqual(self.call('secretary', 'post', self.path + '/draft', json=payload).status_code, 403)
        self.db.data['consultations']['signed']['patientId'] = 'record-a'
        self.assertEqual(self.call('secretary', 'post', self.path + '/draft', json=payload).status_code, 200)
        self.db.data['consultations']['signed']['finalDiagnosis'] = 'Synthetic amended record'
        response = self.call('doctor-a', 'post', self.path + '/finalize-draft', json={'expectedRevision': 2, 'statement': 'Reviewed', 'signedAcknowledged': True})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Awaiting Doctor Approval')
    def test_generation_failure_does_not_change_request_or_enqueue_notifications(self):
        self.create(); self.source(); self.action('start')
        count = len(self.db.data['notifications'])
        with patch('services.request_drafts.render_pdf', side_effect=RuntimeError('Synthetic render outage')):
            response = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceType': 'consultation', 'sourceId': 'signed', 'doctorId': 'doctor-a'})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.db.data['requests'][self.key]['status'], 'Processing')
        self.assertEqual(len(self.db.data['notifications']), count)
    def test_verified_lab_copy_uses_only_reviewed_patient_observations(self):
        self.create('Lab Report'); self.action('start')
        self.db.data['laboratory'] = {'verified': {'patientId': 'record-a', 'state': 'verified', 'reviewedBy': 'doctor-a', 'reviewedAt': datetime.now(CLINIC_TZ), 'date': '2026-10-13', 'biomarkers': [{'name': 'Synthetic observation', 'value': 4, 'unit': 'mg/L', 'referenceRange': '1-5'}]}}
        response = self.call('secretary', 'post', self.path + '/draft', json={'expectedRevision': 1, 'sourceType': 'lab', 'sourceId': 'verified', 'doctorId': 'doctor-a'})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['request']['status'], 'Awaiting Doctor Approval')
        self.assertEqual(self.action('release').status_code, 409)
