import unittest
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
from fastapi.testclient import TestClient
from services.ocr import parse_and_extract_lab_document

class CompletenessTests(unittest.TestCase):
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
