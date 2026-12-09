"""New uploads and jobs wake the worker at once instead of waiting for its next idle poll."""
import os
import threading
import unittest
from unittest.mock import patch

import test_phase1_access as fixture  # sets up the backend import path
from services import worker_wake


class WorkerWakeTests(unittest.TestCase):
    def listener(self):
        item = worker_wake.WakeListener(listen_port=0).start()
        self.addCleanup(item.close)
        env = patch.dict(os.environ, {'WORKER_WAKE_PORT': str(item.port)})
        env.start()
        self.addCleanup(env.stop)
        return item

    def test_a_wake_message_reaches_every_waiting_loop(self):
        item = self.listener()
        queue, scanner = item.event(), item.event()
        worker_wake.notify()
        self.assertTrue(queue.wait(2))
        self.assertTrue(scanner.wait(2))

    def test_wait_returns_early_when_woken_and_resets(self):
        item = self.listener()
        event = item.event()
        threading.Timer(0.2, worker_wake.notify).start()
        self.assertTrue(worker_wake.wait(event, None, 10))
        self.assertFalse(event.is_set())  # cleared, so the next wait sleeps normally
        self.assertFalse(worker_wake.wait(event, None, 0.05))

    def test_without_a_listener_polling_still_works(self):
        stop = threading.Event()
        self.assertFalse(worker_wake.wait(None, stop, 0.01))
        with patch.dict(os.environ, {'WORKER_WAKE_PORT': '1'}):
            worker_wake.notify()  # nobody listening: never raises

    def test_queued_jobs_and_uploads_send_a_wake_message(self):
        flow = fixture.Phase1AccessTests(); flow.setUp(); self.addCleanup(flow.doCleanups)
        from services.task_queue import DurableTaskQueue
        with patch('services.task_queue.atomic', side_effect=fixture.memory_atomic), \
             patch('services.worker_wake.notify') as notify:
            DurableTaskQueue(flow.db).submit('correlate', [{}], 'doctor-a', 'record-a')
        notify.assert_called_once()
        with patch('services.worker_wake.notify') as notify:
            from services.document_processing import create_read_job
            tx = unittest.mock.MagicMock()
            with patch('services.upload_clearance.require_clean'):
                create_read_job(tx, flow.db, {'filename': 'synthetic.png', 'uploadedBy': 'patient-a', 'patientId': 'record-a'}, 'lab-1')
            notify.assert_called_once()

    def test_the_scan_loop_wakes_for_a_new_upload(self):
        from services import upload_clearance
        stop, wake = threading.Event(), threading.Event()
        cycles = []

        class Db:
            def collection(self, name):
                return self
            def where(self, *args, **kwargs):
                return self
            def order_by(self, *args, **kwargs):
                return self
            def limit(self, *args, **kwargs):
                return self
            def stream(self):
                cycles.append(1)
                if len(cycles) >= 2:
                    stop.set()
                return []

        thread = threading.Thread(target=upload_clearance.scan_loop, args=(Db(), stop, wake), daemon=True)
        with patch.dict(os.environ, {'MAINTENANCE_MODE': 'false'}):
            thread.start()
            threading.Timer(0.2, wake.set).start()  # idle wait would be 10 s; the wake ends it early
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(cycles), 2)



class ContainerWakeTests(unittest.TestCase):
    """In Docker the API and the worker are separate containers; the address comes from the settings."""
    def test_the_wake_message_goes_to_the_configured_worker_address(self):
        from unittest.mock import MagicMock, patch
        sent = MagicMock()
        with patch.dict(os.environ, {'WORKER_WAKE_HOST': 'worker', 'WORKER_WAKE_PORT': '47299'}),                 patch('socket.socket') as factory:
            factory.return_value.__enter__.return_value.sendto = sent
            worker_wake.notify()
        sent.assert_called_once_with(worker_wake.MESSAGE, ('worker', 47299))

    def test_an_unknown_worker_name_never_raises(self):
        with patch.dict(os.environ, {'WORKER_WAKE_HOST': 'no-such-host.invalid'}):
            worker_wake.notify()

    def test_a_password_recovery_request_wakes_the_worker(self):
        import test_phase1_access as fixtures
        from services import password_recovery
        flow = fixtures.Phase1AccessTests(); flow.setUp(); self.addCleanup(flow.doCleanups)
        with patch('services.worker_wake.notify') as notify, patch('services.password_recovery.atomic', side_effect=fixtures.memory_atomic):
            self.assertTrue(password_recovery.reserve_delivery(flow.db, 'someone@example.test', '203.0.113.9'))
        notify.assert_called_once()


if __name__ == '__main__':
    unittest.main()
