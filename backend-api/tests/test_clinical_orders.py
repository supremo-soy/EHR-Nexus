"""Clinical order commands, retry behavior, and result attachment on synthetic records."""
import unittest
from unittest.mock import patch
from services.clinical_contract import CLINIC_TZ
from datetime import datetime
import test_phase1_access as fixtures


class ClinicalOrderTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        guard = patch('routes.orders.atomic', side_effect=fixtures.memory_atomic)
        guard.start()
        self.addCleanup(guard.stop)
        self.db.data['orders'] = {'lab': {'patientId': 'record-a', 'patient': 'Synthetic A', 'doctorId': 'doctor-a',
                                          'type': 'Laboratory Request', 'details': 'Synthetic test', 'status': 'pending'}}
        self.payload = {'patientId': 'record-a', 'type': 'Laboratory Request', 'details': ' Synthetic request ',
                        'priority': 'Routine', 'idempotencyKey': 'synthetic-order-command'}

    def call(self, method, path='/orders', actor='doctor-a', **kwargs):
        return self.fixture.call(actor, method, path, **kwargs)

    def test_create_uses_server_patient_date_and_initial_state(self):
        response = self.call('post', json={**self.payload, 'patient': 'Spoofed name', 'status': 'completed'})
        self.assertEqual(response.status_code, 201, response.json)
        row = response.json['order']
        self.assertEqual(row['patient'], 'Synthetic A')
        self.assertEqual(row['details'], 'Synthetic request')
        self.assertEqual(row['doctorId'], 'doctor-a')
        self.assertEqual(row['date'], datetime.now(CLINIC_TZ).date().isoformat())
        self.assertEqual((row['status'], row['revision']), ('pending', 1))
        self.assertNotIn('idempotencyKey', row)
        self.assertNotIn('commandFingerprint', row)

    def test_retry_returns_one_order_and_changed_command_conflicts(self):
        first = self.call('post', json=self.payload)
        again = self.call('post', json=self.payload)
        self.assertEqual(first.json, again.json)
        self.assertEqual(len(self.db.data['orders']), 2)
        changed = self.call('post', json={**self.payload, 'details': 'A different request'})
        self.assertEqual(changed.status_code, 409)
        other = self.call('post', actor='doctor-b', json=self.payload)
        self.assertNotEqual(first.json['order']['id'], other.json['order']['id'])

    def test_patient_merge_is_resolved_and_deleted_patient_rejected(self):
        self.db.data['patients']['alias'] = {'mergedInto': 'record-a'}
        row = self.call('post', json={**self.payload, 'patientId': 'alias'}).json['order']
        self.assertEqual(row['patientId'], 'record-a')
        self.db.data['patients']['record-b']['isDeleted'] = True
        self.assertEqual(self.call('post', json={**self.payload, 'patientId': 'record-b'}).status_code, 409)

    def test_invalid_types_priorities_and_prescriptions_cannot_be_created(self):
        for extra in ({'type': 'Prescription'}, {'type': 'Medication'}, {'type': 'Unknown'},
                      {'priority': 'Whatever'}, {'details': '  '}, {'idempotencyKey': 'x'},
                      {'medications': [{'name': 'Synthetic'}]}, {'consultationId': '../a'}):
            with self.subTest(extra=extra):
                self.assertEqual(self.call('post', json={**self.payload, **extra}).status_code, 400)
        self.assertEqual(len(self.db.data['orders']), 1)

    def test_encounter_patient_must_match(self):
        self.assertEqual(self.call('post', json={**self.payload, 'consultationId': 'b'}).status_code, 400)
        self.assertEqual(self.call('post', json={**self.payload, 'consultationId': 'a'}).status_code, 201)

    def test_creation_roles_and_supported_types(self):
        for role in ('patient-a', 'secretary'):
            self.assertEqual(self.call('post', actor=role, json=self.payload).status_code, 403)
        for kind in ('Imaging', 'Referral', 'Laboratory'):
            response = self.call('post', json={**self.payload, 'type': kind, 'idempotencyKey': 'synthetic-' + kind})
            self.assertEqual(response.status_code, 201, response.json)

    def test_revision_protects_progress_and_cancellation_preserves_instructions(self):
        response = self.call('put', '/orders/lab', json={'status': 'processing', 'expectedRevision': 0})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['order']['revision'], 1)
        stale = self.call('put', '/orders/lab', json={'status': 'cancelled', 'expectedRevision': 0})
        self.assertEqual(stale.status_code, 409)
        latest = self.call('put', '/orders/lab', json={'status': 'cancelled', 'expectedRevision': 1})
        self.assertEqual(latest.status_code, 200, latest.json)
        self.assertEqual(latest.json['order']['details'], 'Synthetic test')
        self.assertEqual(latest.json['order']['revision'], 2)
        self.assertEqual(self.call('put', '/orders/lab', json={'status': 'processing', 'expectedRevision': 2}).status_code, 409)

    def test_missing_or_invalid_version_and_direct_completion_are_rejected(self):
        for body in ({'status': 'processing'}, {'status': 'processing', 'expectedRevision': True},
                     {'status': 'completed', 'expectedRevision': 0}, {'status': 'processing', 'expectedRevision': -1}):
            self.assertEqual(self.call('put', '/orders/lab', json=body).status_code, 400)

    def test_cross_doctor_and_patient_status_writes_are_denied(self):
        for actor, status in (('doctor-b', 403), ('patient-a', 403), ('secretary', 403)):
            self.assertEqual(self.call('put', '/orders/lab', actor=actor,
                                       json={'status': 'cancelled', 'expectedRevision': 0}).status_code, status)
        self.db.data['orders']['lab'].pop('doctorId')
        self.assertEqual(self.call('put', '/orders/lab', actor='doctor-b',
                                   json={'status': 'processing', 'expectedRevision': 0}).status_code, 200)

    def test_attached_closed_unknown_and_issued_prescriptions_are_not_mutated(self):
        original = self.db.data['orders']['lab'].copy()
        for extra in ({'resultId': 'report'}, {'resultUrl': '/api/v1/upload/report.pdf'}, {'status': 'submitted'},
                      {'status': 'completed'}, {'status': 'unknown'}, {'type': 'Prescription'}, {'type': ' Prescription '}):
            self.db.data['orders']['lab'] = {**original, **extra}
            self.assertEqual(self.call('put', '/orders/lab', json={'status': 'cancelled', 'expectedRevision': 0}).status_code, 409)
            self.assertEqual(self.db.data['orders']['lab']['details'], 'Synthetic test')

    def test_legacy_empty_revision_and_mixed_case_pending_are_supported(self):
        self.db.data['orders']['lab'].update(revision=None, status='Pending')
        response = self.call('put', '/orders/lab', json={'status': 'processing', 'expectedRevision': 0})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['order']['revision'], 1)

    def test_legacy_laboratory_alias_attaches_original_without_completing_order(self):
        for index, kind in enumerate(('Laboratory', 'Lab', 'lab test', 'Laboratory Request')):
            key = 'alias-' + str(index)
            filename = 'synthetic-' + str(index) + '.pdf'
            self.db.data['orders'][key] = {**self.db.data['orders']['lab'], 'type': kind}
            self.db.data.setdefault('uploaded_files', {})[filename] = {'ownerId': 'doctor-a', 'state': 'unattached', 'originalFilename': filename}
            response = self.call('post', '/laboratory/submissions', json={'patientId': 'record-a', 'orderId': key,
                                 'filename': filename, 'fileUrl': '/api/v1/upload/' + filename, 'documentCategory': 'laboratory'})
            self.assertEqual(response.status_code, 201, response.json)
            self.assertEqual(self.db.data['orders'][key]['status'], 'submitted')
            self.assertEqual(response.json['lab']['observationVerificationState'], 'unverified')


if __name__ == '__main__':
    unittest.main()
