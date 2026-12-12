"""Secret safety regressions use generated inert fixtures, never real keys."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from clinical_core.runtime_secrets import load_local_environment, load_ai_environment

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

scanner = module('phase1_secret_scan', ROOT/'security-tests/quality/secret_scan.py')
preflight = module('phase1_secret_preflight', ROOT/'backend-api/scripts/check_secret_storage.py')

class SecretHardeningTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / '.test-tmp'
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'backend-api').mkdir()
        (self.root/'Ai-System').mkdir()

    def external(self):
        external = self.root/'private.env'
        external.write_text('INTERNAL_AI_SECRET=synthetic-shared\nPAYMONGO_SECRET_KEY=synthetic-payment\nFIREBASE_SERVICE_ACCOUNT_KEY_PATH=synthetic-file\n', encoding='utf-8')
        (self.root/'backend-api/.env').write_text('NEXUS_ENV_FILE="'+external.as_posix()+'"\n', encoding='utf-8')
        return external

    def test_external_configuration_and_operator_precedence(self):
        self.external()
        with patch.dict(os.environ, {'INTERNAL_AI_SECRET': 'operator-value'}, clear=True):
            load_local_environment(self.root/'backend-api')
            self.assertEqual(os.environ['INTERNAL_AI_SECRET'], 'operator-value')
            self.assertEqual(os.environ['PAYMONGO_SECRET_KEY'], 'synthetic-payment')
        from clinical_core.runtime_secrets import apply_environment_values
        with patch.dict(os.environ, {'INTERNAL_AI_SECRET': 'operator-value'}, clear=True):
            apply_environment_values({'INTERNAL_AI_SECRET_FILE': '/synthetic/file'})
            self.assertNotIn('INTERNAL_AI_SECRET_FILE', os.environ)

    def test_backup_and_monitor_explicit_env_file_follow_pointer(self):
        from clinical_core.runtime_secrets import load_environment_file
        self.external()
        with patch.dict(os.environ, {}, clear=True):
            load_environment_file(self.root/'backend-api/.env')
            self.assertEqual(os.environ['INTERNAL_AI_SECRET'], 'synthetic-shared')

    def test_ai_only_inherits_internal_secret_from_external_gateway(self):
        external = self.external()
        for env in ({}, {'NEXUS_ENV_FILE': str(external)}):
            with patch.dict(os.environ, env, clear=True):
                load_ai_environment(self.root/'Ai-System')
                self.assertEqual(os.environ['INTERNAL_AI_SECRET'], 'synthetic-shared')
                self.assertNotIn('PAYMONGO_SECRET_KEY', os.environ)
                self.assertNotIn('FIREBASE_SERVICE_ACCOUNT_KEY_PATH', os.environ)

    def test_external_missing_relative_and_recursive_files_fail_closed(self):
        for pointer in ('missing.env', str(self.root/'missing.env')):
            (self.root/'backend-api/.env').write_text('NEXUS_ENV_FILE='+pointer, encoding='utf-8')
            with patch.dict(os.environ, {}, clear=True), self.assertRaises(RuntimeError):
                load_local_environment(self.root/'backend-api')
        external = self.external()
        external.write_text('NEXUS_ENV_FILE='+str(external), encoding='utf-8')
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(RuntimeError):
            load_local_environment(self.root/'backend-api')

    def test_production_ai_does_not_read_gateway_secrets(self):
        self.external()
        with patch.dict(os.environ, {'APP_ENV': 'production'}, clear=True):
            load_ai_environment(self.root/'Ai-System')
            self.assertNotIn('INTERNAL_AI_SECRET', os.environ)

    def test_external_file_failure_codes_distinguish_missing_denied_and_invalid_without_paths(self):
        from clinical_core.runtime_secrets import external_environment_values, EnvironmentFileError
        cases = [('not-absolute.env', 'ENV_FILE_NOT_ABSOLUTE'),
                 (str(self.root/'private-missing.env'), 'ENV_FILE_MISSING'),
                 (str(self.root), 'ENV_FILE_NOT_REGULAR')]
        for pointer, code in cases:
            with self.assertRaises(EnvironmentFileError) as failure:
                external_environment_values(pointer)
            self.assertEqual(failure.exception.code, code)
            self.assertNotIn(str(self.root), str(failure.exception))
        with patch.object(Path, 'stat', side_effect=PermissionError('private-path-and-value')):
            with self.assertRaises(EnvironmentFileError) as failure:
                external_environment_values(str(self.root/'private.env'))
        self.assertEqual(failure.exception.code, 'ENV_FILE_ACCESS_DENIED')
        self.assertNotIn('private-path-and-value', str(failure.exception))

    def test_external_file_encoding_and_size_remain_bounded_and_bom_is_supported(self):
        from clinical_core.runtime_secrets import external_environment_values, EnvironmentFileError
        path = self.root/'private.env'
        path.write_bytes(b'\xef\xbb\xbfINTERNAL_AI_SECRET=synthetic-only\n')
        self.assertEqual(external_environment_values(str(path))['INTERNAL_AI_SECRET'], 'synthetic-only')
        for raw, code in [(b'\xff\xff', 'ENV_FILE_ENCODING'), (b'x'*65537, 'ENV_FILE_TOO_LARGE')]:
            path.write_bytes(raw)
            with self.assertRaises(EnvironmentFileError) as failure:
                external_environment_values(str(path))
            self.assertEqual(failure.exception.code, code)

    def test_redacted_patterns_and_public_firebase_config(self):
        token = b'sk_' + b'test_' + b'z'*24
        key = b'-----BEGIN ' + b'PRIVATE KEY-----\n' + b'A'*40
        self.assertIn('paymongo-secret', scanner.rules(token))
        self.assertIn('private-key', scanner.rules(key))
        self.assertIn('private-key', scanner.rules(json.dumps({'private_key': key.decode()}).encode()))
        self.assertEqual(scanner.rules(b'VITE_FIREBASE_API_KEY=public-client-configuration'), [])
        self.assertNotIn(token.decode(), json.dumps({'rules': scanner.rules(token)}))
        inert = b'whsk_' + b'quality_synthetic'
        self.assertEqual(scanner.rules(inert, 'security-tests/quality/server.py'), [])
        self.assertIn('paymongo-webhook-secret', scanner.rules(inert, 'other.py'))
        self.assertIn('paymongo-webhook-secret', scanner.rules(token.replace(b'sk_test_', b'whsk_'), 'security-tests/quality/server.py'))

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], check=True, capture_output=True)

    def test_google_api_key_review_is_redacted_and_survives_file_removal(self):
        key = 'AI' + 'za' + 'z'*35
        self.assertIn('google-api-key-review', scanner.rules(key.encode()))
        self.assertEqual(scanner.rules((key + 'z').encode()), [])
        self.assertEqual(scanner.rules(b'FIREBASE_WEB_API_KEY=replace-me'), [])
        self.git('init')
        self.git('config', 'user.name', 'Synthetic')
        self.git('config', 'user.email', 'synthetic@example.test')
        path = self.root/'simulation.py'
        path.write_text('API_KEY = "'+key+'"')
        self.git('add', '.')
        self.git('commit', '-m', 'inert key fixture')
        path.unlink()
        self.git('add', '-u')
        self.git('commit', '-m', 'remove fixture')
        report = scanner.scan_git(self.root, history=True)
        self.assertTrue(any(row['rule'] == 'google-api-key-review' for row in report['findings']))
        self.assertNotIn(key, json.dumps(report))

    def test_staged_scans_index_not_modified_working_file(self):
        self.git('init')
        path = self.root/'settings.txt'
        path.write_text('sk_'+'test_'+'z'*24)
        self.git('add', 'settings.txt')
        path.write_text('removed from working file')
        report = scanner.scan_git(self.root, staged=True)
        self.assertEqual(report['findings'][0]['rule'], 'paymongo-secret')
        self.assertNotIn('z'*24, json.dumps(report))

    def test_history_keeps_deleted_credential_findings(self):
        self.git('init')
        self.git('config', 'user.name', 'Synthetic')
        self.git('config', 'user.email', 'synthetic@example.test')
        path = self.root/'firebase-adminsdk.json'
        path.write_text('{}')
        self.git('add', '.')
        self.git('commit', '-m', 'fixture')
        path.unlink()
        self.git('add', '-u')
        self.git('commit', '-m', 'remove fixture')
        report = scanner.scan_git(self.root, history=True)
        self.assertTrue(any(row['rule'] == 'credential-file-in-git' for row in report['findings']))

    def test_local_scan_includes_ignored_credentials_but_not_uploads(self):
        token = 'sk_'+'test_'+'z'*24
        (self.root/'backend-api/.env').write_text(token)
        (self.root/'uploads').mkdir()
        (self.root/'uploads/patient.txt').write_text(token)
        report = scanner.scan_worktree(self.root)
        self.assertEqual(len(report['findings']), 1)
        self.assertNotIn('z'*24, json.dumps(report))

    def test_preflight_reports_broad_permissions_and_checkout_placement(self):
        (self.root/'backend-api/.env').write_text('INTERNAL_AI_SECRET=synthetic-only')
        with patch.dict(os.environ, {}, clear=True), patch.object(preflight, 'restricted', return_value=False):
            result = preflight.inspect(self.root)
        self.assertFalse(result['passed'])
        self.assertTrue(any(row['rule'] == 'broad-secret-permissions' for row in result['findings']))
        self.assertNotIn('synthetic-only', json.dumps(result))

    def test_release_dockerfile_only_copies_allowlisted_runtime(self):
        docker = (ROOT/'backend-api/Dockerfile').read_text()
        self.assertNotIn('COPY backend-api /', docker)
        self.assertNotIn('COPY . ', docker)
        for forbidden in ('create_admin.py', 'create_test_users.py', 'seed_realistic.py', 'delete_stuck.py'):
            self.assertNotIn(forbidden, docker)

    def test_the_worker_can_publish_scanned_uploads(self):
        # The upload scanner runs in the worker and writes each cleared file into uploads; read-only failed every scan.
        compose = (ROOT/'compose.production.yml').read_text()
        worker = compose[compose.index('  worker:'):compose.index('  reports:')]
        self.assertIn('uploads:/data/uploads]', worker)
        self.assertNotIn('uploads:/data/uploads:ro', worker)

    def test_release_image_contains_every_config_file_the_backend_reads(self):
        # A missing file only fails on the server (FileNotFoundError), never in local tests.
        import re
        docker = (ROOT/'backend-api/Dockerfile').read_text()
        used = set()
        for path in (ROOT/'backend-api/services').glob('*.py'):
            text = path.read_text(encoding='utf-8')
            used |= set(re.findall(r"'config'\s*/\s*'([\w.-]+\.json)'", text))
            used |= set(re.findall(r"'config/([\w.-]+\.json)'", text))
        self.assertIn('subscription_plans.json', used)
        for name in sorted(used):
            self.assertIn(f'COPY backend-api/config/{name} /app/backend-api/config/{name}', docker)

if __name__ == '__main__':
    unittest.main()
