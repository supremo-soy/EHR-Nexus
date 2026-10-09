"""Synthetic requests only; do not start the model-loading lifespan."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import main
from fastapi.testclient import TestClient


class InternalAuthTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_missing_secret_fails_closed(self):
        with patch.object(main, 'INTERNAL_SECRET', ''):
            response = self.client.post('/api/v1/ai/medication-check', json={})
            self.assertEqual(response.status_code, 503)

    def test_missing_or_wrong_header_is_rejected(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            for headers in [{}, {'X-Internal-Secret': 'wrong-secret'}]:
                response = self.client.post('/api/v1/ai/medication-check', json={}, headers=headers)
                self.assertEqual(response.status_code, 401)

    def test_valid_internal_header_runs_service(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            response = self.client.post('/api/v1/ai/medication-check', json={}, headers={'X-Internal-Secret': 'synthetic-secret'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['status'], 'success')
            self.assertIsNone(response.json()['is_safe'])
            self.assertEqual(response.json()['contractVersion'], 3)

    def test_reference_units_and_contract_endpoints(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            headers={'X-Internal-Secret':'synthetic-secret'}
            result=self.client.post('/api/v1/ai/calculate/ascvd',headers=headers,json={'age':55,'gender':'female','systolic':120,
                'total_chol':213/38.67,'hdl_chol':50/38.67,'cholesterol_unit':'mmol/L','population':'white','has_ascvd':False,
                'is_smoker':False,'has_diabetes':False,'on_bp_meds':False})
            self.assertEqual(result.status_code,200,result.text)
            self.assertAlmostEqual(result.json()['risk_score'],2.1,delta=.1)
            self.assertEqual(result.json()['contractVersion'],3)
            result=self.client.post('/api/v1/ai/medication-check',headers=headers,json={'new_medications':['warfarin','ibuprofen']})
            self.assertEqual(result.json()['conflicts'][0]['ruleId'],'bleeding')

    def test_all_clinical_routes_require_internal_auth(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            for route in main.app.routes:
                if route.path.startswith('/api/v1/ai/'):
                    self.assertEqual(self.client.post(route.path, json={}).status_code, 401, route.path)


if __name__ == '__main__':
    unittest.main()
