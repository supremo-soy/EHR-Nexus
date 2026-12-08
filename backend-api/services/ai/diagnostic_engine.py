"""Server-side selection for diagnostic suggestions."""
from functools import lru_cache
from importlib import import_module
import logging
import os


def selected_engine():
    # Codex-AI is the research engine: development, or a local launch that names no environment.
    app_env = os.getenv('APP_ENV')
    local = app_env == 'development' or (app_env is None and os.getenv('NEXUS_LOCAL_LAUNCH') == '1')
    default = 'codex' if local else 'original'
    selection = os.getenv('EHR_DIAGNOSTIC_ENGINE', default).strip().lower()
    if selection not in ('codex', 'original'):
        raise ValueError('EHR_DIAGNOSTIC_ENGINE must be codex or original')
    if selection == 'codex' and not codex_available():
        return 'original'  # The Codex-AI folder is local research work; a checkout without it uses the original engine.
    return selection


@lru_cache(maxsize=1)
def codex_available():
    try:
        import_module('Codex-AI.clinical_core')
        return True
    except ImportError:
        logging.getLogger(__name__).warning('Codex-AI engine is not installed; using the original diagnostic engine')
        return False


@lru_cache(maxsize=2)
def _engine_package(selection):
    name = 'Codex-AI.clinical_core' if selection == 'codex' else 'clinical_core'
    return import_module(name)


def active_identity():
    selection = selected_engine()
    package = _engine_package(selection)
    policy = import_module(f'{package.__name__}.evidence_engine').load_knowledge()
    return package.ENGINE_VERSION, policy['hash']


def matches_active_engine(provenance):
    version, policy_hash = active_identity()
    return (isinstance(provenance, dict) and provenance.get('engineVersion') == version
            and provenance.get('rankingPolicyHash') == policy_hash)


def codex_correlator():
    package = _engine_package('codex')
    return import_module(f'{package.__name__}.correlator')
