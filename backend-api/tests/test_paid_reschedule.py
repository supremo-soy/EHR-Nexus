"""A paid visit can move to another date or time; its length, doctor and service stay fixed."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import test_phase1_access  # noqa: F401  (sets up the backend import path)
from services import appointment_billing as billing
from services.clinical_contract import ClinicalError

NOW = datetime(2026, 12, 11, 2, 0, tzinfo=timezone.utc)


def paid():
    return {'paymentVersion': 1, 'status': 'confirmed', 'paymentStatus': 'paid', 'checkoutAttemptId': 'attempt-1',
            'date': '2026-12-14', 'time': '15:00', 'durationMinutes': 30, 'doctorId': 'doctor-a', 'type': 'Consultation',
            'startsAt': NOW + timedelta(days=3)}


class PaidRescheduleTests(unittest.TestCase):
    def apply(self, data, old=None):
        old = old or paid()
        row = {**old, **data}
        with patch.object(billing, 'now', return_value=NOW):
            billing.apply_payment_transition(row, old, data)
        return row

    def test_moving_a_paid_visit_keeps_it_confirmed_and_paid(self):
        row = self.apply({'date': '2026-12-15', 'time': '09:00', 'startsAt': NOW + timedelta(days=4)})
        self.assertEqual(row['status'], 'confirmed'); self.assertEqual(row['paymentStatus'], 'paid')

    def test_a_paid_visit_keeps_its_length(self):
        with self.assertRaisesRegex(ClinicalError, 'length cannot change'):
            self.apply({'date': '2026-12-15', 'durationMinutes': 60})

    def test_a_paid_visit_is_cancelled_through_refunds(self):
        with self.assertRaisesRegex(ClinicalError, 'Payments & Refunds'):
            self.apply({'status': 'cancelled'})

    def test_a_payment_still_in_progress_blocks_moving(self):
        old = {**paid(), 'paymentStatus': 'unpaid', 'status': 'awaiting_payment'}
        with self.assertRaisesRegex(ClinicalError, 'payment in progress'):
            self.apply({'date': '2026-12-15'}, old)


if __name__ == '__main__':
    unittest.main()
