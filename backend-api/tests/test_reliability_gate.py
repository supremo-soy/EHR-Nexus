"""An incomplete or stale acceptance run must never become a rollout approval."""
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('reliability_gate', Path(__file__).resolve().parents[1] / 'scripts/check_reliability_rollout.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class ReliabilityGateTests(unittest.TestCase):
    def test_missing_failed_or_skipped_stages_do_not_pass(self):
        stages = {name: {'status': 'passed'} for name in gate.STAGES}
        self.assertTrue(gate.make_report(stages, {'file': 'hash'}, {'file': 'hash'})['automatedChecksPassed'])
        for status in ('not_run', 'failed', 'skipped'):
            stages['android']['status'] = status
            self.assertFalse(gate.make_report(stages, {}, {})['automatedChecksPassed'])

    def test_changed_source_invalidates_checks_and_local_pass_is_not_rollout_approval(self):
        stages = {name: {'status': 'passed'} for name in gate.STAGES}
        report = gate.make_report(stages, {'source': 'before'}, {'source': 'after'})
        self.assertFalse(report['automatedChecksPassed'])
        report = gate.make_report(stages, {}, {})
        self.assertTrue(report['automatedChecksPassed'])
        self.assertFalse(report['rolloutComplete'])
        self.assertEqual(report['productionReadiness'], 'not_assessed')
        self.assertEqual(report['externalAcceptance']['runningServiceRestart'], 'not_performed')

    def test_fixture_environment_does_not_inherit_service_credentials_or_environment_pointer(self):
        with patch.dict(os.environ, {'NEXUS_ENV_FILE': 'synthetic-private-file', 'PAYMONGO_SECRET_KEY': 'synthetic-private-key',
                                    'SMTP_PASSWORD': 'synthetic-private-password', 'GOOGLE_APPLICATION_CREDENTIALS': 'synthetic-private-json'}):
            env = gate.synthetic_environment()
        for key in ('NEXUS_ENV_FILE', 'PAYMONGO_SECRET_KEY', 'SMTP_PASSWORD', 'GOOGLE_APPLICATION_CREDENTIALS'):
            self.assertNotIn(key, env)
        self.assertEqual(env['GCLOUD_PROJECT'], 'demo-ehr-reliability')
        self.assertEqual(env['PAYMENTS_SANDBOX_ENABLED'], 'false')


if __name__ == '__main__':
    unittest.main()
