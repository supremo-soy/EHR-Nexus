"""Bounded, resumable merchant-resource checks. No charge/refund creation here."""
import hashlib
import time
from datetime import timedelta
from uuid import uuid4
from services.appointment_billing import now, instant, reference
from services.clinical_contract import ClinicalError, atomic, read, object_payload, CLINIC_TZ
from services.payment_setup import checkout_ready
from services.scheduling import actor_clinic, appointment_in_clinic, require_appointment_clinic
from services import paymongo_checkout as provider


def exception_owner(appointment_id):
    return 'Secretary' if appointment_id else 'Administrator'


def issue(db, key, code, appointment_id=None, provider_id=None, open_=True):
    ref = db.collection('payment_exceptions').document(hashlib.sha256(key.encode()).hexdigest())
    def save(tx):
        previous = read(ref, tx)
        if not open_ and not previous.exists:
            return
        row = previous.to_dict() if previous.exists else {}
        tx.set(ref, {**row, 'code': code, 'state': 'open' if open_ else 'resolved',
                     'appointmentId': appointment_id, 'providerReference': provider_id,
                     'ownerRole': exception_owner(appointment_id),
                     'mode': 'sandbox', 'firstSeenAt': row.get('firstSeenAt', now().isoformat()), 'checkedAt': now().isoformat()})
    atomic(db, save)


