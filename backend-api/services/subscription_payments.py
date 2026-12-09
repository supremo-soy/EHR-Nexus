"""Clinic subscription checkout in PayMongo test mode.

A subscription changes only after PayMongo confirms one matching test payment, read back with this merchant's key.
"""
import hashlib
from datetime import datetime, timedelta, timezone
from uuid import UUID
from services import clinic_registration as registration
from services import paymongo_checkout as provider
from services import subscriptions as plans
from services.appointment_billing import instant, now, reference
from services.audit_events import event
from services.clinical_contract import ClinicalError, atomic, object_payload, read
from services.operations import bounded_rows
from services.payment_setup import checkout_ready

def receipt_response(db, payment_id, clinic_id=None):
    """PDF receipt of one subscription payment. clinic_id limits it to that clinic (None: EHR Nexus administrator)."""
    from io import BytesIO
    from flask import send_file
    from reportlab.pdfgen.canvas import Canvas
    from services.clinical_contract import CLINIC_TZ
    row = db.collection(PAYMENTS).document(reference(payment_id, 'payment')).get().to_dict() or {}
    if not row or (clinic_id is not None and row.get('clinicId') != clinic_id):
        raise ClinicalError('Receipt unavailable', 404)
    output = BytesIO()
    pdf = Canvas(output)
    pdf.setTitle('EHR Nexus subscription receipt')
    pdf.setFont('Helvetica-Bold', 18)
    pdf.drawString(48, 780, 'EHR Nexus | Subscription payment receipt')
    pdf.setFont('Helvetica', 11)
    lines = [row['clinicName'], f"Plan: {row['plan'].title()} ({row['interval']})",
             f"Total paid: {row['currency']} {row['amountMinor']/100:,.2f}",
             f"Paid on: {instant(row['paidAt']).astimezone(CLINIC_TZ):%Y-%m-%d %H:%M} (Asia/Manila)",
             f"PayMongo reference: {payment_id}"]
    if row.get('mode') == 'sandbox':
        lines.append('Test payment: no money was transferred.')
    for i, line in enumerate(lines):
        pdf.drawString(48, 738-i*24, line)
    pdf.save()
    output.seek(0)
    response = send_file(output, mimetype='application/pdf', as_attachment=True, download_name=f'subscription-{payment_id}.pdf')
    response.cache_control.no_store = True
    return response


ATTEMPTS = 'subscription_payment_attempts'
PAYMENTS = 'subscription_payments'
OPEN = ('creating', 'unconfirmed', 'ready')


def overview(db, actor):
    key, clinic = registration.admin_clinic(db, actor)
    row = plans.record(db, key)
    rules = plans.catalog()
    payments = [{'id': snap.id, **{field: snap.to_dict().get(field) for field in ('plan', 'interval', 'amountMinor', 'paidAt', 'periodEnd')}}
                for snap in bounded_rows(db.collection(PAYMENTS).where('clinicId', '==', key))]
    payments.sort(key=lambda item: str(item['paidAt']), reverse=True)
    waiting = any(snap.to_dict().get('state') in OPEN and snap.to_dict().get('sessionId')
                  for snap in bounded_rows(db.collection(ATTEMPTS).where('clinicId', '==', key)))
    return {**plans.view(db, key, clinic['name'], row), 'usage': plans.usage(db, key, row) if row else None,
            'seats': plans.seats(db, key, clinic['name']), 'plans': list(rules['plans'].values()), 'trialDays': rules['trialDays'],
            'graceDays': rules['graceDays'], 'payments': payments[:24], 'paymentWaiting': waiting, 'checkoutAvailable': checkout_ready(), 'mode': 'sandbox'}


