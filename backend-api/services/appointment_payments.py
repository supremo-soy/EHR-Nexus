"""Durable single-session checkout, signed callbacks and conservative hold expiry."""
import hashlib
import hmac
import json
import os
import time
from uuid import UUID
from services.clinical_contract import ClinicalError, atomic, read, object_payload
from services.appointment_billing import orphaned_checkout, now, instant, reference
from services.payment_setup import checkout_ready, payment_secret
from services.scheduling import actor_clinic, require_appointment_clinic
from services import paymongo_checkout as provider


def owned_booking(db, actor, appointment_id, tx=None):
    from utils.auth import patient_ids_for
    ref = db.collection('appointments').document(reference(appointment_id, 'appointment'))
    snap = read(ref, tx)
    row = snap.to_dict() if snap.exists else {}
    if not row or actor['role'] != 'Patient' or row.get('patientId') not in patient_ids_for(actor):
        raise ClinicalError('Appointment is unavailable for this account', 403)
    return ref, row


def refresh_patient_payment(db, actor, appointment_id):
    _, booking = owned_booking(db, actor, appointment_id)
    attempt_id = booking.get('checkoutAttemptId')
    if attempt_id and booking.get('paymentStatus') != 'paid':
        attempt = db.collection('appointment_payment_attempts').document(attempt_id).get().to_dict() or {}
        session_id = attempt.get('sessionId')
        if session_id and attempt.get('appointmentId') == appointment_id:
            session = provider.get_checkout(session_id)
            attrs = session['attributes']
            if session['id'] != session_id or attrs.get('reference_number') != attempt_id:
                raise ClinicalError('Provider session does not match this booking', 409)
            if any(p.get('attributes', {}).get('status') == 'paid' for p in attrs.get('payments', [])):
                key = hashlib.sha256(('poll:' + session_id).encode()).hexdigest()
                apply_provider_session(db, session, key, 'authenticated_provider_reconciliation')
    return payment_status(db, actor, appointment_id)


def payment_status(db, actor, appointment_id):
    _, row = owned_booking(db, actor, appointment_id)
    from services.payment_operations import settlement_view
    attempt_id = row.get('checkoutAttemptId')
    attempt = db.collection('appointment_payment_attempts').document(attempt_id).get().to_dict() if attempt_id else {}
    cutoff = checkout_deadline(row) if row.get('competitiveBooking') else None
    return {'appointmentId': appointment_id, 'status': row.get('status'), 'mode': 'sandbox',
            'paymentStatus': row.get('paymentStatus', 'not_required'), 'quoteId': row.get('quoteId'),
            'feeQuote': row.get('feeQuote'), 'paymentDueAt': row.get('paymentDueAt'),
            'checkoutAvailable': checkout_ready(), 'attemptStatus': (attempt or {}).get('state'),
            'checkoutRecoverable': bool((attempt or {}).get('state') == 'unconfirmed' and (attempt or {}).get('sessionId')),
            'checkoutRetryable': orphaned_checkout(attempt),
            'changeRequiresAcceptance': row.get('changeRequiresAcceptance', False), 'payFirst': bool(row.get('payFirst')),
            'competitiveBooking': bool(row.get('competitiveBooking')), 'paymentResolution': row.get('paymentResolution'),
            'bookingCutoffPassed': bool(cutoff and now() > cutoff),
            # A competitive booking has no short payment deadline; it can be paid until the booking cutoff.
            'payBy': cutoff.isoformat() if cutoff else row.get('paymentDueAt'),
            **settlement_view(db, appointment_id, row)}


def checkout_deadline(row):
    return instant(row.get('reservationExpiresAt') if row.get('competitiveBooking') else row.get('paymentDueAt'))


