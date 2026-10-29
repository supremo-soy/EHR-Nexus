"""Connected reliability acceptance using synthetic stores and temporary bytes."""
import copy
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import test_request_extras as extras
import test_request_approvals as approvals
import test_document_backup_boundaries as backups
import test_worklist_pages as paging
import test_financial_delivery as financial
from services import uploads
from services.clinical_contract import patient_version
from services.recovery import create_bundle, encode, verify_bundle, restore_empty, verify_restored


class ReliabilityRolloutTests(unittest.TestCase):
    def use_fixture(self, case):
        case.setUp()
        self.addCleanup(case.doCleanups)
        return case

    def test_generated_manual_recovery_release_then_backup_and_isolated_restore(self):
        flow = self.use_fixture(extras.RequestExtrasTests())
        db = flow.db
        db.project = 'demo-reliability-acceptance'
        root = Path(flow.directory.name)
        original = flow.draft()
        source = copy.deepcopy(original['draftSource'])
        self.assertEqual(flow.action('return', 'doctor-a', reason='Reviewed manual replacement needed').status_code, 200)
        db.data.setdefault('consultations/signed/addenda', {})['reviewed-amendment'] = {'text': 'Synthetic amended context', 'created_at': datetime.now(timezone.utc)}
        self.assertEqual(flow.action('prepare', fileUrl=approvals.RequestApprovalTests.document(flow, 'manual.pdf'), doctorId='doctor-a').status_code, 200)
        self.assertIsNone(db.data['requests'][flow.key]['draftSource'])
        signed = approvals.RequestApprovalTests.document(flow, 'manual-signed.pdf', 'doctor-a')
        self.assertEqual(flow.action('approve', 'doctor-a', fileUrl=signed, signedAcknowledged=True).status_code, 200)
        (root / 'manual-signed.pdf').unlink()
        self.assertEqual(flow.action('release').status_code, 409)
        self.assertEqual(flow.action('recover', reason='Missing original identified during release').status_code, 200)
        self.assertEqual(flow.action('prepare', fileUrl=approvals.RequestApprovalTests.document(flow, 'replacement.pdf'), doctorId='doctor-a').status_code, 200)
        self.assertEqual(flow.action('release').status_code, 409)
        final_url = approvals.RequestApprovalTests.document(flow, 'replacement-signed.pdf', 'doctor-a')
        self.assertEqual(flow.action('approve', 'doctor-a', fileUrl=final_url, signedAcknowledged=True).status_code, 200)
        self.assertEqual(flow.action('release').status_code, 200)
        for actor in ('patient-a', 'doctor-a', 'secretary', 'admin'):
            response = flow.call(actor, 'get', '/requests/')
            self.assertEqual(response.status_code, 200, response.json)
            row = next(row for row in response.json if row['id'] == flow.key)
            self.assertEqual(row['status'], 'Released')
            if actor == 'patient-a':
                self.assertEqual(row['fileUrl'], final_url)
                self.assertNotIn('signatureSnapshot', row['approval'])
                self.assertNotIn('draftSource', row)
        self.assertEqual(flow.call('patient-b', 'get', final_url.replace('/api/v1', '')).status_code, 403)
        archives = db.data['requests/' + flow.key + '/document_recoveries']
        self.assertTrue(any(row.get('draftSource') == source for row in archives.values()))
        records = {collection + '/' + key: encode(row) for collection, rows in db.data.items() for key, row in rows.items()}
        bundle = create_bundle(records, root, db.project, b's' * 32, {'configurationFingerprints': {'synthetic': 'fixture'}})
        manifest, files = verify_bundle(bundle, b's' * 32)
        self.assertFalse(manifest['attachmentIntegrity']['complete'])
        self.assertNotIn('manual-signed.pdf', files)
        target = backups.RestoreStore()
        with tempfile.TemporaryDirectory(dir=root.parent) as destination:
            outcome = restore_empty(target, bundle, b's' * 32, Path(destination) / 'restored')
            self.assertFalse(outcome['attachmentsComplete'])
            with patch('services.recovery.snapshot', return_value=manifest['records']):
                verified = verify_restored(target, bundle, b's' * 32, Path(destination) / 'restored', set(db.data['users']), {'synthetic': 'fixture'})
        self.assertTrue(verified['bundleIntegrityPassed'])
        self.assertFalse(verified['integrityPassed'])
        self.assertEqual(target.records['requests/' + flow.key]['fileUrl'], final_url)

    def test_real_merge_preserves_direct_projected_dashboard_and_patient_history(self):
        case = self.use_fixture(paging.WorklistPageTests())
        flow, db = case.fixture, case.db
        now = datetime.now(timezone.utc)
        from services.clinical_contract import CLINIC_TZ
        today = now.astimezone(CLINIC_TZ).date().isoformat()
        db.data['patients']['destination'] = {'name': 'Synthetic canonical patient'}
        db.data['appointments'] = {'retained-appointment': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': today, 'time': '09:00', 'status': 'confirmed'}}
        db.data['consultations'] = {'retained-note': {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': now, 'status': 'finalized', 'soap': {'subjective': 'Synthetic original note'}}}
        original_note = copy.deepcopy(db.data['consultations']['retained-note'])
        with patch.dict('os.environ', {'DASHBOARD_MATERIALIZED': 'false', 'CLINIC_ID': ''}):
            before = flow.call('doctor-a', 'get', '/dashboard/')
            self.assertEqual(before.status_code, 200, before.json)
            result = flow.call('admin', 'post', '/patients/record-a/merge/destination', json={
                'reason': 'Reviewed synthetic duplicate', 'reviewedPatient': {},
                'expectedSourceVersion': patient_version(db.data['patients']['record-a']),
                'expectedTargetVersion': patient_version(db.data['patients']['destination']),
            })
            self.assertEqual(result.status_code, 200, result.json)
            after = flow.call('doctor-a', 'get', '/dashboard/')
            self.assertEqual(after.status_code, 200, after.json)
            self.assertEqual(before.json['stats'], after.json['stats'])
            self.assertEqual(after.json['upNext'][0]['id'], 'destination')
            self.assertEqual(db.data['consultations']['retained-note'], original_note)
            history = flow.call('patient-a', 'get', '/consultations/destination?paging=cursor')
            self.assertEqual(history.status_code, 200, history.json)
            self.assertEqual(history.json['items'][0]['patientId'], 'record-a')
            from services.dashboard_reports import refresh_reports, read_report
            self.assertTrue(refresh_reports(db, now))
            projected = read_report(db, {'uid': 'doctor-a', 'role': 'Doctor'}, '', now)
            self.assertEqual(projected['stats'], after.json['stats'])

    def test_cleanup_continuation_rechecks_attachment_race_before_deleting(self):
        case = self.use_fixture(paging.WorklistPageTests())
        flow, db = case.fixture, case.db
        expired = datetime.now(timezone.utc) - timedelta(days=1)
        db.data['uploaded_files'] = {f'a-{i:04}': {'state': 'linked', 'expiresAt': expired} for i in range(350)}
        for filename in ('z-raced.pdf', 'z-unused.pdf'):
            db.data['uploaded_files'][filename] = {'state': 'unattached', 'ownerId': 'secretary', 'expiresAt': expired}
            (Path(flow.directory.name) / filename).write_bytes(b'%PDF synthetic retention probe')
        first = flow.call('admin', 'post', '/upload/cleanup-unattached', json={'dryRun': True})
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(first.json['candidates'], [])
        self.assertTrue(first.json['hasMore'])
        select = uploads.expired_unattached_page
        def attach_after_selection(*args, **kwargs):
            selected = select(*args, **kwargs)
            self.assertIn('z-raced.pdf', selected['items'])
            db.data['uploaded_files']['z-raced.pdf'].update(state='linked', resultId='retained-result')
            return selected
        with patch.object(uploads, 'expired_unattached_page', side_effect=attach_after_selection):
            result = flow.call('admin', 'post', '/upload/cleanup-unattached', json={'dryRun': False, 'cursor': first.json['nextCursor']})
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(result.json['skipped'], ['z-raced.pdf'])
        self.assertEqual(result.json['deleted'], ['z-unused.pdf'])
        self.assertTrue((Path(flow.directory.name) / 'z-raced.pdf').is_file())
        self.assertFalse((Path(flow.directory.name) / 'z-unused.pdf').exists())
        self.assertEqual(db.data['uploaded_files']['z-raced.pdf']['state'], 'linked')

    def test_paid_refund_progress_and_notification_retry_share_the_same_records(self):
        case = self.use_fixture(financial.RefundProgressTests())
        refund, db = case.refunds, case.db
        from services import appointment_notification_outbox as outbox
        with patch.object(outbox, 'context', side_effect=RuntimeError('Synthetic notification outage')):
            outbox.process_pending_notifications(db)
            self.assertEqual(refund.pay.webhook().status_code, 200)
        self.assertEqual(len(db.data['appointment_payments']), 1)
        self.assertEqual(db.data['appointments'][refund.row['id']]['paymentStatus'], 'paid')
        for i in range(20):
            db.data.setdefault('appointment_refunds', {})[f'old-unknown-{i:02}'] = {'state': 'unconfirmed', 'nextPollAt': (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()}
        result = refund.cancel()
        self.assertEqual(result.status_code, 200, result.json)
        key = result.json['data']['refundIds'][0]
        command = db.data['appointment_refunds'][key]
        refund.resources[command['providerRefundId']]['attributes']['status'] = 'succeeded'
        command['nextPollAt'] = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        from services.payment_operations import process_pending_refunds
        process_pending_refunds(db)
        process_pending_refunds(db)
        self.assertEqual(db.data['appointment_refunds'][key]['state'], 'succeeded')
        self.assertEqual(refund.create.call_count, 1)
        self.assertTrue(db.data['appointment_refunds']['old-unknown-00']['reconciliationRequired'])
        for job in db.data[outbox.COLLECTION].values():
            if job['state'] == 'pending':
                job['nextAttemptAt'] = datetime.now(timezone.utc) - timedelta(seconds=1)
        for _ in range(20):
            pending = [key for key, row in db.data[outbox.COLLECTION].items() if row['state'] == 'pending']
            if not pending:
                break
            for key in pending:
                outbox.deliver_page(db, key, page_size=10)
        self.assertTrue(all(row['state'] == 'complete' for row in db.data[outbox.COLLECTION].values()))
        self.assertEqual(len(db.data['appointment_payments']), 1)


if __name__ == '__main__':
    unittest.main()
