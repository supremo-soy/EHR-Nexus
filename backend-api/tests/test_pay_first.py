"""Pay first: the patient pays when booking, then the clinic confirms or declines with a full refund. Synthetic only."""
import copy
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from services.payment_setup import demo_policy as current_policy
from services.appointment_billing import instant, now
from services.appointment_payments import apply_provider_session, expire_reservation
from services.clinical_contract import CLINIC_TZ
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

    def test_policy_pays_at_booking_with_two_day_cancellation_notice(self):
        policy = current_policy()
        self.assertEqual((policy['paymentDue'], policy['cancellationNoticeDays']), ('at_booking', 2))

    def test_checkout_leaves_the_time_open_and_has_no_countdown(self):
        row = self.pay.book()
        self.assertEqual((row['status'], row['paymentStatus'], row['payFirst']), ('awaiting_payment', 'unpaid', True))
        self.assertIsNone(row['paymentDueAt'])
        self.assertTrue(row['competitiveBooking'])
        self.assertEqual(self.pay.book()['status'], 'awaiting_payment')
        self.assertFalse(self.db.data.get('appointment_notification_jobs'))
        status = self.pay.call('patient-a', 'get', '/payments/appointments/' + row['id']).json['data']
        self.assertEqual(instant(status['payBy']), instant(self.db.data['appointments'][row['id']]['reservationExpiresAt']))  # pay until the booking cutoff
        self.assertEqual(self.pay.checkout(row).status_code, 200)

    def test_patient_withdraws_an_unpaid_request_with_an_open_checkout(self):
        row = self.pay.book()
        self.assertEqual(self.pay.checkout(row).status_code, 200)
        revision = self.db.data['appointments'][row['id']]['revision']
        moved = self.pay.call('patient-a', 'put', '/appointments/' + row['id'], json={'status': 'cancelled', 'date': '2099-12-01', 'expectedRevision': revision})
        self.assertNotEqual(moved.status_code, 200)  # only a plain withdrawal skips the notice rules
        response = self.pay.call('patient-a', 'put', '/appointments/' + row['id'], json={'status': 'cancelled', 'expectedRevision': revision})
        self.assertEqual(response.status_code, 200, response.json)
        stored = self.db.data['appointments'][row['id']]
        self.assertEqual((stored['status'], stored['date']), ('cancelled', row['date']))
        self.assertEqual(self.db.data['appointment_payment_attempts'][stored['checkoutAttemptId']]['state'], 'expired')

    def test_a_failed_checkout_creation_does_not_lock_the_booking(self):
        row = self.pay.book()
        with patch('services.paymongo_checkout.create_checkout', side_effect=TimeoutError('Synthetic lost response')):
            self.assertEqual(self.pay.checkout(row).status_code, 502)
        stored = self.db.data['appointments'][row['id']]
        response = self.pay.call('patient-a', 'put', '/appointments/' + row['id'], json={'status': 'cancelled', 'expectedRevision': stored['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(self.db.data['appointment_payment_attempts'][stored['checkoutAttemptId']]['state'], 'expired')

    def test_verified_payment_confirms_the_visit(self):
        row = self.booked_and_paid()
        self.assertEqual((row['status'], row['paymentStatus'], row['bookingStatus']), ('confirmed', 'paid', 'confirmed'))
        self.assertTrue(self.db.data.get('appointment_notification_jobs'))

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
            self.assertEqual((data['paymentStatus'], data['status']), ('paid', 'confirmed'))
        self.assertEqual(len(self.db.data['appointment_payments']), 1)
        self.assertEqual(self.pay.webhook().status_code, 200)
        self.pay.create.assert_called_once()

    def test_a_doctor_without_a_secretary_cancels_a_paid_visit_with_a_full_refund(self):
        row = self.booked_and_paid()
        self.assertEqual(row['status'], 'confirmed')
        self.assertEqual(self.pay.call('doctor-b', 'put', '/appointments/' + row['id'], json={'status': 'cancelled', 'expectedRevision': row['revision']}).status_code, 403)
        response = self.pay.call('doctor-a', 'put', '/appointments/' + row['id'], json={'status': 'cancelled', 'expectedRevision': row['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['status'], 'cancelled')
        refunds = list(self.db.data['appointment_refunds'].values())
        self.assertEqual([item['kind'] for item in refunds], ['clinic_cancellation'])

    def test_legacy_paid_request_can_still_be_declined_and_refunded(self):
        booking = self.pay.book()
        stored = self.db.data['appointments'][booking['id']]
        stored.update(competitiveBooking=False, paymentDueAt=(now() + timedelta(minutes=10)).isoformat())
        self.assertEqual(self.pay.checkout(booking).status_code, 200)
        self.pay.paid()
        self.assertEqual(self.pay.webhook().status_code, 200)
        row = stored | {'id': booking['id']}
        response = self.pay.call('doctor-a', 'put', '/appointments/' + row['id'], json={'status': 'declined', 'expectedRevision': row['revision']})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json['appointment']['status'], 'declined')
        refunds = list(self.db.data['appointment_refunds'].values())
        self.assertEqual([(item['amountMinor'], item['kind']) for item in refunds], [(50000, 'clinic_cancellation')])

    def test_checkout_closes_after_the_booking_cutoff(self):
        row = self.pay.book()
        self.pay.overdue(row)
        self.assertTrue(expire_reservation(self.db, row['id']))
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'expired')
        self.assertEqual(self.pay.book(self.pay.quote())['status'], 'awaiting_payment')

    def test_competing_verified_payments_claim_once_and_queue_one_full_refund(self):
        first, second = self.pay.book(), self.pay.book(time='09:15')
        self.assertEqual(self.pay.checkout(first).status_code, 200)
        self.pay.paid()
        first_session = copy.deepcopy(self.pay.session)
        self.assertEqual(self.pay.checkout(second).status_code, 200)
        self.pay.paid()
        second_session = copy.deepcopy(self.pay.session)
        second_session['id'] = 'cs_synthetic2'
        second_session['attributes']['payments'][0]['id'] = 'pay_synthetic2'
        second_attempt = second_session['attributes']['reference_number']
        self.db.data['appointment_payment_attempts'][second_attempt]['sessionId'] = second_session['id']
        self.assertEqual(apply_provider_session(self.db, first_session, 'first')['bookingStatus'], 'confirmed')
        self.assertEqual(apply_provider_session(self.db, second_session, 'second')['bookingStatus'], 'declined')
        apply_provider_session(self.db, second_session, 'duplicate')
        self.assertEqual(len(self.db.data['appointment_payments']), 2)
        commands = list(self.db.data['appointment_refunds'].values())
        self.assertEqual([(row['appointmentId'], row['amountMinor']) for row in commands], [(second['id'], 50000)])
        lost = self.pay.call('patient-a', 'get', '/payments/appointments/' + second['id']).json['data']
        self.assertEqual(lost['paymentResolution'], 'slot_unavailable')

    def test_a_delayed_notification_uses_the_verified_payment_time(self):
        row = self.pay.book()
        self.assertEqual(self.pay.checkout(row).status_code, 200)
        settled_at = now().replace(microsecond=0) - timedelta(minutes=2)
        self.db.data['appointments'][row['id']]['reservationExpiresAt'] = (settled_at + timedelta(minutes=1)).isoformat()
        self.pay.paid(paid_at=int(settled_at.timestamp()))
        self.assertEqual(self.pay.webhook().status_code, 200)
        self.assertEqual(self.db.data['appointments'][row['id']]['status'], 'confirmed')

    def test_patients_can_book_any_future_time_but_not_a_past_one(self):
        cutoff = datetime(2099, 11, 3, 9, 0, tzinfo=CLINIC_TZ)  # the visit time itself
        path = '/doctors/availability/doctor-a?date=2099-11-03'
        with patch('services.appointment_billing.now', return_value=cutoff + timedelta(minutes=1)):
            quote = self.pay.quote()
            self.assertNotIn('9:00 AM', self.pay.call('patient-a', 'get', path).json['slots'])
            response = self.pay.call('patient-a', 'post', '/appointments/', json={'patientId': 'record-a',
                'doctorId': 'doctor-a', 'date': '2099-11-03', 'time': '09:00', 'type': 'Consultation',
                'quoteId': quote['id'], 'acceptedPolicyVersion': quote['policyVersion']})
            self.assertEqual(response.status_code, 409)
            self.assertIn('future time', response.json['message'])
        with patch('services.appointment_billing.now', return_value=cutoff):
            self.assertIn('9:00 AM', self.pay.call('patient-a', 'get', path).json['slots'])
            self.pay.book()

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