def start_checkout(db, actor, payload):
    data = object_payload(payload, {'appointmentId', 'quoteId', 'idempotencyKey', 'acceptedPolicyVersion'})
    try:
        UUID(data.get('idempotencyKey', ''))
    except (ValueError, TypeError, AttributeError):
        raise ClinicalError('A UUID idempotency key is required')
    appointment_id = reference(data.get('appointmentId'), 'appointment')
    quote_id = reference(data.get('quoteId'), 'quote')
    if not checkout_ready():
        raise ClinicalError('Sandbox checkout is not configured. No payment was collected.', 503)
    attempt_id = hashlib.sha256(('sandbox:' + appointment_id + ':' + quote_id).encode()).hexdigest()
    attempt_ref = db.collection('appointment_payment_attempts').document(attempt_id)
    def reserve(tx):
        booking_ref, row = owned_booking(db, actor, appointment_id, tx)
        snap = read(attempt_ref, tx)
        previous = snap.to_dict() if snap.exists else {}
        if row.get('paymentVersion') != 1 or row.get('quoteId') != quote_id:
            raise ClinicalError('This appointment has no payable quote', 409)
        if row.get('paymentStatus') == 'paid':
            raise ClinicalError('Payment is already verified. Refresh appointments.', 409)
        deadline = checkout_deadline(row)
        if row.get('status') != 'awaiting_payment' or not deadline or now() > deadline:
            raise ClinicalError('This checkout is closed. Choose another appointment time.', 409)
        if row.get('changeRequiresAcceptance') and data.get('acceptedPolicyVersion') != row['feeQuote']['policyVersion']:
            raise ClinicalError('Accept the updated demo price and policy before checkout')
        if previous and orphaned_checkout(previous) and row.get('checkoutAttemptId') == attempt_id:
            # The earlier try never produced a payment link; start it again under the same reference.
            retried = {**previous, 'state': 'creating', 'createdAt': now().isoformat(), 'nextCheckAt': now().isoformat(),
                       'retries': previous.get('retries', 0) + 1}
            tx.set(attempt_ref, retried)
            return retried, True
        if previous:
            return previous, False
        if row.get('competitiveBooking'):
            from services.scheduling import prepare_booking
            prepare_booking(db, tx, {**row, 'status': 'confirmed'}, appointment_id)
        if row.get('checkoutAttemptId'):
            raise ClinicalError('An existing checkout requires reconciliation', 409)
        attempt = {'appointmentId': appointment_id, 'quoteId': quote_id, 'ownerId': actor['uid'],
                   'state': 'creating', 'mode': 'sandbox', 'reference': attempt_id,
                   'createdAt': now().isoformat(), 'nextCheckAt': now().isoformat(), 'feeQuote': {**row['feeQuote'], 'amountMinor': row.get('paymentDueMinor', row['feeQuote']['amountMinor'])},
                   'idempotencyHash': hashlib.sha256(data['idempotencyKey'].encode()).hexdigest()}
        tx.create(attempt_ref, attempt)
        tx.update(booking_ref, {'checkoutAttemptId': attempt_id, 'paymentStatus': 'processing', 'revision': row.get('revision', 0) + 1,
                               'changeRequiresAcceptance': False, 'acceptedPolicyVersion': row['feeQuote']['policyVersion'], 'policyAcceptedAt': now().isoformat()})
        return attempt, True
    attempt, create = atomic(db, reserve)
    if create or (attempt.get('state') == 'unconfirmed' and attempt.get('sessionId')):
        try:
            if create:
                session = provider.create_checkout(attempt_id, attempt['feeQuote'])
                session_id = provider.session_id(session['id'])
                if session['attributes'].get('livemode') is not False:
                    raise ClinicalError('Checkout response requires reconciliation', 502)
                # V2 creation returns only the URL, mode and timestamps. Save its
                # ID before reading the full resource; retries must never POST again.
                def remember(tx):
                    current = read(attempt_ref, tx).to_dict()
                    if current.get('sessionId') not in (None, session_id):
                        raise ClinicalError('Checkout reference conflict', 409)
                    saved = {'sessionId': session_id,
                             'state': 'unconfirmed' if current['state'] == 'creating' else current['state']}
                    tx.update(attempt_ref, saved)
                    return {**current, **saved}
                attempt = atomic(db, remember)
            session = provider.get_checkout(attempt['sessionId'])
            attrs = session['attributes']
            if (session.get('id') != attempt['sessionId'] or attrs.get('livemode') is not False
                    or attrs.get('reference_number') != attempt_id or attrs.get('status') != 'active'
                    or (attempt.get('state') != 'paid' and any(p.get('attributes', {}).get('status') in ('paid', 'pending', 'processing') for p in attrs.get('payments', [])))
                    or not provider.checkout_url(attrs.get('checkout_url'))):
                raise ClinicalError('Checkout response requires reconciliation', 502)
            def attach(tx):
                current = read(attempt_ref, tx).to_dict()
                if current.get('sessionId') and current['sessionId'] != session['id']:
                    raise ClinicalError('Checkout reference conflict', 409)
                updated = {**current, 'sessionId': session['id'], 'checkoutUrl': attrs['checkout_url'],
                           'state': 'ready' if current['state'] in ('creating', 'unconfirmed') else current['state']}
                tx.set(attempt_ref, updated)
                return updated
            attempt = atomic(db, attach)
        except Exception:
            def uncertain(tx):
                snap = read(attempt_ref, tx)
                current = snap.to_dict()
                if current.get('state') == 'creating':
                    tx.update(attempt_ref, {'state': 'unconfirmed'})
            atomic(db, uncertain)
            raise ClinicalError('PayMongo did not open the checkout. Nothing was charged. Try again in a moment, or contact the clinic if this keeps happening.', 502) from None
    if attempt.get('state') != 'ready' or not provider.checkout_url(attempt.get('checkoutUrl')):
        raise ClinicalError('Checkout is processing or requires reconciliation. Refresh payment status before retrying.', 409)
    return {'appointmentId': appointment_id, 'attemptId': attempt_id, 'mode': 'sandbox', 'checkoutUrl': attempt['checkoutUrl']}


