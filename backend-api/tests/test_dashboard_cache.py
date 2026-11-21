"""The doctor dashboard reuses its result until a dashboard record changes (Firestore read budget)."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import test_phase1_access as fixture
from services.clinical_contract import CLINIC_TZ
from routes.dashboard import clear_dashboard_cache


class DashboardCacheTests(unittest.TestCase):
    def setUp(self):
        self.flow = fixture.Phase1AccessTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        clear_dashboard_cache()
        self.addCleanup(clear_dashboard_cache)
        db = self.db = self.flow.db
        today = datetime.now(timezone.utc).astimezone(CLINIC_TZ).date().isoformat()
        db.data['patients'] = {f'p{i}': {'name': f'Synthetic {i}', 'clinic': 'General Clinic'} for i in range(3)}
        db.data['appointments'] = {f'a{i}': {'patientId': f'p{i}', 'doctorId': 'doctor-a', 'date': today, 'time': '09:00', 'status': 'confirmed'} for i in range(3)}
        db.data['consultations'], db.data['orders'], db.data['laboratory'] = {}, {}, {}
        db.data.setdefault('operations', {})['dashboard_generation'] = {'generation': 1}
        self.streams = []
        original = fixture.Query.stream

        def stream(query, *args, **kwargs):
            self.streams.append(query.name)
            return original(query, *args, **kwargs)

        patcher = patch.object(fixture.Query, 'stream', stream)
        patcher.start()
        self.addCleanup(patcher.stop)
        env = patch.dict('os.environ', {'DASHBOARD_MATERIALIZED': 'false', 'CLINIC_ID': '', 'DASHBOARD_CACHE_SECONDS': '300'})
        env.start()
        self.addCleanup(env.stop)
        self.today = today

    def dashboard(self, uid='doctor-a'):
        response = self.flow.call(uid, 'get', '/dashboard/')
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def record_reads(self):
        return [name for name in self.streams if name in ('appointments', 'consultations', 'orders', 'patients', 'laboratory')]

    def test_repeat_load_reuses_the_result_without_reading_records(self):
        first = self.dashboard()
        self.assertEqual(first['stats']['appointments']['value'], '3')
        self.assertTrue(self.record_reads())
        self.streams.clear()
        second = self.dashboard()
        self.assertEqual(second, first)
        self.assertEqual(self.record_reads(), [])

    def test_a_dashboard_record_change_recalculates(self):
        self.dashboard()
        self.db.data['appointments']['a3'] = {'patientId': 'p0', 'doctorId': 'doctor-a', 'date': self.today, 'time': '10:00', 'status': 'confirmed'}
        self.db.data['operations']['dashboard_generation'] = {'generation': 2}  # bumped by every audited write
        self.streams.clear()
        updated = self.dashboard()
        self.assertTrue(self.record_reads())
        self.assertEqual(updated['stats']['appointments']['value'], '4')

    def test_results_are_never_shared_between_accounts(self):
        self.dashboard('doctor-a')
        self.streams.clear()
        other = self.dashboard('doctor-b')
        self.assertTrue(self.record_reads())
        self.assertNotIn('Synthetic 0', str(other))
        self.assertEqual(other['stats']['appointments']['value'], '0')

    def test_expired_entries_recalculate(self):
        self.dashboard()
        self.streams.clear()
        with patch('routes.dashboard.time.monotonic', return_value=10**9):
            self.dashboard()
        self.assertTrue(self.record_reads())

    def test_without_a_change_signal_the_dashboard_is_computed_live(self):
        with patch('routes.dashboard._generation', side_effect=RuntimeError('unavailable')):
            self.dashboard()
            self.streams.clear()
            self.dashboard()
        self.assertTrue(self.record_reads())

    def test_testing_mode_keeps_the_cache_off_unless_enabled(self):
        with patch.dict('os.environ', {}, clear=False):
            import os
            os.environ.pop('DASHBOARD_CACHE_SECONDS', None)
            self.dashboard()
            self.streams.clear()
            self.dashboard()
        self.assertTrue(self.record_reads())


if __name__ == '__main__':
    unittest.main()
