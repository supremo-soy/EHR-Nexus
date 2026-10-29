"""The readiness gate must never mistake mocked checks for provider validation."""
import json
import unittest
from scripts.run_payment_checks import report, preflight


class PaymentReadinessTests(unittest.TestCase):
    def test_passing_local_checks_cannot_claim_provider_or_live_readiness(self):
        result = report({name: {'status': 'passed'} for name in ('backend', 'frontend', 'firestore', 'build')})
        self.assertTrue(result['automatedChecksPassed'])
        self.assertEqual(result['providerValidation']['status'], 'not_run')
        self.assertFalse(result['demoReady'])
        self.assertFalse(result['livePaymentsEnabled'])

    def test_missing_failed_or_skipped_stage_prevents_complete_local_gate(self):
        passed = {name: {'status': 'passed'} for name in ('backend', 'frontend', 'firestore', 'build')}
        for state in ('not_run', 'failed'):
            self.assertFalse(report({**passed, 'firestore': {'status': state}})['automatedChecksPassed'])
        self.assertFalse(report({})['automatedChecksPassed'])

    def test_preflight_redacts_credentials_and_rejects_live_mode_even_if_keys_exist(self):
        env = {'PAYMENTS_MODE': 'live', 'PAYMONGO_SECRET_KEY': 'sk_live_private', 'PAYMONGO_WEBHOOK_SECRET': 'private'}
        result = preflight(env)
        self.assertFalse(result['configurationComplete'])
        self.assertNotIn('private', json.dumps(result))

    def test_complete_configuration_is_not_provider_validation(self):
        result = preflight({'PAYMENTS_MODE': 'sandbox', 'PAYMENTS_SANDBOX_ENABLED': 'true',
            'PAYMONGO_SECRET_KEY': 'sk_test_private', 'PAYMONGO_WEBHOOK_SECRET': 'private',
            'PAYMENTS_RETURN_ORIGIN': 'http://localhost:5173'})
        self.assertTrue(result['configurationComplete'])
        self.assertEqual(result['providerValidation'], 'not_run')
        self.assertNotIn('private', json.dumps(result))
        self.assertFalse(preflight({})['configurationComplete'])


if __name__ == '__main__':
    unittest.main()
