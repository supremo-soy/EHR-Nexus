"""
Launcher script for EHR NEXUS AI Microservice on Port 5001.
"""

import sys
import os
import json
from datetime import datetime, timezone
from pathlib import Path

# Ensure current directory is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from clinical_core.runtime_secrets import load_ai_environment, internal_secret


def record_check(passed, stage, code=None, error=None):
    """Preflight evidence contains status only; never secret values or paths."""
    if '--check' not in sys.argv:
        return
    report = {'schemaVersion': 1, 'checkedAt': datetime.now(timezone.utc).isoformat(),
              'passed': passed, 'stage': stage, 'code': code,
              'errorType': type(error).__name__ if error else None,
              'windowsError': getattr(error, 'winerror', None) if error else None,
              'processId': os.getpid(), 'environmentPointerConfigured': bool(os.getenv('NEXUS_ENV_FILE')),
              'internalSecretFileConfigured': bool(os.getenv('INTERNAL_AI_SECRET_FILE')),
              'secretsPrinted': False}
    folder = Path(__file__).resolve().parent.parent / '.cache' / 'startup'
    try:
        folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(report, indent=2) + '\n'
        (folder / 'ai-last-check.json').write_text(text, encoding='utf-8')
        if not passed:
            (folder / 'ai-last-failure.json').write_text(text, encoding='utf-8')
    except OSError:
        print('Startup diagnostic could not be saved; use the reason code shown in this window.')


stage = 'environment-file'
try:
    load_ai_environment(Path(__file__).resolve().parent)
    stage = 'internal-secret-file'
    secret_configured = bool(internal_secret())
except (OSError, RuntimeError, UnicodeError) as error:
    code = getattr(error, 'code', None)
    if not code:
        suffix = 'MISSING' if isinstance(error, FileNotFoundError) else 'ACCESS_DENIED' if isinstance(error, PermissionError) else 'INVALID'
        code = ('AI_SECRET_FILE_' if stage == 'internal-secret-file' else 'LOCAL_ENV_FILE_') + suffix
    record_check(False, stage, code, error)
    print('AI configuration check failed: ' + code)
    print('Check backend-api/.env and its external-file permissions. For direct Python startup, also check NEXUS_ENV_FILE in this terminal.')
    print('Safe diagnostic: .cache/startup/ai-last-failure.json')
    sys.exit(2)

import uvicorn

if __name__ == "__main__":
    if '--check' in sys.argv:
        import main
        if not secret_configured:
            record_check(False, 'internal-secret-file', 'AI_SECRET_NOT_CONFIGURED')
            print('AI startup check failed: configure the shared internal AI secret.')
            sys.exit(2)
        record_check(True, 'complete')
        print('AI startup check passed: imports and internal authentication are configured.')
        sys.exit(0)
    print("=" * 60)
    print("Starting EHR NEXUS AI Microservice on http://127.0.0.1:5001")
    print("Interactive Swagger API Docs available at http://127.0.0.1:5001/docs")
    print("=" * 60)
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=5001,
        reload=os.getenv('APP_ENV', 'development') == 'development',
        access_log=False,
        log_level="info"
    )