def start_checkout(db, actor, payload):
    data = object_payload(payload, {'plan', 'interval', 'idempotencyKey'})
    try:
        UUID(data.get('idempotencyKey', ''))
    except (ValueError, TypeError, AttributeError):
        raise ClinicalError('A UUID idempotency key is required')
    amount = plans.price(data.get('plan'), data.get('interval'))
    if not checkout_ready():
        raise ClinicalError('Test checkout is not configured. No payment was collected.', 503)
    key, clinic = registration.admin_clinic(db, actor)
    limits = plans.catalog()['plans'][data['plan']]
    for field, used in plans.seats(db, key, clinic['name']).items():
        if used > limits[field]:
            raise ClinicalError(f"Your clinic has {used} {field} and the {limits['label']} plan allows {limits[field]}. Deactivate accounts or cancel invitations first.", 409)
    # An unpaid checkout for the same choice is reused instead of opening a second one.
    for snap in bounded_rows(db.collection(ATTEMPTS).where('clinicId', '==', key)):
        row = snap.to_dict()
        if (row.get('state') == 'ready' and row['plan'] == data['plan'] and row['interval'] == data['interval'] and row['amountMinor'] == amount
                and instant(row['createdAt']) > now() - timedelta(hours=12) and provider.checkout_url(row.get('checkoutUrl'))):
            try:
                session = provider.get_checkout(row['sessionId'])
            except ClinicalError:
                continue
            if session['attributes'].get('status') == 'active' and not session['attributes'].get('payments'):
                return {'attemptId': snap.id, 'checkoutUrl': row['checkoutUrl'], 'mode': 'sandbox'}
    attempt_id = hashlib.sha256(f"subscription:{key}:{data['idempotencyKey']}".encode()).hexdigest()
    ref = db.collection(ATTEMPTS).document(attempt_id)

    def reserve(tx):
        own, _ = registration.admin_clinic(db, actor, tx)
        snap = read(ref, tx)
        if own != key:
            raise ClinicalError('Clinic administrator access changed. Sign in again.', 403)
        if snap.exists:
            old = snap.to_dict()
            if old['plan'] != data['plan'] or old['interval'] != data['interval']:
                raise ClinicalError('This request was already used for another plan. Reload and choose again.', 409)
            return old, False
        row = {'clinicId': key, 'clinicName': clinic['name'], 'plan': data['plan'], 'interval': data['interval'], 'amountMinor': amount,
               'currency': 'PHP', 'state': 'creating', 'mode': 'sandbox', 'ownerId': actor['uid'], 'createdAt': now().isoformat()}
        tx.create(ref, row)
        return row, True
    attempt, fresh = atomic(db, reserve)

    def save(changes):
        def write(tx):
            current = read(ref, tx).to_dict()
            if current.get('sessionId') not in (None, changes.get('sessionId', current.get('sessionId'))):
                raise ClinicalError('Checkout reference conflict', 409)
            if current['state'] == 'paid':
                return current
            tx.update(ref, changes)
            return {**current, **changes}
        return atomic(db, write)
    if fresh or attempt['state'] == 'unconfirmed' and attempt.get('sessionId'):
        try:
            if fresh:
                label = f"{limits['label']} plan, {'1 year' if data['interval'] == 'yearly' else '1 month'}"
                created = provider.create_session(attempt_id, 'EHR Nexus clinic subscription. Test payment only; no real charges.',
                                                  'EHR Nexus - ' + label, amount, 'PHP', '/clinic/subscription')
                # Saved before the full read, so a retry never creates a second checkout.
                attempt = save({'sessionId': provider.session_id(created['id']), 'state': 'unconfirmed'})
            session = provider.get_checkout(attempt['sessionId'])
            attrs = session['attributes']
            if (session.get('id') != attempt['sessionId'] or attrs.get('livemode') is not False or attrs.get('reference_number') != attempt_id
                    or attrs.get('status') != 'active' or not provider.checkout_url(attrs.get('checkout_url'))):
                raise ClinicalError('Checkout response requires checking', 502)
            attempt = save({'checkoutUrl': attrs['checkout_url'], 'state': 'ready'})
        except Exception:
            atomic(db, lambda tx: tx.update(ref, {'state': 'unconfirmed'}) if read(ref, tx).to_dict()['state'] == 'creating' else None)
            raise ClinicalError('Checkout could not be confirmed. No plan was changed. Check the payment before trying again.', 502) from None
    if attempt['state'] != 'ready' or not provider.checkout_url(attempt.get('checkoutUrl')):
        raise ClinicalError('This checkout was already used. Refresh the subscription before paying again.', 409)
    return {'attemptId': attempt_id, 'checkoutUrl': attempt['checkoutUrl'], 'mode': 'sandbox'}


