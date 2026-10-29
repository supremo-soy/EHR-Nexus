"""Bounded, synthetic AI authentication suite with redacted thread diagnostics."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import io
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ('fastapi', 'starlette', 'httpx', 'anyio', 'pydantic', 'uvicorn')


def versions():
    values = {'python': platform.python_version(), 'platform': platform.system()}
    for package in PACKAGES:
        try:
            values[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            values[package] = 'unavailable'
    return values


def diagnostic_snapshot():
    # No source lines, locals, arguments, absolute paths or request/secret values.
    return [[{'module': Path(frame.filename).name, 'function': frame.name, 'line': frame.lineno}
             for frame in traceback.extract_stack(stack)[-30:]]
            for stack in list(sys._current_frames().values())[:24]]


def isolated_environment():
    allowed = ('PATH', 'SystemRoot', 'WINDIR', 'COMSPEC', 'TEMP', 'TMP', 'LANG', 'LC_ALL', 'LD_LIBRARY_PATH')
    env = {name: os.environ[name] for name in allowed if name in os.environ}
    env.update(APP_ENV='development', CLINICAL_ML_ENABLED='false',
               INTERNAL_AI_SECRET='phase9-synthetic-internal-only', INTERNAL_AI_SECRET_FILE='',
               PYTHONUNBUFFERED='1', PYTHONUTF8='1', PYTHONNOUSERSITE='1',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               NO_PROXY='127.0.0.1,localhost,::1')
    return env


def run_owned(command, timeout, env, cwd=ROOT):
    """Own exactly this process; termination kills its threads, not other services."""
    started = time.monotonic();timed_out = False
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        child = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=out, stderr=err, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True;child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill();child.wait(timeout=3)
        finally:
            if child.poll() is None:
                child.kill();child.wait(timeout=3)
        # Raw stdout/stderr are never published; only our validated result schema.
        out.seek(0);lines = out.read(262144).decode('utf-8', errors='replace').splitlines()
    worker = None;snapshots = []
    for line in lines:
        try:
            value = json.loads(line)
            if value.get('kind') == 'ai-auth-result':
                worker = value
            elif value.get('kind') == 'ai-auth-threads':
                snapshots.append(value['threads'])
        except (ValueError, AttributeError, KeyError):
            continue
    return {'exitCode': child.returncode, 'timedOut': timed_out, 'childStopped': child.poll() is not None,
            'durationSeconds': round(time.monotonic() - started, 3), 'worker': worker, 'threadSnapshots': snapshots[-3:]}


class QuietOutput(io.TextIOBase):
    def write(self, value):
        return len(value)


class SafeResult(unittest.TestResult):
    def __init__(self):
        super().__init__();self.successes = []

    def entry(self, test, error=None):
        identity = test.id()
        if not re.fullmatch(r'[A-Za-z0-9_.]+', identity):
            identity = 'synthetic_test'
        return {'test': identity, **({'exceptionType': type(error[1]).__name__} if error else {})}

    def addSuccess(self, test):
        self.successes.append(self.entry(test))

    def addError(self, test, err):
        self.errors.append(self.entry(test, err))

    def addFailure(self, test, err):
        self.failures.append(self.entry(test, err))

    def addSubTest(self, test, subtest, err):
        if err:
            (self.failures if issubclass(err[0], test.failureException) else self.errors).append(self.entry(test, err))

    def addSkip(self, test, reason):
        self.skipped.append(self.entry(test))


def worker():
    output = sys.stdout
    def emit(value):
        output.write(json.dumps(value) + '\n');output.flush()
    done = threading.Event()
    def watch():
        while not done.wait(5):
            emit({'kind': 'ai-auth-threads', 'threads': diagnostic_snapshot()})
    watcher = threading.Thread(target=watch, daemon=True, name='synthetic-test-watchdog');watcher.start()
    original_connect = socket.socket.connect
    def loopback_only(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6) and (not isinstance(address, tuple) or address[0] not in ('127.0.0.1', '::1')):
            raise RuntimeError('Synthetic AI tests refuse non-loopback connections')
        return original_connect(sock, address)
    result = SafeResult();failure = None
    sys.path.insert(0, str(ROOT));sys.path.insert(0, str(ROOT / 'Ai-System/tests'))
    try:
        # The application import helper bypasses operator dotenv loading only.
        # Real authentication guards, schemas and handlers remain active.
        with patch('sys.stdout', QuietOutput()), patch('sys.stderr', QuietOutput()), patch.object(socket.socket, 'connect', loopback_only):
            from ai_test_support import test_app
            main = test_app()
            suite = unittest.defaultTestLoader.discover(str(ROOT / 'Ai-System/tests'))
            suite.run(result)
            if main.ModelLoader().loaded or main.ModelLoader().rf_model is not None:
                raise RuntimeError('Clinical model activation is not allowed in this suite')
    except BaseException as error:
        failure = type(error).__name__
    finally:
        done.set();watcher.join(timeout=2)
    passed = (failure is None and result.wasSuccessful() and result.testsRun > 0 and not result.skipped
              and not result.expectedFailures and not result.unexpectedSuccesses)
    emit({'kind': 'ai-auth-result', 'passed': passed, 'testsRun': result.testsRun,
          'successes': result.successes, 'failures': result.failures, 'errors': result.errors,
          'skipped': result.skipped, 'failureType': failure, 'versions': versions(),
          'routeCount': len(getattr(sys.modules.get('ai_test_support'), 'CASES', {})),
          'externalConnectionsAllowed': False, 'clinicalMlEnabled': False})
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout-seconds', type=int, default=90)
    parser.add_argument('--output', type=Path, default=ROOT / '.cache/quality/security-phase9-ai-auth.json')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker()
    if not 1 <= args.timeout_seconds <= 180:
        parser.error('Timeout must be between 1 and 180 seconds')
    try:
        run = run_owned([sys.executable, '-u', str(Path(__file__).resolve()), '--worker'], args.timeout_seconds, isolated_environment())
        passed = run['exitCode'] == 0 and not run['timedOut'] and run['childStopped'] and bool(run['worker'] and run['worker'].get('passed'))
    except OSError:
        run = {'exitCode': None, 'timedOut': False, 'childStopped': True, 'worker': None,
               'failureType': 'ProcessUnavailable', 'threadSnapshots': []};passed = False
    report = {'schemaVersion': 1, 'checkedAt': datetime.now(timezone.utc).isoformat(), 'passed': passed,
              'scope': 'Bounded synthetic real AI app ASGI/loopback tests; no Firebase, clinical ML, actual secrets or provider traffic',
              'versions': versions(), **run}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': passed, 'timedOut': run['timedOut'], 'childStopped': run['childStopped'],
                      'testsRun': (run.get('worker') or {}).get('testsRun', 0)}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
