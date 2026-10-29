"""Phase 6 lifecycle acceptance checks. Every provider call is synthetic and mocked."""
import copy
import unittest
from datetime import timedelta
from unittest.mock import patch
import test_appointment_payments as payments
import test_payment_operations as refunds
from services.appointment_billing import now
from services.appointment_payments import expire_reservation


class PaymentDemoLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.flow = payments.AppointmentPaymentsTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)
        self.db = self.flow.db

    def status(self, row):
        response = self.flow.call('patient-a', 'get', '/payments/appointments/' + row['id'])
        self.assertEqual(response.status_code, 200, response.json)
        return response.json['data']

    def test_failed_attempt_cannot_confirm_and_saved_checkout_is_reused(self):
        row = self.flow.approve(self.flow.book())
        first = self.flow.checkout(row)
        self.flow.paid(status='failed')
        self.assertEqual(self.flow.webhook().status_code, 409)
        current = self.status(row)
        self.assertEqual(current['status'], 'awaiting_payment')
        self.assertEqual(current['paymentReferences'], [])
        self.assertEqual(self.flow.checkout(row).json, first.json)
        self.flow.create.assert_called_once()

    def test_abandoned_checkout_has_no_money_and_expires_before_releasing_slot(self):
        row = self.flow.approve(self.flow.book())
        self.flow.checkout(row)
        self.assertEqual(self.status(row)['totalPaidMinor'], 0)
        self.flow.overdue(row)
        self.assertTrue(expire_reservation(self.db, row['id']))
        self.flow.expire.assert_called_once_with('cs_synthetic')
        self.assertEqual(self.status(row)['status'], 'expired')
        self.assertEqual(self.flow.checkout(row).status_code, 409)
        self.assertEqual(self.flow.book()['date'], row['date'])  # Released slot can be requested again.

    def test_delayed_callback_for_on_time_funds_confirms_still_held_reservation(self):
        row = self.flow.approve(self.flow.book())
        self.flow.checkout(row)
        due = now() - timedelta(minutes=5)
        self.db.data['appointments'][row['id']]['paymentDueAt'] = due.isoformat()
        self.flow.paid(paid_at=int((due - timedelta(seconds=30)).timestamp()))
        self.assertEqual(self.flow.webhook().status_code, 200)
        self.assertEqual(self.status(row)['status'], 'confirmed')

    def test_callback_after_expiry_records_funds_for_review_without_reclaiming_slot(self):
        row = self.flow.approve(self.flow.book())
        self.flow.checkout(row)
        self.flow.overdue(row)
        self.assertTrue(expire_reservation(self.db, row['id']))
        replacement = self.flow.book()
        self.flow.paid()
        self.assertEqual(self.flow.webhook().status_code, 200)
        self.assertEqual(self.status(row)['status'], 'payment_review')
        self.assertEqual(self.db.data['appointments'][replacement['id']]['status'], 'pending')
        self.assertEqual(len(self.db.data['appointment_payments']), 1)

    def test_gcash_maya_and_card_all_require_verified_provider_payment(self):
        for index, method in enumerate(('gcash', 'paymaya', 'card')):
            with self.subTest(method=method):
                row = self.flow.approve(self.flow.book(time=f'{9+index}:00'))
                self.flow.checkout(row)
                self.flow.paid(source={'type': method})
                self.flow.session['attributes']['payments'][0]['id'] = 'pay_synthetic_' + method
                event = {'data': {'id': 'evt_' + method, 'attributes': {'type': 'checkout_session.payment.paid',
                    'livemode': False, 'data': {'id': 'cs_synthetic'}}}}
                self.assertEqual(self.flow.webhook(event).status_code, 200)
                current = self.status(row)
                self.assertEqual((current['status'], current['totalPaidMinor']), ('confirmed', 50000))

    def test_browser_success_parameter_has_no_authority_before_or_after_callback(self):
        row = self.flow.approve(self.flow.book())
        self.flow.checkout(row)
        result = self.flow.call('patient-a', 'get', '/payments/appointments/' + row['id'] + '?checkout=returned&paid=true')
        self.assertEqual(result.json['data']['status'], 'awaiting_payment')
        self.flow.paid()
        self.assertEqual(self.flow.webhook().status_code, 200)
        self.assertEqual(self.status(row)['status'], 'confirmed')


class RefundDemoLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.flow = refunds.PaymentOperationsTests()
        self.flow.setUp()
        self.addCleanup(self.flow.doCleanups)

    def event(self, provider_id):
        return {'data': {'id': 'evt_synthetic_refund', 'attributes': {'type': 'refund.succeeded',
            'livemode': False, 'data': {'id': provider_id}}}}

    def test_refund_callback_requires_signature_and_retrieval_then_settles_only_once(self):
        result = self.flow.cancel()
        command_id = result.json['data']['refundIds'][0]
        command = self.flow.db.data['appointment_refunds'][command_id]
        provider_id = command['providerRefundId']
        self.flow.resources[provider_id]['attributes']['status'] = 'succeeded'
        event = self.event(provider_id)
        self.assertEqual(self.flow.pay.webhook(event, signature='t=1,te=forged,li=').status_code, 401)
        self.flow.get.assert_not_called()
        self.assertEqual(self.flow.pay.webhook(event).status_code, 200)
        self.assertEqual(self.flow.pay.webhook(event).status_code, 200)
        ledger = self.flow.db.data['appointment_payments']['pay_synthetic']
        self.assertEqual((ledger['refundedMinor'], ledger['reservedRefundMinor']), (25000, 0))
        self.flow.create.assert_called_once()

    def test_signed_refund_event_cannot_override_pending_provider_proof(self):
        result = self.flow.cancel('clinic_cancellation')
        command = self.flow.db.data['appointment_refunds'][result.json['data']['refundIds'][0]]
        self.assertEqual(self.flow.pay.webhook(self.event(command['providerRefundId'])).status_code, 200)
        ledger = self.flow.db.data['appointment_payments']['pay_synthetic']
        self.assertEqual((ledger.get('refundedMinor', 0), ledger['reservedRefundMinor']), (0, 50000))

    def test_refund_success_before_create_response_is_not_overwritten_by_stale_pending(self):
        def early(command):
            pending = self.flow.provider_refund(command)
            resource = copy.deepcopy(pending)
            resource['attributes']['status'] = 'succeeded'
            self.flow.resources[resource['id']] = resource
            self.assertEqual(self.flow.pay.webhook(self.event(resource['id'])).status_code, 200)
            return pending
        self.flow.create.side_effect = early
        response = self.flow.cancel()
        command = self.flow.db.data['appointment_refunds'][response.json['data']['refundIds'][0]]
        self.assertEqual(command['state'], 'succeeded')
        self.assertEqual(self.flow.db.data['appointment_payments']['pay_synthetic']['refundedMinor'], 25000)


if __name__ == '__main__':
    unittest.main()
