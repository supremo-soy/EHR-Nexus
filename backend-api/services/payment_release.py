"""Offline live-release evidence assessment; never enables collection or reads keys."""
from pathlib import Path
import hashlib
import re

SCENARIOS = ('success', 'failure', 'abandonment', 'authentication', 'delayed_callback',
             'duplicate_callback', 'out_of_order_callback', 'invalid_signature',
             'expired_reservation', 'return_before_callback', 'resume_after_restart',
             'lost_response', 'full_refund', 'partial_refund', 'refund_failure_retry',
             'reschedule_price_change', 'late_payment', 'clinic_cancellation', 'settlement')
APPROVALS = ('merchant_and_channels', 'fees_and_policy', 'refund_authority', 'receipt_wording',
             'accounting_and_settlement_owner', 'staging_security', 'secret_rotation_and_rollback',
             'controlled_live_test_authorization')


def assessment(manifest, root):
    """Evidence uses reviewed relative paths/hashes; output contains no source contents."""
    root = Path(root).resolve()
    def evidence(value):
        if not isinstance(value, dict) or value.get('status') != 'passed' or not value.get('reviewer') or not value.get('checkedAt'):
            return False
        name, digest = value.get('evidenceFile'), value.get('sha256')
        if not isinstance(name, str) or not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest): return False
        path = (root / name).resolve()
        if not path.is_relative_to(root) or path == root or not path.is_file() or path.stat().st_size > 1024 * 1024: return False
        return hashlib.sha256(path.read_bytes()).hexdigest() == digest
    missing = []
    if manifest.get('schemaVersion') != 1: missing.append('schema')
    if not re.fullmatch('[a-f0-9]{40}', str(manifest.get('sourceRevision', ''))): missing.append('reviewed_source_revision')
    for name in ('merchantOwner', 'policyVersion'):
        if not isinstance(manifest.get(name), str) or not manifest[name].strip(): missing.append(name)
    for name in APPROVALS:
        if not evidence(manifest.get('approvals', {}).get(name)): missing.append('approval:' + name)
    for method in ('gcash', 'paymaya', 'card'):
        for scenario in SCENARIOS:
            item = manifest.get('providerAcceptance', {}).get(method, {}).get(scenario)
            # Unsupported provider simulations still need an evidenced alternative acceptance.
            if not evidence(item) or item.get('environment') != 'provider_sandbox':
                missing.append(method + ':' + scenario)
    environments = manifest.get('environments', {})
    if environments != {
        'sandbox': {'secretFileVariable':'PAYMONGO_SECRET_KEY_FILE','webhookFileVariable':'PAYMONGO_WEBHOOK_SECRET_FILE'},
        'live': {'secretFileVariable':'PAYMONGO_LIVE_SECRET_KEY_FILE','webhookFileVariable':'PAYMONGO_LIVE_WEBHOOK_SECRET_FILE'}}:
        missing.append('isolated_environment_contract')
    return {'evidenceComplete': not missing, 'missing': missing, 'livePaymentsEnabled': False,
            'releaseState': 'blocked', 'remainingReleaseSteps': [
                'Review and implement the separate live adapter and live policy against approved evidence.',
                'Deploy isolated live resources and verify HTTPS endpoints, merchant scope and mode binding.',
                'Perform the explicitly authorized controlled transaction/refund and verify bank settlement.',
                'Record clinic-owner rollout approval. Environment keys alone never enable live collection.']}
