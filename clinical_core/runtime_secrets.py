"""Shared deployment secret-file support; do not expose file contents."""
import os
import io
import stat
from pathlib import Path


class EnvironmentFileError(RuntimeError):
    """Stable, safe reason codes; never retain a path or configuration value."""
    def __init__(self, code):
        self.code = code
        super().__init__('External environment file could not be loaded: ' + code)


def external_environment_values(pointer):
    from dotenv import dotenv_values
    path = Path(pointer)
    if not path.is_absolute():
        raise EnvironmentFileError('ENV_FILE_NOT_ABSOLUTE')
    try:
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            raise EnvironmentFileError('ENV_FILE_NOT_REGULAR')
        if info.st_size > 64 * 1024:
            raise EnvironmentFileError('ENV_FILE_TOO_LARGE')
        with path.open('rb') as stream:
            raw = stream.read(64 * 1024 + 1)
        if len(raw) > 64 * 1024:
            raise EnvironmentFileError('ENV_FILE_TOO_LARGE')
        values = {k: v for k, v in dotenv_values(stream=io.StringIO(raw.decode('utf-8-sig'))).items() if isinstance(v, str)}
    except FileNotFoundError:
        raise EnvironmentFileError('ENV_FILE_MISSING') from None
    except PermissionError:
        raise EnvironmentFileError('ENV_FILE_ACCESS_DENIED') from None
    except UnicodeError:
        raise EnvironmentFileError('ENV_FILE_ENCODING') from None
    except OSError:
        raise EnvironmentFileError('ENV_FILE_IO_ERROR') from None
    if values.get('NEXUS_ENV_FILE'):
        raise EnvironmentFileError('ENV_FILE_NESTED_POINTER')
    return values


def local_environment_values(service_dir, use_process_pointer=True):
    """Read service configuration and one explicit external file without logging it."""
    from dotenv import dotenv_values
    service_dir = Path(service_dir)
    values = {}
    for path in (service_dir.parent / '.env', service_dir / '.env'):
        values.update({k: v for k, v in dotenv_values(path).items() if isinstance(v, str)})
    pointer = (os.environ.get('NEXUS_ENV_FILE') if use_process_pointer else None) or values.get('NEXUS_ENV_FILE')
    if pointer:
        values.update(external_environment_values(pointer))
    return values

def load_local_environment(service_dir):
    """Environment variables set by the operator always take precedence."""
    apply_environment_values(local_environment_values(service_dir))

def apply_environment_values(values):
    explicit = set(os.environ)
    for key, value in values.items():
        # Inline/file alternatives represent one setting. Do not load a file
        # over an explicitly supplied inline secret (including an empty value).
        alternative = key[:-5] if key.endswith('_FILE') else key + '_FILE'
        if alternative in explicit:
            continue
        os.environ.setdefault(key, value)

def environment_file_values(path):
    """Resolve an explicit operator --env-file, including the migration pointer."""
    from dotenv import dotenv_values
    path = Path(path)
    values = {k: v for k, v in dotenv_values(path).items() if isinstance(v, str)}
    pointer = os.environ.get('NEXUS_ENV_FILE') or values.get('NEXUS_ENV_FILE')
    if pointer:
        values.update(external_environment_values(pointer))
    return values

def load_environment_file(path):
    apply_environment_values(environment_file_values(path))

def load_ai_environment(service_dir):
    """Load local AI configuration; share only the gateway secret in development."""
    service_dir = Path(service_dir)
    # Only the AI's explicit environment is loaded wholesale. The gateway's
    # external file may also contain payment/Firebase credentials: never copy it.
    apply_environment_values(local_environment_values(service_dir, use_process_pointer=False))
    if os.getenv('APP_ENV', 'development') == 'development' and not (
        os.getenv('INTERNAL_AI_SECRET') or os.getenv('INTERNAL_AI_SECRET_FILE')
    ):
        gateway = local_environment_values(service_dir.parent / 'backend-api')
        for key in ('INTERNAL_AI_SECRET', 'INTERNAL_AI_SECRET_FILE'):
            if gateway.get(key): os.environ[key] = gateway[key]

def internal_secret():
    path = os.getenv('INTERNAL_AI_SECRET_FILE')
    value = Path(path).read_text(encoding='utf-8').strip() if path else os.getenv('INTERNAL_AI_SECRET', '')
    if os.getenv('APP_ENV') == 'production' and len(value) < 32:
        raise RuntimeError('Production internal AI secret must contain at least 32 characters')
    return value
