"""Test-only hosted checkout transport; secrets and clinical data stay server-side."""
import base64
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
from services.clinical_contract import ClinicalError
from services.payment_setup import checkout_ready, payment_secret


def checkout_url(value):
    try:
        parsed = urlparse(value)
        return bool(parsed.scheme == 'https' and parsed.hostname == 'checkout.paymongo.com'
                    and not parsed.username and not parsed.password and parsed.port in (None, 443))
    except (ValueError, TypeError):
        return False


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def provider_request(method, path, body=None, idempotency_key=None):
    if not checkout_ready():
        raise ClinicalError('Sandbox checkout is not configured. No payment was collected.', 503)
    if not re.fullmatch(r'/v2/checkout_sessions|/v1/checkout_sessions/cs_[A-Za-z0-9_-]+(?:/expire)?|/v1/refunds(?:/ref_[A-Za-z0-9_-]+)?|/v1/payments/pay_[A-Za-z0-9_-]+', path):
        raise ClinicalError('Invalid provider operation')
    key = payment_secret('PAYMONGO_SECRET_KEY')
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json',
               'Authorization': 'Basic ' + base64.b64encode((key + ':').encode()).decode()}
    if idempotency_key:
        headers['Idempotency-Key'] = idempotency_key
    req = Request('https://api.paymongo.com' + path, method=method,
                  data=json.dumps(body).encode() if body is not None else None,
                  headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as response:
            resource = json.loads(response.read(1024 * 1024))['data']
        expected = 'refund' if '/refunds' in path else 'payment' if '/payments/' in path else 'checkout_session'
        if resource.get('type') != expected or resource.get('attributes', {}).get('livemode') is not False:
            raise ValueError('Unexpected provider mode')
        return resource
    except HTTPError as error:
        # Do not expose response bodies or credential-bearing request objects.
        raise ClinicalError('Provider did not confirm this checkout operation.', 502 if error.code != 400 else 409) from None
    except Exception:
        raise ClinicalError('Provider response is unconfirmed. Do not create another checkout.', 502) from None


def create_checkout(attempt_id, quote):
    return create_session(attempt_id, 'EHR Nexus consultation fee. Test payment only; no real charges.', 'EHR Nexus - Consultation',
                          quote['amountMinor'], quote['currency'], '/patient/appointments')


def create_session(attempt_id, description, item, amount_minor, currency, return_path):
    origin = os.getenv('PAYMENTS_RETURN_ORIGIN', '').rstrip('/')
    return provider_request('POST', '/v2/checkout_sessions', {'data': {'attributes': {
        'reference_number': attempt_id,
        'description': description,
        'show_description': True,
        'line_items': [{'name': item, 'amount': amount_minor, 'currency': currency, 'quantity': 1}],
        'payment_method_types': ['gcash', 'paymaya', 'card'],
        'success_url': origin + return_path + '?checkout=returned',
        'cancel_url': origin + return_path + '?checkout=cancelled',
        'send_email_receipt': False, 'pass_on_fees': False,
    }}})


def session_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'cs_[A-Za-z0-9_-]{1,200}', value):
        raise ClinicalError('Invalid checkout reference')
    return value


def get_checkout(value):
    return provider_request('GET', '/v1/checkout_sessions/' + session_id(value))


def expire_checkout(value):
    return provider_request('POST', '/v1/checkout_sessions/' + session_id(value) + '/expire', {})


def refund_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'ref_[A-Za-z0-9_-]{1,200}', value):
        raise ClinicalError('Invalid refund reference')
    return value


def create_refund(command):
    return provider_request('POST', '/v1/refunds', {'data': {'attributes': {
        'amount': command['amountMinor'], 'payment_id': command['paymentId'],
        'reason': 'others', 'notes': 'EHR sandbox refund ' + command['id'],
    }}}, idempotency_key=command['id'])


def get_refund(value):
    return provider_request('GET', '/v1/refunds/' + refund_id(value))


def get_payment(value):
    if not isinstance(value, str) or not re.fullmatch(r'pay_[A-Za-z0-9_-]{1,200}', value):
        raise ClinicalError('Invalid payment reference')
    return provider_request('GET', '/v1/payments/' + value)