def verify_signature(raw, header):
    secret = payment_secret('PAYMONGO_WEBHOOK_SECRET')
    if not secret or not checkout_ready():
        raise ClinicalError('Sandbox callback is not configured', 503)
    try:
        parts = [entry.strip().split('=', 1) for entry in header.split(',')]
        fields = dict(parts)
        if len(parts) != len(fields) or abs(time.time() - int(fields['t'])) > 300 or fields.get('li'):
            raise ValueError()
        secrets = [secret]
        previous = payment_secret('PAYMONGO_WEBHOOK_SECRET_PREVIOUS')
        until = instant(os.getenv('PAYMONGO_WEBHOOK_SECRET_PREVIOUS_UNTIL'))
        if previous and until and 0 < (until - now()).total_seconds() <= 86400:
            secrets.append(previous)
        matches = [hmac.compare_digest(hmac.new(value.encode(), fields['t'].encode() + b'.' + raw, hashlib.sha256).hexdigest(), fields.get('te', '')) for value in secrets]
        if not any(matches):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise ClinicalError('Invalid sandbox webhook signature', 401) from None


def reconcile_checkout(db, actor, payload):
    """Bind a dashboard-found session after an ambiguous POST; never declare paid."""
    if actor['role'] not in ('Secretary', 'Administrator'):
        raise ClinicalError('Payment staff access required', 403)
    data = object_payload(payload, {'appointmentId', 'sessionId'})
    ref = db.collection('appointments').document(reference(data.get('appointmentId'), 'appointment'))
    snap = ref.get()
    if not snap.exists:
        raise ClinicalError('Payment booking not found', 404)
    row = snap.to_dict()
    require_appointment_clinic(row, actor_clinic(db, actor))
    from services.clinic_registration import require_patient_reference
    require_patient_reference(db, actor, row.get('patientId'))
    attempt_id = row.get('checkoutAttemptId')
    if not attempt_id:
        raise ClinicalError('No checkout attempt exists', 404)
    session = provider.get_checkout(provider.session_id(data.get('sessionId')))
    attrs = session['attributes']
    if attrs.get('livemode') is not False or attrs.get('reference_number') != attempt_id:
        raise ClinicalError('Provider session does not match this reservation', 409)
    attempt_ref = db.collection('appointment_payment_attempts').document(attempt_id)
    def bind(tx):
        booking = read(ref, tx).to_dict() or {}
        attempt = read(attempt_ref, tx).to_dict() or {}
        require_appointment_clinic(booking, actor_clinic(db, actor, tx))
        require_patient_reference(db, actor, booking.get('patientId'), tx)
        if not attempt or booking.get('checkoutAttemptId') != attempt_id or attempt.get('sessionId') not in (None, session['id']):
            raise ClinicalError('Reconciliation reference changed', 409)
        if attempt.get('state') == 'paid':
            return
        deadline = checkout_deadline(booking)
        payable = booking.get('status') == 'awaiting_payment' and deadline and now() <= deadline
        url = attrs.get('checkout_url')
        tx.update(attempt_ref, {'sessionId': session['id'], 'state': 'ready' if payable and attrs.get('status') == 'active' and provider.checkout_url(url) else 'expiring',
                                'checkoutUrl': url if provider.checkout_url(url) else None,
                                'reconciledBy': actor['uid'], 'reconciledAt': now().isoformat()})
    atomic(db, bind)
    return {'reconciled': True, 'paymentVerified': False}


