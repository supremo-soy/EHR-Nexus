"""Repeatable, synthetic payment acceptance checks; never creates provider transactions.

Run with the backend virtualenv Python from any directory. Default: backend + UI.
Add --with-emulator --build for the complete local gate. --preflight checks only
process configuration and optional mounted secret files; it never loads .env files or contacts a provider.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend-api'))
from services.payment_setup import validate_payment_environment, payment_secret

BACKEND_TESTS = ['test_quality_phase6', 'test_payment_sandbox', 'test_appointment_payments', 'test_payment_operations',
                 'test_payment_demo', 'test_payment_readiness', 'test_doctor_scheduling',
                 'test_phase2_workflows', 'test_phase1_access']
UI_TESTS = ['paymentOperations.test.mjs', 'appointmentCheckout.test.mjs', 'patientAppointmentRequest.test.mjs',
            'patientAppointments.test.mjs', 'phase4Api.test.mjs', 'secretaryAppointments.test.mjs']
EMULATOR_TESTS = ['RealFirestoreWorkflows.' + name for name in (
    'test_payment_quote_consumed_once_under_concurrent_booking',
    'test_payment_expiry_job_releases_due_quoted_reservation',
    'test_payment_checkout_and_webhook_are_transactionally_idempotent',
    'test_concurrent_refund_reserves_and_settles_once',
    'test_concurrent_paid_reschedule_consumes_quote_once',
    'test_phase6_checkout_poll_uses_saved_session_and_persists_recovery',
    'test_phase6_daily_reconciliation_resumes_pages_and_excludes_a_second_worker')]


def preflight(env):
    """Return readiness flags only. No credential value, origin or network IO."""
    try:
        validate_payment_environment(env)
        # checkout_ready uses process env; reproduce its origin checks against this explicit mapping.
        from urllib.parse import urlparse
        origin = urlparse(env.get('PAYMENTS_RETURN_ORIGIN', ''))
        safe_origin = bool((origin.scheme == 'https' or origin.scheme == 'http' and origin.hostname in ('localhost', '127.0.0.1'))
                           and origin.netloc and origin.path in ('', '/') and not origin.username and not origin.password
                           and not origin.query and not origin.fragment)
        checks = {'sandboxModeValid': True, 'sandboxEnabled': env.get('PAYMENTS_SANDBOX_ENABLED') == 'true',
                  'testSecretPresent': bool(payment_secret('PAYMONGO_SECRET_KEY', env)),
                  'webhookSecretPresent': bool(payment_secret('PAYMONGO_WEBHOOK_SECRET', env)), 'returnOriginValid': safe_origin}
    except (RuntimeError, ValueError):
        checks = {'sandboxModeValid': False}
    return {'configurationComplete': all(checks.values()), 'checks': checks,
            'providerValidation': 'not_run', 'livePaymentsEnabled': False}


def synthetic_environment():
    env = dict(os.environ)
    # Never reuse a merchant secret/account configuration in automated fixtures.
    for key in list(env):
        if key.startswith(('PAYMONGO_', 'PAYMENTS_', 'VITE_', 'FIREBASE_')) or key in ('GOOGLE_APPLICATION_CREDENTIALS', 'FIRESTORE_EMULATOR_HOST'):
            env.pop(key)
    env.update(PAYMENTS_MODE='sandbox', PAYMENTS_SANDBOX_ENABLED='false', PAYMONGO_SECRET_KEY='',
               PAYMONGO_PUBLIC_KEY='', PAYMONGO_WEBHOOK_SECRET='', GCLOUD_PROJECT='demo-ehr-nexus',
               PYTHONPATH=str(ROOT / 'backend-api/tests') + os.pathsep + str(ROOT),
               EHR_TEST_PYTHON=sys.executable, CI='true', NO_UPDATE_NOTIFIER='true', RAYON_NUM_THREADS='2',
               FIREBASE_EMULATORS_PATH=str(ROOT / '.cache/firebase-emulators'),
               XDG_CONFIG_HOME=str(ROOT / '.cache/firebase-config'))
    return env


def run_stage(name, command, cwd, env, output, timeout=240):
    log = output / (name + '.log')
    result = {'status': 'failed', 'log': str(log.relative_to(ROOT))}
    try:
        # No shell, raw user input, keys or provider request. All commands are fixed below.
        with log.open('w', encoding='utf-8') as stream:
            process = subprocess.run(command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
        text = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', log.read_text(encoding='utf-8', errors='replace'))
        counts = re.findall(r'Ran (\d+) tests?|Tests\s+(\d+) passed', text)
        count = sum(int(a or b) for a, b in counts)
        result['exitCode'] = process.returncode
        if name != 'build':
            result['tests'] = count
        if process.returncode == 0 and (name == 'build' and 'built in' in text or name != 'build' and count > 0):
            result['status'] = 'passed'
    except subprocess.TimeoutExpired:
        result['error'] = 'Local check timed out. Inspect its synthetic log; no provider action was made.'
    except OSError:
        result['error'] = 'Local runtime or dependency unavailable. Install the documented dependencies and retry.'
    return result


def report(stages):
    complete = all(stages.get(name, {}).get('status') == 'passed' for name in ('backend', 'frontend', 'firestore', 'build'))
    return {'schemaVersion': 1, 'generatedAt': datetime.now(timezone.utc).isoformat(), 'mode': 'sandbox',
            'fixture': 'synthetic; provider calls mocked', 'stages': stages,
            'automatedChecksPassed': complete, 'providerValidation': {'status': 'not_run',
                'reason': 'Run the manual provider test matrix with test credentials and an HTTPS webhook; local tests cannot attest it.'},
            'demoReady': False, 'livePaymentsEnabled': False}


def emulator_port():
    for port in (28089, 38089, 48089):
        try:
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', port))
            return port
        except OSError:
            continue
    raise OSError('Dedicated emulator ports are occupied')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-emulator', action='store_true', help='Start an isolated demo Firestore emulator on an available dedicated test port.')
    parser.add_argument('--build', action='store_true', help='Also compile the production frontend bundle.')
    parser.add_argument('--preflight', action='store_true', help='Check shell configuration flags only; never read .env or contact PayMongo.')
    args = parser.parse_args(argv)
    if args.preflight:
        result = preflight(os.environ)
        print(json.dumps(result, indent=2))
        return 0 if result['configurationComplete'] else 2
    output = ROOT / '.cache/payment-phase6'
    output.mkdir(parents=True, exist_ok=True)
    stages = {name: {'status': 'not_run'} for name in ('backend', 'frontend', 'firestore', 'build')}
    (output / 'report.json').write_text(json.dumps(report(stages), indent=2) + '\n', encoding='utf-8')
    node = shutil.which('node') or 'node'
    env = synthetic_environment()
    commands = [('backend', [sys.executable, '-m', 'unittest', *BACKEND_TESTS], ROOT / 'backend-api'),
                ('frontend', [node, '--max-old-space-size=768', '--max-semi-space-size=8',
                              'node_modules/vitest/vitest.mjs', 'run', '--config', 'vitest.config.mjs', *UI_TESTS,
                              '--maxWorkers=1', '--testTimeout=15000'], ROOT / 'security-tests')]
    if args.with_emulator:
        try:
            port = emulator_port()
        except OSError:
            stages['firestore'] = {'status': 'failed', 'error': 'Dedicated emulator ports 28089/38089/48089 are occupied. Existing services were left untouched.'}
            (output / 'report.json').write_text(json.dumps(report(stages), indent=2) + '\n', encoding='utf-8')
            print(stages['firestore']['error'])
            return 1
        config = output / 'firebase.json'
        config.write_text(json.dumps({'firestore': {'rules': str(ROOT / 'firestore.rules')}, 'emulators': {
            'firestore': {'host': '127.0.0.1', 'port': port}, 'ui': {'enabled': False}, 'singleProjectMode': True}}), encoding='utf-8')
        commands.append(('firestore', [node, '--max-old-space-size=512', '--max-semi-space-size=8',
            'node_modules/firebase-tools/lib/bin/firebase.js', 'emulators:exec', '--only', 'firestore', '--project',
            'demo-ehr-nexus', '--config', str(config), 'node run-phase2.mjs ' + ' '.join(EMULATOR_TESTS)], ROOT / 'security-tests'))
    if args.build:
        commands.append(('build', [node, '--max-old-space-size=768', '--max-semi-space-size=8', 'node_modules/vite/bin/vite.js', 'build'], ROOT / 'frontend-web'))
    for name, command, cwd in commands:
        stages[name] = run_stage(name, command, cwd, env, output)
        print(name + ': ' + stages[name]['status'], flush=True)
        # Keep a truthful partial report even when a later stage fails or is interrupted.
        (output / 'report.json').write_text(json.dumps(report(stages), indent=2) + '\n', encoding='utf-8')
    print('Report: ' + str(output / 'report.json'))
    print('Provider simulation is NOT verified by this command. No live payments are enabled.')
    return 1 if any(value['status'] == 'failed' for value in stages.values()) else 0


if __name__ == '__main__':
    raise SystemExit(main())
