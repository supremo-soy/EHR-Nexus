"""Standalone synthetic PayMongo smoke test. Dry-run by default; never a booking API."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys
import uuid
from urllib.request import Request, HTTPRedirectHandler
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.payment_setup import demo_policy, validate_payment_environment

ENDPOINT = 'https://api.paymongo.com/v2/checkout_sessions'


def payload():
    policy = demo_policy()
    service = next(s for s in policy['services'] if s['id'] == 'consultation')
    return {'data': {'attributes': {
        'line_items': [{'name': 'Sandbox consultation test - no real charges',
                        'amount': service['amountMinor'], 'currency': 'PHP', 'quantity': 1}],
        'payment_method_types': [m['id'] for m in policy['methods']],
        'success_url': 'http://localhost:5173/patient/appointments?testCheckout=returned',
        'cancel_url': 'http://localhost:5173/patient/appointments?testCheckout=cancelled',
        'reference_number': 'SANDBOX-' + uuid.uuid4().hex,
        'send_email_receipt': False, 'pass_on_fees': False,
    }}}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def create_session(env=None, transport=None):
    env = os.environ if env is None else env
    validate_payment_environment(env)
    key = env.get('PAYMONGO_SECRET_KEY', '').strip()
    if not key or env.get('PAYMENTS_SANDBOX_SMOKE_ENABLED') != 'true':
        raise RuntimeError('Set a backend test secret and PAYMENTS_SANDBOX_SMOKE_ENABLED=true to run the synthetic smoke test.')
    # Rebuild from trusted policy: callers cannot supply payment methods or amounts.
    body = payload()
    request = Request(ENDPOINT, data=json.dumps(body).encode(), headers={
        'Content-Type': 'application/json', 'Accept': 'application/json',
        'Authorization': 'Basic ' + base64.b64encode((key + ':').encode()).decode(),
    }, method='POST')
    if transport is None:
        from urllib.request import build_opener
        transport = build_opener(NoRedirect()).open
    try:
        with transport(request, timeout=20) as response:
            result = json.loads(response.read(1024 * 1024))['data']
        attributes = result['attributes']
        address = urlparse(attributes['checkout_url'])
        if (attributes.get('livemode') is not False or not result['id'].startswith('cs_')
                or address.scheme != 'https' or address.hostname != 'checkout.paymongo.com'
                or address.username or address.password or address.port not in (None, 443)):
            raise ValueError('Unexpected checkout response')
        return {'id': result['id'], 'checkoutUrl': attributes['checkout_url'], 'mode': 'sandbox'}
    except Exception:
        # Never log credentials, provider response bodies, or retry a possible mutation.
        raise RuntimeError('Sandbox checkout was not confirmed. Check the provider dashboard before retrying.') from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--dry-run', action='store_true')
    options.add_argument('--create', action='store_true')
    args = parser.parse_args()
    try:
        validate_payment_environment()
        body = payload()
        if args.create:
            print(json.dumps(create_session()))
        else:
            print(json.dumps({'dryRun': True, 'endpoint': ENDPOINT, 'payload': body}, indent=2))
        print('Test mode: no real charges. Use simulated wallets and provider test cards only.')
    except (RuntimeError, ValueError):
        print('Sandbox setup failed. Check test-key configuration and provider dashboard; no automatic retry.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
