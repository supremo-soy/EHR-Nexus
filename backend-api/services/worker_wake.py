"""Wake the background worker as soon as new work is saved.

The worker otherwise finds work by polling Firestore, and while idle it waits up to a minute
between polls to save reads. After saving an upload or a queued job, the API sends one local
UDP message; the worker wakes immediately instead of waiting. The message carries no data and
costs no Firestore reads. When the worker runs on another machine (or is not listening), the
message is simply lost and polling still finds the work.

In Docker the API and the worker are separate containers: set WORKER_WAKE_HOST to the worker's
service name for the API, and WORKER_WAKE_BIND=0.0.0.0 for the worker. No port is published.
"""
import logging
import os
import socket
import threading

HOST = '127.0.0.1'
MESSAGE = b'wake'


def port():
    try:
        return int(os.getenv('WORKER_WAKE_PORT', '47214'))
    except ValueError:
        return 47214


def notify():
    """Tell the worker that new work is waiting. Never raises."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            sender.sendto(MESSAGE, (os.getenv('WORKER_WAKE_HOST') or HOST, port()))
    except OSError:
        pass


class WakeListener:
    """Listens for wake messages and sets every registered event."""

    def __init__(self, listen_port=None):
        self.events = []
        self._lock = threading.Lock()
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind((os.getenv('WORKER_WAKE_BIND') or HOST, port() if listen_port is None else listen_port))
        self.port = self.socket.getsockname()[1]
        self._closed = False

    def event(self):
        created = threading.Event()
        with self._lock:
            self.events.append(created)
        return created

    def start(self):
        threading.Thread(target=self._run, daemon=True, name='worker-wake').start()
        return self

    def _run(self):
        while not self._closed:
            try:
                data, _ = self.socket.recvfrom(64)
            except OSError:
                return
            if data == MESSAGE:
                with self._lock:
                    for item in self.events:
                        item.set()

    def close(self):
        self._closed = True
        try:
            self.socket.close()
        except OSError:
            pass


def start_listener():
    """Returns a running listener, or None if the port is unavailable (polling still works)."""
    try:
        return WakeListener().start()
    except OSError as error:
        logging.warning('worker_wake_unavailable error_type=%s', type(error).__name__)
        return None


def wait(event, stop, seconds):
    """Wait up to `seconds`; return True early when woken. `stop` may be None or an Event."""
    if event is None:
        if stop is not None:
            stop.wait(seconds)
        else:
            import time
            time.sleep(seconds)
        return False
    import time
    deadline = time.monotonic() + seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or (stop is not None and stop.is_set()):
            return False
        # Short slices so a stop request is honoured promptly while waiting for a wake.
        if event.wait(min(remaining, 0.5) if stop is not None else remaining):
            event.clear()
            return True
