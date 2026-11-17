"""Synthetic requests with controlled lifespan teardown and clinical ML disabled."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from ai_test_support import test_app
main = test_app()
from fastapi.testclient import TestClient


class InternalAuthTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(main.app))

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

    def test_diagnostic_invalid_input_is_not_a_service_failure(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            result = self.client.post('/api/v1/ai/correlate', headers={'X-Internal-Secret':'synthetic-secret'},
                json={'patient':{}, 'history':[], 'current':{'temp':98.6, 'temperatureUnit':'C'}})
            self.assertEqual(result.status_code, 422)
            self.assertIn('Temperature', result.json()['detail'])

    def test_diagnostic_source_evidence_crosses_service_boundary(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            result = self.client.post('/api/v1/ai/correlate', headers={'X-Internal-Secret':'synthetic-secret'},
                json={'patient':{}, 'history':[], 'current':{'subjective':'No fever. Mother has cough.'}})
            self.assertEqual(result.status_code, 200)
            rows = result.json()['correlations']
            self.assertIsNone(rows[0]['rankingScore'])
            self.assertTrue(rows[0]['findingEvidence'])
            self.assertEqual(rows[0]['provenance']['engineVersion'], '4.0.0')


    def test_shared_pipeline_parity_across_remote_serialization(self):
        from clinical_core.correlator import correlate_diagnostics
        cases=[({},{}),({'age':45},{'subjective':'Cough and fever.'}),
               ({'age':12},{'subjective':'Cough and fever.'}),
               ({'age':45,'isPregnant':True},{'subjective':'Cough and fever.'}),
               ({'age':45},{'subjective':'No cough or fever.'}),
               ({'age':45},{'subjective':'Mother has cough and fever.'}),
               ({'id':'synthetic','age':45},{'subjective':'Cough.','clinicalContext':{'patientIds':['synthetic'],'laboratories':[{'id':'unverified','patientId':'synthetic','state':'draft','biomarkers':[]}]}})]
        with patch.object(main,'INTERNAL_SECRET','synthetic-secret'):
            for patient,current in cases:
                expected=correlate_diagnostics(patient,[],current)
                response=self.client.post('/api/v1/ai/correlate',headers={'X-Internal-Secret':'synthetic-secret'},json={'patient':patient,'history':[],'current':current})
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()['correlations'],expected)

    def test_calculator_and_medication_remote_parity(self):
        from clinical_core.risk_scores import calculate_news2_score
        from clinical_core.safety import medication_review
        normal={'age':45,'isPregnant':False,'rr':16,'spo2':98,'bp':'120/80','hr':70,'temp':37,'supplementalOxygen':False,'consciousness':'alert','spo2Scale':1}
        with patch.object(main,'INTERNAL_SECRET','synthetic-secret'):
            for vitals in (normal,{}, {**normal,'rr':8},{**normal,'age':12},{**normal,'spo2Scale':2}):
                response=self.client.post('/api/v1/ai/calculate/news2',headers={'X-Internal-Secret':'synthetic-secret'},json={'vitals':vitals})
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json(),{**calculate_news2_score(vitals),'contractVersion':3})
            for new,current,allergies in ((['amoxicillin'],[],['penicillin']),(['warfarin','ibuprofen'],[],[]),(['unknown-brand'],[],['unknown-allergy'])):
                response=self.client.post('/api/v1/ai/medication-check',headers={'X-Internal-Secret':'synthetic-secret'},json={'new_medications':new,'current_medications':current,'allergies':allergies})
                expected=medication_review(new,current,allergies)
                self.assertEqual(response.json(),{**expected,'screeningStatus':expected['status'],'status':'success','contractVersion':3})

if __name__ == '__main__':
    unittest.main()
