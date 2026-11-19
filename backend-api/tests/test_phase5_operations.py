"""Operational regressions with synthetic records and no external credentials."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import test_phase1_access as fixtures
from services.task_queue import DurableTaskQueue
from services.audit_events import audited_operation
from services.operations import directory_fields, bounded_rows
from services.clinical_contract import ClinicalError
from services.recovery import encode, decode, create_bundle, verify_bundle, validate_path
from services.runtime import validate_production

class Phase5OperationsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.now = datetime(2026, 10, 8, tzinfo=timezone.utc)

    def test_diagnostic_request_replay_and_fahrenheit_survive_gateway(self):
        body = {'patient': {'id':'record-a'}, 'current':{'subjective':'Synthetic cough','temp':98.6,'temperatureUnit':'F'}, 'analysisRequestId':'synthetic-retry-key'}
        first = self.fixture.call('doctor-a', 'post', '/ai/correlate', json=body)
        second = self.fixture.call('doctor-a', 'post', '/ai/correlate', json=body)
        self.assertEqual(first.status_code, 202, first.json)
        self.assertEqual(first.json['taskId'], second.json['taskId'])
        self.assertEqual(len(self.db.data['task_payloads']), 1)
        body['current']['subjective'] = 'Changed finding'
        self.assertEqual(self.fixture.call('doctor-a', 'post', '/ai/correlate', json=body).status_code, 409)

    def test_request_keys_are_owner_scoped_and_expired_keys_do_not_recreate(self):
        queue = DurableTaskQueue(self.db)
        first = queue.submit('correlate', [], 'doctor-a', 'record-a', self.now, request_id='synthetic-key')
        other = queue.submit('correlate', [], 'doctor-b', 'record-a', self.now, request_id='synthetic-key')
        self.assertNotEqual(first, other)
        with self.assertRaises(ClinicalError):
            queue.submit('correlate', [], 'doctor-a', 'record-a', self.now + timedelta(days=8), request_id='synthetic-key')
        self.assertEqual(len(self.db.data['task_payloads']), 2)

    def test_diagnostic_server_error_preserves_cors_and_safe_response_headers(self):
        with patch.object(fixtures.runner.AsyncTaskRunner, 'submit_task', side_effect=RuntimeError('synthetic-private-detail')):
            response = self.fixture.client.post('/api/v1/ai/correlate',
                headers={'Authorization': 'Bearer doctor-a', 'Origin': 'http://localhost:5173'},
                json={'patient': {'id': 'record-a'}, 'current': {'subjective': 'Synthetic fever'}})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.headers['Access-Control-Allow-Origin'], 'http://localhost:5173')
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.json['requestId'], response.headers['X-Request-ID'])
        self.assertNotIn('synthetic-private-detail', response.get_data(as_text=True))
        self.assertEqual(response.json['message'], 'Service unavailable. Please retry.')

    def test_diagnostic_server_error_does_not_allow_an_unconfigured_origin(self):
        with patch.object(fixtures.runner.AsyncTaskRunner, 'submit_task', side_effect=RuntimeError('synthetic-private-detail')):
            response = self.fixture.client.post('/api/v1/ai/correlate',
                headers={'Authorization': 'Bearer doctor-a', 'Origin': 'https://untrusted.example'},
                json={'patient': {'id': 'record-a'}})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('Access-Control-Allow-Origin', response.headers)

    def test_diagnostic_arguments_round_trip_history_without_nested_firestore_arrays(self):
        args = [{'id': 'record-a'}, [{'soap': {'subjective': 'Synthetic headache'}}], {'subjective': 'Synthetic fever'}]
        queue = DurableTaskQueue(self.db)
        key = queue.submit('correlate', args, 'doctor-a', 'record-a', self.now)
        self.assertIsInstance(self.db.data['task_payloads'][key]['args'], dict)
        self.assertEqual(queue.claim(key, self.now)['args'], args)

    def test_legacy_suggestion_arguments_remain_recoverable(self):
        args = ['plan', {'id': 'record-a'}, {'assessment': 'Synthetic clinician assessment'}]
        queue = DurableTaskQueue(self.db)
        key = queue.submit('suggest', args, 'doctor-a', 'record-a', self.now)
        self.db.data['task_payloads'][key] = {'args': args}
        self.assertEqual(queue.claim(key, self.now)['args'], args)

    def test_malformed_argument_positions_fail_without_execution(self):
        queue = DurableTaskQueue(self.db)
        key = queue.submit('correlate', [], 'doctor-a', 'record-a', self.now)
        self.db.data['task_payloads'][key]['args'] = {'1': {'subjective': 'Synthetic private note'}}
        self.assertIsNone(queue.claim(key, self.now))
        self.assertEqual(self.db.data['tasks'][key]['status'], 'FAILED')
        self.assertNotIn('Synthetic private', self.db.data['tasks'][key]['error'])

    def test_local_ai_shares_gateway_secret_without_loading_gateway_credentials(self):
        from clinical_core.runtime_secrets import load_ai_environment
        import os
        with tempfile.TemporaryDirectory(dir=self.fixture.directory.name) as directory:
            root = Path(directory)
            (root / 'Ai-System').mkdir(); (root / 'backend-api').mkdir()
            (root / 'backend-api' / '.env').write_text('INTERNAL_AI_SECRET=synthetic-gateway-secret\nFIREBASE_SERVICE_ACCOUNT_KEY_PATH=private-credential\n', encoding='utf-8')
            with patch.dict('os.environ', {}, clear=True):
                load_ai_environment(root / 'Ai-System')
                self.assertEqual(os.environ['INTERNAL_AI_SECRET'], 'synthetic-gateway-secret')
                self.assertNotIn('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', os.environ)
            (root / 'Ai-System' / '.env').write_text('INTERNAL_AI_SECRET=synthetic-service-secret\n', encoding='utf-8')
            with patch.dict('os.environ', {}, clear=True):
                load_ai_environment(root / 'Ai-System')
                self.assertEqual(os.environ['INTERNAL_AI_SECRET'], 'synthetic-service-secret')
            with patch.dict('os.environ', {'INTERNAL_AI_SECRET': 'synthetic-environment-secret'}, clear=True):
                load_ai_environment(root / 'Ai-System')
                self.assertEqual(os.environ['INTERNAL_AI_SECRET'], 'synthetic-environment-secret')

    def test_production_ai_does_not_inherit_development_gateway_secret(self):
        from clinical_core.runtime_secrets import load_ai_environment, internal_secret
        import os
        with tempfile.TemporaryDirectory(dir=self.fixture.directory.name) as directory:
            root = Path(directory)
            (root / 'Ai-System').mkdir(); (root / 'backend-api').mkdir()
            (root / 'backend-api' / '.env').write_text('INTERNAL_AI_SECRET=synthetic-gateway-secret\n', encoding='utf-8')
            with patch.dict('os.environ', {'APP_ENV': 'production'}, clear=True):
                load_ai_environment(root / 'Ai-System')
                self.assertNotIn('INTERNAL_AI_SECRET', os.environ)
                with self.assertRaises(RuntimeError): internal_secret()

    def test_notification_keyword_filter_preserves_recipient_scope(self):
        self.db.data['notifications'] = {'own': {'recipientId': 'doctor-a', 'message': 'Synthetic own'},
                                        'other': {'recipientId': 'doctor-b', 'message': 'Synthetic other'}}
        response = self.fixture.call('doctor-a', 'get', '/notifications')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['id'] for row in response.json], ['own'])

    def test_report_keys_separate_doctor_and_staff_and_clinic_scopes(self):
        from services.dashboard_reports import report_key
        doctor, staff = {'uid': 'staff', 'role': 'Doctor'}, {'uid': 'staff', 'role': 'Administrator'}
        self.assertNotEqual(report_key(doctor, None), report_key(staff, None))
        self.assertNotEqual(report_key(doctor, None), report_key(doctor, 'single-clinic'))
        self.assertEqual(report_key(staff, 'a'), report_key({'uid': 'secretary', 'role': 'Secretary'}, 'a'))

    def test_worker_diagnostics_identify_index_and_auth_failure_without_private_text(self):
        from worker import failure_details
        from google.api_core import exceptions
        cause, instruction = failure_details(exceptions.FailedPrecondition('Query requires an index. Synthetic private diagnostic text'))
        self.assertEqual(cause, 'missing_index')
        self.assertIn('status+availableAt', instruction)
        self.assertIn('status+leaseUntil', instruction)
        for error, expected in [(exceptions.PermissionDenied('Synthetic private'), 'permission_denied'),
                                (exceptions.ServiceUnavailable('Synthetic private'), 'database_unavailable'),
                                (ValueError('Synthetic private'), 'unexpected_failure')]:
            cause, instruction = failure_details(error)
            self.assertEqual(cause, expected)
            self.assertNotIn('Synthetic private', instruction)

    def test_worker_missing_index_guidance_matches_payment_stage_and_redacts_provider_text(self):
        from worker import failure_details
        from google.api_core import exceptions
        error = exceptions.FailedPrecondition('Query requires index: private provider URL and diagnostic text')
        for stage, expected in [('payment_reservation_expiry', 'appointments status+expiryCheckAt'),
                                ('payment_refund_processing', 'appointment_refunds state+nextPollAt')]:
            with self.subTest(stage=stage):
                cause, instruction = failure_details(error, stage)
                self.assertEqual(cause, 'missing_index')
                self.assertIn(expected, instruction)
                self.assertNotIn('tasks status', instruction)
                self.assertNotIn('private provider', instruction)
                self.assertIn('retries automatically', instruction)

    def test_payment_index_deployment_is_additive_and_matches_the_repository_definitions(self):
        import json
        root = Path(__file__).resolve().parents[2]
        config = json.loads((root / 'firebase.payment-indexes.json').read_text())
        self.assertEqual(set(config['firestore']), {'indexes'})
        partial = json.loads((root / config['firestore']['indexes']).read_text())
        full = json.loads((root / 'firestore.indexes.json').read_text())
        self.assertEqual(partial['fieldOverrides'], [])
        self.assertEqual({entry['collectionGroup'] for entry in partial['indexes']}, {'appointments', 'appointment_refunds', 'appointment_payment_attempts'})
        self.assertEqual(len(partial['indexes']), 3)
        for entry in partial['indexes']:
            self.assertIn(entry, full['indexes'])

    def test_worker_backs_off_repeated_failure_and_heartbeats_only_after_recovery(self):
        from unittest.mock import MagicMock
        from google.api_core import exceptions
        import worker
        db, queue = MagicMock(), MagicMock()
        queue.candidates.side_effect = [exceptions.FailedPrecondition('requires an index'),
                                       exceptions.FailedPrecondition('requires an index'), []]
        with patch('firebase_config.initialize_firebase'), patch('firebase_admin.firestore.client', return_value=db), \
             patch('worker.start_payment_worker'), patch('worker.start_recovery_worker'), patch('worker.start_notification_worker'), \
             patch('services.upload_clearance.start_scan_worker'), \
             patch('services.task_queue.DurableTaskQueue', return_value=queue), \
             patch('services.appointment_payments.expire_due_reservations'), \
             patch('services.payment_operations.process_pending_refunds'), \
             patch.dict('os.environ', {'MAINTENANCE_MODE': 'false'}), \
             patch('worker.time.monotonic', return_value=1000), \
             patch('worker.time.sleep', side_effect=[None, None, KeyboardInterrupt]) as sleeps, \
             self.assertLogs(level='INFO') as logs, self.assertRaises(KeyboardInterrupt):
            worker.main()
        self.assertEqual([call.args[0] for call in sleeps.call_args_list], [30, 30, 2])
        self.assertEqual(sum('worker_cycle_failed' in entry for entry in logs.output), 1)
        self.assertTrue(any('worker_cycle_recovered' in entry for entry in logs.output))
        db.collection.assert_called_once_with('worker_heartbeats')
        db.collection.return_value.document.return_value.set.assert_called_once()

    def test_worker_reports_the_actual_failing_payment_job(self):
        from unittest.mock import MagicMock
        from google.api_core import exceptions
        import worker
        for expiry_fails, expected_stage, expected_index in [
            (True, 'payment_reservation_expiry', 'appointments status+expiryCheckAt'),
            (False, 'payment_refund_processing', 'appointment_refunds state+nextPollAt')]:
            with self.subTest(stage=expected_stage):
                db, queue = MagicMock(), MagicMock()
                queue.candidates.return_value = []
                failure = exceptions.FailedPrecondition('requires an index; private provider text')
                stop = MagicMock()
                stop.is_set.side_effect = [False, True]
                with \
                     patch('services.appointment_payments.expire_due_reservations', side_effect=failure if expiry_fails else None), \
                     patch('services.payment_operations.process_pending_refunds', side_effect=None if expiry_fails else failure), \
                     patch('services.payment_reconciliation.process_pending_checkouts'), \
                     patch('services.payment_reconciliation.daily_reconciliation'), \
                     patch('services.appointment_notification_outbox.process_pending_notifications'), \
                     patch('services.workflow_notifications.process_pending_notifications'), \
                     patch.dict('os.environ', {'MAINTENANCE_MODE': 'false'}), \
                     self.assertLogs(level='INFO') as logs:
                    worker.payment_loop(db, 'synthetic-worker', stop)
                message = '\n'.join(logs.output)
                self.assertIn('stage=' + expected_stage, message)
                self.assertIn(expected_index, message)
                self.assertNotIn('private provider text', message)
                db.collection.assert_not_called()

    def test_reports_fail_when_expired_or_from_another_clinic_day(self):
        from services.dashboard_reports import report_key, read_report
        actor = {'uid': 'doctor-a', 'role': 'Doctor'}
        key = report_key(actor, None)
        row = {'clinicDate': '2026-10-08', 'generatedAt': self.now, 'generation': 1, 'report': {}}
        self.db.data['dashboard_reports'] = {key: row}
        with self.assertRaises(ClinicalError): read_report(self.db, actor, None, self.now + timedelta(seconds=301))
        with self.assertRaises(ClinicalError): read_report(self.db, actor, None, self.now + timedelta(days=1))
        with self.assertRaises(ClinicalError): read_report(self.db, {'uid': 'doctor-b', 'role': 'Doctor'}, None, self.now)

    def test_report_labels_reveal_pending_refresh_without_mutating_snapshot(self):
        from services.dashboard_reports import report_key, read_report
        actor = {'uid': 'doctor-a', 'role': 'Doctor'}
        self.db.data['dashboard_reports'] = {report_key(actor, None): {'clinicDate': '2026-10-08',
            'generatedAt': self.now, 'generation': 1, 'report': {'stats': {}}}}
        self.db.data['operations'] = {'dashboard_generation': {'generation': 2}}
        report = read_report(self.db, actor, None, self.now)
        self.assertEqual(report['reportStatus'], 'refresh-pending')
        self.assertIn('08:00:00 Asia/Manila', report['metricLabel'])
        self.assertIn('First 5', report['queueLabel'])
        self.assertNotIn('metricLabel', self.db.data['dashboard_reports'][report_key(actor, None)]['report'])

    def test_restart_reclaims_job_and_fences_abandoned_worker(self):
        queue = DurableTaskQueue(self.db)
        key = queue.submit('suggest', ['plan', {'id': 'record-a'}, {}], 'doctor-a', 'record-a', self.now)
        first = queue.claim(key, self.now)
        self.assertIsNone(queue.claim(key, self.now + timedelta(seconds=1)))
        restarted = DurableTaskQueue(self.db).claim(key, self.now + timedelta(seconds=121))
        self.assertNotEqual(first['leaseId'], restarted['leaseId'])
        self.assertFalse(queue.finish(first, 'obsolete', now=self.now + timedelta(seconds=122)))
        self.assertTrue(queue.finish(restarted, 'recovered', now=self.now + timedelta(seconds=122)))
        self.assertEqual(self.db.data['tasks'][key]['result'], 'recovered')
        self.assertIsNone(queue.claim(key, self.now + timedelta(seconds=250)))

    def test_failed_jobs_back_off_and_stop_after_bounded_attempts(self):
        queue = DurableTaskQueue(self.db)
        key = queue.submit('correlate', [], 'doctor-a', 'record-a', self.now)
        for attempt in range(3):
            now = self.now + timedelta(seconds=20 * attempt)
            job = queue.claim(key, now)
            self.assertEqual(job['attempts'], attempt + 1)
            queue.finish(job, failed=True, now=now + timedelta(seconds=1))
            if attempt < 2: self.assertIsNone(queue.claim(key, now + timedelta(seconds=2)))
        self.assertEqual(self.db.data['tasks'][key]['status'], 'FAILED')

    def test_worker_child_deadline_stops_execution_and_leaves_recoverable_lease(self):
        from worker import execute
        queue = DurableTaskQueue(self.db)
        key = queue.submit('suggest', ['plan', {'id': 'record-a'}, {}], 'doctor-a', 'record-a', self.now)
        abandoned = queue.claim(key, self.now)
        success, result = execute(abandoned, timeout=0.01)
        self.assertFalse(success); self.assertIsNone(result)
        recovered = queue.claim(key, self.now + timedelta(seconds=121))
        self.assertIsNotNone(recovered)

    def test_task_submission_and_polling_never_expose_private_arguments(self):
        queue = DurableTaskQueue(self.db)
        key = queue.submit('correlate', [{'clinical': 'synthetic-private'}], 'doctor-a', 'record-a')
        response = self.fixture.call('doctor-a', 'get', '/tasks/' + key)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('synthetic-private', response.get_data(as_text=True))
        self.assertEqual(self.fixture.call('doctor-b', 'get', '/tasks/' + key).status_code, 403)
        with self.assertRaises(ValueError): queue.submit('arbitrary-code', [], 'doctor-a', 'record-a')

    def test_required_audit_failure_rolls_back_resource_write(self):
        server = fixtures.server
        ref = self.db.collection('patients').document('new-record')
        original = fixtures.Document.create
        def failing(ref, row):
            if ref.collection_name == 'auditLogs': raise RuntimeError('Synthetic audit outage')
            original(ref, row)
        with server.app.test_request_context('/api/v1/patients/', method='POST'):
            fixtures.auth.request.user = {'uid': 'doctor-a', 'role': 'Doctor'}
            with patch.object(fixtures.Document, 'create', failing), self.assertRaises(RuntimeError):
                fixtures.memory_atomic(self.db, audited_operation(self.db, lambda tx: tx.create(ref, {'name': 'Synthetic'})))
        self.assertFalse(ref.get().exists)

    def test_audit_metadata_excludes_body_credentials_and_email(self):
        with fixtures.server.app.test_request_context('/api/v1/patients/', method='POST', json={'secret': 'synthetic-private'}):
            fixtures.auth.request.user = {'uid': 'doctor-a', 'role': 'Doctor', 'email': 'synthetic@example.test'}
            fixtures.memory_atomic(self.db, audited_operation(self.db, lambda tx: tx.create(self.db.collection('patients').document('new'), {'name': 'Synthetic'})))
        row = next(iter(self.db.data['auditLogs'].values()))
        self.assertEqual(row['userId'], 'doctor-a')
        self.assertEqual(row['resources'], ['patients/new'])
        self.assertNotIn('secret', str(row)); self.assertNotIn('synthetic@example.test', str(row))

    def test_bounded_reads_refuse_incomplete_success(self):
        with self.assertRaises(ClinicalError) as error: bounded_rows(self.db.collection('patients'), 1)
        self.assertEqual(error.exception.status, 503)

    def test_directory_metadata_preserves_archives_and_unknown_gender(self):
        self.assertEqual(directory_fields({'name': 'SYNTHETIC', 'status': 'Inactive'})['directoryStatus'], 'inactive')
        self.assertEqual(directory_fields({'name': 'Synthetic', 'isDeleted': True})['directoryStatus'], 'deleted')
        self.assertEqual(directory_fields({'name': 'Synthetic', 'mergedInto': 'target'})['directoryStatus'], 'merged')
        self.assertEqual(directory_fields({'name': 'Synthetic'})['directoryGender'], 'unknown')
        with patch.dict('os.environ', {'DIRECTORY_INDEXED': 'true'}):
            self.assertEqual(self.fixture.call('doctor-a', 'get', '/patients/?paginate=true').status_code, 503)

    def test_encrypted_backup_round_trip_and_corruption_detection(self):
        records = {'patients/p': encode({'name': 'Synthetic private name', 'at': self.now, 'bytes': b'\x01\x02', 'map': {'type': 'timestamp', 'value': 'literal'}}),
                   'orders/o': encode({'patientId': 'p'}), 'uploaded_files/result.pdf': encode({'state': 'linked', 'orderId': 'o'})}
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1] / '.test-tmp') as directory:
            Path(directory, 'result.pdf').write_bytes(b'%PDF synthetic')
            bundle = create_bundle(records, directory, 'demo-ehr-nexus', b'k' * 32)
            self.assertNotIn(b'Synthetic private name', bundle)
            manifest, files = verify_bundle(bundle, b'k' * 32)
            restored = decode(manifest['records']['patients/p'])
            self.assertEqual(restored['at'], self.now)
            self.assertEqual(restored['map']['value'], 'literal')
            self.assertEqual(restored['bytes'], b'\x01\x02')
            self.assertEqual(files['result.pdf'], b'%PDF synthetic')
            with self.assertRaises(Exception): verify_bundle(bundle[:-1] + bytes([bundle[-1] ^ 1]), b'k' * 32)
            with self.assertRaises(Exception): verify_bundle(bundle, b'x' * 32)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1] / '.test-tmp') as directory, self.assertRaises(ValueError):
            create_bundle(records, directory, 'demo-ehr-nexus', b'k' * 32)

    def test_recovery_rejects_unsafe_paths_and_dangling_references(self):
        for name in ('../outside', 'nested/file', 'C:outside', '\\outside'):
            with self.assertRaises(ValueError): validate_path(name)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1] / '.test-tmp') as directory, self.assertRaises(ValueError):
            create_bundle({'orders/o': encode({'patientId': 'missing'})}, directory, 'demo-ehr-nexus', b'k' * 32)

    def test_production_rejects_development_defaults(self):
        with patch.dict('os.environ', {'APP_ENV': 'production', 'ALLOWED_ORIGINS': 'http://localhost:5173'}, clear=True):
            with self.assertRaises(RuntimeError): validate_production()
        with patch.dict('os.environ', {'APP_ENV': 'production', 'ALLOWED_ORIGINS': 'https://staging.example.test',
            'RATELIMIT_STORAGE_URI': 'redis://private:6379', 'INTERNAL_AI_SECRET': 'k' * 32}, clear=True): validate_production()

    def test_operational_api_denial_and_sanitized_request_failure(self):
        self.assertEqual(self.fixture.call('doctor-a', 'get', '/admin/operations').status_code, 403)
        with patch('routes.patients.bounded_rows', side_effect=RuntimeError('Synthetic private clinical payload')):
            response = self.fixture.call('doctor-a', 'get', '/patients/')
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('private clinical', response.get_data(as_text=True))
        self.assertEqual(len(response.headers['X-Request-ID']), 32)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')

    def test_operational_counts_fail_independently_without_hiding_readiness(self):
        from google.api_core.exceptions import FailedPrecondition
        checks = {'database': True, 'worker': True, 'uploadStorage': True, 'rateLimiter': True}
        with patch('routes.operations.readiness', return_value=checks), \
             patch('routes.operations.queue_count', side_effect=[2, FailedPrecondition('Private index URL requires index'), 0, RuntimeError('Private payload')]):
            response = self.fixture.call('admin', 'get', '/admin/operations')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertTrue(response.json['readiness']['database'])
        self.assertEqual(response.json['queue'], {'pending': 2, 'olderThan60Seconds': None, 'expiredLeases': 0, 'failedLast15Minutes': None})
        self.assertEqual(response.json['queueErrors'], {'olderThan60Seconds': 'missing_index', 'failedLast15Minutes': 'unavailable'})
        self.assertNotIn('Private', response.get_data(as_text=True))

    def test_operational_storage_failure_preserves_other_checks_and_queue(self):
        checks = {'database': True, 'worker': True, 'uploadStorage': True, 'rateLimiter': True}
        with patch('routes.operations.readiness', return_value=checks), \
             patch('routes.operations.queue_count', return_value=0), \
             patch('routes.operations.shutil.disk_usage', side_effect=OSError('private path')):
            response = self.fixture.call('admin', 'get', '/admin/operations')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json['readiness']['uploadStorage'])
        self.assertTrue(response.json['readiness']['worker'])
        self.assertIsNone(response.json['uploadStorage']['freePercent'])
        self.assertEqual(response.json['queue']['pending'], 0)

    def test_account_profile_and_patient_commit_together_with_unknown_facts(self):
        from unittest.mock import MagicMock
        with patch('routes.admin.uuid4', return_value=MagicMock(hex='new-account')), patch('routes.admin.firebase_auth.update_user'), patch('routes.admin.firebase_auth.create_user', return_value=MagicMock(uid='new-account')), patch('routes.admin.firebase_auth.set_custom_user_claims'):
            response = self.fixture.call('admin', 'post', '/admin/users', json={'email': 'synthetic@example.test', 'password': 'synthetic-password', 'role': 'Patient', 'f_name': 'Synthetic', 'l_name': 'Patient'})
        self.assertEqual(response.status_code, 201, response.json)
        self.assertEqual(self.db.data['users']['new-account']['patientId'], 'new-account')
        self.assertIsNone(self.db.data['patients']['new-account']['age'])
        self.assertEqual(self.db.data['patients']['new-account']['gender'], 'unknown')

    def test_failed_account_profile_commit_compensates_created_auth_account(self):
        from unittest.mock import MagicMock
        with patch('routes.admin.uuid4', return_value=MagicMock(hex='new-account')), patch('routes.admin.firebase_auth.create_user', return_value=MagicMock(uid='new-account')), patch('routes.admin.firebase_auth.set_custom_user_claims'), patch('routes.admin.firebase_auth.delete_user') as cleanup, patch('routes.admin.atomic', side_effect=RuntimeError('Synthetic audit outage')):
            response = self.fixture.call('admin', 'post', '/admin/users', json={'email': 'synthetic@example.test', 'password': 'synthetic-password', 'role': 'Patient', 'f_name': 'Synthetic', 'l_name': 'Patient'})
        self.assertEqual(response.status_code, 503)
        cleanup.assert_called_once_with('new-account')
        self.assertNotIn('new-account', self.db.data['users'])

    def test_request_release_attaches_file_atomically_and_prevents_reuse(self):
        self.db.data['requests'] = {'r': {'patientId': 'record-a', 'type': 'Medical Records', 'status': 'Pending Review'}}
        (Path(self.fixture.directory.name) / 'synthetic.pdf').write_bytes(b'%PDF-synthetic')
        self.db.data['uploaded_files'] = {'synthetic.pdf': {'ownerId': 'secretary', 'state': 'unattached'}}
        response = self.fixture.call('secretary', 'put', '/requests/r', json={'status': 'Released', 'fileUrl': '/api/v1/upload/synthetic.pdf'})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['uploaded_files']['synthetic.pdf']['state'], 'linked')
        self.assertEqual(self.fixture.call('secretary', 'put', '/requests/r', json={'status': 'Released', 'fileUrl': '/api/v1/upload/synthetic.pdf'}).status_code, 403)

    def test_operational_proposal_flags_ambiguous_dates_without_guessing(self):
        source = Path(__file__).resolve().parents[1] / 'scripts' / 'phase5_migration.py'
        spec = importlib.util.spec_from_file_location('phase5_migration', source)
        module = importlib.util.module_from_spec(spec)
        import sys
        sys.path.insert(0, str(source.parent)); spec.loader.exec_module(module)
        proposal = module.propose({'patients': {'p': {'name': 'Synthetic', 'created_at': 'Oct 8, 2026'}},
                                   'tasks': {'old': {'status': 'RUNNING'}}})
        self.assertTrue(proposal['warnings'])
        self.assertNotIn('created_at', proposal['changes'][0]['patch'])
        self.assertEqual(proposal['changes'][1]['patch']['status'], 'FAILED')
