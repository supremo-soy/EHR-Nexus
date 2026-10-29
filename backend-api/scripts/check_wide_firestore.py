"""Start and stop only an owned isolated demo emulator; never reuse a listener."""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--suite', choices=('wide', 'android-phase1'), default='wide')
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT/'.cache').resolve()):
        parser.error('Evidence must remain under workspace .cache')
    output.mkdir(parents=True, exist_ok=True)
    record = {'passed': False, 'tests': 0, 'scope': 'owned-loopback-demo-emulator', 'deployedIndexesVerified': False}
    child = None
    try:
        port = None
        for candidate in (48089, 38089, 28089):
            with socket.socket() as probe:
                try:
                    probe.bind(('127.0.0.1', candidate))
                    port = candidate
                    break
                except OSError:
                    pass
        if port is None:
            raise RuntimeError('No dedicated test port available')
        from check_reliability_rollout import synthetic_environment
        env = synthetic_environment()
        project = 'demo-ehr-wide-audit' if args.suite == 'wide' else 'demo-ehr-nexus'
        script = 'wide_audit_firestore.py' if args.suite == 'wide' else 'android_completion_phase1.py'
        env.update(FIRESTORE_EMULATOR_HOST=f'127.0.0.1:{port}', GCLOUD_PROJECT=project)
        java = shutil.which('java') or str(ROOT/'.cache/jdk17/jdk17.0.20_12/bin/java.exe')
        jar = ROOT/'.cache/firebase-emulators/cloud-firestore-emulator-v1.22.0.jar'
        with (output/'firestore-emulator.log').open('w', encoding='utf-8') as log:
            child = subprocess.Popen([str(java), '-Xmx512m', '-jar', str(jar), '--host', '127.0.0.1', '--port', str(port), '--project_id', project], env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            ready = False
            for _ in range(100):
                if child.poll() is not None:
                    break
                try:
                    with socket.create_connection(('127.0.0.1', port), timeout=.2):
                        ready = True
                        break
                except OSError:
                    time.sleep(.2)
            if not ready:
                raise RuntimeError('Owned emulator did not become ready')
            with (output/'firestore-tests.log').open('w', encoding='utf-8') as tests:
                result = subprocess.run([sys.executable, str(ROOT/'backend-api/integration-tests'/script), '-q'], cwd=ROOT, env=env, stdout=tests, stderr=subprocess.STDOUT, timeout=120)
            text = (output/'firestore-tests.log').read_text(encoding='utf-8')
            count = re.search(r'Ran (\d+) tests', text)
            record.update(tests=int(count.group(1)) if count else 0, exitCode=result.returncode, suite=args.suite)
            record['passed'] = result.returncode == 0 and record['tests'] == 3
    except Exception as error:
        record['failureType'] = type(error).__name__
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
        record['ownedEmulatorStopped'] = child is not None and child.poll() is not None
    (output/'firestore-results.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(record))
    return 0 if record['passed'] and record['ownedEmulatorStopped'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
