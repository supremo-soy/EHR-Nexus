"""Bounded local security verification; creates evidence, never approval or deployment.

Run --suite core, firestore, journeys, android or audit, using a fresh --label.
Each report binds the before/after candidate hash and retains bounded private logs.
External provider, cloud, scanner and device acceptance must be recorded separately.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from release_acceptance import candidate, digest

ROOT = Path(__file__).resolve().parents[2]


def commands(suite, node, python):
    cli = str(ROOT/'security-tests/node_modules/firebase-tools/lib/bin/firebase.js')
    if suite == 'core':
        return [('backend', [python, '-m', 'unittest', 'discover', '-s', 'backend-api/tests'], ROOT, 240),
                ('ai', [python, 'security-tests/quality/ai_auth_runner.py'], ROOT, 120),
                ('web', [node, 'node_modules/vitest/vitest.mjs', 'run', '--maxWorkers=2'], ROOT/'security-tests', 600),
                ('privacy', [node, '--test', 'draftPrivacy.test.mjs', 'quality/guards.test.mjs'], ROOT/'security-tests', 90),
                ('lint', [node, 'node_modules/eslint/bin/eslint.js', '.', '--max-warnings', '38'], ROOT/'frontend-web', 180),
                ('build', [node, 'node_modules/vite/bin/vite.js', 'build'], ROOT/'frontend-web', 180),
                ('mobile-contract', [python, 'security-tests/quality/mobile_contract.py'], ROOT, 30),
                ('source-secrets', [python, 'security-tests/quality/secret_scan.py', '--local'], ROOT, 60),
                ('public-artifacts', [python, 'security-tests/quality/security_artifacts.py'], ROOT, 60)]
    if suite in ('firestore', 'journeys'):
        config = 'firebase.security-tests.json' if suite == 'firestore' else 'firebase.quality-tests.json'
        target = 'security-tests/run-phase7.mjs' if suite == 'firestore' else 'security-tests/quality/run.mjs'
        return [(suite, [node, cli, 'emulators:exec', '--only', 'firestore' if suite == 'firestore' else 'auth,firestore',
                         '--project', 'demo-ehr-nexus', '--config', config, f'"{node}" {target}'], ROOT, 900)]
    if suite == 'android':
        return [('android', [str(ROOT/'android-app/gradlew.bat') if os.name == 'nt' else './gradlew',
                            'testDebugUnitTest', 'compileDebugKotlin', 'compileReleaseKotlin',
                            'compileDebugAndroidTestKotlin', '-PEHR_API_BASE_URL=https://staging.example.invalid/api/v1/',
                            '--no-daemon'], ROOT/'android-app', 600)]
    if suite == 'audit':
        return [('dependencies', [python, 'security-tests/quality/dependency_security.py'], ROOT, 600),
                ('historical-secrets', [python, 'security-tests/quality/secret_scan.py', '--history'], ROOT, 120)]
    raise ValueError('Unknown suite')


def assess_checks(checks, before, after):
    return bool(checks) and before == after and all(
        x.get('exitCode') == 0 and not x.get('timedOut') and x.get('outputBytes', 0) > 0 for x in checks)


def external_gates():
    return [
        {'id': 'container-high-findings', 'state': 'blocked', 'owner': 'engineering',
         'evidence': '_unused/MD FILES/SECURITY_PHASE_8_IMAGE_FINDINGS.json'},
        {'id': 'disclosed-credential-revocation', 'state': 'pending-operator-verification', 'owner': 'Firebase operator'},
        {'id': 'cloud-iam-rules-mfa-recovery', 'state': 'pending-independent-verification', 'owner': 'security reviewer'},
        {'id': 'actual-scanner-and-mail-delivery', 'state': 'pending-operator-verification', 'owner': 'clinic operator'},
        {'id': 'actual-provider-sandbox-wallet-card-refund', 'state': 'pending-provider-verification', 'owner': 'payment reviewer'},
        {'id': 'physical-android-and-hosted-matrix', 'state': 'pending', 'owner': 'device/release reviewer'},
        {'id': 'restore-incident-training-clinical-review', 'state': 'pending-human-review', 'owner': 'clinic owner'},
        {'id': 'hosting', 'state': 'deferred-by-user', 'owner': 'clinic owner'}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite', choices=['core', 'firestore', 'journeys', 'android', 'audit'], required=True)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', args.label):
        parser.error('Use a short nonclinical label')
    folder = ROOT/'.cache/quality/security-phase10'/args.label
    folder.mkdir(parents=True, exist_ok=False)  # Never overwrite previous evidence.
    before = digest(candidate())
    env = {**os.environ, 'EHR_TEST_PYTHON': sys.executable, 'NO_UPDATE_NOTIFIER': 'true',
           'NO_PROXY': '127.0.0.1,localhost', 'RAYON_NUM_THREADS': '2'}
    node = env.get('EHR_TEST_NODE', 'node')
    checks = []
    for name, command, cwd, timeout in commands(args.suite, node, sys.executable):
        started = time.monotonic(); timed_out = False
        with (folder/(name+'.log')).open('wb') as log:
            try:
                result = subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
                code = result.returncode
            except subprocess.TimeoutExpired:
                code = 124; timed_out = True
            except OSError:
                code = 127
        row = {'id': name, 'exitCode': code, 'timedOut': timed_out,
               'seconds': round(time.monotonic()-started, 2), 'outputBytes': (folder/(name+'.log')).stat().st_size,
               'log': (folder/(name+'.log')).relative_to(ROOT).as_posix()}
        checks.append(row); print(json.dumps(row), flush=True)
    after = digest(candidate())
    passed = assess_checks(checks, before, after)
    report = {'schemaVersion': 1, 'suite': args.suite, 'checkedAt': datetime.now(timezone.utc).isoformat(),
              'candidateHash': before, 'candidateAfter': after, 'sourceUnchanged': before == after,
              'localChecksPassed': passed, 'checks': checks, 'externalGates': external_gates(),
              'releaseAccepted': False, 'scope': 'Synthetic local checks; provider transport/scanner/mail fixtures are not external acceptance.'}
    (folder/'report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
