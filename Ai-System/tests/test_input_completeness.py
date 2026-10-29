import unittest
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_test_support import test_app
main = test_app()
from fastapi.testclient import TestClient
from services.ocr import parse_and_extract_lab_document
from clinical_core.ocr import PARSER_VERSION

class CompletenessTests(unittest.TestCase):
    def test_parser_version_and_size_validation_cross_service_boundary(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'), TestClient(main.app) as client:
            headers={'X-Internal-Secret':'synthetic-secret'}
            response=client.post('/api/v1/ai/parse-lab-document',headers=headers,json={'text_content':'WBC 8.2 K/uL 4-11'})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['parserVersion'],PARSER_VERSION)
            self.assertEqual(response.json()['biomarkers'][0]['unit'],'K/uL')
            oversized=client.post('/api/v1/ai/parse-lab-document',headers=headers,json={'text_content':'a'*200001})
            self.assertEqual(oversized.status_code,422)

    def test_missing_risk_factors_are_incomplete_through_service(self):
        with patch.object(main, 'INTERNAL_SECRET', 'synthetic-secret'):
            with TestClient(main.app) as client:
                response = client.post('/api/v1/ai/calculate/ascvd', headers={'X-Internal-Secret': 'synthetic-secret'},
                    json={'age': 50, 'gender': 'male', 'systolic': 120, 'total_chol': 200, 'hdl_chol': 50})
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.json()['risk_score'])
                self.assertIn('Incomplete', response.json()['category'])

    def test_parser_retains_observed_units_and_source_ranges_only(self):
        missing = parse_and_extract_lab_document('Glucose: 110')['biomarkers'][0]
        self.assertIsNone(missing['unit'])
        self.assertIsNone(missing['referenceRange'])
        self.assertEqual(missing['status'], 'uninterpreted')
        measured = parse_and_extract_lab_document('  Glucose: 110 mg/dL ref 70–100')['biomarkers'][0]
        self.assertEqual(measured['value'], 110)
        self.assertEqual(measured['unit'], 'mg/dL')
        self.assertEqual(measured['referenceRange'], '70–100')
