"""Synthetic sandbox setup and authenticated fee contract; never contact PayMongo."""
import copy
import io
import json
import unittest
from unittest.mock import patch
from services.payment_setup import demo_policy, payment_preview, validate_payment_environment
from scripts.create_sandbox_checkout import create_session, payload, ENDPOINT
import test_phase1_access as fixtures


class PaymentSetupTests(unittest.TestCase):
    def setUp(self):
        isolation=patch.dict('os.environ', {'PAYMONGO_SECRET_KEY':'','PAYMONGO_PUBLIC_KEY':'','PAYMONGO_WEBHOOK_SECRET':'','PAYMENTS_SANDBOX_ENABLED':'false'})
        isolation.start();self.addCleanup(isolation.stop)

    def test_hosted_checkout_has_clear_generic_copy_without_patient_information(self):
        from services.paymongo_checkout import create_checkout
        with patch('services.paymongo_checkout.provider_request') as request, patch.dict('os.environ', {'PAYMENTS_RETURN_ORIGIN': 'http://localhost:5173'}):
            create_checkout('a' * 64, {'amountMinor': 50000, 'currency': 'PHP', 'patientName': 'Private patient', 'reason': 'Private clinical reason'})
        attrs = request.call_args.args[2]['data']['attributes']
        self.assertEqual(attrs['line_items'][0]['name'], 'EHR Nexus - Consultation')
        self.assertEqual(attrs['line_items'][0]['amount'], 50000)
        self.assertEqual(attrs['reference_number'], 'a' * 64)
        self.assertTrue(attrs['show_description'])
        self.assertIn('no real charges', attrs['description'])
        self.assertNotIn('Private', json.dumps(attrs))

    def test_checkout_returns_to_configured_deployed_site(self):
        from services.paymongo_checkout import create_checkout
        with patch('services.paymongo_checkout.provider_request') as request, patch.dict('os.environ', {'PAYMENTS_RETURN_ORIGIN': 'https://example.test'}):
            create_checkout('a' * 64, {'amountMinor': 50000, 'currency': 'PHP'})
        attrs = request.call_args.args[2]['data']['attributes']
        self.assertEqual(attrs['success_url'], 'https://example.test/patient/appointments?checkout=returned')
        self.assertEqual(attrs['cancel_url'], 'https://example.test/patient/appointments?checkout=cancelled')

    def test_keys_are_optional_but_live_and_mixed_keys_are_rejected(self):
        validate_payment_environment({})
        validate_payment_environment({'PAYMENTS_MODE': 'sandbox', 'PAYMONGO_SECRET_KEY': 'sk_test_synthetic'})
        for env in ({'PAYMENTS_MODE': 'live'}, {'PAYMENTS_MODE': 'unknown'},
                    {'PAYMONGO_SECRET_KEY': 'sk_live_sensitive'}, {'PAYMONGO_PUBLIC_KEY': 'pk_live_sensitive'},
                    {'PAYMONGO_SECRET_KEY': 'sk_test_'}, {'PAYMONGO_SECRET_KEY': 'unknown_sensitive'}):
            with self.subTest(env=list(env)):
                with self.assertRaises(RuntimeError) as error:
                    validate_payment_environment(env)
                self.assertNotIn('sensitive', str(error.exception))

    def test_integer_price_demo_policy_and_wallet_order(self):
        policy = demo_policy()
        self.assertIs(policy['demo'], True)
        self.assertEqual(policy['services'][0]['amountMinor'], 50000)
        self.assertEqual([m['id'] for m in policy['methods']], ['gcash', 'paymaya', 'card'])
        preview = payment_preview('synthetic-doctor', 'Synthetic Clinic')
        self.assertFalse(preview['checkoutAvailable'])
        self.assertTrue(preview['estimateOnly'])
        self.assertEqual(preview['paymentDue'], 'after_clinic_approval')

    def test_invalid_config_fails_closed(self):
        for field, value in [('demo', False), ('currency', 'USD'), ('refundPercent', 150), ('paymentDeadlineHours', 0)]:
            policy = demo_policy()
            policy[field] = value
            with patch('services.payment_setup.POLICY_FILE') as file:
                file.read_text.return_value = json.dumps(policy)
                with self.assertRaises(ValueError):
                    demo_policy()
        policy = demo_policy()
        policy['services'][0]['amountMinor'] = 500.5
        with patch('services.payment_setup.POLICY_FILE') as file:
            file.read_text.return_value = json.dumps(policy)
            with self.assertRaises(ValueError):
                demo_policy()

    def test_smoke_payload_is_synthetic_and_contains_no_clinical_information(self):
        body = payload()['data']['attributes']
        self.assertEqual(body['payment_method_types'], ['gcash', 'paymaya', 'card'])
        self.assertNotIn('qrph', json.dumps(body))
        self.assertNotIn('billing', body)
        self.assertNotIn('metadata', body)
        self.assertFalse(body['pass_on_fees'])
        self.assertFalse(body['send_email_receipt'])

    def test_script_cannot_send_without_explicit_opt_in_and_test_key(self):
        for env in ({}, {'PAYMONGO_SECRET_KEY': 'sk_test_synthetic'},
                    {'PAYMENTS_SANDBOX_SMOKE_ENABLED': 'true', 'PAYMONGO_SECRET_KEY': 'sk_live_sensitive'}):
            with self.assertRaises(RuntimeError):
                create_session(env, transport=lambda *a, **kw: self.fail('Must not contact provider'))

    def test_script_uses_fixed_test_endpoint_and_rejects_live_or_unsafe_response(self):
        env = {'PAYMONGO_SECRET_KEY': 'sk_test_synthetic', 'PAYMENTS_SANDBOX_SMOKE_ENABLED': 'true'}
        attempts = []
        def transport(request, timeout):
            attempts.append(request)
            self.assertEqual(request.full_url, ENDPOINT)
            self.assertEqual(timeout, 20)
            return io.BytesIO(json.dumps({'data': {'id': 'cs_synthetic', 'attributes': attributes}}).encode())
        attributes = {'livemode': False, 'checkout_url': 'https://checkout.paymongo.com/cs_synthetic'}
        self.assertEqual(create_session(env, transport)['mode'], 'sandbox')
        self.assertEqual(json.loads(attempts[0].data)['data']['attributes']['line_items'][0]['amount'], 50000)
        for changed in ({'livemode': True}, {'checkout_url': 'https://evil.example/cs_synthetic'},
                        {'checkout_url': 'https://checkout.paymongo.com@evil.example/pay'},
                        {'checkout_url': 'http://checkout.paymongo.com/pay'}):
            attributes = {**{'livemode': False, 'checkout_url': 'https://checkout.paymongo.com/cs_synthetic'}, **changed}
            with self.assertRaises(RuntimeError) as error:
                create_session(env, transport)
            self.assertNotIn('sk_test_', str(error.exception))

    def test_timeout_has_no_automatic_mutation_retry(self):
        with patch('scripts.create_sandbox_checkout.payload', wraps=payload), patch('urllib.request.OpenerDirector.open', side_effect=TimeoutError) as network:
            with self.assertRaises(RuntimeError):
                create_session({'PAYMONGO_SECRET_KEY': 'sk_test_synthetic', 'PAYMENTS_SANDBOX_SMOKE_ENABLED': 'true'})
            network.assert_called_once()