def process_webhook(db, raw, header):
    verify_signature(raw, header)
    try:
        event = json.loads(raw)['data']
        # Both documented event envelopes: classic attributes and channel event.
        details = event.get('attributes', event)
        if details.get('livemode') is not False:
            raise ValueError()
        if details.get('type') in ('refund.succeeded', 'payment.refund.updated', 'payment.refunded'):
            from services.payment_operations import apply_refund
            resource = details['data']
            if resource.get('type') == 'refund' or str(resource.get('id', '')).startswith('ref_'):
                return {'refund': apply_refund(db, provider.get_refund(resource['id']))['state']}
            # Classic payment.refunded carries a payment, not a refund resource.
            from services.payment_reconciliation import reconcile_payment_refunds
            return {'refunds': reconcile_payment_refunds(db, resource['id'])}
        if details.get('type') != 'checkout_session.payment.paid':
            return {'ignored': True}
        resource = details['data']
        checkout_id = provider.session_id(resource['id'])
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ClinicalError('Invalid sandbox payment event') from None
    # Re-fetch with this merchant's test key; signed dashboard examples cannot fabricate money.
    session = provider.get_checkout(checkout_id)
    from services.subscription_payments import apply_session
    subscription = apply_session(db, session, hashlib.sha256(raw).hexdigest())
    if subscription is not None:
        return subscription
    result = apply_provider_session(db, session, hashlib.sha256(raw).hexdigest())
    if result.get('ignored'):
        from services.payment_reconciliation import issue
        issue(db, 'unmatched:' + checkout_id, 'unmatched_event', provider_id=checkout_id)
    return result


