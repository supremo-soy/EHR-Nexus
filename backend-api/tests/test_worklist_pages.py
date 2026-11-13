"""Large synthetic worklists, identity merges and cleanup continuation boundaries."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import test_phase1_access as fixture
from test_financial_delivery import PageQuery
from services.worklist_pages import page, worklist
from services.uploads import expired_unattached_page
from services.dashboard_metrics import metrics
from services.clinical_contract import ClinicalError


class Query(PageQuery):
    def clone(self, **changes):
        values = dict(db=self.db, name=self.name, original=self.original, filters=self.filters, cap=self.cap, cursor=self.cursor, order=self.order)
        return Query(**(values | changes))
    def add(self, value):
        return self.original(self.name).add(value)
    def select(self, fields):
        return self


class WorklistPageTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        original = self.db.collection
        dependency = patch.object(self.db, 'collection', side_effect=lambda name: Query(self.db, name, original))
        dependency.start()
        self.addCleanup(dependency.stop)

    def collect(self, kind, user, params=None, patient_id=None):
        params = dict(params or {}, paging='cursor', pageSize=37)
        items, seen = [], set()
        for _ in range(100):
            result = worklist(self.db, user, kind, params, patient_id)
            self.assertLessEqual(result['scanned'], 300)
            items.extend(result['items'])
            if not result['hasMore']:
                return items
            self.assertNotIn(result['nextCursor'], seen)
            seen.add(result['nextCursor'])
            params['cursor'] = result['nextCursor']
        self.fail('Continuation did not terminate')

    def test_patient_paged_records_resolve_only_missing_clinician_names(self):
        self.db.data['users']['doctor-a']['name'] = 'Synthetic Doctor'
        self.db.data['appointments']['a']['doctorId'] = 'doctor-a'
        self.db.data['consultations']['a']['doctorId'] = 'doctor-a'
        user = {'uid': 'patient-a', 'role': 'Patient', 'patientId': 'record-a'}
        with self.fixture.client.application.test_request_context():
            from flask import request
            request.user = user
            for kind in ('appointments', 'consultations'):
                row = next(item for item in self.collect(kind, user, patient_id='record-a') if item['id'] == 'a')
                self.assertEqual(row['doctorName'], 'Synthetic Doctor')
                self.assertEqual(row['doctorNameSource'], 'current-profile')

    def test_requests_continue_after_1001_closed_and_filter_scope_is_bound(self):
        self.db.data['requests'] = {f'a-{i:04}': {'status': 'Released', 'patientId': 'record-a'} for i in range(1001)}
        self.db.data['requests']['z-open'] = {'status': 'Processing', 'patientId': 'record-a'}
        user = {'uid': 'secretary', 'role': 'Secretary'}
        with self.fixture.client.application.test_request_context():
            from flask import request
            request.user = user
            rows = self.collect('requests', user, {'status': 'Processing'})
            self.assertEqual([row['id'] for row in rows], ['z-open'])
            first = worklist(self.db, user, 'requests', {'pageSize': 1})
            with self.assertRaises(ClinicalError):
                worklist(self.db, user, 'requests', {'pageSize': 1, 'cursor': first['nextCursor'], 'status': 'Processing'})
            with self.assertRaises(ClinicalError):
                worklist(self.db, {'uid': 'doctor-a', 'role': 'Doctor'}, 'requests', {'cursor': first['nextCursor']})

    def test_all_other_worklists_cross_legacy_limit_without_exposing_other_doctor(self):
        user = {'uid': 'doctor-a', 'role': 'Doctor'}
        for kind in ('appointments', 'orders'):
            self.db.data[kind] = {f'a-{i:04}': {'doctorId': 'doctor-b'} for i in range(1001)}
            self.db.data[kind]['z-legacy'] = {'patientId': 'record-a'}
            self.db.data[kind]['z-own'] = {'doctorId': 'doctor-a'}
            self.assertEqual([row['id'] for row in self.collect(kind, user)], ['z-legacy', 'z-own'])
        for kind in ('medications', 'consultations'):
            self.db.data[kind] = {f'{i:04}': {'patientId': 'record-a'} for i in range(1005)}
            self.assertEqual(len(self.collect(kind, user, patient_id='record-a')), 1005)

    def test_laboratory_alias_dedup_and_migration(self):
        self.db.data['laboratory'] = {'a': {'patientId': 'record-a', 'patient_id': 'record-a'}}
        self.db.data['laboratories'] = {'b': {'patient_id': 'record-a'}, 'c': {'patientId': 'record-a', 'migratedTo': 'a'}}
        rows = self.collect('laboratory', {'uid': 'doctor-a', 'role': 'Doctor'}, patient_id='record-a')
        self.assertEqual({row['id'] for row in rows}, {'a', 'legacy:b'})

    def test_cleanup_progresses_past_retained_prefix_and_deleted_anchor(self):
        expired = datetime.now(timezone.utc) - timedelta(days=1)
        self.db.data['uploaded_files'] = {f'a-{i:04}': {'state': 'linked', 'expiresAt': expired} for i in range(350)}
        self.db.data['uploaded_files']['z-expired'] = {'state': 'ready', 'expiresAt': expired}
        self.db.data['uploaded_files']['z-live'] = {'expiresAt': expired + timedelta(days=3)}
        first = expired_unattached_page(self.db)
        self.assertEqual(first['items'], [])
        self.assertTrue(first['hasMore'])
        del self.db.data['uploaded_files']['a-0299']
        second = expired_unattached_page(self.db, first['nextCursor'])
        self.assertEqual(second['items'], ['z-expired'])
        self.assertFalse(second['hasMore'])

    def test_merge_preserves_counts_and_deduplicates_signed_patients_without_rewriting(self):
        now = datetime(2026, 10, 25, tzinfo=timezone.utc)
        patients = [{'id': 'old', 'mergedInto': 'new', 'status': 'merged'}, {'id': 'new', 'name': 'Synthetic'}]
        appointments = [{'id': 'a', 'patientId': 'old', 'doctorId': 'd', 'date': '2026-10-25', 'time': '09:00', 'status': 'confirmed'}]
        notes = [{'id': 'n' + pid, 'patientId': pid, 'doctorId': 'd', 'date': now, 'status': 'finalized'} for pid in ('old', 'new')]
        result = metrics(patients, appointments, notes, [], [], {'uid': 'd', 'role': 'Doctor'}, now=now)
        self.assertEqual(result['stats']['appointments']['value'], '1')
        self.assertEqual(result['stats']['activePatients']['value'], '1')
        self.assertEqual(result['chartData'][-1]['patients'], 1)
        self.assertEqual(result['upNext'][0]['id'], 'new')
        self.assertEqual(appointments[0]['patientId'], 'old')
        patients[1]['mergedInto'] = 'old'
        self.assertEqual(metrics(patients, appointments, notes, [], [], {'uid': 'd', 'role': 'Doctor'}, now=now)['stats']['appointments']['value'], '0')

    def test_routes_keep_patient_redaction_and_history_continuations(self):
        self.db.data['requests'] = {
            'a': {'patientId': 'record-a', 'status': 'Processing', 'draftFileUrl': '/private/draft', 'fileUrl': '/private/final'},
            'b': {'patientId': 'record-b', 'status': 'Released'},
        }
        response = self.fixture.call('patient-a', 'get', '/requests/?paging=cursor')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual([row['id'] for row in response.json['items']], ['a'])
        self.assertNotIn('fileUrl', response.json['items'][0])
        self.assertNotIn('draftFileUrl', response.json['items'][0])
        denied = self.fixture.call('patient-a', 'get', '/medications/record-b?paging=cursor')
        self.assertEqual(denied.status_code, 403)
        self.db.data['consultations'] = {f'a-{i:04}': {'doctorId': 'doctor-b', 'patientId': 'record-b'} for i in range(1001)}
        self.db.data['consultations']['z'] = {'doctorId': 'doctor-a', 'patientId': 'record-a', 'status': 'Finalized', 'date': '2026-10-25'}
        params = '?paging=cursor&pageSize=10&status=finalized'
        response = self.fixture.call('doctor-a', 'get', '/consultations/history' + params)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['items'], [])
        self.assertTrue(response.json['hasMore'])
        for _ in range(10):
            if not response.json['hasMore']:
                break
            response = self.fixture.call('doctor-a', 'get', '/consultations/history' + params + '&cursor=' + response.json['nextCursor'])
            self.assertEqual(response.status_code, 200, response.json)
            if response.json['items']:
                self.assertEqual([row['id'] for row in response.json['items']], ['z'])
                break
        else:
            self.fail('History continuation never reached the matching record')
        self.assertEqual(response.json['items'][0]['patientId'], 'record-a')

    def test_bad_cursor_is_a_client_error(self):
        for cursor in ('!', 'a', 'null', 'e30'):
            with self.assertRaises(ClinicalError):
                page(self.db, [('orders', self.db.collection('orders'), lambda row: True)], {'cursor': cursor}, ['scope'])

    def test_history_completion_and_save_times_in_both_list_contracts(self):
        stamp = datetime(2026, 11, 6, 13, 35, tzinfo=timezone.utc)
        base = {'doctorId': 'doctor-a', 'patientId': 'record-a', 'date': '2026-11-06'}
        self.db.data['consultations'] = {
            'signed': {**base, 'status': 'Finalized', 'finalizedAt': stamp, 'updated_at': stamp + timedelta(hours=1)},
            'draft': {**base, 'status': 'Draft', 'updated_at': stamp},
            'legacy': {**base, 'status': 'Finalized', 'finalizedAt': '2026-11-06'},
        }
        for suffix, field in (('?paging=cursor&pageSize=50', 'items'), ('?pageSize=50', 'consultations')):
            response = self.fixture.call('doctor-a', 'get', '/consultations/history' + suffix)
            self.assertEqual(response.status_code, 200, response.json)
            rows = {row['id']: row for row in response.json[field]}
            self.assertEqual(rows['signed']['finalizedAt'], '2026-11-06T21:35:00+08:00')
            self.assertIsNone(rows['signed']['savedAt'])
            self.assertEqual(rows['draft']['savedAt'], '2026-11-06T21:35:00+08:00')
            self.assertIsNone(rows['draft']['finalizedAt'])
            self.assertIsNone(rows['legacy']['finalizedAt'])


if __name__ == '__main__':
    unittest.main()