class PaymentPreviewTests(unittest.TestCase):
    def setUp(self):
        isolation=patch.dict('os.environ', {'PAYMONGO_SECRET_KEY':'','PAYMONGO_PUBLIC_KEY':'','PAYMONGO_WEBHOOK_SECRET':'','PAYMENTS_SANDBOX_ENABLED':'false'})
        isolation.start();self.addCleanup(isolation.stop)
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db

    def request(self, selection='doctorId=doctor-a&clinicName=General%20Clinic', actor='patient-a'):
        return self.fixture.call(actor, 'get', '/payments/preview?' + selection)

    def test_preview_requires_authentication_and_never_creates_financial_records(self):
        self.assertEqual(self.fixture.client.get('/api/v1/payments/preview').status_code, 401)
        before = copy.deepcopy(self.db.data)
        response = self.request()
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['data']['service']['amountMinor'], 50000)
        self.assertEqual(self.db.data, before)
        self.assertFalse(response.json['data']['checkoutAvailable'])
        self.assertNotIn('secret', json.dumps(response.json).lower())
        self.assertNotIn('patient', json.dumps(response.json).lower())

    def test_missing_inactive_unknown_doctor_and_mismatched_clinic_rejected(self):
        for query, code in [('doctorId=missing&clinicName=General%20Clinic', 404),
                            ('doctorId=patient-a&clinicName=General%20Clinic', 404),
                            ('doctorId=doctor-a&clinicName=Wrong', 400), ('', 400),
                            ('doctorId=doctor-a&clinicName=General%20Clinic&amountMinor=1', 400),
                            ('doctorId=doctor-a&doctorId=doctor-b&clinicName=General%20Clinic', 400)]:
            self.assertEqual(self.request(query).status_code, code)
        self.db.data['users']['doctor-a']['isActive'] = False
        self.assertEqual(self.request().status_code, 404)

    def test_affiliation_selection_and_server_fee_changes_are_reflected(self):
        self.db.data['users']['doctor-a']['affiliations'] = [{'name': 'Synthetic Clinic'}]
        self.assertEqual(self.request().status_code, 400)
        policy = demo_policy()
        policy['services'][0]['amountMinor'] = 65000
        with patch('services.payment_setup.demo_policy', return_value=policy):
            response = self.request('doctorId=doctor-a&clinicName=Synthetic%20Clinic')
        self.assertEqual(response.json['data']['service']['amountMinor'], 65000)

    def test_missing_config_does_not_fall_back_to_a_hardcoded_price(self):
        with patch('services.payment_setup.demo_policy', side_effect=ValueError('private config path')):
            response = self.request()
        self.assertEqual(response.status_code, 500)
        self.assertNotIn('private config', response.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