def apply_provider_session(db, session, event_key, verification='signed_webhook_and_provider'):
    """Only callers that just retrieved this merchant's resource may settle it."""
    checkout_id = provider.session_id(session.get('id'))
    attrs = session['attributes']
    attempt_id = attrs.get('reference_number')
    if not isinstance(attempt_id, str) or len(attempt_id) != 64 or not all(c in '0123456789abcdef' for c in attempt_id):
        return {'ignored': True}
    attempt_ref = db.collection('appointment_payment_attempts').document(attempt_id)
    event_ref = db.collection('appointment_payment_events').document(event_key)
    def apply(tx):
        seen = read(event_ref, tx)
        snap = read(attempt_ref, tx)
        if seen.exists:
            return {'duplicate': True}
        if not snap.exists:
            return {'ignored': True}
        attempt = snap.to_dict()
        booking_ref = db.collection('appointments').document(attempt['appointmentId'])
        booking = read(booking_ref, tx).to_dict() or {}
        paid = [p for p in attrs.get('payments', []) if p.get('attributes', {}).get('status') == 'paid']
        if len(paid) != 1:
            raise ClinicalError('Provider has not verified one successful payment', 409)
        payment = paid[0]
        values = payment['attributes']
        payment_id = reference(payment.get('id'), 'provider payment')
        ledger_ref = db.collection('appointment_payments').document(payment_id)
        ledger = read(ledger_ref, tx)
        quote = attempt['feeQuote']
        if ledger.exists:
            if ledger.to_dict().get('attemptId') != attempt_id:
                raise ClinicalError('Provider payment was already assigned', 409)
            tx.create(event_ref, {'attemptId': attempt_id, 'duplicate': True, 'at': now().isoformat()})
            return {'duplicate': True}
        if (session.get('id') != checkout_id or attrs.get('livemode') is not False
                or attempt.get('mode') != 'sandbox' or attrs.get('reference_number') != attempt_id
                or (attempt.get('sessionId') and attempt['sessionId'] != checkout_id)
                or type(values.get('amount')) is not int or values['amount'] != quote['amountMinor']
                or values.get('currency') != quote['currency'] or values.get('livemode') is not False
                or values.get('source', {}).get('type') not in ('gcash', 'paymaya', 'card')
                or booking.get('quoteId') != attempt['quoteId'] or booking.get('checkoutAttemptId') != attempt_id):
            raise ClinicalError('Payment does not match the accepted sandbox quote', 409)
        competitive = bool(booking.get('competitiveBooking'))
        due = checkout_deadline(booking)
        paid_at = instant(values.get('paid_at'))
        if type(values.get('paid_at')) in (int, float):
            from datetime import datetime, timezone
            paid_at = datetime.fromtimestamp(values['paid_at'], timezone.utc)
        # Delay is allowed only if the provider recorded payment before the deadline.
        on_time = due and (paid_at <= due if paid_at else now() <= due)
        from services.patient_identity import retained_patient_context
        _, _, active_patient = retained_patient_context(db, booking.get('patientId'), tx)
        confirm = booking.get('status') == 'awaiting_payment' and on_time and active_patient
        from services.scheduling import prepare_booking, write_locks
        locks = []
        if competitive:
            starts_at = instant(booking.get('startsAt'))
            confirm = confirm and starts_at is not None and starts_at > now()
        if confirm and competitive:
            try:
                locks = prepare_booking(db, tx, {**booking, 'status': 'confirmed'}, attempt['appointmentId'])
            except ClinicalError as error:
                if error.status not in (400, 404, 409):
                    raise
                confirm = False
        waiting = confirm and not competitive and booking.get('payFirst') and not booking.get('clinicApprovedAt')
        lost = competitive and not confirm
        new_status = 'pending' if waiting else 'confirmed' if confirm else 'declined' if lost else 'payment_review'
        recorded_at = now().isoformat()
        payment_row = {'appointmentId': attempt['appointmentId'], 'attemptId': attempt_id,
                       'providerPaymentId': payment_id, 'amountMinor': values['amount'],
                       'currency': values['currency'], 'mode': 'sandbox', 'status': 'paid',
                       'verification': verification, 'verifiedAt': recorded_at,
                       'sourceMethod': values.get('source', {}).get('type'), 'paidAt': (paid_at or now()).isoformat()}
        deferred = None
        if confirm and booking.get('deferredCreditRefundMinor', 0):
            from services.payment_operations import records, reserve_refunds
            funds = records(db, attempt['appointmentId'], tx=tx)
            deferred = reserve_refunds(db, funds, booking['deferredCreditRefundMinor'], booking['rescheduleOperationId'], attempt['appointmentId'], 'reschedule_credit')
        if lost:
            from services.payment_operations import reserve_refunds
            refunds, _ = reserve_refunds(db, [(payment_id, payment_row)], values['amount'],
                                         'slot-unavailable:' + attempt_id, attempt['appointmentId'], 'slot_unavailable')
            payment_row['reservedRefundMinor'] = values['amount']
            for refund in refunds:
                tx.create(db.collection('appointment_refunds').document(refund['id']), refund)
        from services.appointment_notification_outbox import enqueue
        changed = {**booking, 'status': new_status, 'revision': booking.get('revision', 0) + 1}
        tx.create(ledger_ref, payment_row)
        tx.update(attempt_ref, {'state': 'paid', 'sessionId': checkout_id})
        tx.update(booking_ref, {'paymentStatus': 'paid', 'status': new_status, 'bookingStatus': 'under_review' if waiting else new_status,
                                'paymentVerifiedAt': now().isoformat(), 'revision': booking.get('revision', 0) + 1,
                                'paymentDueMinor': 0, 'deferredCreditRefundMinor': 0,
                                **({'paymentResolution': 'slot_unavailable'} if lost else {})})
        write_locks(tx, locks)
        if deferred:
            from services.payment_operations import write_refunds
            write_refunds(db, tx, deferred)
        tx.create(event_ref, {'attemptId': attempt_id, 'at': now().isoformat()})
        enqueue(db, tx, changed, attempt['appointmentId'], None, booking)
        return {'verified': True, 'bookingStatus': new_status}
    return atomic(db, apply)


