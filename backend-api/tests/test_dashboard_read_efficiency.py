"""Dashboard reads remain bounded while preserving identity and clinic scope."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import test_phase1_access as fixture
from services.clinical_contract import CLINIC_TZ


class DashboardReadEfficiencyTests(unittest.TestCase):
    def test_batched_identity_reads_preserve_scope_and_merged_records(self):
        flow = fixture.Phase1AccessTests()
        flow.setUp()
        self.addCleanup(flow.doCleanups)
        db = flow.db
        today = datetime.now(timezone.utc).astimezone(CLINIC_TZ).date().isoformat()
        db.data['patients'] = {
            f'p{i}': {'name': f'Synthetic {i}', 'clinic': 'General Clinic'}
            for i in range(20)
        }
        db.data['patients']['old'] = {'mergedInto': 'p0', 'status': 'merged', 'clinic': 'General Clinic'}
        db.data['patients']['older'] = {'mergedInto': 'old', 'status': 'merged', 'clinic': 'General Clinic'}
        db.data['patients']['foreign'] = {'name': 'Synthetic foreign', 'clinic': 'Other Clinic'}
        db.data['appointments'] = {
            f'a{i}': {'patientId': f'p{i}', 'doctorId': 'doctor-a', 'date': today, 'time': '09:00', 'status': 'confirmed'}
            for i in range(20)
        }
        db.data['appointments']['foreign'] = {'patientId': 'foreign', 'doctorId': 'doctor-a', 'date': today, 'time': '09:00', 'status': 'confirmed'}
        db.data['consultations'] = {'merged': {'patientId': 'older', 'doctorId': 'doctor-a', 'status': 'finalized', 'date': today}}
        db.data['orders'] = {}
        db.data['laboratory'] = {}
        calls = []
        original = fixture.Query.stream

        def stream(query, *args, **kwargs):
            if query.name == 'patients' and any(field == 'mergedInto' for field, _, _ in query.filters):
                calls.append(query.filters)
            return original(query, *args, **kwargs)

        with patch.object(fixture.Query, 'stream', stream), patch.dict('os.environ', {'DASHBOARD_MATERIALIZED': 'false', 'CLINIC_ID': ''}):
            response = flow.call('doctor-a', 'get', '/dashboard/')
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['stats']['activePatients']['value'], '20')
        self.assertEqual(response.json['stats']['appointments']['value'], '20')
        self.assertEqual(response.json['chartData'][-1]['patients'], 1)
        self.assertLessEqual(len(calls), 3)
        self.assertNotIn('Synthetic foreign', str(response.json))