def apply_session(db, session, event_key):
    """Apply a session that was just read from PayMongo. None when it is not a subscription checkout."""
    checkout_id = provider.session_id(session.get('id'))
    attrs = session['attributes']
    attempt_id = attrs.get('reference_number')
    if not isinstance(attempt_id, str) or len(attempt_id) != 64 or any(char not in '0123456789abcdef' for char in attempt_id):
        return None
    ref = db.collection(ATTEMPTS).document(attempt_id)
    event_ref = db.collection('subscription_payment_events').document(event_key)

    def apply(tx):
        snap = read(ref, tx)
        if not snap.exists:
            return None
        if read(event_ref, tx).exists:
            return {'duplicate': True}
        attempt = snap.to_dict()
        paid = [item for item in attrs.get('payments', []) if item.get('attributes', {}).get('status') == 'paid']
        if len(paid) != 1:
            raise ClinicalError('Provider has not verified one successful payment', 409)
        values = paid[0]['attributes']
        payment_id = reference(paid[0].get('id'), 'provider payment')
        ledger_ref = db.collection(PAYMENTS).document(payment_id)
        ledger = read(ledger_ref, tx)
        appointment = read(db.collection('appointment_payments').document(payment_id), tx)
        subscription_ref = plans.subscription_ref(db, attempt['clinicId'])
        row = read(subscription_ref, tx).to_dict()
        if ledger.exists:
            if ledger.to_dict().get('attemptId') != attempt_id:
                raise ClinicalError('Provider payment was already assigned', 409)
            return {'duplicate': True}
        if (appointment.exists or attempt.get('mode') != 'sandbox' or attrs.get('livemode') is not False or values.get('livemode') is not False
                or (attempt.get('sessionId') and attempt['sessionId'] != checkout_id)
                or type(values.get('amount')) is not int or values['amount'] != attempt['amountMinor'] or values.get('currency') != attempt['currency']
                or values.get('source', {}).get('type') not in ('gcash', 'paymaya', 'card')):
            raise ClinicalError('Payment does not match the chosen plan', 409)
        changes = plans.paid_period(row, attempt['plan'], attempt['interval'])
        paid_at = values.get('paid_at')
        paid_at = datetime.fromtimestamp(paid_at, timezone.utc).isoformat() if type(paid_at) in (int, float) else now().isoformat()
        tx.set(subscription_ref, changes)
        tx.create(ledger_ref, {'clinicId': attempt['clinicId'], 'clinicName': attempt['clinicName'], 'attemptId': attempt_id, 'plan': attempt['plan'],
                               'interval': attempt['interval'], 'amountMinor': values['amount'], 'currency': values['currency'], 'paidAt': paid_at,
                               'periodEnd': changes['periodEnd'], 'mode': 'sandbox'})
        tx.update(ref, {'state': 'paid', 'sessionId': checkout_id, 'paymentId': payment_id})
        tx.create(event_ref, {'attemptId': attempt_id, 'at': now().isoformat()})
        tx.create(db.collection('auditLogs').document(), event({'uid': attempt['ownerId'], 'role': 'ClinicAdmin'}, 'SUBSCRIPTION_PAID', [subscription_ref.path], attempt['plan']))
        return {'subscription': changes['plan']}
    return atomic(db, apply)


def settle(db, attempt_id, row):
    """Read one checkout back from PayMongo. Returns True when it was paid."""
    session = provider.get_checkout(row['sessionId'])
    if session.get('id') != row['sessionId'] or session['attributes'].get('reference_number') != attempt_id:
        raise ClinicalError('Provider details do not match this checkout', 409)
    paid = [item for item in session['attributes'].get('payments', []) if item.get('attributes', {}).get('status') == 'paid']
    if paid:
        apply_session(db, session, hashlib.sha256(f"check:{attempt_id}:{paid[0].get('id')}".encode()).hexdigest())
        return True
    if session['attributes'].get('status') == 'expired':
        ref = db.collection(ATTEMPTS).document(attempt_id)
        def expire(tx):
            if (read(ref, tx).to_dict() or {}).get('state') in OPEN:
                tx.update(ref, {'state': 'expired'})
        atomic(db, expire)
    return False


def check_payment(db, actor, payload):
    data = object_payload(payload, {'attemptId'})
    key, _ = registration.admin_clinic(db, actor)
    requested = data.get('attemptId')
    if requested is not None:
        if (not isinstance(requested, str) or len(requested) != 64
                or any(char not in '0123456789abcdef' for char in requested)):
            raise ClinicalError('Invalid subscription checkout reference')
        row = db.collection(ATTEMPTS).document(requested).get().to_dict()
        if not row or row.get('clinicId') != key:
            raise ClinicalError('Subscription checkout not found', 404)
        rows = [(requested, row)]
    else:
        rows = [(snap.id, snap.to_dict()) for snap in bounded_rows(db.collection(ATTEMPTS).where('clinicId', '==', key))]
        rows.sort(key=lambda item: item[1].get('createdAt', ''), reverse=True)
    pending = [(attempt_id, row) for attempt_id, row in rows if row.get('state') in OPEN and row.get('sessionId')][:5]
    if pending and not checkout_ready():
        raise ClinicalError('Test checkout is not configured.', 503)
    found = False
    for attempt_id, row in pending:
        found = settle(db, attempt_id, row) or found

    result = overview(db, actor)
    if requested or (rows and not result['paymentWaiting'] and not found):
        # Read the latest state because a webhook may have settled it during the check.
        current = db.collection(ATTEMPTS).document(requested or rows[0][0]).get().to_dict() or {}
        state = current.get('state')
        found = state == 'paid'
        if requested:
            result['checkoutState'] = 'paid' if found else 'pending' if state in OPEN and current.get('sessionId') else 'closed'
    return {**result, 'paymentFound': found}


def recover_pending(db, limit=25):
    """Daily check of unpaid checkouts, in case a payment callback was lost."""
    if not checkout_ready():
        return 0
    found = 0
    for snap in db.collection(ATTEMPTS).where('state', '==', 'ready').limit(limit).stream():
        try:
            if settle(db, snap.id, snap.to_dict()):
                found += 1
            elif instant(snap.to_dict()['createdAt']) < now() - timedelta(days=3):
                db.collection(ATTEMPTS).document(snap.id).update({'state': 'abandoned'})
        except ClinicalError:
            continue  # checked again tomorrow
    return found
