"""Integrated budget/denial regressions. Only inert synthetic Firestore is used."""
import copy
import io
import importlib.util
import sys
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import test_phase1_access as fixtures
from services import cost_limits
from services.clinical_contract import ClinicalError

QUALITY = Path(__file__).resolve().parents[2] / 'security-tests/quality'
sys.path.insert(0, str(QUALITY))
spec = importlib.util.spec_from_file_location('phase10_security', QUALITY/'security_verification.py')
verification = importlib.util.module_from_spec(spec); spec.loader.exec_module(verification)


class SecurityEvidenceTests(unittest.TestCase):
    def test_failed_empty_timed_out_and_changed_candidate_never_pass(self):
        good = {'exitCode': 0, 'timedOut': False, 'outputBytes': 50}
        self.assertTrue(verification.assess_checks([good], 'same', 'same'))
        self.assertFalse(verification.assess_checks([], 'same', 'same'))
        self.assertFalse(verification.assess_checks([good], 'old', 'new'))
        for change in ({'exitCode': 1}, {'timedOut': True}, {'outputBytes': 0}):
            self.assertFalse(verification.assess_checks([{**good, **change}], 'same', 'same'))

    def test_external_blockers_are_explicit_and_never_prefilled_with_approval(self):
        gates = {row['id']: row for row in verification.external_gates()}
        self.assertEqual(gates['container-high-findings']['state'], 'blocked')
        self.assertEqual(gates['hosting']['state'], 'deferred-by-user')
        self.assertTrue(all(row['owner'] for row in gates.values()))
        self.assertNotIn('accepted', {row['state'] for row in gates.values()})


class IntegratedSecurityTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        self.at = datetime(2026, 10, 17, 0, 0, tzinfo=timezone.utc)

    def test_two_api_consumers_share_budget_and_rejection_writes_nothing(self):
        for n in range(10):
            cost_limits.consume(self.db, 'doctor-a', 'extract', self.at)
        before = copy.deepcopy(self.db.data)
        with self.assertRaises(ClinicalError) as denied:
            cost_limits.consume(self.db, 'doctor-a', 'extract', self.at)
        self.assertEqual(denied.exception.status, 429)
        self.assertEqual(self.db.data, before)
        cost_limits.consume(self.db, 'doctor-b', 'extract', self.at)
        cost_limits.consume(self.db, 'doctor-a', 'upload', self.at)
        cost_limits.consume(self.db, 'doctor-a', 'extract', self.at + timedelta(minutes=1))

    def test_hourly_budget_cannot_be_bypassed_by_minute_rollover(self):
        for minute in range(6):
            for _ in range(10):
                cost_limits.consume(self.db, 'doctor-a', 'upload', self.at + timedelta(minutes=minute))
        before = copy.deepcopy(self.db.data)
        with self.assertRaises(ClinicalError):
            cost_limits.consume(self.db, 'doctor-a', 'upload', self.at + timedelta(minutes=6))
        self.assertEqual(before, self.db.data)
        cost_limits.consume(self.db, 'doctor-a', 'upload', self.at + timedelta(hours=1))
        self.assertNotIn('doctor-a', repr(self.db.data['operation_budgets']))

    def test_store_outage_fails_before_upload_storage_or_ocr(self):
        with patch.object(cost_limits, 'consume', side_effect=RuntimeError('synthetic-private-sentinel')), \
                patch('services.upload_clearance.store') as store, \
                patch.object(fixtures.server.AIEngine, 'parse_and_extract_lab_document') as ocr:
            response = self.fixture.call('patient-a', 'post', '/upload/',
                data={'file': (io.BytesIO(b'synthetic'), 'sample.pdf')}, content_type='multipart/form-data')
            self.assertEqual(response.status_code, 503)
            response = self.fixture.call('doctor-a', 'post', '/upload/extract-labs', json={'text': 'synthetic'})
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('sentinel', response.get_data(as_text=True))
            store.assert_not_called(); ocr.assert_not_called()

    def test_exhaustion_stops_expensive_handlers_and_missing_sessions_do_not_consume(self):
        with patch.object(cost_limits, 'consume', side_effect=ClinicalError('Operation limit reached.', 429)), \
                patch.object(fixtures.server.AIEngine, 'parse_and_extract_lab_document') as ocr:
            response = self.fixture.call('doctor-a', 'post', '/upload/extract-labs', json={'text': 'synthetic'})
            self.assertEqual(response.status_code, 429)
            ocr.assert_not_called()
        with patch.object(cost_limits, 'consume') as consume:
            self.fixture.client.environ_base.pop('HTTP_X_WEB_SESSION', None)
            response = self.fixture.client.post('/api/v1/upload/', headers={'Authorization': 'Bearer patient-a'})
            self.assertEqual(response.status_code, 401)
            consume.assert_not_called()