def expire_reservation(db, appointment_id):
    """Close local checkout access first; release only after provider expiry is certain."""
    ref = db.collection('appointments').document(appointment_id)
    def claim(tx):
        snap = read(ref, tx)
        row = snap.to_dict() if snap.exists else {}
        due = instant(row.get('reservationExpiresAt'))
        if row.get('paymentVersion') != 1 or row.get('paymentStatus') == 'paid' or row.get('status') not in ('pending', 'awaiting_payment') or not due or due > now():
            return None
        attempt_id = row.get('checkoutAttemptId')
        attempt = read(db.collection('appointment_payment_attempts').document(attempt_id), tx).to_dict() if attempt_id else None
        if attempt and attempt.get('state') != 'paid':
            tx.update(db.collection('appointment_payment_attempts').document(attempt_id), {'state': 'expiring'})
        from datetime import timedelta
        tx.update(ref, {'expiryCheckAt': (now() + timedelta(minutes=1)).isoformat()})
        return row, attempt
    claimed = atomic(db, claim)
    if not claimed:
        return False
    row, attempt = claimed
    if attempt and not attempt.get('sessionId') and not orphaned_checkout(attempt):
        return False  # A creation still in flight is never released blindly.
    if attempt and attempt.get('sessionId'):
        try:
            session = provider.get_checkout(attempt['sessionId'])
            attrs = session['attributes']
            if attrs.get('reference_number') != row['checkoutAttemptId'] or attrs.get('livemode') is not False:
                return False
            if any(p.get('attributes', {}).get('status') in ('paid', 'pending', 'processing') for p in attrs.get('payments', [])):
                return False
            if attrs.get('status') != 'expired':
                session = provider.expire_checkout(attempt['sessionId'])
            if session.get('attributes', {}).get('status') != 'expired':
                return False
        except ClinicalError:
            return False
    def finish(tx):
        current = read(ref, tx).to_dict() or {}
        if current.get('paymentStatus') == 'paid' or current.get('status') not in ('pending', 'awaiting_payment') or current.get('reservationExpiresAt') != row['reservationExpiresAt']:
            return False
        from services.scheduling import prepare_booking, write_locks
        expired = {**current, 'status': 'expired', 'bookingStatus': 'expired', 'paymentStatus': 'expired', 'revision': current.get('revision', 0) + 1}
        locks = prepare_booking(db, tx, expired, appointment_id, current)
        from services.appointment_notification_outbox import enqueue
        tx.set(ref, expired)
        if current.get('checkoutAttemptId'):
            tx.update(db.collection('appointment_payment_attempts').document(current['checkoutAttemptId']), {'state': 'expired'})
        write_locks(tx, locks)
        enqueue(db, tx, expired, appointment_id, None, current)
        return True
    return atomic(db, finish)


def expire_due_reservations(db, limit=25, budget_seconds=10):
    # Retry times move ambiguous sessions behind other overdue holds.
    total = 0
    for status in ('pending', 'awaiting_payment'):
        deadline = time.monotonic() + budget_seconds
        query = db.collection('appointments').where('status', '==', status).where('expiryCheckAt', '<=', now().isoformat()).order_by('expiryCheckAt').limit(limit)
        for snap in query.stream():
            if time.monotonic() >= deadline: break
            total += bool(expire_reservation(db, snap.id))
    return total
