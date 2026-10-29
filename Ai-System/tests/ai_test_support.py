"""Test-only import boundary: never load an operator's environment or models."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

TEST_SECRET = 'phase9-synthetic-internal-only'


def test_app():
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / 'Ai-System'))
    os.environ.update(APP_ENV='development', CLINICAL_ML_ENABLED='false',
                      INTERNAL_AI_SECRET=TEST_SECRET, INTERNAL_AI_SECRET_FILE='')
    # Configuration loading is the only mocked startup dependency. The real
    # application, authentication dependency, middleware and endpoints run.
    with patch('clinical_core.runtime_secrets.load_ai_environment', return_value=None):
        import main
    if main.INTERNAL_SECRET != TEST_SECRET:
        raise RuntimeError('AI tests require their own isolated application import')
    return main


CASES = {
    '/api/v1/ai/correlate': ({'patient': {}, 'history': [], 'current': {}}, {'patient': 'PRIVATE_SYNTHETIC_INPUT'}),
    '/api/v1/ai/medication-check': ({}, {'new_medications': 'PRIVATE_SYNTHETIC_INPUT'}),
    '/api/v1/ai/alerts': ({'patient_data': {}}, {'patient_data': 'PRIVATE_SYNTHETIC_INPUT'}),
    '/api/v1/ai/suggest': ({'field': 'assessment', 'patient': {}, 'soap': {}}, {'field': []}),
    '/api/v1/ai/parse-lab-document': ({'text_content': 'WBC 8.2 K/uL 4-11'}, {'text_content': []}),
    '/api/v1/ai/calculate/news2': ({'vitals': {}}, {'vitals': 'PRIVATE_SYNTHETIC_INPUT'}),
    '/api/v1/ai/calculate/qsofa': ({'vitals': {}}, {'vitals': 'PRIVATE_SYNTHETIC_INPUT'}),
    '/api/v1/ai/calculate/ascvd': ({'age': 55, 'gender': 'female', 'systolic': 120,
        'total_chol': 213, 'hdl_chol': 50, 'population': 'white', 'has_ascvd': False,
        'is_smoker': False, 'has_diabetes': False, 'on_bp_meds': False}, {'age': 'PRIVATE_SYNTHETIC_INPUT'}),
}
