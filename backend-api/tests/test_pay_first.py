"""Pay first: the patient pays when booking, then the clinic confirms or declines with a full refund. Synthetic only."""
import copy
import unittest
from datetime import timedelta
from unittest.mock import patch
from services.payment_setup import demo_policy as current_policy
from services.appointment_billing import instant, now
from services.appointment_payments import expire_reservation
import test_appointment_payments as base


class PayFirstTests(unittest.TestCase):
    def setUp(self):
        self.pay = base.AppointmentPaymentsTests(); self.pay.setUp(); self.addCleanup(self.pay.doCleanups)
        self.db = self.pay.db
        policy = patch('services.payment_setup.demo_policy', side_effect=current_policy)
        policy.start(); self.addCleanup(policy.stop)
        self.resources = {}
        refund = patch('services.paymongo_checkout.create_refund', side_effect=self.provider_refund)
        refund.start(); self.addCleanup(refund.stop)

    def provider_refund(self, command):
        key = 'ref_' + command['id'][:16]
        self.resources[key] = {'id': key, 'type': 'refund', 'attributes': {'livemode': False, 'amount': command['amountMinor'], 'currency': 'PHP',
                               'payment_id': command['paymentId'], 'notes': 'EHR sandbox refund ' + command['id'], 'status': 'pending'}}
        return copy.deepcopy(self.resources[key])

    def booked_and_paid(self):
        row = self.pay.book()
        self.assertEqual(self.pay.checkout(row).status_code, 200)
        self.pay.paid()
        self.assertEqual(self.pay.webhook().status_code, 200)
        return self.db.data['appointments'][row['id']] | {'id': row['id']}

    def test_policy_pays_at_booking_with_one_day_notice(self):
        policy = current_policy()
        self.assertEqual((policy['paymentDue'], policy['cancellationNoticeDays']), ('at_booking', 1))

    def test_booking_holds_the_time_for_fifteen_minutes_and_does_not_notify_the_clinic(self):
        row = self.pay.book()
        self.assertEqual((row['status'], row['paymentStatus'], row['payFirst']), ('awaiting_payment', 'unpaid', True))
        held = instant(row['paymentDueAt']) - now()
        self.assertTrue(timedelta(minutes=14) < held <= timedelta(minutes=15))
        self.assertFalse(self.db.data.get('appointment_notification_jobs'))
        self.assertEqual(self.pay.checkout(row).status_code, 200)

    def test_payment_sends_the_request_to_the_clinic_which_confirms_it(self):
        row = self.booked_and_paid()
        self.assertEqual((row['status'], row['paymentStatus'], row['bookingStatus']), ('pending', 'paid', 'under_review'))
        self.assertTrue(self.db.data.get('appointment_notification_jobs'))
        confirmed = self.pay.approve(row)
        self.assertEqual((confirmed['status'], confirmed['bookingStatus']), ('confirmed', 'confirmed'))
        self.assertTrue(confirmed['clinicApprovedAt'])

    def test_patient_refresh_recovers_paid_checkout_without_webhook(self):
        row = self.pay.book()
        self.assertEqual(self.pay.checkout(row).status_code, 200)
        path = '/payments/appointments/' + row['id'] + '/refresh'
        self.pay.paid()
        self.assertEqual(self.pay.call('patient-b', 'post', path).status_code, 403)
        for _ in range(2):
            response = self.pay.call('patient-a', 'post', path)
            self.assertEqual(response.status_code, 200, response.json)
            data = response.json['data']
            self.assertEqual((data['paymentStatus'], data['status']), ('paid', 'pending'))
        self.assertEqual(len(self.db.data['appointment_payments']), 1)
        self.assertEqual(self.pay.webhook().status_code, 200)
        self.pay.create.assert_called_once()

    def test_declining_a_paid_request_refunds_it_in_full(self):
        row = self.booked_and_paid()
        response = self.pay.call('doctor-a', 'put', '/appointments/' + row['id'], json={'status': 'declined', 'expectedRevision': row['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['status'], 'declined')
        refunds = list(self.db.data['appointment_refunds'].values())
        self.assertEqual([(item['amountMinor'], item['kind']) for item in refunds], [(50000, 'clinic_cancellation')])

    def test_an_unpaid_hold_expires_and_frees_the_time(self):
        row = self.pay.book()
        self.pay.overdue(row)
        self.assertTrue(expire_reservation(self.db, row['id']))
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'expired')
        self.assertEqual(self.pay.book(self.pay.quote())['status'], 'awaiting_payment')

    def test_receipt_only_for_paid_bookings_of_the_patient_or_clinic(self):
        row = self.pay.book()
        self.assertEqual(self.pay.call('patient-a', 'get', f"/payments/appointments/{row['id']}/receipt").status_code, 409)
        self.pay.checkout(row); self.pay.paid(); self.pay.webhook()
        receipt = self.pay.call('patient-a', 'get', f"/payments/appointments/{row['id']}/receipt")
        self.assertEqual(receipt.status_code, 200)
        self.assertEqual(receipt.mimetype, 'application/pdf')
        self.assertTrue(receipt.data.startswith(b'%PDF'))
        self.assertEqual(self.pay.call('patient-b', 'get', f"/payments/appointments/{row['id']}/receipt").status_code, 403)
        self.assertEqual(self.pay.call('secretary', 'get', f"/payments/appointments/{row['id']}/receipt").status_code, 200)


if __name__ == '__main__':
    unittest.main()
