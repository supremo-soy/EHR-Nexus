"""Shared deployment secret-file support; do not expose file contents."""
import os
from pathlib import Path

def load_ai_environment(service_dir):
    """Load local AI configuration; share only the gateway secret in development."""
    from dotenv import load_dotenv, dotenv_values
    service_dir = Path(service_dir)
    load_dotenv(service_dir / '.env')
    load_dotenv(service_dir.parent / '.env')
    if os.getenv('APP_ENV', 'development') == 'development' and not (
        os.getenv('INTERNAL_AI_SECRET') or os.getenv('INTERNAL_AI_SECRET_FILE')
    ):
        gateway = dotenv_values(service_dir.parent / 'backend-api' / '.env')
        for key in ('INTERNAL_AI_SECRET', 'INTERNAL_AI_SECRET_FILE'):
            if gateway.get(key): os.environ[key] = gateway[key]

def internal_secret():
    path = os.getenv('INTERNAL_AI_SECRET_FILE')
    value = Path(path).read_text(encoding='utf-8').strip() if path else os.getenv('INTERNAL_AI_SECRET', '')
    if os.getenv('APP_ENV') == 'production' and len(value) < 32:
        raise RuntimeError('Production internal AI secret must contain at least 32 characters')
    return value
