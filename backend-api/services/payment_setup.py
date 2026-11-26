"""Sandbox policy and configuration guards. Live collection stays disabled."""
import json
import os
from pathlib import Path

POLICY_FILE = Path(__file__).resolve().parents[1] / 'config' / 'payments.demo.json'


def payment_secret(name, environ=None):
    env = os.environ if environ is None else environ
    value, path = env.get(name, '').strip(), env.get(name + '_FILE', '').strip()
    if value and path:
        raise RuntimeError(f'Configure {name} or its secret file, not both.')
    if path:
        try:
            if Path(path).stat().st_size > 4096: raise ValueError()
            value = Path(path).read_text(encoding='utf-8').strip()
        except (OSError, UnicodeError, ValueError):
            raise RuntimeError(f'{name} secret file could not be read.') from None
    return value


def checkout_ready():
    validate_payment_environment()
    from urllib.parse import urlparse
    origin = urlparse(os.getenv('PAYMENTS_RETURN_ORIGIN', ''))
    safe_origin = (origin.scheme == 'https' or origin.scheme == 'http' and origin.hostname in ('localhost', '127.0.0.1'))
    return bool(os.getenv('PAYMENTS_SANDBOX_ENABLED') == 'true'
                and payment_secret('PAYMONGO_SECRET_KEY')
                and payment_secret('PAYMONGO_WEBHOOK_SECRET')
                and safe_origin and origin.netloc and origin.path in ('', '/')
                and not origin.username and not origin.password and not origin.query and not origin.fragment)


def validate_payment_environment(environ=None):
    env = os.environ if environ is None else environ
    if env.get('PAYMENTS_MODE', 'sandbox') != 'sandbox':
        raise RuntimeError('Only PAYMENTS_MODE=sandbox is supported in this release.')
    for variable, prefix in (('PAYMONGO_SECRET_KEY', 'sk_test_'), ('PAYMONGO_PUBLIC_KEY', 'pk_test_')):
        value = payment_secret(variable, env)
        if value and (not value.startswith(prefix) or len(value) <= len(prefix)):
            raise RuntimeError(f'{variable} must be a PayMongo test key. Live payments are disabled.')
    if env.get('APP_ENV') == 'production' and env.get('PAYMENTS_SANDBOX_ENABLED') == 'true':
        from urllib.parse import urlsplit
        for name in ('PAYMENTS_RETURN_ORIGIN', 'PAYMENTS_WEBHOOK_ORIGIN'):
            try:
                url = urlsplit(env.get(name, ''))
                valid = url.scheme == 'https' and bool(url.hostname) and not url.username and not url.password and not url.query and not url.fragment and url.path in ('', '/') and url.port in (None, 443)
            except ValueError: valid = False
            if not valid: raise RuntimeError(f'Production sandbox {name} requires an exact HTTPS origin.')


def demo_policy():
    policy = json.loads(POLICY_FILE.read_text(encoding='utf-8'))
    if (policy.get('schemaVersion') != 1 or policy.get('demo') is not True
            or policy.get('currency') != 'PHP' or not policy.get('policyVersion')
            or policy.get('paymentDue') not in ('at_booking', 'after_clinic_approval')
            or policy.get('pricing') != 'fixed_per_service'):
        raise ValueError('Invalid demo payment policy')
    services = policy.get('services', [])
    if not services or len({s.get('id') for s in services}) != len(services):
        raise ValueError('Invalid demo services')
    for service in services:
        if (type(service.get('amountMinor')) is not int or not 2000 <= service['amountMinor'] <= 10000000
                or not service.get('id') or not service.get('label') or not service.get('appointmentType')):
            raise ValueError('Invalid demo service price')
    methods = [(m.get('id'), m.get('kind')) for m in policy.get('methods', [])]
    if methods != [('gcash', 'ewallet'), ('paymaya', 'ewallet'), ('card', 'card')]:
        raise ValueError('Only simulated GCash, Maya and test cards are supported')
    for key, low, high in (('paymentDeadlineHours', 1, 168), ('cancellationNoticeDays', 0, 30),
                           ('refundPercent', 0, 100), ('noShowRefundPercent', 0, 100)):
        if type(policy.get(key)) is not int or not low <= policy[key] <= high:
            raise ValueError('Invalid demo policy rule')
    return policy


def payment_preview(doctor_id, clinic_name, service_id='consultation'):
    from datetime import datetime
    from services.clinical_contract import CLINIC_TZ
    policy = demo_policy()
    service = next((s for s in policy['services'] if s['id'] == service_id), None)
    if not service:
        raise ValueError('Unknown consultation service')
    return {
        'mode': 'sandbox', 'provider': 'paymongo', 'demo': True,
        'clinicDate': datetime.now(CLINIC_TZ).date().isoformat(),
        'checkoutAvailable': checkout_ready(), 'estimateOnly': True,
        'doctorId': doctor_id, 'clinicName': clinic_name,
        'policyVersion': policy['policyVersion'], 'currency': policy['currency'],
        'service': service, 'methods': policy['methods'],
        **{key: policy[key] for key in ('paymentDue', 'paymentDeadlineHours',
           'cancellationNoticeDays', 'refundPercent', 'noShowRefundPercent')},
    }
