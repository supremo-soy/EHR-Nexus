"""Actual ASGI and loopback HTTP, synthetic data, no clinical ML/provider use."""
import socket
import threading
import time
import unittest
from unittest.mock import patch
import httpx
import uvicorn
from fastapi.testclient import TestClient
from ai_test_support import CASES, TEST_SECRET, test_app

main = test_app()


class AuthBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(main.app))
        self.assertFalse(main.ModelLoader().loaded)
        self.assertIsNone(main.ModelLoader().rf_model)

    def check_error(self, response, status):
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertRegex(response.headers['x-request-id'], r'^[a-f0-9]{32}$')
        self.assertNotIn(TEST_SECRET, response.text)
        self.assertNotIn('PRIVATE_SYNTHETIC_INPUT', response.text)

    def test_every_clinical_route_is_in_the_authentication_matrix(self):
        routes = {route.path for route in main.app.routes if route.path.startswith('/api/v1/ai/')}
        self.assertEqual(routes, set(CASES))

    def test_missing_configuration_returns_503_on_every_route(self):
        with patch.object(main, 'INTERNAL_SECRET', ''):
            for path, (valid, _) in CASES.items():
                with self.subTest(route=path):
                    self.check_error(self.client.post(path, json=valid, headers={'X-Internal-Secret': TEST_SECRET}), 503)

    def test_absent_or_wrong_header_returns_401_on_every_route(self):
        for path, (valid, _) in CASES.items():
            for headers in ({}, {'X-Internal-Secret': 'wrong-synthetic-credential'}):
                with self.subTest(route=path, hasHeader=bool(headers)):
                    self.check_error(self.client.post(path, json=valid, headers=headers), 401)

    def test_non_ascii_wrong_header_is_401_rather_than_a_server_error(self):
        for path, (valid, _) in CASES.items():
            with self.subTest(route=path):
                self.check_error(self.client.post(path, json=valid, headers={'X-Internal-Secret': b'\xff'}), 401)

    def test_valid_internal_credentials_accept_all_synthetic_requests(self):
        for path, (valid, _) in CASES.items():
            with self.subTest(route=path):
                response = self.client.post(path, json=valid, headers={'X-Internal-Secret': TEST_SECRET})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['contractVersion'], 3)

    def test_authenticated_malformed_inputs_remain_422_on_every_route(self):
        for path, (_, invalid) in CASES.items():
            with self.subTest(route=path):
                self.check_error(self.client.post(path, json=invalid, headers={'X-Internal-Secret': TEST_SECRET}), 422)

    def test_wrong_typed_body_does_not_bypass_authentication(self):
        for path, (_, invalid) in CASES.items():
            with self.subTest(route=path):
                self.check_error(self.client.post(path, json=invalid), 401)

    def test_repeated_client_lifespans_close_their_portal_threads(self):
        before = {thread.ident for thread in threading.enumerate()}
        for _ in range(3):
            with TestClient(main.app) as client:
                self.assertEqual(client.post('/api/v1/ai/medication-check', json={}, headers={'X-Internal-Secret': TEST_SECRET}).status_code, 200)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            portals = [t for t in threading.enumerate() if t.ident not in before and 'portal' in t.name.lower()]
            if not portals:
                break
            time.sleep(.01)
        self.assertFalse(portals)

    def test_loopback_http_enforces_auth_and_closes_its_server(self):
        listener = socket.socket();listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(main.app, log_level='critical', access_log=False, lifespan='on'))
        thread = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True, name='synthetic-ai-http')
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(server.started)
            with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False, timeout=2) as client:
                for path, (valid, invalid) in CASES.items():
                    with self.subTest(route=path):
                        self.check_error(client.post(path, json=valid), 401)
                        self.check_error(client.post(path, json=valid, headers={'X-Internal-Secret': 'wrong-synthetic-credential'}), 401)
                        self.assertEqual(client.post(path, json=valid, headers={'X-Internal-Secret': TEST_SECRET}).status_code, 200)
                        self.check_error(client.post(path, json=invalid, headers={'X-Internal-Secret': TEST_SECRET}), 422)
                with patch.object(main, 'INTERNAL_SECRET', ''):
                    self.check_error(client.post('/api/v1/ai/medication-check', json={}), 503)
        finally:
            server.should_exit = True;thread.join(timeout=5);listener.close()
            self.assertFalse(thread.is_alive(), 'Owned synthetic server failed to stop')