def within_budget(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise ClinicalError('Reconciliation budget reached. Remaining checks need another pass.', 503)


def reconcile_payment_refunds(db, payment_id, deadline=None):
    """Retrieve refunds from the merchant API; never trust webhook status alone."""
    within_budget(deadline)
    resource = provider.get_payment(payment_id)
    attrs = resource.get('attributes', {})
    if resource.get('id') != payment_id or attrs.get('livemode') is not False:
        raise ClinicalError('Payment reference requires reconciliation', 409)
    ledger = db.collection('appointment_payments').document(payment_id).get()
    if not ledger.exists:
        issue(db, 'unmatched:' + payment_id, 'unmatched_event', provider_id=payment_id)
        return 0
    from services.payment_operations import apply_refund
    refunds = attrs.get('refunds', [])
    if not isinstance(refunds, list) or len(refunds) > 100:
        raise ClinicalError('Refund history requires administrator review', 409)
    count = 0
    for refund in refunds:
        within_budget(deadline)
        value = provider.get_refund(refund.get('id') if isinstance(refund, dict) else refund)
        notes = value.get('attributes', {}).get('notes', '')
        if isinstance(notes, str) and notes.startswith('EHR sandbox refund '):
            apply_refund(db, value); count += 1
        else:
            issue(db, 'external-refund:' + payment_id, 'external_refund', ledger.to_dict().get('appointmentId'), payment_id)
    return count


def reconcile_booking(db, appointment_id, deadline=None, *, clinic=None):
    """Recover missed notifications using saved IDs; never create a new checkout."""
    from services.appointment_payments import apply_provider_session
    ref = db.collection('appointments').document(appointment_id)
    booking = ref.get().to_dict() or {}
    if booking.get('paymentVersion') != 1:
        return
    require_appointment_clinic(booking, clinic)
    attempt_id = booking.get('checkoutAttemptId')
    attempt = db.collection('appointment_payment_attempts').document(attempt_id).get().to_dict() or {} if attempt_id else {}
    created = instant(attempt.get('createdAt'))
    unknown = bool(attempt_id and not attempt.get('sessionId') and (
        attempt.get('state') != 'creating' or not created or now() - created > timedelta(minutes=1)))
    issue(db, 'unknown:' + appointment_id, 'unknown_checkout', appointment_id, open_=unknown)
    if attempt.get('sessionId'):
        within_budget(deadline)
        session = provider.get_checkout(attempt['sessionId'])
        attrs = session.get('attributes', {})
        if session.get('id') != attempt['sessionId'] or attrs.get('reference_number') != attempt_id or attrs.get('livemode') is not False:
            raise ClinicalError('Provider session does not match this booking', 409)
        if any(p.get('attributes', {}).get('status') == 'paid' for p in attrs.get('payments', [])):
            key = hashlib.sha256(('poll:' + session['id']).encode()).hexdigest()
            apply_provider_session(db, session, key, 'authenticated_provider_reconciliation')
        issue(db, 'unmatched:' + session['id'], 'unmatched_event', appointment_id, session['id'], open_=False)
    from services.payment_operations import records, apply_refund
    for refund_id, refund in records(db, appointment_id, 'appointment_refunds'):
        within_budget(deadline)
        if refund.get('providerRefundId') and refund.get('state') not in ('succeeded', 'failed', 'retried'):
            apply_refund(db, provider.get_refund(refund['providerRefundId']))
        fresh = db.collection('appointment_refunds').document(refund_id).get().to_dict()
        stamp = instant(fresh.get('createdAt'))
        stuck = fresh.get('state') in ('failed', 'creating', 'unconfirmed') or (
            fresh.get('state') in ('pending', 'processing') and (not stamp or now() - stamp > timedelta(hours=24)))
        issue(db, 'refund:' + refund_id, 'stuck_refund', appointment_id, fresh.get('providerRefundId'), open_=stuck)
    booking = ref.get().to_dict()
    paid = records(db, appointment_id)
    issue(db, 'paid:' + appointment_id, 'paid_unconfirmed', appointment_id,
          open_=bool(paid and (booking.get('paymentStatus') != 'paid' or booking.get('status') == 'payment_review')))
    for payment_id, ledger in paid:
        within_budget(deadline)
        payment = provider.get_payment(payment_id)
        attrs = payment.get('attributes', {})
        if (payment.get('id') != payment_id or attrs.get('livemode') is not False or attrs.get('status') != 'paid'
                or type(attrs.get('amount')) is not int or attrs['amount'] != ledger['amountMinor'] or attrs.get('currency') != ledger['currency']):
            raise ClinicalError('Provider ledger amount differs', 409)
        # Only record provider accounting fields, never billing/contact/card details.
        fee, net = attrs.get('fee'), attrs.get('net_amount')
        valid = type(fee) is int and fee >= 0 and type(net) is int and net >= 0
        expected = ledger.get('expectedFeeMinor')
        code = 'fee_difference' if type(expected) is int and valid and fee != expected else 'fee_review_required'
        needs_review = not valid or type(expected) is not int or fee != expected
        issue(db, 'fee:' + payment_id, code, appointment_id, payment_id, open_=needs_review)
        db.collection('appointment_payments').document(payment_id).update({
            'providerFeeMinor': fee if type(fee) is int else None,
            'providerNetMinor': net if type(net) is int else None,
            'providerPayoutReference': attrs.get('payout') if isinstance(attrs.get('payout'), str) else None,
            'accountingCheckedAt': now().isoformat(), 'bankSettlementVerified': False})
        reconcile_payment_refunds(db, payment_id, deadline)
    issue(db, 'mismatch:' + appointment_id, 'provider_mismatch', appointment_id, open_=False)


def reconcile_saved_checkout(db, actor, payload):
    if actor.get('role') not in ('Secretary', 'Administrator'):
        raise ClinicalError('Payment staff access required', 403)
    data = object_payload(payload, {'appointmentId'})
    appointment_id = reference(data.get('appointmentId'), 'appointment')
    row = db.collection('appointments').document(appointment_id).get()
    if not row.exists or row.to_dict().get('paymentVersion') != 1:
        raise ClinicalError('Payment booking not found', 404)
    clinic = actor_clinic(db, actor)
    require_appointment_clinic(row.to_dict(), clinic)
    from services.clinic_registration import require_patient_reference
    require_patient_reference(db, actor, row.to_dict().get('patientId'))
    if not checkout_ready():
        raise ClinicalError('Sandbox provider access is not configured', 503)
    reconcile_booking(db, appointment_id, clinic=clinic)
    return {'checked': True, 'appointmentId': appointment_id, 'mode': 'sandbox'}


def process_pending_checkouts(db, limit=5, budget_seconds=10):
    """Returns how many due checkouts were found (the worker slows down when none are)."""
    if not checkout_ready(): return 0
    found = 0
    from google.cloud.firestore_v1.base_query import FieldFilter
    query = db.collection('appointment_payment_attempts').where(filter=FieldFilter('state', 'in', ['creating', 'ready', 'unconfirmed', 'expiring']))
    docs = query.where(filter=FieldFilter('nextCheckAt', '<=', now().isoformat())).order_by('nextCheckAt').limit(limit).stream()
    deadline = time.monotonic() + budget_seconds
    for snap in docs:
        found += 1
        if time.monotonic() >= deadline: break
        row = snap.to_dict()
        try:
            reconcile_booking(db, row['appointmentId'], deadline)
        except ClinicalError:
            issue(db, 'mismatch:' + row['appointmentId'], 'provider_mismatch', row['appointmentId'])
        finally:
            db.collection('appointment_payment_attempts').document(snap.id).update({'nextCheckAt': (now() + timedelta(minutes=1)).isoformat()})
    return found


def daily_reconciliation(db, limit=5, budget_seconds=10):
    """Checkpoint one small page. A lease prevents replicas advancing it twice."""
    if not checkout_ready():
        return {'state': 'configuration_required'}
    ref = db.collection('operations').document('payment_reconciliation')
    token = uuid4().hex
    today = now().astimezone(CLINIC_TZ).date().isoformat()
    def claim(tx):
        row = read(ref, tx).to_dict() or {}
        if row.get('date') == today and row.get('state') == 'complete': return 'complete'
        if instant(row.get('leaseUntil')) and instant(row['leaseUntil']) > now(): return None
        state = row if row.get('date') == today else {'date': today, 'cursor': None, 'checked': 0, 'errors': 0}
        state = {**state, 'state': 'running', 'lease': token, 'leaseUntil': (now() + timedelta(minutes=5)).isoformat(), 'mode': 'sandbox'}
        tx.set(ref, state)
        return state
    state = atomic(db, claim)
    if state == 'complete': return {'state': 'complete'}
    if state is None: return {'state': 'already_running_or_complete'}
    query = db.collection('appointments').where('paymentVersion', '==', 1).order_by('__name__')
    if state.get('cursor'):
        query = query.start_after({'__name__': db.collection('appointments').document(state['cursor'])})
    docs = list(query.limit(limit + 1).stream())
    checked, errors, cursor = 0, 0, state.get('cursor')
    deadline = time.monotonic() + budget_seconds
    for snap in docs[:limit]:
        if time.monotonic() >= deadline: break
        try:
            reconcile_booking(db, snap.id, deadline)
        except ClinicalError:
            issue(db, 'mismatch:' + snap.id, 'provider_mismatch', snap.id)
            errors += 1
        checked += 1; cursor = snap.id
    complete = len(docs) <= limit and checked == len(docs)
    def finish(tx):
        current = read(ref, tx).to_dict() or {}
        if current.get('lease') != token: return
        daily_ref = db.collection('payment_reconciliation_runs').document(today)
        previous_daily = read(daily_ref, tx) if complete else None
        summary = {'date': today, 'mode': 'sandbox', 'checked': state.get('checked', 0) + checked,
                   'errors': state.get('errors', 0) + errors, 'state': 'complete' if complete else 'running',
                   'checkedAt': now().isoformat(), 'bankSettlementVerified': False}
        tx.update(ref, {'cursor': cursor, 'checked': state.get('checked', 0) + checked,
                        'errors': state.get('errors', 0) + errors, 'state': 'complete' if complete else 'running',
                        'leaseUntil': now().isoformat(), 'checkedAt': summary['checkedAt'],
                        'bankSettlementVerified': False})
        if complete and not previous_daily.exists:
            tx.create(daily_ref, summary)
    atomic(db, finish)
    return {'state': 'complete' if complete else 'running', 'checked': checked, 'errors': errors}


def reconciliation_status(db, actor):
    if actor.get('role') not in ('Secretary', 'Administrator'):
        raise ClinicalError('Payment staff access required', 403)
    report = db.collection('operations').document('payment_reconciliation').get().to_dict() or {}
    exceptions = list(db.collection('payment_exceptions').where('state', '==', 'open').limit(51).stream())
    clinic = actor_clinic(db, actor)
    if clinic is not None:
        from services.clinic_registration import scoped_patient_rows
        _, patient_visible = scoped_patient_rows(db, actor)
        visible = {}
        scoped = []
        for snap in exceptions:
            appointment_id = snap.to_dict().get('appointmentId')
            if not appointment_id:
                continue
            if appointment_id not in visible:
                row = db.collection('appointments').document(appointment_id).get().to_dict()
                visible[appointment_id] = bool(row and appointment_in_clinic(row, clinic) and patient_visible(row))
            if visible[appointment_id]:
                scoped.append(snap)
        exceptions = scoped
    return {'mode': 'sandbox', 'report': {k: report.get(k) for k in ('date', 'state', 'checked', 'errors', 'checkedAt')},
            'bankSettlementVerified': False, 'hasMoreExceptions': len(exceptions) > 50,
            'exceptions': [{'id': s.id, **{k: s.to_dict().get(k) for k in ('code', 'appointmentId', 'providerReference', 'checkedAt')},
                            'ownerRole': exception_owner(s.to_dict().get('appointmentId'))} for s in exceptions[:50]]}
