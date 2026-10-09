"""Run only in the isolated demo emulator, never with service credentials."""
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import urllib.request

if os.environ.get('FIRESTORE_EMULATOR_HOST') not in ('127.0.0.1:8089', 'localhost:8089'):
    raise RuntimeError('This destructive synthetic fixture reset requires the isolated local emulator on port 8089')
os.environ['GCLOUD_PROJECT'] = 'demo-ehr-nexus'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials

class EmulatorCredential(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()

firebase_admin.initialize_app(EmulatorCredential(), {'projectId': 'demo-ehr-nexus'})
import firebase_config
with patch.object(firebase_config, 'initialize_firebase'):
    import app as server
from utils import auth
db = firestore.client()

class RealFirestoreWorkflows(unittest.TestCase):
    def setUp(self):
        host = os.environ['FIRESTORE_EMULATOR_HOST']
        req = urllib.request.Request(f'http://{host}/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents', method='DELETE')
        urllib.request.urlopen(req, timeout=10).close()
        for uid, row in {'doctor': {'role': 'Doctor'}, 'patient': {'role': 'Patient', 'patientId': 'p'},
                         'other': {'role': 'Patient', 'patientId': 'q'}}.items():
            db.collection('users').document(uid).set(row)
        db.collection('patients').document('p').set({'name': 'Synthetic Patient', 'dob': '2000-01-01'})
        db.collection('patients').document('q').set({'name': 'Synthetic Other'})
        self.auth_patch = patch.object(auth, 'verify_token', side_effect=lambda token: {'uid': token})
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)
        server.app.config.update(TESTING=True)
        server.limiter.enabled = False
        self.booking = {'patientId': 'p', 'doctorId': 'doctor', 'patientName': 'Synthetic',
                        'date': '2026-11-02', 'time': '9:00 AM', 'type': 'Consultation'}
        self.command = {'patientId': 'p', 'idempotencyKey': 'test-completion',
                        'soap': {key: 'Synthetic section' for key in ('subjective', 'objective', 'assessment', 'plan')},
                        'finalDiagnosis': 'Synthetic diagnosis',
                        'medications': [{'name': 'Synthetic drug', 'dosage': '1 mg', 'frequency': 'daily', 'duration': '1 day'}],
                        'labs': [{'name': 'Synthetic panel'}]}
        review = self.call('/ai/medication-check', {'patientId': 'p', 'new_medications': self.command['medications']}).json
        self.command['medicationReview'] = {'fingerprint': review['fingerprint'], 'coverageAcknowledged': True,
            'unknownAllergiesAcknowledged': True, 'overrideConflictIds': [], 'reason': 'Synthetic regimen reviewed for this test'}


    def call(self, path, data, actor='doctor', method='post'):
        with server.app.test_client() as client:
            return getattr(client, method)(f'/api/v1{path}', json=data, headers={'Authorization': f'Bearer {actor}'})

    def test_concurrent_booking_single_reservation_and_release(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda _: self.call('/appointments/', self.booking, 'patient'), range(4)))
        self.assertEqual(sorted(r.status_code for r in responses), [201, 409, 409, 409], [r.json for r in responses])
        winner = next(r.json['appointment']['id'] for r in responses if r.status_code == 201)
        self.assertEqual(self.call('/appointments/', {**self.booking, 'time': '09:15'}, 'patient').status_code, 409)
        self.assertEqual(self.call(f'/appointments/{winner}', {'date': '2026-11-03', 'time': '09:00'}, 'patient', 'put').status_code, 200)
        self.assertEqual(self.call('/appointments/', self.booking, 'patient').status_code, 201)

    def test_concurrent_completion_replays_one_record_set(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(lambda _: self.call('/consultations/complete', self.command), range(3)))
        self.assertTrue(all(r.status_code == 200 for r in responses), [r.json for r in responses])
        self.assertEqual(len(list(db.collection('consultations').stream())), 1)
        self.assertEqual(len(list(db.collection('orders').stream())), 2)
        self.assertEqual(len(list(db.collection('medications').stream())), 1)
        self.assertEqual(len(list(db.collection('document_jobs').stream())), 1)
        self.assertTrue(db.collection('patients').document('p').get().to_dict()['lastVisit'])

    def test_concurrent_prescriptions_invalidate_the_second_review(self):
        commands = [{**self.command, 'idempotencyKey': f'competing-{n}'} for n in range(2)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda command: self.call('/consultations/complete', command), commands))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409], [r.json for r in responses])
        self.assertEqual(len(list(db.collection('medications').stream())), 1)
        self.assertEqual(len(list(db.collection('prescribing_reviews').stream())), 1)
        self.assertEqual(db.collection('medication_revisions').document('p').get().to_dict()['revision'], 1)

    def test_booking_conflict_rolls_back_signing_and_orders(self):
        self.assertEqual(self.call('/appointments/', self.booking, 'patient').status_code, 201)
        command = {**self.command, 'followUp': {'date': '2026-11-02', 'time': '09:10'}}
        self.assertEqual(self.call('/consultations/complete', command).status_code, 409)
        self.assertEqual(list(db.collection('orders').stream()), [])
        self.assertEqual(list(db.collection('consultations').stream()), [])
        self.assertNotIn('lastVisit', db.collection('patients').document('p').get().to_dict())

    def test_two_results_cannot_claim_one_order(self):
        db.collection('orders').document('lab').set({'patientId': 'p', 'type': 'Laboratory Request', 'status': 'pending'})
        for filename in ('one.pdf', 'two.pdf'):
            db.collection('uploaded_files').document(filename).set({'ownerId': 'patient', 'state': 'unattached'})
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda name: self.call('/orders/lab/results', {'fileUrl': f'/api/v1/upload/{name}'}, 'patient'), ('one.pdf', 'two.pdf')))
        self.assertEqual(sorted(r.status_code for r in responses), [201, 409], [r.json for r in responses])
        self.assertEqual(len(list(db.collection('laboratory').stream())), 1)
        self.assertEqual(sum(d.to_dict().get('state') == 'linked' for d in db.collection('uploaded_files').stream()), 1)

    def test_revision_prevents_lost_updates(self):
        response = self.call('/consultations/', {'patientId': 'p', 'soap': self.command['soap']})
        self.assertEqual(response.status_code, 201, response.json)
        cid = response.json['consultation']['id']
        payload = {'expectedRevision': 1, 'finalDiagnosis': 'Synthetic update'}
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: self.call(f'/consultations/{cid}', payload, method='put'), range(2)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409], [r.json for r in responses])

    def test_document_failure_retry_and_patient_download(self):
        import tempfile
        import pathlib
        outcome = self.call('/consultations/complete', self.command).json['completion']
        order_id = outcome['orderIds'][0]
        with patch('routes.pdf_generator.generate_prescription_pdf', side_effect=RuntimeError('Synthetic rendering failure')):
            self.assertEqual(self.call(f'/orders/{order_id}/document', {}).status_code, 503)
        self.assertEqual(len(list(db.collection('consultations').stream())), 1)
        root = pathlib.Path(__file__).resolve().parents[1] / '.test-tmp'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as directory, patch.dict(server.app.config, UPLOAD_FOLDER=directory):
            response = self.call(f'/orders/{order_id}/document', {})
            self.assertEqual(response.status_code, 200, response.json)
            url = response.json['document']['url']
            with server.app.test_client() as client:
                download = client.get(url, headers={'Authorization': 'Bearer patient'})
                self.assertEqual(download.status_code, 200)
                self.assertTrue(download.data.startswith(b'%PDF'))
                download.close()
                denied = client.get(url, headers={'Authorization': 'Bearer other'})
                self.assertEqual(denied.status_code, 403)
            repeated = self.call(f'/orders/{order_id}/document', {})
            self.assertEqual(repeated.json['document']['url'], url)

    def test_reviewed_migration_is_repeatable_and_detects_stale_exports(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from phase2_migration import fingerprint
        from apply_phase2_migration import apply_change
        from services.clinical_contract import ClinicalError
        source = {'patient_id': 'p', 'biomarkers': [{'name': 'Synthetic', 'value': 4, 'units': 'mmol/L'}]}
        db.collection('laboratories').document('old').set(source)
        change = {'collection': 'laboratory', 'id': 'legacy-old', 'sourceCollection': 'laboratories', 'sourceId': 'old',
                  'beforeHash': fingerprint(source), 'create': {'patientId': 'p', 'state': 'unreviewed-legacy', 'biomarkers': source['biomarkers']}}
        self.assertEqual(apply_change(db, change, 'synthetic-review'), 'applied')
        self.assertEqual(apply_change(db, change, 'synthetic-review'), 'already-applied')
        patient = db.collection('patients').document('p').get().to_dict()
        patient_change = {'collection': 'patients', 'id': 'p', 'beforeHash': fingerprint(patient), 'patch': {'schemaVersion': 2}}
        db.collection('patients').document('p').update({'name': 'Changed after export'})
        with self.assertRaises(ClinicalError):
            apply_change(db, patient_change, 'synthetic-review')
        self.assertNotIn('schemaVersion', db.collection('patients').document('p').get().to_dict())

    def test_concurrent_draft_revisions_and_clear_tombstone(self):
        path = '/patients/p/draft'
        with ThreadPoolExecutor(max_workers=2) as executor:
            replies = list(executor.map(lambda text: self.call(path, {'formData': {'subjective': text}, 'expectedRevision': 0}, method='put'), ['A', 'B']))
        self.assertEqual(sorted(reply.status_code for reply in replies), [200, 409])
        current = self.call(path, None, method='get').json
        self.assertEqual(current['revision'], 1)
        self.assertIn(current['draft']['formData']['subjective'], ['A', 'B'])
        self.assertEqual(self.call(path + '?expectedRevision=1', None, method='delete').json['revision'], 2)
        self.assertEqual(self.call(path, {'formData': {'subjective': 'Stale'}, 'expectedRevision': 1}, method='put').status_code, 409)
        self.assertIsNone(self.call(path, None, method='get').json['draft'])

    def test_diagnostic_submission_persists_history_and_returns_completed_matches(self):
        from services.task_queue import DurableTaskQueue
        from clinical_core.correlator import correlate_diagnostics
        db.collection('consultations').document('history').set({'patientId': 'p', 'status': 'Finalized',
            'date': '2026-10-01', 'soap': {'subjective': 'Synthetic headache'}})
        current = {'subjective': 'Fever with headache, muscle pain, joint pain and rash.',
                   'objective': 'Synthetic examination', 'temp': 38.2, 'temperatureUnit': 'C',
                   'bp': '120/80', 'hr': 96, 'rr': 18, 'spo2': 98}
        response = self.call('/ai/correlate', {'patient': {'id': 'p'}, 'current': current})
        self.assertEqual(response.status_code, 202, response.json)
        key = response.json['taskId']
        queue = DurableTaskQueue(db)
        job = queue.claim(key)
        self.assertIsNotNone(job)
        self.assertEqual(job['args'][1][0]['soap']['subjective'], 'Synthetic headache')
        result = correlate_diagnostics(*job['args'])
        self.assertTrue(queue.finish(job, result))
        with server.app.test_client() as client:
            polled = client.get('/api/v1/tasks/' + key, headers={'Authorization': 'Bearer doctor',
                'Origin': 'http://localhost:5173'})
        self.assertEqual(polled.status_code, 200)
        self.assertEqual(polled.headers['Access-Control-Allow-Origin'], 'http://localhost:5173')
        self.assertEqual(polled.json['status'], 'SUCCESS')
        self.assertEqual(polled.json['result'][0]['condition'], 'Consider: Dengue Fever')
        self.assertNotIn('args', polled.json)

    def test_durable_worker_claim_restart_and_expired_cleanup(self):
        from services.task_queue import DurableTaskQueue
        from datetime import datetime, timezone, timedelta
        queue, now = DurableTaskQueue(db), datetime.now(timezone.utc)
        key = queue.submit('suggest', ['plan', {'id': 'p'}, {}], 'doctor', 'p', now)
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(lambda _: DurableTaskQueue(db).claim(key, now), range(2)))
        self.assertEqual(sum(job is not None for job in claims), 1)
        original = next(job for job in claims if job)
        recovered = DurableTaskQueue(db).claim(key, now + timedelta(seconds=121))
        self.assertFalse(queue.finish(original, 'stale', now=now + timedelta(seconds=122)))
        self.assertTrue(queue.finish(recovered, 'recovered', now=now + timedelta(seconds=122)))
        self.assertEqual(list(queue.candidates(now + timedelta(seconds=200))), [])
        self.assertEqual(queue.purge_expired(now + timedelta(days=8)), 1)
        self.assertFalse(db.collection('tasks').document(key).get().exists)
        self.assertFalse(db.collection('task_payloads').document(key).get().exists)

    def test_indexed_directory_filters_before_pages_with_duplicate_names(self):
        from services.operations import directory_fields
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from phase5_migration import activate_directory
        for key in ('p', 'q'):
            ref = db.collection('patients').document(key)
            ref.update(directory_fields(ref.get().to_dict()))
        for key, status, gender in [('a', 'Active', 'male'), ('b', 'Active', 'male'), ('c', 'Archived', 'male'), ('d', 'Active', 'female')]:
            row = {'name': 'Same synthetic name', 'status': status, 'gender': gender}
            db.collection('patients').document(key).set({**row, **directory_fields(row)})
        activate_directory(db, 'synthetic-review')
        with patch.dict(os.environ, {'DIRECTORY_INDEXED': 'true'}):
            path = '/patients/?paginate=true&pageSize=1&search=same&gender=male'
            first = self.call(path, None, method='get')
            self.assertEqual(first.status_code, 200, first.json)
            self.assertEqual(first.json['patients'][0]['id'], 'a')
            self.assertTrue(first.json['hasMore'])
            second = self.call(path + '&startAfter=a', None, method='get')
            self.assertEqual(second.json['patients'][0]['id'], 'b')
            self.assertFalse(second.json['hasMore'])
        self.assertTrue(any(row.to_dict().get('action') == 'DIRECTORY_ACTIVATED' for row in db.collection('auditLogs').stream()))

    def test_encrypted_database_and_attachment_restore_drill(self):
        from services.recovery import snapshot, create_bundle, restore_empty, encode
        import tempfile
        root = Path(__file__).resolve().parents[1] / '.test-tmp'
        root.mkdir(exist_ok=True)
        db.collection('consultations').document('signed').set({'patientId': 'p', 'status': 'Finalized', 'signedAt': firestore.SERVER_TIMESTAMP})
        db.collection('consultations').document('signed').collection('addenda').document('add').set({'text': 'Synthetic retained addendum'})
        db.collection('uploaded_files').document('synthetic.pdf').set({'state': 'linked', 'patientId': 'p'})
        with tempfile.TemporaryDirectory(dir=root) as source, tempfile.TemporaryDirectory(dir=root) as target:
            Path(source, 'synthetic.pdf').write_bytes(b'%PDF synthetic restore drill')
            records = snapshot(db)
            bundle = create_bundle(records, source, 'demo-ehr-nexus', b'k' * 32)
            req = urllib.request.Request(f"http://{os.environ['FIRESTORE_EMULATOR_HOST']}/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents", method='DELETE')
            urllib.request.urlopen(req, timeout=10).close()
            outcome = restore_empty(db, bundle, b'k' * 32, target)
            self.assertEqual(outcome, {'documents': len(records), 'attachments': 1})
            self.assertEqual(snapshot(db), records)
            self.assertEqual(Path(target, 'synthetic.pdf').read_bytes(), Path(source, 'synthetic.pdf').read_bytes())
            with self.assertRaises(ValueError): restore_empty(db, bundle, b'k' * 32, target)

    def test_restore_rejects_target_with_orphaned_subcollections(self):
        from services.recovery import create_bundle, restore_empty
        import tempfile
        root = Path(__file__).resolve().parents[1] / '.test-tmp'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as source, tempfile.TemporaryDirectory(dir=root) as target:
            bundle = create_bundle({}, source, 'demo-ehr-nexus', b'k' * 32)
            req = urllib.request.Request(f"http://{os.environ['FIRESTORE_EMULATOR_HOST']}/emulator/v1/projects/demo-ehr-nexus/databases/(default)/documents", method='DELETE')
            urllib.request.urlopen(req, timeout=10).close()
            db.collection('consultations').document('missing-parent').collection('addenda').document('existing').set({'text': 'Synthetic orphan'})
            with self.assertRaises(ValueError): restore_empty(db, bundle, b'k' * 32, target)
            self.assertTrue(db.collection('consultations').document('missing-parent').collection('addenda').document('existing').get().exists)

    def test_indexed_directory_read_bound_with_growing_archive_fixture(self):
        from services.operations import directory_fields
        import services.operations as operations
        from time import monotonic
        for start in range(0, 2000, 400):
            batch = db.batch()
            for number in range(start, start + 400):
                row = {'name': f'Synthetic workload {number:05d}', 'status': 'Archived' if number % 2 else 'Active', 'gender': 'male'}
                batch.create(db.collection('patients').document(f'fixture-{number:05d}'), {**row, **directory_fields(row)})
            batch.commit()
        db.collection('operations').document('directory').set({'version': 3, 'reviewId': 'synthetic-fixture'})
        with patch.dict(os.environ, {'DIRECTORY_INDEXED': 'true'}), patch.object(operations, 'record_reads', wraps=operations.record_reads) as reads:
            started = monotonic()
            first = self.call('/patients/?paginate=true&pageSize=50&search=synthetic%20workload&gender=male', None, method='get')
            elapsed = monotonic() - started
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(len(first.json['patients']), 50)
        self.assertTrue(first.json['hasMore'])
        self.assertTrue(all(row['status'] == 'Active' for row in first.json['patients']))
        self.assertEqual(reads.call_args.args, (51,))
        print(f'Synthetic 2,000-row indexed page: {elapsed:.3f}s, 51 query documents; deployment index/latency acceptance remains separate')

    def test_materialized_dashboard_isolated_and_invalidated_with_mutations(self):
        from services.dashboard_reports import refresh_reports, read_report
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        booking = {**self.booking, 'date': now.astimezone(__import__('zoneinfo').ZoneInfo('Asia/Manila')).date().isoformat()}
        self.assertEqual(self.call('/appointments/', booking, 'patient').status_code, 201)
        db.collection('users').document('doctor-b').set({'role': 'Doctor'})
        db.collection('patients').document('p').update({'privateNotes': 'Synthetic private note'})
        self.assertTrue(refresh_reports(db, now))
        own = read_report(db, {'uid': 'doctor', 'role': 'Doctor'}, None, now)
        other = read_report(db, {'uid': 'doctor-b', 'role': 'Doctor'}, None, now)
        self.assertEqual(own['stats']['activePatients']['value'], '1')
        self.assertEqual(other['stats']['activePatients']['value'], '0')
        self.assertNotIn('privateNotes', own['upNext'][0])
        with patch.dict(os.environ, {'DASHBOARD_MATERIALIZED': 'true'}), patch('routes.dashboard.bounded_rows', side_effect=AssertionError('API must use its read model')):
            reply = self.call('/dashboard/', None, method='get')
            self.assertEqual(reply.status_code, 200, reply.json)
            self.assertEqual(reply.json['reportStatus'], 'current')
        self.assertEqual(self.call('/patients/', {'name': 'Synthetic newly added'}).status_code, 201)
        self.assertEqual(read_report(db, {'uid': 'doctor', 'role': 'Doctor'}, None, now)['reportStatus'], 'refresh-pending')
        self.assertTrue(refresh_reports(db, now))
        self.assertEqual(read_report(db, {'uid': 'doctor', 'role': 'Doctor'}, None, now)['reportStatus'], 'current')

    def test_projection_discards_snapshot_crossed_by_a_clinical_write(self):
        import services.dashboard_reports as reports
        self.assertTrue(reports.refresh_reports(db))
        prior = db.collection('operations').document('dashboard_projection').get().to_dict()
        original = reports.paged_rows
        def crossed(database, name, size=200):
            rows = original(database, name, size)
            if name == 'patients':
                self.assertEqual(self.call('/patients/', {'name': 'Synthetic concurrent write'}).status_code, 201)
            return rows
        with patch.object(reports, 'paged_rows', side_effect=crossed):
            self.assertFalse(reports.refresh_reports(db))
        self.assertEqual(db.collection('operations').document('dashboard_projection').get().to_dict(), prior)

    def test_mutation_audit_failure_rolls_back_actual_firestore_transaction(self):
        from services.audit_events import AuditedTransaction
        with patch.object(AuditedTransaction, 'finish', side_effect=RuntimeError('Synthetic audit failure')):
            response = self.call('/patients/', {'name': 'Synthetic new record'})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len(list(db.collection('patients').stream())), 2)
        response = self.call('/patients/', {'name': 'Synthetic new record'})
        self.assertEqual(response.status_code, 201, response.json)
        rows = [snap.to_dict() for snap in db.collection('auditLogs').stream()]
        self.assertTrue(any(row.get('action') == 'POST:patients.create_patient' and row.get('userId') == 'doctor' for row in rows))

if __name__ == '__main__':
    unittest.main(verbosity=2)
