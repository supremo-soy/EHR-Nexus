"""Server-side selection for diagnostic suggestions."""
from functools import lru_cache
from importlib import import_module
import os


def selected_engine():
    default = 'codex' if os.getenv('APP_ENV') == 'development' else 'original'
    selection = os.getenv('EHR_DIAGNOSTIC_ENGINE', default).strip().lower()
    if selection not in ('codex', 'original'):
        raise ValueError('EHR_DIAGNOSTIC_ENGINE must be codex or original')
    return selection


@lru_cache(maxsize=2)
def _engine_package(selection):
    name = 'Codex-AI.clinical_core' if selection == 'codex' else 'clinical_core'
    return import_module(name)


def active_identity():
    selection = selected_engine()
    package = _engine_package(selection)
    if selection == 'codex':
        policy = import_module(f'{package.__name__}.evidence_engine').load_knowledge()
    else:
        policy = import_module(f'{package.__name__}.evidence_engine').load_knowledge()
    return package.ENGINE_VERSION, policy['hash']


def matches_active_engine(provenance):
    version, policy_hash = active_identity()
    return (isinstance(provenance, dict) and provenance.get('engineVersion') == version
            and provenance.get('rankingPolicyHash') == policy_hash)


def codex_correlator():
    package = _engine_package('codex')
    return import_module(f'{package.__name__}.correlator')
