"""Owned-process deadlines, private diagnostics and AI gateway auth boundaries."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend-api'))
spec = importlib.util.spec_from_file_location('ai_auth_runner', ROOT / 'security-tests/quality/ai_auth_runner.py')
runner = importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


class BoundedAiTests(unittest.TestCase):
    def test_operator_secrets_and_provider_proxy_configuration_are_not_inherited(self):
        with patch.dict(os.environ, {'NEXUS_ENV_FILE': 'PRIVATE_CONFIG', 'PAYMONGO_SECRET_KEY': 'PRIVATE_CREDENTIAL',
            'FIREBASE_SERVICE_ACCOUNT_KEY_PATH': 'PRIVATE_CONFIG', 'HTTP_PROXY': 'PRIVATE_PROXY',
            'INTERNAL_AI_SECRET': 'PRIVATE_CREDENTIAL', 'INTERNAL_AI_SECRET_FILE': 'PRIVATE_CONFIG'}):
            env = runner.isolated_environment()
        for key in ('NEXUS_ENV_FILE', 'PAYMONGO_SECRET_KEY', 'FIREBASE_SERVICE_ACCOUNT_KEY_PATH', 'HTTP_PROXY'):
            self.assertNotIn(key, env)
        self.assertEqual(env['CLINICAL_ML_ENABLED'], 'false')
        self.assertEqual(env['INTERNAL_AI_SECRET_FILE'], '')
        self.assertNotIn('PRIVATE_', json.dumps(env))

    def test_hung_child_is_a_failure_and_only_the_owned_child_is_stopped(self):
        other = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(30)'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            started = time.monotonic()
            result = runner.run_owned([sys.executable, '-c', 'import time;time.sleep(30)'], .2, runner.isolated_environment())
            self.assertTrue(result['timedOut']);self.assertTrue(result['childStopped'])
            self.assertIsNone(result['worker']);self.assertNotEqual(result['exitCode'], 0)
            self.assertLess(time.monotonic() - started, 5)
            self.assertIsNone(other.poll())
        finally:
            other.terminate();other.wait(timeout=3)

    def test_raw_child_output_is_not_a_published_diagnostic(self):
        result = runner.run_owned([sys.executable, '-c', "import sys;print('PRIVATE_SYNTHETIC_VALUE');sys.exit(7)"], 3, runner.isolated_environment())
        self.assertEqual(result['exitCode'], 7)
        self.assertNotIn('PRIVATE_SYNTHETIC_VALUE', json.dumps(result))

    def test_watchdog_emits_safe_frames_before_a_forced_suite_timeout(self):
        code = f'''import importlib.util,unittest,time
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('bounded_ai', {str(ROOT / 'security-tests/quality/ai_auth_runner.py')!r})
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
class SyntheticHang(unittest.TestCase):
 def runTest(self):time.sleep(30)
with patch.object(unittest.defaultTestLoader,'discover',return_value=unittest.TestSuite([SyntheticHang()])):
 runner.worker()
'''
        result=runner.run_owned([sys.executable,'-u','-c',code],7,runner.isolated_environment())
        self.assertTrue(result['timedOut']);self.assertTrue(result['childStopped'])
        self.assertTrue(result['threadSnapshots'])
        self.assertIsNone(result['worker'])
        for snapshot in result['threadSnapshots']:
            for frames in snapshot:
                for frame in frames:self.assertNotRegex(frame['module'],r'[/\\]')

    def test_thread_snapshot_contains_no_paths_source_lines_or_locals(self):
        private_value = 'PRIVATE_SYNTHETIC_LOCAL'
        snapshot = runner.diagnostic_snapshot()
        self.assertTrue(snapshot)
        self.assertNotIn(private_value, json.dumps(snapshot))
        for thread in snapshot:
            for frame in thread:
                self.assertEqual(set(frame), {'module', 'function', 'line'})
                self.assertNotRegex(frame['module'], r'[/\\]')

    def test_process_creation_failure_cannot_report_success(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'report.json'
            with patch.object(sys, 'argv', ['ai-auth', '--output', str(output)]), patch.object(runner, 'run_owned', side_effect=OSError('PRIVATE_SYNTHETIC_VALUE')), patch('sys.stdout', io.StringIO()):
                self.assertEqual(runner.main(), 1)
            value = json.loads(output.read_text())
            self.assertFalse(value['passed']);self.assertEqual(value['failureType'], 'ProcessUnavailable')
            self.assertNotIn('PRIVATE_SYNTHETIC_VALUE', output.read_text())


class GatewayAuthTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, {'INTERNAL_AI_SECRET': 'phase9-synthetic-only', 'INTERNAL_AI_SECRET_FILE': '', 'CLINICAL_ML_ENABLED': 'false'}):
            from services.ai import ai_client
        self.client = ai_client
        self.enterContext(patch.object(ai_client, 'INTERNAL_SECRET', 'phase9-synthetic-only'))
        self.enterContext(patch.object(ai_client, 'AI_SERVICE_URL', 'http://127.0.0.1:5599'))

    def test_missing_gateway_secret_never_sends_an_unauthenticated_request(self):
        with patch.object(self.client, 'INTERNAL_SECRET', ''), patch.object(self.client.urllib.request, 'urlopen') as send:
            with self.assertRaises(RuntimeError):self.client._post_json('/api/v1/ai/medication-check', {})
            send.assert_not_called()

    def test_authenticated_remote_success_does_not_invoke_fallback(self):
        rows = self.client.local_correlate({}, [], {})
        response = unittest.mock.MagicMock();response.__enter__.return_value = response
        response.status = 200;response.read.return_value = json.dumps({'status': 'success', 'contractVersion': 3, 'correlations': rows}).encode()
        with patch.object(self.client.urllib.request, 'urlopen', return_value=response) as send, patch.object(self.client, 'local_correlate') as fallback:
            actual = self.client.correlate_diagnostics({}, [], {})
            self.assertEqual(actual[0]['provenance']['executionPath'], 'remote-shared-core')
            request = send.call_args.args[0]
            self.assertEqual(request.get_header('X-internal-secret'), 'phase9-synthetic-only')
            fallback.assert_not_called()

    def test_denied_remote_auth_uses_explicit_local_fallback_without_retry_or_disclosure(self):
        error = HTTPError('http://127.0.0.1:5599', 401, 'PRIVATE_SYNTHETIC_VALUE', None, None)
        with patch.object(self.client.urllib.request, 'urlopen', side_effect=error) as send, self.assertLogs(self.client.logger, level='WARNING') as log:
            rows = self.client.correlate_diagnostics({}, [], {})
        send.assert_called_once()
        self.assertEqual(rows[0]['provenance']['executionPath'], 'local-shared-core')
        self.assertEqual(rows[0]['provenance']['fallbackReason'], 'remote-unavailable-or-incompatible-contract')
        self.assertNotIn('PRIVATE_SYNTHETIC_VALUE', repr(log.output))
        self.assertNotIn('phase9-synthetic-only', repr(log.output))

    def test_local_fallback_preserves_invalid_input_rejection(self):
        from clinical_core.input_validation import ClinicalInputError
        with patch.object(self.client.urllib.request, 'urlopen', side_effect=HTTPError('http://127.0.0.1:5599', 401, 'denied', None, None)):
            with self.assertRaises(ClinicalInputError):
                self.client.correlate_diagnostics({}, [], {'temp': 98.6, 'temperatureUnit': 'C'})

    def test_internal_credential_is_not_copied_to_a_redirected_request(self):
        response = unittest.mock.MagicMock();response.__enter__.return_value = response
        response.status = 200;response.read.return_value = b'{}'
        with patch.object(self.client.urllib.request, 'urlopen', return_value=response) as send:
            self.client._post_json('/api/v1/ai/medication-check', {})
        request = send.call_args.args[0]
        redirected = HTTPRedirectHandler().redirect_request(request, None, 302, 'Found', {}, 'http://127.0.0.1:5598/other')
        self.assertIsNone(redirected.get_header('X-internal-secret'))
