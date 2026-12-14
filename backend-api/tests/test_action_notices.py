"""What people are told after each action: specific appointment notices and doctor's-order notices."""
import unittest

import test_phase1_access as fixture
from services.appointment_notification_outbox import change_summary, notice_text


def row(status, date='2026-12-15', time='10:00'):
    return {'status': status, 'date': date, 'time': time}


class AppointmentWordingTests(unittest.TestCase):
    def text(self, new, old=None, event='updated'):
        return notice_text(change_summary(new, old), event)

    def test_each_change_says_what_happened_with_date_and_time_only(self):
        self.assertEqual(self.text(row('cancelled'), row('confirmed')), ('Appointment cancelled', 'The visit on Dec 15, 2026 at 10:00 AM was cancelled.'))
        self.assertEqual(self.text(row('declined'), row('pending'))[0], 'Appointment request declined')
        self.assertEqual(self.text(row('confirmed'), row('pending')), ('Appointment confirmed', 'The visit on Dec 15, 2026 at 10:00 AM is confirmed.'))
        self.assertEqual(self.text(row('confirmed', '2026-12-16', '14:00'), row('confirmed')),
                         ('Appointment rescheduled', 'Moved from Dec 15, 2026 at 10:00 AM to Dec 16, 2026 at 2:00 PM.'))
        self.assertEqual(self.text(row('awaiting_payment'), row('pending'))[0], 'Payment needed')
        self.assertEqual(self.text(row('expired'), row('awaiting_payment'))[0], 'Booking expired')
        self.assertEqual(self.text(row('pending'), None, 'created')[0], 'New appointment request')

    def test_older_jobs_without_details_keep_the_general_wording(self):
        self.assertEqual(notice_text(None, 'updated')[0], 'Appointment update')


class OrderNoticeTests(unittest.TestCase):
    call = fixture.Phase1AccessTests.call

    def setUp(self):
        from unittest.mock import patch
        fixture.Phase1AccessTests.setUp(self)
        guard = patch('routes.orders.atomic', side_effect=fixture.memory_atomic)  # as the clinical-order tests run it
        guard.start(); self.addCleanup(guard.stop)

    def notices(self):
        from workflow_notice_support import drain
        drain(self.db)
        return [item for item in self.db.data.get('notifications', {}).values() if item.get('kind') == 'doctor-order']

    def test_the_patient_is_told_about_a_new_order_and_a_cancellation_without_its_contents(self):
        created = self.call('doctor-a', 'post', '/orders', json={'patientId': 'record-a', 'type': 'Laboratory', 'details': 'Complete blood count'})
        self.assertEqual(created.status_code, 201, created.json)
        issued = self.notices()
        self.assertEqual({item['recipientId'] for item in issued}, {'patient-a'})  # the patient only
        self.assertEqual(issued[0]['title'], "New doctor's orders")
        self.assertNotIn('blood', issued[0]['message'].lower())  # never names the test
        order = created.json['order']
        cancelled = self.call('doctor-a', 'put', f"/orders/{order['id']}", json={'status': 'cancelled', 'expectedRevision': order.get('revision', 1)})
        self.assertEqual(cancelled.status_code, 200, cancelled.json)
        self.assertIn("Doctor's order cancelled", {item['title'] for item in self.notices()})


if __name__ == '__main__':
    unittest.main()
