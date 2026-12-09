"""Background maintenance slows down while idle and only one worker runs per computer (Firestore read budget)."""
import os
import socket
import unittest
from unittest.mock import patch

import test_phase1_access as fixture  # sets up the backend import path
import worker


class Stop:
    """Runs a loop for a fixed number of cycles and records each wait."""
    def __init__(self, cycles):
        self.cycles, self.waits = cycles, []

    def is_set(self):
        return len(self.waits) >= self.cycles

    def wait(self, seconds):
        self.waits.append(seconds)


PAYMENT_STEPS = ('services.appointment_payments.expire_due_reservations',
                 'services.payment_operations.process_pending_refunds',
                 'services.payment_reconciliation.process_pending_checkouts')


def run_payment_loop(cycles, found=0, reconciliation='configuration_required'):
    stop = Stop(cycles)
    patches = [patch(name, return_value=found) for name in PAYMENT_STEPS]
    patches.append(patch('services.payment_reconciliation.daily_reconciliation', return_value={'state': reconciliation}))
    patches.append(patch.dict(os.environ, {'MAINTENANCE_MODE': 'false'}))
    db = fixture.FakeDb({}) if hasattr(fixture, 'FakeDb') else unittest.mock.MagicMock()
    for item in patches: item.start()
    try:
        worker.payment_loop(db, 'synthetic-worker', stop)
    finally:
        for item in reversed(patches): item.stop()
    return stop.waits


class WorkerReadBudgetTests(unittest.TestCase):
    def test_found_work_counts_only_positive_results(self):
        for value in (1, 3, True, 2.0):
            self.assertTrue(worker.found_work(value), value)
        for value in (0, None, False, -1, {}, 'yes'):
            self.assertFalse(worker.found_work(value), value)

    def test_idle_backoff_doubles_to_the_ceiling_and_resets_on_work(self):
        self.assertEqual(worker.idle_backoff(60, False, 60, 300), 120)
        self.assertEqual(worker.idle_backoff(240, False, 60, 300), 300)
        self.assertEqual(worker.idle_backoff(300, False, 60, 300), 300)
        self.assertEqual(worker.idle_backoff(300, True, 60, 300), 60)

    def test_idle_payment_maintenance_slows_to_ten_minutes(self):
        self.assertEqual(run_payment_loop(5), [120, 240, 480, 600, 600])

    def test_due_payment_work_keeps_the_one_minute_cycle(self):
        self.assertEqual(run_payment_loop(3, found=2), [60, 60, 60])

    def test_unconfigured_payments_do_not_keep_the_loop_busy(self):
        self.assertEqual(run_payment_loop(2, reconciliation='configuration_required'), [120, 240])

    def test_an_unfinished_daily_reconciliation_keeps_the_one_minute_cycle(self):
        self.assertEqual(run_payment_loop(2, reconciliation='running'), [60, 60])

    def test_a_failing_payment_step_retries_every_minute(self):
        stop = Stop(2)
        with patch('services.appointment_payments.expire_due_reservations', side_effect=RuntimeError()), \
             patch('services.payment_operations.process_pending_refunds', return_value=0), \
             patch('services.payment_reconciliation.process_pending_checkouts', return_value=0), \
             patch('services.payment_reconciliation.daily_reconciliation', return_value={'state': 'configuration_required'}), \
             patch.dict(os.environ, {'MAINTENANCE_MODE': 'false'}), self.assertLogs(level='ERROR'):
            worker.payment_loop(unittest.mock.MagicMock(), 'synthetic-worker', stop)
        self.assertEqual(stop.waits, [60, 60])

    def test_idle_notification_delivery_slows_to_five_minutes(self):
        stop = Stop(3)
        with patch('services.appointment_notification_outbox.process_pending_notifications', return_value=0), \
             patch('services.workflow_notifications.process_pending_notifications', return_value=0), \
             patch.dict(os.environ, {'MAINTENANCE_MODE': 'false'}):
            worker.notification_loop(unittest.mock.MagicMock(), stop)
        self.assertEqual(stop.waits, [120, 240, 300])

    def test_pending_notifications_keep_the_one_minute_cycle(self):
        stop = Stop(2)
        with patch('services.appointment_notification_outbox.process_pending_notifications', return_value=1), \
             patch('services.workflow_notifications.process_pending_notifications', return_value=0), \
             patch.dict(os.environ, {'MAINTENANCE_MODE': 'false'}):
            worker.notification_loop(unittest.mock.MagicMock(), stop)
        self.assertEqual(stop.waits, [60, 60])

    def test_maintenance_steps_report_how_much_they_found(self):
        flow = fixture.Phase1AccessTests(); flow.setUp(); self.addCleanup(flow.doCleanups)
        from services.payment_operations import process_pending_refunds
        from services.appointment_notification_outbox import process_pending_notifications as outbox
        from services.workflow_notifications import process_pending_notifications as workflow
        from services.payment_reconciliation import process_pending_checkouts
        self.assertEqual(process_pending_refunds(flow.db), 0)
        self.assertEqual(outbox(flow.db), 0)
        self.assertEqual(workflow(flow.db), 0)
        with patch('services.payment_reconciliation.checkout_ready', return_value=False):
            self.assertEqual(process_pending_checkouts(flow.db), 0)


class SingleWorkerTests(unittest.TestCase):
    def free_port(self):
        probe = socket.socket(); probe.bind(('127.0.0.1', 0)); port = probe.getsockname()[1]; probe.close()
        return port

    def test_a_second_worker_on_the_same_computer_is_refused(self):
        port = self.free_port()
        with patch.dict(os.environ, {'WORKER_ALLOW_MULTIPLE': 'false'}):
            first = worker.single_instance_guard(port)
            self.assertTrue(first)
            try:
                self.assertIs(worker.single_instance_guard(port), False)
            finally:
                first.close()
            again = worker.single_instance_guard(port)  # free again once the first worker stops
            self.assertTrue(again)
            again.close()

    def test_multiple_workers_can_be_allowed_explicitly(self):
        with patch.dict(os.environ, {'WORKER_ALLOW_MULTIPLE': 'true'}):
            self.assertIsNone(worker.single_instance_guard(self.free_port()))


if __name__ == '__main__':
    unittest.main()
