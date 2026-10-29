"""Phase 3 failure-boundary checks; real transaction races live in integration-tests."""
import copy
import io
import os
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
import test_phase1_access as fixtures
from routes import admin
from services import account_recovery
from services.clinical_contract import ClinicalError, canonical_patient_id
from services.integrity_review import audit_export, apply_derived, fingerprint
from services.lab_results import observations
from services.operations import bounded_rows


class QualityPhase3Tests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        for name in ('create_user', 'get_user', 'set_custom_user_claims', 'update_user', 'revoke_refresh_tokens', 'delete_user'):
            mock = patch.object(admin.firebase_auth, name, return_value=MagicMock(custom_claims={'retainedClaim': 'value'}))
            setattr(self, name, mock.start()); self.addCleanup(mock.stop)

    def call(self, actor, method, path, **kwargs): return self.fixture.call(actor, method, path, **kwargs)

    def create(self):
        return self.call('admin', 'post', '/admin/users', json={'f_name':'Quality', 'l_name':'Account',
            'role':'Patient', 'email':'quality@example.test', 'password':'synthetic-password'})

    def test_create_lost_commit_ack_never_deletes_committed_identity(self):
        def uncertain(db, operation):
            fixtures.memory_atomic(db, operation)
            raise RuntimeError('synthetic lost commit acknowledgement')
        with patch.object(admin, 'atomic', side_effect=uncertain): result = self.create()
        self.assertEqual(result.status_code, 503, result.json)
        op = self.db.data['account_operations'][result.json['recoveryId']]
        self.assertEqual(op['state'], 'complete')
        self.assertIn(op['uid'], self.db.data['patients'])
        self.assertEqual(self.db.data['users'][op['uid']]['patientId'], op['uid'])
        self.delete_user.assert_not_called()
        self.assertEqual(self.create_user.call_args.kwargs['disabled'], True)
        self.assertNotIn('synthetic-password', str(self.db.data))

    def test_failed_compensation_is_restricted_durable_and_audited(self):
        self.set_custom_user_claims.side_effect = RuntimeError('synthetic failure')
        self.delete_user.side_effect = RuntimeError('synthetic cleanup outage')
        result = self.create(); self.assertEqual(result.status_code, 503)
        op_id = result.json['recoveryId']; row = self.db.data['account_operations'][op_id]
        self.assertEqual(row['state'], 'needs-review')
        self.assertIn(row['uid'], self.db.data['account_operation_locks'])
        body = {'expectedRevision': row['revision'], 'reason': 'Reviewed synthetic orphan identity'}
        for actor in ('secretary', 'doctor-a', 'patient-a'):
            self.assertEqual(self.call(actor, 'post', f'/admin/account-recovery/{op_id}/reconcile', json=body).status_code, 403)
        self.delete_user.side_effect = None
        recovered = self.call('admin', 'post', f'/admin/account-recovery/{op_id}/reconcile', json=body)
        self.assertEqual(recovered.status_code, 200, recovered.json)
        self.assertEqual(self.db.data['account_operations'][op_id]['state'], 'compensated')
        self.assertNotIn(row['uid'], self.db.data['account_operation_locks'])
        self.assertTrue(any(r.get('action') == 'ACCOUNT_RECONCILED' for r in self.db.data['auditLogs'].values()))

    def test_revocation_failure_keeps_committed_disable_and_blocks_overlapping_change(self):
        self.revoke_refresh_tokens.side_effect = RuntimeError('synthetic revoke outage')
        response = self.call('admin', 'patch', '/admin/users/doctor-a', json={'isActive':False, 'expectedRevision':0})
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.db.data['users']['doctor-a']['isActive'])
        self.assertEqual(self.call('admin', 'patch', '/admin/users/doctor-a', json={'isActive':True, 'expectedRevision':1}).status_code, 409)
        self.assertEqual(self.call('doctor-a', 'get', '/patients/record-a').status_code, 403)
        op_id = response.json['recoveryId']; op = self.db.data['account_operations'][op_id]
        self.revoke_refresh_tokens.side_effect = None
        result = self.call('admin', 'post', f'/admin/account-recovery/{op_id}/reconcile', json={'expectedRevision':op['revision'], 'reason':'Reviewed revoke retry'})
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.update_user.call_args.kwargs['disabled'], True)

    def test_live_operation_cannot_be_reconciled_and_stale_recovery_cannot_release_lock(self):
        op_id = account_recovery.begin(self.db, 'reserved-quality-uid', 'admin', 'create')
        with self.assertRaises(ClinicalError): account_recovery.recover(self.db, op_id, 'admin', 0, 'Early retry')
        row = self.db.data['account_operations'][op_id]
        row.update(recoveryLeaseUntil=datetime.now(timezone.utc)-timedelta(seconds=1), recoveryToken='newer-recovery')
        with self.assertRaises(ClinicalError):
            fixtures.memory_atomic(self.db, lambda tx:account_recovery.assert_primary(self.db,tx,op_id))
        with self.assertRaises(ClinicalError): account_recovery.complete(self.db, op_id, 'complete')
        self.assertIn('reserved-quality-uid', self.db.data['account_operation_locks'])

    def test_definitive_auth_collision_never_deletes_a_preexisting_identity(self):
        self.create_user.side_effect = admin.firebase_auth.UidAlreadyExistsError('synthetic collision', None, None)
        response = self.create()
        self.assertEqual(response.status_code, 503)
        self.delete_user.assert_not_called()
        self.assertEqual(next(iter(self.db.data['account_operations'].values()))['state'], 'compensated')

    def test_role_change_preserves_unrelated_custom_claims(self):
        result = self.call('admin', 'patch', '/admin/users/doctor-a', json={'role':'Secretary', 'expectedRevision':0})
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(self.set_custom_user_claims.call_args.args[1], {'retainedClaim':'value', 'role':'Secretary'})

    def test_patient_compare_and_swap_rejects_missing_and_stale_version(self):
        first = self.call('secretary', 'get', '/patients/record-a').json
        body = {'contactNumber':'synthetic-one', 'expectedVersion':first['version']}
        self.assertEqual(self.call('secretary', 'put', '/patients/record-a', json=body).status_code, 200)
        self.assertEqual(self.call('secretary', 'put', '/patients/record-a', json={**body, 'contactNumber':'stale'}).status_code, 409)
        self.assertEqual(self.call('secretary', 'put', '/patients/record-a', json={'notes':'no version'}).status_code, 409)
        self.assertEqual(self.db.data['patients']['record-a']['contactNumber'], 'synthetic-one')

    def test_invalid_ids_aliases_and_deep_merge_fail_explicitly(self):
        for value in ([], 123, '..', 'a/b', ' '):
            self.assertEqual(self.call('secretary', 'post', '/patients/', json={'id':value,'name':'Synthetic'}).status_code, 400)
        with self.assertRaises(ClinicalError): observations([{'name':'Synthetic','value':1,'unit':'mg','units':'g'}])
        self.assertEqual(self.call('secretary','post','/patients/',json={'name':'Synthetic','status':'Finalized'}).status_code,400)
        for i in range(12): self.db.data['patients'][f'chain-{i}'] = {'mergedInto':f'chain-{i+1}'}
        with self.assertRaises(ClinicalError) as failed: canonical_patient_id(self.db, 'chain-0')
        self.assertEqual(failed.exception.status, 409)

    def test_upload_source_survives_lost_metadata_commit_ack(self):
        def uncertain(db, operation):
            fixtures.memory_atomic(db, operation)
            raise RuntimeError('lost synthetic acknowledgement')
        with patch('services.upload_clearance.atomic', side_effect=uncertain):
            response = self.call('patient-a', 'post', '/upload/', data={'file':(io.BytesIO(fixtures.pdf_bytes()),'quality.pdf')})
        self.assertEqual(response.status_code, 503)
        name = next(iter(self.db.data['uploaded_files']))
        self.assertTrue((Path(self.fixture.directory.name)/'.quarantine'/name).exists())
        self.assertNotIn('lost synthetic', response.get_data(as_text=True))

    def test_compatibility_limits_are_not_partial_success_and_date_scopes_before_cap(self):
        self.db.data['orders'] = {k:{'patientId':'record-a','doctorId':'doctor-a'} for k in ('one','two')}
        with patch.dict(os.environ, {'LEGACY_QUERY_LIMIT':'1'}):
            self.assertEqual(self.call('doctor-a', 'get', '/orders').status_code, 503)
            response = self.call('doctor-a', 'get', '/appointments/?date=2026-11-01')
            self.assertEqual(response.status_code, 200, response.json)
        for budget in ('-1', '0', 'unbounded', '999999'):
            with patch.dict(os.environ, {'LEGACY_QUERY_LIMIT':budget}), self.assertRaises(ClinicalError):
                bounded_rows(self.db.collection('orders'))

    def test_offline_integrity_finds_wrong_owner_and_never_proposes_clinical_changes(self):
        data = copy.deepcopy(self.db.data)
        data['orders'] = {'wrong':{'patientId':'record-a', 'consultationId':'b', 'details':'private synthetic instructions'}}
        before = copy.deepcopy(data)
        report = audit_export(data)
        self.assertEqual(data, before)
        self.assertTrue(any(i['code'] == 'wrong-patient-consultationId' for i in report['issues']))
        self.assertNotIn('private synthetic instructions', str(report))
        for change in report['changes']:
            self.assertIn(change['collection'], ('patients', 'uploaded_files'))
        malformed={'patients':{'bad':{'uid':['bad'], 'mergedInto':{}}}, 'orders':{'bad':{'patientId':[], 'resultId':{}}}, 'addenda':{'bad':{'consultationId':[]}}}
        self.assertTrue(audit_export(malformed)['issues'])

    def test_migration_rehearsal_restores_exact_preimage_and_refuses_later_edits(self):
        report = audit_export(self.db.data); review = fingerprint(report)
        change = next(c for c in report['changes'] if c['id'] == 'record-a')
        before = copy.deepcopy(self.db.data['patients']['record-a'])
        self.assertEqual(apply_derived(self.db, change, review), 'applied')
        self.assertEqual(apply_derived(self.db, change, review), 'already-applied')
        self.assertEqual(apply_derived(self.db, change, review, rollback=True), 'rolled-back')
        self.assertEqual(self.db.data['patients']['record-a'], before)
        apply_derived(self.db, change, review)
        self.db.data['patients']['record-a']['notes'] = 'Later protected edit'
        with self.assertRaises(ClinicalError): apply_derived(self.db, change, review, rollback=True)
        self.assertEqual(self.db.data['patients']['record-a']['notes'], 'Later protected edit')

    def test_migration_hashes_equivalent_timezone_instants_identically(self):
        instant=datetime(2026,10,16,tzinfo=timezone.utc)
        self.assertEqual(fingerprint({'created_at':instant}), fingerprint({'created_at':instant.astimezone(timezone(timedelta(hours=8)))}))

    def test_payment_maintenance_is_independent_of_failed_expiry(self):
        from worker import payment_loop
        stop = MagicMock(); stop.is_set.side_effect = [False, True]
        with patch('services.appointment_payments.expire_due_reservations', side_effect=RuntimeError()), \
             patch('services.payment_operations.process_pending_refunds') as refunds, \
             patch.dict(os.environ, {'MAINTENANCE_MODE':'false'}):
            payment_loop(self.db, 'synthetic-worker', stop)
        refunds.assert_called_once_with(self.db)
        self.assertNotIn('payment_worker_heartbeats', self.db.data)
