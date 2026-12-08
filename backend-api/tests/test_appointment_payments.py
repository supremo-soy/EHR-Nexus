"""Sandbox ledger tests with synthetic records and a mocked payment provider."""
import copy
import hashlib
import hmac
import json
import os
import time
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4
import test_phase1_access as fixtures
from services.appointment_billing import now
from services.appointment_payments import expire_reservation


class AppointmentPaymentsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Phase1AccessTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db = self.fixture.db
        env = patch.dict(os.environ, {'PAYMENTS_MODE': 'sandbox', 'PAYMENTS_SANDBOX_ENABLED': 'true',
                                     'PAYMONGO_SECRET_KEY': 'sk_test_synthetic', 'PAYMONGO_WEBHOOK_SECRET': 'whsk_synthetic',
                                     'PAYMENTS_RETURN_ORIGIN': 'http://localhost:5173'})
        env.start(); self.addCleanup(env.stop)
        self.db.data['appointments'] = {}
        # These suites cover the approve-then-pay policy; test_pay_first covers paying at booking.
        from services import payment_setup
        policy = payment_setup.demo_policy
        legacy = patch('services.payment_setup.demo_policy', side_effect=lambda: {**policy(), 'paymentDue': 'after_clinic_approval', 'cancellationNoticeDays': 3, 'policyVersion': 'consultation-demo-2026-10-15'})
        legacy.start(); self.addCleanup(legacy.stop)
        self.session = None
        create = patch('services.paymongo_checkout.create_checkout', side_effect=self.create_provider)
        self.create = create.start(); self.addCleanup(create.stop)
        get = patch('services.paymongo_checkout.get_checkout', side_effect=lambda value: copy.deepcopy(self.session))
        self.get = get.start(); self.addCleanup(get.stop)
        expire = patch('services.paymongo_checkout.expire_checkout', side_effect=self.expire_provider)
        self.expire = expire.start(); self.addCleanup(expire.stop)

    def call(self, actor, method, path, **kwargs):
        return self.fixture.call(actor, method, path, **kwargs)

    def quote(self, **extra):
        response = self.call('patient-a', 'post', '/payments/quotes', json={'doctorId': 'doctor-a', 'clinicName': 'General Clinic', 'patientId': 'record-a', **extra})
        self.assertEqual(response.status_code, 201, response.json)
        return response.json['data']

    def book(self, quote=None, **extra):
        quote = quote or self.quote()
        response = self.call('patient-a', 'post', '/appointments/', json={'patientId': 'record-a', 'doctorId': 'doctor-a',
             'date': '2099-11-03', 'time': '09:00', 'type': 'Consultation', 'quoteId': quote['id'],
             'acceptedPolicyVersion': quote['policyVersion'], **extra})
        self.assertEqual(response.status_code, 201, response.json)
        return response.json['appointment']

    def approve(self, appointment):
        response = self.call('secretary', 'put', '/appointments/' + appointment['id'], json={'status': 'confirmed', 'expectedRevision': appointment['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        return response.json['appointment']

    def checkout(self, booking, **extra):
        return self.call('patient-a', 'post', '/payments/checkout', json={'appointmentId': booking['id'], 'quoteId': booking['quoteId'], 'idempotencyKey': str(uuid4()), **extra})

    def create_provider(self, attempt_id, quote):
        self.session = {'id': 'cs_synthetic', 'type': 'checkout_session', 'attributes': {'livemode': False,
            'reference_number': attempt_id, 'checkout_url': 'https://checkout.paymongo.com/cs_synthetic', 'status': 'active', 'payments': []}}
        return copy.deepcopy(self.session)

    def expire_provider(self, session_id):
        self.session['attributes']['status'] = 'expired'
        return copy.deepcopy(self.session)

    def paid(self, **extra):
        self.session['attributes']['payments'] = [{'id': 'pay_synthetic', 'attributes': {
            'status': 'paid', 'amount': 50000, 'currency': 'PHP', 'livemode': False,
            'paid_at': int(time.time()), 'source': {'type': 'gcash'}, **extra}}]

    def webhook(self, event=None, signature=None):
        event = event or {'data': {'id': 'evt_synthetic', 'type': 'event', 'attributes': {
            'type': 'checkout_session.payment.paid', 'livemode': False, 'data': {'id': 'cs_synthetic'}}}}
        raw = json.dumps(event).encode()
        timestamp = str(int(time.time()))
        digest = hmac.new(b'whsk_synthetic', timestamp.encode() + b'.' + raw, hashlib.sha256).hexdigest()
        return self.fixture.client.post('/api/v1/payments/webhook', data=raw, content_type='application/json',
            headers={'Paymongo-Signature': signature or f't={timestamp},te={digest},li='})

    def overdue(self, booking):
        row = self.db.data['appointments'][booking['id']]
        row.update(paymentDueAt=(now() - timedelta(minutes=5)).isoformat(), reservationExpiresAt=(now() - timedelta(minutes=5)).isoformat())

    def test_quote_amount_is_saved_and_policy_accepted_without_current_price_drift(self):
        quote = self.quote()
        with patch('services.payment_setup.demo_policy', side_effect=AssertionError('Booking must use its immutable quote')):
            row = self.book(quote)
        self.assertEqual(row['feeQuote']['amountMinor'], 50000)
        self.assertEqual(row['bookingStatus'], 'under_review')
        self.assertEqual(row['paymentStatus'], 'unpaid')
        self.assertEqual(self.db.data['appointment_quotes'][quote['id']]['usedBy'], row['id'])

    def test_patient_books_only_at_the_clinic_where_they_are_registered(self):
        self.db.data['patients']['record-a']['clinic'] = 'Other Clinic'
        response = self.call('patient-a', 'post', '/payments/quotes',
                             json={'doctorId': 'doctor-a', 'clinicName': 'General Clinic', 'patientId': 'record-a'})
        self.assertEqual(response.status_code, 409, response.json)
        self.assertIn('where you are registered (Other Clinic)', response.json['message'])
        self.assertFalse(self.db.data.get('appointment_quotes'))

    def test_quote_missing_spoofed_expired_or_reused_cannot_create_new_charge(self):
        payload = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2099-11-03', 'time': '09:00', 'type': 'Consultation'}
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=payload).status_code, 400)
        quote = self.quote()
        quoted = {**payload, 'quoteId': quote['id'], 'acceptedPolicyVersion': quote['policyVersion']}
        self.assertEqual(self.call('patient-b', 'post', '/appointments/', json={**quoted, 'patientId': 'record-b'}).status_code, 403)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json={**quoted, 'acceptedPolicyVersion': 'spoofed'}).status_code, 400)
        self.db.data['appointment_quotes'][quote['id']]['expiresAt'] = (now() - timedelta(seconds=1)).isoformat()
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json=quoted).status_code, 409)
        quote = self.quote(); row = self.book(quote)
        self.assertEqual(self.call('patient-a', 'post', '/appointments/', json={**quoted, 'quoteId': quote['id'], 'time': '11:00'}).status_code, 409)

    def test_approval_waits_for_payment_and_cannot_be_manually_marked_paid(self):
        row = self.approve(self.book())
        self.assertEqual((row['status'], row['bookingStatus'], row['paymentStatus']), ('awaiting_payment', 'awaiting_payment', 'unpaid'))
        self.assertTrue(row['paymentDueAt'])
        same = self.approve(row)
        self.assertEqual(same['paymentDueAt'], row['paymentDueAt'])
        self.assertEqual(self.call('secretary', 'put', '/appointments/' + row['id'], json={'paymentStatus': 'paid', 'expectedRevision': same['revision']}).status_code, 400)
        self.assertEqual(self.call('patient-a', 'put', '/appointments/' + row['id'], json={'status': 'confirmed'}).status_code, 403)

    def test_legacy_confirmed_booking_stays_free_and_cannot_checkout(self):
        self.db.data['appointments']['legacy'] = {'patientId': 'record-a', 'doctorId': 'doctor-a', 'date': '2099-11-03', 'time': '10:00', 'status': 'pending', 'revision': 1}
        response = self.call('secretary', 'put', '/appointments/legacy', json={'status': 'confirmed', 'expectedRevision': 1})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertNotIn('feeQuote', response.json['appointment'])
        self.assertEqual(response.json['appointment']['status'], 'confirmed')
        self.assertEqual(self.checkout({'id': 'legacy', 'quoteId': 'none'}).status_code, 409)

    def test_checkout_auth_approval_keys_and_server_amount_are_enforced(self):
        row = self.book()
        self.assertEqual(self.checkout(row).status_code, 409)
        row = self.approve(row)
        self.assertEqual(self.checkout(row, amountMinor=1).status_code, 400)
        self.assertEqual(self.call('patient-b', 'post', '/payments/checkout', json={'appointmentId': row['id'], 'quoteId': row['quoteId'], 'idempotencyKey': str(uuid4())}).status_code, 403)
        with patch.dict(os.environ, {'PAYMONGO_SECRET_KEY': ''}):
            self.assertEqual(self.checkout(row).status_code, 503)
        self.create.assert_not_called()

    def test_retry_even_with_new_key_reuses_one_session_and_preserves_unpaid_state(self):
        row = self.approve(self.book())
        first, second = self.checkout(row), self.checkout(row)
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(second.json, first.json)
        self.create.assert_called_once()
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'awaiting_payment')
        self.assertEqual(len(self.db.data.get('appointment_payments', {})), 0)

    def test_uncertain_creation_can_be_retried_because_no_link_was_issued(self):
        row = self.approve(self.book())
        self.create.side_effect = TimeoutError('synthetic')
        self.assertEqual(self.checkout(row).status_code, 502)
        # No session ID came back, so no one holds a payment link; a fresh create is safe.
        self.create.side_effect = self.create_provider
        self.assertEqual(self.checkout(row).status_code, 200)
        self.assertEqual(self.create.call_count, 2)

    def test_minimal_v2_creation_response_is_verified_using_full_session(self):
        row = self.approve(self.book())
        def minimal(attempt_id, quote):
            full = self.create_provider(attempt_id, quote)
            return {'id': full['id'], 'type': 'checkout_session', 'attributes': {
                'livemode': False, 'checkout_url': full['attributes']['checkout_url']}}
        self.create.side_effect = minimal
        response = self.checkout(row)
        self.assertEqual(response.status_code, 200, response.json)
        self.get.assert_called_once_with('cs_synthetic')
        attempt = self.db.data['appointment_payment_attempts'][self.db.data['appointments'][row['id']]['checkoutAttemptId']]
        self.assertEqual(attempt['state'], 'ready')
        self.assertEqual(attempt['sessionId'], 'cs_synthetic')

    def test_failed_verification_keeps_session_and_retry_never_creates_again(self):
        row = self.approve(self.book())
        self.get.side_effect = TimeoutError('synthetic GET timeout')
        self.assertEqual(self.checkout(row).status_code, 502)
        attempt = self.db.data['appointment_payment_attempts'][self.db.data['appointments'][row['id']]['checkoutAttemptId']]
        self.assertEqual((attempt['state'], attempt['sessionId']), ('unconfirmed', 'cs_synthetic'))
        status = self.call('patient-a', 'get', '/payments/appointments/' + row['id'])
        self.assertTrue(status.json['data']['checkoutRecoverable'])
        self.get.side_effect = lambda value: copy.deepcopy(self.session)
        self.assertEqual(self.checkout(row).status_code, 200)
        self.create.assert_called_once()

    def test_retrieved_session_must_match_reference_and_not_be_expired(self):
        for changed in ({'reference_number': 'wrong'}, {'status': 'expired'}, {'livemode': True}):
            with self.subTest(changed=changed):
                row = self.approve(self.book(time='11:00' if 'status' in changed else '12:00' if 'livemode' in changed else '10:00'))
                def mismatch(value):
                    full = copy.deepcopy(self.session)
                    full['attributes'].update(changed)
                    return full
                self.get.side_effect = mismatch
                self.assertEqual(self.checkout(row).status_code, 502)
                self.assertNotEqual(self.db.data['appointments'][row['id']]['paymentStatus'], 'paid')

    def test_only_signed_matched_provider_payment_confirms_and_duplicates_do_not_reapply(self):
        row = self.approve(self.book()); self.checkout(row); self.paid()
        self.assertEqual(self.webhook(signature='t=1,te=bad,li=').status_code, 401)
        first = self.webhook()
        self.assertEqual(first.status_code, 200, first.json)
        revision = self.db.data['appointments'][row['id']]['revision']
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'confirmed')
        self.assertEqual(self.webhook().status_code, 200)
        self.assertEqual(self.db.data['appointments'][row['id']]['revision'], revision)
        self.assertEqual(len(self.db.data['appointment_payments']), 1)

    def test_signed_fake_dashboard_payment_cannot_confirm(self):
        row = self.approve(self.book()); self.checkout(row)
        self.assertEqual(self.webhook().status_code, 409)
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'awaiting_payment')

    def test_amount_currency_mode_and_method_mismatches_are_rejected(self):
        row = self.approve(self.book()); self.checkout(row)
        for extra in ({'amount': 1}, {'currency': 'USD'}, {'livemode': True}, {'source': {'type': 'qrph'}}):
            self.paid(**extra)
            self.assertEqual(self.webhook().status_code, 409)
        self.assertNotEqual(self.db.data['appointments'][row['id']]['paymentStatus'], 'paid')

    def test_new_channel_event_shape_and_webhook_before_checkout_response(self):
        row = self.approve(self.book())
        def early(attempt_id, quote):
            result = self.create_provider(attempt_id, quote)
            self.paid()
            event = {'data': {'type': 'checkout_session.payment.paid', 'livemode': False, 'data': {'id': 'cs_synthetic'}}}
            self.assertEqual(self.webhook(event).status_code, 200)
            return result
        self.create.side_effect = early
        self.assertEqual(self.checkout(row).status_code, 409)  # Already paid; no stale checkout URL returned.
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'confirmed')

    def test_expiry_releases_only_after_remote_session_expired_and_does_not_starve_retries(self):
        row = self.approve(self.book()); self.checkout(row); self.overdue(row)
        self.assertTrue(expire_reservation(self.db, row['id']))
        self.expire.assert_called_once()
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'expired')
        available = self.call('patient-a', 'get', '/doctors/availability/doctor-a?date=2099-11-03').json['slots']
        self.assertIn('9:00 AM', available)

    def test_pending_payment_or_ambiguous_provider_keeps_slot_until_verified(self):
        row = self.approve(self.book()); self.checkout(row); self.overdue(row)
        self.session['attributes']['payments'] = [{'attributes': {'status': 'processing'}}]
        self.assertFalse(expire_reservation(self.db, row['id']))
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'awaiting_payment')
        self.assertGreater(self.db.data['appointments'][row['id']]['expiryCheckAt'], now().isoformat())
        self.expire.assert_not_called()

    def test_unpaid_review_hold_expires_without_provider_call(self):
        row = self.book(); self.overdue(row)
        self.assertTrue(expire_reservation(self.db, row['id']))
        self.get.assert_not_called(); self.expire.assert_not_called()

    def test_late_payment_goes_to_review_and_never_rebooks_a_released_slot(self):
        row = self.approve(self.book()); self.checkout(row); self.overdue(row); self.paid()
        response = self.webhook()
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['appointments'][row['id']]['paymentStatus'], 'paid')
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'payment_review')

    def test_paid_reschedule_cancel_and_unpaid_consultation_bypass_are_blocked(self):
        row = self.approve(self.book()); self.checkout(row)
        for actor, update in [('patient-a', {'status': 'cancelled'}), ('secretary', {'date': '2099-11-04'})]:
            self.assertEqual(self.call(actor, 'put', '/appointments/' + row['id'], json=update).status_code, 409)
        self.assertEqual(self.call('doctor-a', 'post', '/consultations/', json={'patientId': 'record-a', 'appointmentId': row['id']}).status_code, 409)
        self.assertEqual(self.call('patient-b', 'get', '/payments/appointments/' + row['id']).status_code, 403)

    def test_secretary_can_bind_own_clinic_session_without_marking_paid(self):
        row = self.approve(self.book()); self.checkout(row)
        payload = {'appointmentId': row['id'], 'sessionId': 'cs_synthetic'}
        self.assertEqual(self.call('patient-a', 'post', '/payments/reconcile', json=payload).status_code, 403)
        self.db.data['users']['secretary']['clinic'] = 'Other Clinic'
        with patch('services.paymongo_checkout.get_checkout') as retrieve:
            self.assertEqual(self.call('secretary', 'post', '/payments/reconcile', json=payload).status_code, 403)
            retrieve.assert_not_called()
        self.db.data['users']['secretary']['clinic'] = 'General Clinic'
        response = self.call('secretary', 'post', '/payments/reconcile', json=payload)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertIs(response.json['data']['paymentVerified'], False)
        self.assertNotEqual(self.db.data['appointments'][row['id']]['paymentStatus'], 'paid')
        self.session['attributes']['reference_number'] = 'wrong-reference'
        self.assertEqual(self.call('secretary', 'post', '/payments/reconcile', json=payload).status_code, 409)

    def test_signature_rejects_validly_signed_stale_timestamp_and_tampering(self):
        from services.appointment_payments import verify_signature
        from services.clinical_contract import ClinicalError
        raw = b'{"data":{}}'
        for age, signed in ((600, raw), (0, b'different')):
            timestamp = str(int(time.time()) - age)
            digest = hmac.new(b'whsk_synthetic', timestamp.encode() + b'.' + signed, hashlib.sha256).hexdigest()
            with self.assertRaises(ClinicalError):
                verify_signature(raw, f't={timestamp},te={digest},li=')

    def test_financial_notices_are_queued_atomically_without_duplicate_jobs(self):
        booking = self.approve(self.book())
        self.checkout(booking); self.paid()
        before = len(self.db.data.get('notifications',{}))
        self.assertEqual(self.webhook().status_code,200)
        self.assertEqual(len(self.db.data['notifications']),before)
        self.assertEqual(sum(row.get('origin') != 'workflow' for row in self.db.data['appointment_notification_jobs'].values()),1)
        self.assertEqual(self.webhook().status_code,200)
        self.assertEqual(sum(row.get('origin') != 'workflow' for row in self.db.data['appointment_notification_jobs'].values()),1)
        other=self.approve(self.book(time='10:00'))
        self.overdue(other)
        self.assertTrue(expire_reservation(self.db,other['id']))
        self.assertEqual(sum(row.get('origin') != 'workflow' for row in self.db.data['appointment_notification_jobs'].values()),2)
        self.assertFalse(expire_reservation(self.db,other['id']))
        self.assertEqual(sum(row.get('origin') != 'workflow' for row in self.db.data['appointment_notification_jobs'].values()),2)

    def test_archived_patient_payment_is_recorded_without_confirming_care(self):
        booking=self.approve(self.book()); self.checkout(booking)
        response=self.call('admin','delete','/patients/record-a')
        self.assertEqual(response.status_code,200,response.json)
        before=sum(n.get('recipientId')=='patient-a' for n in self.db.data.get('notifications',{}).values())
        self.paid()
        response=self.webhook()
        self.assertEqual(response.status_code,200,response.json)
        stored=self.db.data['appointments'][booking['id']]
        self.assertEqual(stored['paymentStatus'],'paid')
        self.assertEqual(stored['status'],'payment_review')
        self.assertEqual(len(self.db.data['appointment_payments']),1)
        self.assertEqual(sum(n.get('recipientId')=='patient-a' for n in self.db.data['notifications'].values()),before)
        self.assertEqual(self.webhook().status_code,200)
        self.assertEqual(len(self.db.data['appointment_payments']),1)
        staff_view=self.call('secretary','get','/payments/worklist')
        self.assertEqual(staff_view.status_code,200,staff_view.json)
        item=next(item for item in staff_view.json['data']['items'] if item['id']==booking['id'])
        self.assertEqual(item['totalPaidMinor'],50000)
        self.assertEqual(item['status'],'payment_review')
        from services.clinical_contract import canonical_patient_id, ClinicalError
        with self.assertRaises(ClinicalError): canonical_patient_id(self.db,'record-a')

    def test_inactive_patient_payment_goes_to_review(self):
        booking=self.approve(self.book()); self.checkout(booking)
        self.db.data['patients']['record-a']['status']='Inactive'
        self.paid()
        response=self.webhook()
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.db.data['appointments'][booking['id']]['status'],'payment_review')
        self.assertEqual(len(self.db.data['appointment_payments']),1)

    def test_missing_patient_identity_does_not_discard_verified_payment(self):
        booking=self.approve(self.book()); self.checkout(booking)
        del self.db.data['patients']['record-a']
        self.paid()
        response=self.webhook()
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(self.db.data['appointments'][booking['id']]['status'],'payment_review')
        self.assertEqual(len(self.db.data['appointment_payments']),1)


if __name__ == '__main__':
    unittest.main()
