"""Secretary sandbox refunds and rescheduling. Provider IO never runs in a transaction."""
import hashlib
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID
from google.cloud.firestore_v1.base_query import FieldFilter
from services.clinical_contract import ClinicalError, atomic, read, object_payload, CLINIC_TZ
from services.appointment_billing import LATE_CANCELLATION, PATIENT_CHANGE_NOTICE, now, instant, reference, clinic_selection
from services.payment_setup import checkout_ready, payment_preview
from services.scheduling import actor_clinic, normalize, prepare_booking, require_appointment_clinic, write_locks
from services.appointment_notification_outbox import enqueue
from services import paymongo_checkout as provider
from services.financial_ordering import sorted_history, payment_time, refund_time, chronological_bookings

STAFF = ('Secretary', 'Administrator')
ACTIVE_REFUNDS = ('queued', 'creating', 'unconfirmed', 'pending', 'processing')


def staff(actor, roles=STAFF):
    if actor.get('role') not in roles:
        raise ClinicalError('Secretary payment access required', 403)


def command_key(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ClinicalError('A UUID idempotency key is required')


def note(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ClinicalError('Provide a short billing reason (maximum 500 characters)')
    return value.strip()


def booking(db, appointment_id, tx=None, actor=None):
    ref = db.collection('appointments').document(reference(appointment_id, 'appointment'))
    snap = read(ref, tx)
    row = snap.to_dict() if snap.exists else {}
    if row.get('paymentVersion') != 1:
        raise ClinicalError('No sandbox payment record for this appointment', 404)
    if actor is not None:
        require_appointment_clinic(row, actor_clinic(db, actor, tx))
        if actor['role'] == 'Patient':
            from utils.auth import patient_ids_for
            if row.get('patientId') not in patient_ids_for(actor):
                raise ClinicalError('Appointment unavailable', 403)
        if actor['role'] == 'Secretary':
            from services.clinic_registration import require_patient_reference
            require_patient_reference(db, actor, row.get('patientId'), tx)
    return ref, row


def records(db, appointment_id, collection='appointment_payments', tx=None, limit=100):
    result = list(db.collection(collection).where('appointmentId', '==', appointment_id).limit(limit + 1).stream(transaction=tx))
    if len(result) > limit:
        raise ClinicalError('This payment history requires administrator review', 409)
    return [(snap.id, snap.to_dict()) for snap in result]


def balance(rows):
    return sum(row['amountMinor'] - row.get('refundedMinor', 0) - row.get('reservedRefundMinor', 0) for _, row in rows)


def reserve_refunds(db, rows, amount, operation_id, appointment_id, kind):
    """Prepare writes after callers have completed every scheduling/ledger read."""
    if type(amount) is not int or amount < 0 or amount > balance(rows):
        raise ClinicalError('Refund exceeds available verified funds', 409)
    commands, ledger_updates = [], []
    remaining = amount
    for payment_id, row in sorted(rows, key=lambda entry: entry[1].get('verifiedAt', '')):
        available = row['amountMinor'] - row.get('refundedMinor', 0) - row.get('reservedRefundMinor', 0)
        take = min(remaining, available)
        if not take:
            continue
        if take < 100:
            raise ClinicalError('Refund below provider minimum requires administrator review', 409)
        refund_id = hashlib.sha256((operation_id + ':' + payment_id).encode()).hexdigest()
        available_at = now()
        paid_at = instant(row.get('paidAt')) or instant(row.get('verifiedAt'))
        if row.get('sourceMethod') == 'paymaya' and take < row['amountMinor'] and paid_at and paid_at.astimezone(CLINIC_TZ).date() == now().astimezone(CLINIC_TZ).date():
            tomorrow = now().astimezone(CLINIC_TZ).date() + timedelta(days=1)
            available_at = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=CLINIC_TZ).astimezone(timezone.utc)
        command = {'id': refund_id, 'appointmentId': appointment_id, 'operationId': operation_id,
                   'paymentId': payment_id, 'amountMinor': take, 'currency': row['currency'], 'kind': kind,
                   'state': 'queued', 'mode': 'sandbox', 'createdAt': now().isoformat(), 'availableAt': available_at.isoformat(), 'nextPollAt': available_at.isoformat()}
        commands.append(command)
        ledger_updates.append((db.collection('appointment_payments').document(payment_id),
                               {'reservedRefundMinor': row.get('reservedRefundMinor', 0) + take}))
        remaining -= take
        if remaining == 0:
            break
    return commands, ledger_updates


def write_refunds(db, tx, prepared):
    commands, updates = prepared
    for command in commands:
        tx.create(db.collection('appointment_refunds').document(command['id']), command)
    for ref, fields in updates:
        tx.update(ref, fields)


def settlement_view(db, appointment_id, row):
    attempt_id = row.get('checkoutAttemptId')
    attempt = db.collection('appointment_payment_attempts').document(attempt_id).get().to_dict() or {} if attempt_id else {}
    return settlement_details(row, records(db, appointment_id), records(db, appointment_id, 'appointment_refunds'), attempt)


def settlement_details(row, payment_rows, refund_rows, attempt):
    payments = sorted_history(payment_rows, 'payment')
    refunds = sorted_history(refund_rows, 'refund')
    paid = sum(value['amountMinor'] for _, value in payments)
    refunded = sum(value.get('refundedMinor', 0) for _, value in payments)
    pending = sum(value.get('reservedRefundMinor', 0) for _, value in payments)
    return {'checkoutAttempt': {'state': attempt.get('state'), 'sessionId': attempt.get('sessionId')},
            'paymentReferences': [{'reference': key, 'amountMinor': value['amountMinor'], 'currency': value['currency'],
                                   'providerFeeMinor': value.get('providerFeeMinor'), 'providerNetMinor': value.get('providerNetMinor'),
                                   'transactionAt': payment_time(value).isoformat() if payment_time(value) else None,
                                   'verifiedAt': value.get('verifiedAt'), 'refundedMinor': value.get('refundedMinor', 0)} for key, value in payments],
            'totalPaidMinor': paid, 'refundedMinor': refunded, 'pendingRefundMinor': pending,
            'remainingCreditMinor': paid - refunded, 'amountDueMinor': row.get('paymentDueMinor', row.get('feeQuote', {}).get('amountMinor', 0)) if row.get('status') == 'awaiting_payment' else 0,
            'creditReturnMinor': row.get('deferredCreditRefundMinor', 0),
            'refunds': [{'id': key, 'providerReference': value.get('providerRefundId'), 'amountMinor': value['amountMinor'],
                        'state': value['state'], 'kind': value['kind'], 'createdAt': refund_time(value).isoformat() if refund_time(value) else None, 'availableAt': value.get('availableAt')} for key, value in refunds]}


def worklist(db, actor, cursor=None):
    staff(actor)
    entries, has_more, next_cursor = chronological_bookings(db, actor, cursor, clinic=actor_clinic(db, actor))
    appointment_ids = [identity for identity, _, _ in entries]
    payments = page_history(db, 'appointment_payments', appointment_ids)
    refunds = page_history(db, 'appointment_refunds', appointment_ids)
    attempt_ids = {row['checkoutAttemptId'] for _, row, _ in entries if row.get('checkoutAttemptId')}
    attempt_collection = db.collection('appointment_payment_attempts')
    attempt_refs = [attempt_collection.document(key) for key in attempt_ids]
    attempts = {snap.id: snap.to_dict() for snap in db.get_all(attempt_refs) if snap.exists} if attempt_refs else {}
    result = []
    for identity, row, activity_at in entries:
        result.append({'id': identity, 'patientName': row.get('patientName') or row.get('patient') or 'Patient name unavailable',
                       'doctorName': row.get('doctorName') or row.get('doctor') or 'Clinician not recorded',
                       'date': row.get('date'), 'time': row.get('time'), 'status': row.get('status'),
                       'doctorId': row.get('doctorId'), 'durationMinutes': row.get('durationMinutes', 30),
                       'paymentStatus': row.get('paymentStatus'), 'revision': row.get('revision', 0),
                       'feeQuote': row.get('feeQuote'), 'paymentDueAt': row.get('paymentDueAt'),
                       'financialActivityAt': activity_at,
                       **settlement_details(row, payments[identity], refunds[identity], attempts.get(row.get('checkoutAttemptId'), {}))})
    return {'mode': 'sandbox', 'checkoutAvailable': checkout_ready(), 'items': result,
            'hasMore': has_more, 'nextCursor': next_cursor, 'ordering': 'latest-financial-event-desc'}


def page_history(db, collection, appointment_ids):
    """Fetch history for the authorized page with a bounded Firestore query."""
    grouped = {identity: [] for identity in appointment_ids}
    if not grouped:
        return grouped
    limit = 100
    query = db.collection(collection).where(filter=FieldFilter('appointmentId', 'in', appointment_ids))
    for snap in query.limit(len(grouped) * limit + 1).stream():
        row = snap.to_dict()
        history = grouped[row['appointmentId']]
        if len(history) >= limit:
            raise ClinicalError('This payment history requires administrator review', 409)
        history.append((snap.id, row))
    return grouped


def cancellation_preview(db, actor, appointment_id, kind='patient_cancellation', roles=STAFF + ('Patient',)):
    staff(actor, roles)
    _, row = booking(db, appointment_id, actor=actor)
    if actor['role'] == 'Patient' and kind != 'patient_cancellation':
        raise ClinicalError('Patient cancellation required', 403)
    if kind not in ('patient_cancellation', 'clinic_cancellation'):
        raise ClinicalError('Unsupported refund policy')
    funds = records(db, appointment_id)
    if not funds or row.get('status') == 'completed':
        raise ClinicalError('No eligible refundable payment', 409)
    if any(value.get('reservedRefundMinor', 0) for _, value in funds):
        raise ClinicalError('Resolve the outstanding refund first', 409)
    if any(value['state'] not in ('succeeded', 'retried') for _, value in records(db, appointment_id, 'appointment_refunds')):
        raise ClinicalError('Resolve outstanding refunds before another financial change', 409)
    start = instant(row.get('startsAt'))
    if kind == 'patient_cancellation' and (not start or start - now() < PATIENT_CHANGE_NOTICE):
        raise ClinicalError(LATE_CANCELLATION, 409)
    if row.get('status') in ('cancelled', 'declined'):
        raise ClinicalError('This booking is already closed', 409)
    credit = balance(funds)
    percent = row['feeQuote']['refundPercent'] if kind == 'patient_cancellation' else 100
    amount = credit * percent // 100
    if amount < 100:
        raise ClinicalError('Refund is below provider minimum', 409)
    return {'appointmentId': appointment_id, 'kind': kind, 'amountMinor': amount, 'creditMinor': credit,
            'currency': 'PHP', 'policyVersion': row['feeQuote']['policyVersion'], 'refundPercent': percent,
            'revision': row.get('revision', 0), 'demo': True}


def cancel_and_refund(db, actor, payload, closed_status='cancelled', roles=STAFF + ('Patient',)):
    staff(actor, roles)
    data = object_payload(payload, {'appointmentId', 'kind', 'expectedRevision', 'expectedRefundMinor', 'reason', 'idempotencyKey'})
    command_key(data.get('idempotencyKey')); reason = note(data.get('reason'))
    appointment_id = reference(data.get('appointmentId'), 'appointment')
    if actor['role'] == 'Patient' and data.get('kind') != 'patient_cancellation':
        raise ClinicalError('Patient cancellation required', 403)
    operation_id = hashlib.sha256(('cancel:' + appointment_id).encode()).hexdigest()
    op_ref = db.collection('appointment_financial_changes').document(operation_id)
    if not op_ref.get().exists:
        preview = cancellation_preview(db, actor, appointment_id, data.get('kind'), roles)
        if type(data.get('expectedRefundMinor')) is not int or data['expectedRefundMinor'] != preview['amountMinor']:
            raise ClinicalError('Refund amount changed. Review it again.', 409)
        close_pending_checkout(db, appointment_id, data.get('expectedRevision'), actor)
    def commit(tx):
        existing = read(op_ref, tx)
        ref, row = booking(db, appointment_id, tx, actor)
        if existing.exists:
            if existing.to_dict()['kind'] != data.get('kind'):
                raise ClinicalError('This cancellation was already processed under another policy', 409)
            return existing.to_dict()
        if row.get('revision', 0) != data.get('expectedRevision'):
            raise ClinicalError('Appointment changed. Refresh before confirming a refund.', 409)
        if row.get('status') in ('completed', 'cancelled', 'declined'):
            raise ClinicalError('Closed bookings cannot be cancelled again', 409)
        funds = records(db, appointment_id, tx=tx)
        prior_refunds = records(db, appointment_id, 'appointment_refunds', tx=tx)
        if any(value['state'] not in ('succeeded', 'retried') for _, value in prior_refunds):
            raise ClinicalError('Resolve outstanding refunds before another financial change', 409)
        kind = data.get('kind')
        if kind not in ('patient_cancellation', 'clinic_cancellation'):
            raise ClinicalError('Unsupported refund policy')
        start = instant(row.get('startsAt'))
        if kind == 'patient_cancellation' and (not start or start - now() < PATIENT_CHANGE_NOTICE):
            raise ClinicalError(LATE_CANCELLATION, 409)
        if any(value.get('reservedRefundMinor', 0) for _, value in funds):
            raise ClinicalError('Resolve the outstanding refund first', 409)
        amount = balance(funds) * (row['feeQuote']['refundPercent'] if kind == 'patient_cancellation' else 100) // 100
        if amount < 100:
            raise ClinicalError('No eligible refund balance', 409)
        if type(data.get('expectedRefundMinor')) is not int or data['expectedRefundMinor'] != amount:
            raise ClinicalError('Refund amount changed. Review the current refund quote.', 409)
        if row.get('paymentStatus') != 'paid' and row.get('checkoutAttemptId'):
            attempt = read(db.collection('appointment_payment_attempts').document(row['checkoutAttemptId']), tx).to_dict() or {}
            if attempt.get('state') != 'expired':
                raise ClinicalError('Reconcile the open checkout before cancelling this booking', 409)
        closed = {**row, 'status': closed_status, 'bookingStatus': closed_status, 'revision': row.get('revision', 0) + 1}
        locks = prepare_booking(db, tx, closed, appointment_id, row)
        prepared = reserve_refunds(db, funds, amount, operation_id, appointment_id, kind)
        operation = {'id': operation_id, 'appointmentId': appointment_id, 'kind': kind, 'amountMinor': amount,
                     'refundIds': [r['id'] for r in prepared[0]], 'reason': reason, 'actorId': actor['uid'], 'createdAt': now().isoformat(), 'mode': 'sandbox'}
        write_refunds(db, tx, prepared)
        tx.create(op_ref, operation); tx.set(ref, closed); write_locks(tx, locks)
        enqueue(db, tx, closed, appointment_id, actor['uid'], row)
        return operation
    result = atomic(db, commit)
    for refund_id in result['refundIds']:
        dispatch_refund(db, refund_id)
    return result


def decline_paid_request(db, actor, appointment_id, expected_revision):
    """The clinic declines a request the patient already paid: the full amount is refunded."""
    preview = cancellation_preview(db, actor, appointment_id, 'clinic_cancellation', STAFF + ('Doctor',))
    import uuid
    cancel_and_refund(db, actor, {'appointmentId': appointment_id, 'kind': 'clinic_cancellation', 'expectedRevision': expected_revision,
                                  'expectedRefundMinor': preview['amountMinor'], 'reason': 'Declined by the clinic. Full refund.',
                                  'idempotencyKey': str(uuid.uuid4())}, 'declined', STAFF + ('Doctor',))
    _, row = booking(db, appointment_id)
    return row


def cancel_paid_visit(db, actor, appointment_id, expected_revision):
    """The clinic cancels a confirmed, paid visit (a doctor working without a secretary): full refund."""
    preview = cancellation_preview(db, actor, appointment_id, 'clinic_cancellation', STAFF + ('Doctor',))
    import uuid
    cancel_and_refund(db, actor, {'appointmentId': appointment_id, 'kind': 'clinic_cancellation', 'expectedRevision': expected_revision,
                                  'expectedRefundMinor': preview['amountMinor'], 'reason': 'Cancelled by the clinic. Full refund.',
                                  'idempotencyKey': str(uuid.uuid4())}, 'cancelled', STAFF + ('Doctor',))
    _, row = booking(db, appointment_id)
    return row


def close_pending_checkout(db, appointment_id, expected_revision, actor):
    """Close an unpaid surcharge URL before refunding the original credit."""
    _, row = booking(db, appointment_id, actor=actor)
    if row.get('revision', 0) != expected_revision:
        raise ClinicalError('Booking changed. Refresh before cancelling.', 409)
    if row.get('paymentStatus') == 'paid' or not row.get('checkoutAttemptId'):
        return
    attempt_ref = db.collection('appointment_payment_attempts').document(row['checkoutAttemptId'])
    def claim(tx):
        _, current = booking(db, appointment_id, tx, actor)
        attempt = read(attempt_ref, tx).to_dict() or {}
        if current.get('revision', 0) != expected_revision or current.get('paymentStatus') == 'paid':
            raise ClinicalError('Payment changed. Refresh before cancelling.', 409)
        if not attempt.get('sessionId'):
            from services.appointment_billing import orphaned_checkout
            if not orphaned_checkout(attempt):
                raise ClinicalError('Checkout is still being created. Try again in a minute.', 409)
            tx.update(attempt_ref, {'state': 'expired'})  # no payment link was ever issued
            return None
        tx.update(attempt_ref, {'state': 'expiring'})
        return attempt['sessionId']
    session_id = atomic(db, claim)
    if session_id is None:
        return
    resource = provider.get_checkout(session_id)
    attrs = resource['attributes']
    if attrs.get('livemode') is not False or attrs.get('reference_number') != attempt_ref.id:
        raise ClinicalError('Checkout reference requires reconciliation', 409)
    if any(p.get('attributes', {}).get('status') in ('paid', 'pending', 'processing') for p in attrs.get('payments', [])):
        raise ClinicalError('Wait for the ongoing provider payment before cancelling', 409)
    if attrs.get('status') != 'expired':
        resource = provider.expire_checkout(session_id)
    if resource.get('id') != session_id or resource['attributes'].get('livemode') is not False or resource['attributes'].get('status') != 'expired':
        raise ClinicalError('Provider has not confirmed checkout expiry', 409)
    def finish(tx):
        _, current = booking(db, appointment_id, tx)
        attempt = read(attempt_ref, tx).to_dict()
        if current.get('paymentStatus') == 'paid' or attempt.get('state') == 'paid':
            raise ClinicalError('Payment arrived. Refresh before cancelling.', 409)
        tx.update(attempt_ref, {'state': 'expired'})
    atomic(db, finish)


def apply_refund(db, refund_resource):
    attrs = refund_resource.get('attributes', {})
    prefix = 'EHR sandbox refund '
    token = attrs.get('notes', '')
    if not isinstance(token, str) or not token.startswith(prefix):
        raise ClinicalError('Unknown refund operation', 409)
    command_id = token[len(prefix):]
    if len(command_id) != 64 or any(c not in '0123456789abcdef' for c in command_id):
        raise ClinicalError('Invalid refund operation', 409)
    ref = db.collection('appointment_refunds').document(command_id)
    def settle(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Unknown refund operation', 409)
        command = snap.to_dict()
        ledger_ref = db.collection('appointment_payments').document(command['paymentId'])
        ledger = read(ledger_ref, tx).to_dict()
        state = attrs.get('status')
        if (refund_resource.get('type') != 'refund' or attrs.get('livemode') is not False
                or type(attrs.get('amount')) is not int or attrs['amount'] != command['amountMinor']
                or attrs.get('currency') != command['currency'] or attrs.get('payment_id') != command['paymentId']
                or state not in ('pending', 'processing', 'succeeded', 'failed')
                or command.get('providerRefundId') not in (None, refund_resource.get('id'))):
            raise ClinicalError('Refund does not match the reserved sandbox amount', 409)
        provider.refund_id(refund_resource.get('id'))
        if command['state'] in ('succeeded', 'failed', 'retried'):
            return command
        changes = {'providerRefundId': refund_resource['id'], 'reconciliationRequired': False, 'state': state, 'updatedAt': now().isoformat(), 'nextPollAt': (now() + timedelta(seconds=30)).isoformat()}
        if state in ('succeeded', 'failed'):
            reserved = ledger.get('reservedRefundMinor', 0) - command['amountMinor']
            if reserved < 0:
                raise ClinicalError('Refund ledger requires reconciliation', 409)
            tx.update(ledger_ref, {'reservedRefundMinor': reserved, 'refundedMinor': ledger.get('refundedMinor', 0) + (command['amountMinor'] if state == 'succeeded' else 0)})
        tx.update(ref, changes)
        return {**command, **changes}
    return atomic(db, settle)


def dispatch_refund(db, refund_id):
    ref = db.collection('appointment_refunds').document(reference(refund_id, 'refund command'))
    def claim(tx):
        snap = read(ref, tx)
        if not snap.exists:
            raise ClinicalError('Refund command not found', 404)
        row = snap.to_dict()
        if row['state'] != 'queued' or instant(row['availableAt']) > now():
            return None
        tx.update(ref, {'state': 'creating', 'startedAt': now().isoformat()})
        return row
    if not checkout_ready():
        return
    command = atomic(db, claim)
    if not command:
        return
    submission_started = False
    try:
        ledger_ref = db.collection('appointment_payments').document(command['paymentId'])
        ledger = ledger_ref.get().to_dict()
        if not ledger.get('sourceMethod'):
            source = provider.get_payment(command['paymentId'])['attributes']
            if source.get('livemode') is not False or source.get('amount') != ledger['amountMinor'] or source.get('currency') != 'PHP':
                raise ClinicalError('Original payment needs reconciliation', 409)
            method = source.get('source', {}).get('type')
            if method not in ('gcash', 'paymaya', 'card'):
                raise ClinicalError('Original payment method is unavailable', 409)
            ledger_ref.update({'sourceMethod': method})
            if method == 'paymaya' and command['amountMinor'] < ledger['amountMinor']:
                # Old records lack source metadata; conservatively defer until tomorrow.
                tomorrow = now().astimezone(CLINIC_TZ).date() + timedelta(days=1)
                due = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=CLINIC_TZ).astimezone(timezone.utc).isoformat()
                ref.update({'state': 'queued', 'availableAt': due, 'nextPollAt': due})
                return
        submission_started = True
        resource = provider.create_refund(command)
        attrs = resource.get('attributes', {})
        provider.refund_id(resource.get('id'))
        if (resource.get('type') != 'refund' or attrs.get('livemode') is not False
                or type(attrs.get('amount')) is not int or attrs['amount'] != command['amountMinor']
                or attrs.get('payment_id') != command['paymentId'] or attrs.get('currency') != command['currency']
                or attrs.get('notes') != 'EHR sandbox refund ' + command['id']):
            raise ClinicalError('Refund response requires reconciliation', 409)
        # Preserve the provider ID before applying an outcome. A failed ledger
        # write must not discard the only safe way to recover the existing refund.
        def remember(tx):
            current = read(ref, tx).to_dict()
            if current.get('providerRefundId') not in (None, resource['id']):
                raise ClinicalError('Refund reference changed', 409)
            tx.update(ref, {'providerRefundId': resource['id']})
        atomic(db, remember)
        # Authenticated response is matched; only a terminal provider status settles funds.
        apply_refund(db, resource)
    except Exception:
        def uncertain(tx):
            current = read(ref, tx).to_dict()
            if current['state'] == 'creating':
                tx.update(ref, {'state': 'unconfirmed'} if submission_started else {
                    'state': 'queued', 'nextPollAt': (now() + timedelta(minutes=1)).isoformat(),
                    'availableAt': (now() + timedelta(minutes=1)).isoformat()})
        atomic(db, uncertain)


def refresh_refund(db, actor, refund_id, provider_id=None):
    staff(actor)
    ref = db.collection('appointment_refunds').document(reference(refund_id, 'refund'))
    snap = ref.get()
    if not snap.exists:
        raise ClinicalError('Refund not found', 404)
    row = snap.to_dict()
    booking(db, row['appointmentId'], actor=actor)
    value = provider_id or row.get('providerRefundId')
    if value:
        resource = provider.get_refund(value)
        if resource.get('attributes', {}).get('notes') != 'EHR sandbox refund ' + refund_id:
            raise ClinicalError('Provider refund does not match this command', 409)
        return apply_refund(db, resource)
    dispatch_refund(db, refund_id)
    return ref.get().to_dict()


def retry_refund(db, actor, refund_id):
    staff(actor)
    ref = db.collection('appointment_refunds').document(reference(refund_id, 'refund'))
    previous = ref.get().to_dict() or {}
    if not previous:
        raise ClinicalError('Refund not found', 404)
    booking(db, previous['appointmentId'], actor=actor)
    if previous.get('state') == 'retried':
        return previous
    if previous.get('state') != 'failed' or not previous.get('providerRefundId'):
        raise ClinicalError('Only a provider-confirmed failed refund can be retried', 409)
    proof = provider.get_refund(previous['providerRefundId'])
    if proof.get('attributes', {}).get('status') != 'failed' or proof['attributes'].get('notes') != 'EHR sandbox refund ' + refund_id:
        raise ClinicalError('Refund is not confirmed failed by the provider', 409)
    apply_refund(db, proof)  # Validate payment, amount, currency and bound provider reference too.
    def retry(tx):
        old = read(ref, tx).to_dict()
        booking(db, old['appointmentId'], tx, actor)
        if old['state'] == 'retried':
            return old['retryId']
        if old['state'] != 'failed':
            raise ClinicalError('Refund state changed', 409)
        ledger_ref = db.collection('appointment_payments').document(old['paymentId'])
        ledger = read(ledger_ref, tx).to_dict()
        prepared = reserve_refunds(db, [(old['paymentId'], ledger)], old['amountMinor'], old['id'] + ':retry', old['appointmentId'], old['kind'])
        next_id = prepared[0][0]['id']
        write_refunds(db, tx, prepared); tx.update(ref, {'state': 'retried', 'retryId': next_id})
        return next_id
    next_id = atomic(db, retry)
    dispatch_refund(db, next_id)
    return db.collection('appointment_refunds').document(next_id).get().to_dict()


def process_pending_refunds(db, limit=20, budget_seconds=10):
    """Returns how many due refunds were found (the worker slows down when none are)."""
    found = 0
    for state in ('queued', 'pending', 'processing', 'creating', 'unconfirmed'):
        deadline = time.monotonic() + budget_seconds
        docs = list(db.collection('appointment_refunds').where('state', '==', state).where('nextPollAt', '<=', now().isoformat()).order_by('nextPollAt').limit(limit).stream())
        found += len(docs)
        for snap in docs:
            if time.monotonic() >= deadline: break
            row = snap.to_dict()
            try:
                if state == 'queued':
                    dispatch_refund(db, snap.id)
                elif row.get('providerRefundId'):
                    apply_refund(db, provider.get_refund(row['providerRefundId']))
                else:
                    # An ambiguous POST must not be resent; move it out of the hot
                    # polling window so later recoverable commands can advance.
                    ref = db.collection('appointment_refunds').document(snap.id)
                    def defer(tx):
                        current = read(ref, tx).to_dict() or {}
                        if current.get('state') == state and not current.get('providerRefundId'):
                            tx.update(ref, {'nextPollAt': (now() + timedelta(hours=1)).isoformat(),
                                'reconciliationRequired': True})
                    atomic(db, defer)
            except Exception:
                db.collection('appointment_refunds').document(snap.id).update({'nextPollAt': (now() + timedelta(minutes=1)).isoformat()})
                continue
    return found


def reschedule_preview(db, actor, appointment_id, payload):
    staff(actor, STAFF + ('Patient',))
    data = object_payload(payload, {'date', 'time'})
    _, row = booking(db, appointment_id, actor=actor)
    if row.get('status') != 'confirmed' or row.get('paymentStatus') != 'paid':
        raise ClinicalError('Only a paid confirmed visit can use this reschedule flow', 409)
    if actor['role'] == 'Patient':
        starts_at = instant(row.get('startsAt'))
        notice = PATIENT_CHANGE_NOTICE
        if not starts_at or starts_at - now() < notice:
            raise ClinicalError('The accepted notice period for rescheduling has passed', 409)
    target = normalize({'date': data.get('date'), 'time': data.get('time')}, row)
    if row.get('date') == target['date'] and row.get('time') == target['time']:
        raise ClinicalError('Choose a different visit time')
    if target['startsAt'] <= now():
        raise ClinicalError('Choose a future visit time')
    funds = records(db, appointment_id)
    if any(value['state'] not in ('succeeded', 'retried') for _, value in records(db, appointment_id, 'appointment_refunds')):
        raise ClinicalError('Resolve outstanding refunds before rescheduling', 409)
    if any(value.get('reservedRefundMinor', 0) for _, value in funds):
        raise ClinicalError('Resolve the outstanding refund before rescheduling', 409)
    price = payment_preview(row['doctorId'], row['feeQuote']['clinicName'])
    quote = {**row['feeQuote'], **{k: price[k] for k in ('policyVersion', 'paymentDeadlineHours', 'cancellationNoticeDays', 'refundPercent', 'noShowRefundPercent')},
             'service': price['service'], 'amountMinor': price['service']['amountMinor']}
    credit = balance(funds)
    difference = quote['amountMinor'] - credit
    # Small surcharges below checkout minimum use a clearly disclosed replacement charge
    # and return the old credit after verification, never silently waive or overcharge it.
    replacement = 0 < difference < 2000
    return {'appointmentId': appointment_id, 'date': target['date'], 'time': target['time'], 'feeQuote': quote,
            'creditMinor': credit, 'differenceMinor': difference, 'chargeMinor': quote['amountMinor'] if replacement else max(0, difference),
            'refundMinor': credit if replacement else max(0, -difference), 'replacementCharge': replacement,
            'revision': row.get('revision', 0), 'policyVersion': quote['policyVersion'], 'expiresAt': (now() + timedelta(minutes=15)).isoformat()}


def create_reschedule_quote(db, actor, appointment_id, payload):
    quote = reschedule_preview(db, actor, appointment_id, payload)
    ref = db.collection('appointment_change_quotes').document()
    row = {**quote, 'actorId': actor['uid'], 'usedBy': None, 'mode': 'sandbox'}
    ref.create(row)
    return {**row, 'id': ref.id}


def reschedule_paid(db, actor, payload):
    staff(actor, STAFF + ('Patient',))
    data = object_payload(payload, {'quoteId', 'idempotencyKey', 'reason', 'patientConsentConfirmed'})
    command_key(data.get('idempotencyKey')); reason = note(data.get('reason'))
    if data.get('patientConsentConfirmed') is not True:
        raise ClinicalError('Confirm the patient agreed to the new date and demo fee')
    quote_id = reference(data.get('quoteId'), 'reschedule quote')
    op_id = hashlib.sha256(('reschedule:' + quote_id).encode()).hexdigest()
    op_ref = db.collection('appointment_financial_changes').document(op_id)
    def commit(tx):
        existing = read(op_ref, tx)
        if existing.exists:
            saved = existing.to_dict()
            booking(db, saved['appointmentId'], tx, actor)
            return saved
        quote_ref = db.collection('appointment_change_quotes').document(quote_id)
        snapshot = read(quote_ref, tx)
        quote = snapshot.to_dict() if snapshot.exists else {}
        if not quote or quote.get('actorId') != actor['uid'] or quote.get('usedBy') or instant(quote['expiresAt']) <= now():
            raise ClinicalError('Reschedule quote expired or is unavailable', 409)
        appointment_id = quote['appointmentId']
        ref, old = booking(db, appointment_id, tx, actor)
        if old.get('revision', 0) != quote['revision'] or old.get('status') != 'confirmed' or old.get('paymentStatus') != 'paid':
            raise ClinicalError('Booking changed. Review a new reschedule quote.', 409)
        if actor['role'] == 'Patient' and instant(old['startsAt']) - now() < PATIENT_CHANGE_NOTICE:
            raise ClinicalError('Rescheduling notice period passed', 409)
        funds = records(db, appointment_id, tx=tx)
        if any(value['state'] not in ('succeeded', 'retried') for _, value in records(db, appointment_id, 'appointment_refunds', tx=tx)):
            raise ClinicalError('Resolve outstanding refunds before rescheduling', 409)
        if any(value.get('reservedRefundMinor', 0) for _, value in funds) or balance(funds) != quote['creditMinor']:
            raise ClinicalError('Payment credit changed. Review the fee again.', 409)
        clinic_selection(db, old['doctorId'], quote['feeQuote']['clinicName'], tx)
        row = normalize({'date': quote['date'], 'time': quote['time'], 'status': 'awaiting_payment' if quote['chargeMinor'] else 'confirmed'}, old)
        if row['startsAt'] <= now():
            raise ClinicalError('The quoted visit time has passed. Choose a future time.', 409)
        due = min(now() + timedelta(hours=quote['feeQuote']['paymentDeadlineHours']), row['startsAt'])
        row.update(originalFeeQuote=old.get('originalFeeQuote', old['feeQuote']), feeQuote=quote['feeQuote'], quoteId=quote_id,
                   paymentDueMinor=quote['chargeMinor'], deferredCreditRefundMinor=quote['creditMinor'] if quote['replacementCharge'] else 0,
                   paymentStatus='partially_paid' if quote['chargeMinor'] else 'paid', bookingStatus=row['status'],
                   checkoutAttemptId=None, changeRequiresAcceptance=bool(quote['chargeMinor']), rescheduleOperationId=op_id,
                   revision=old.get('revision', 0) + 1, competitiveBooking=False, paymentDueAt=due.isoformat() if quote['chargeMinor'] else None,
                   reservationExpiresAt=due.isoformat(), expiryCheckAt=due.isoformat(), paidCreditMinor=quote['creditMinor'])
        locks = prepare_booking(db, tx, row, appointment_id, old)
        prepared = reserve_refunds(db, funds, quote['refundMinor'] if not quote['replacementCharge'] else 0, op_id, appointment_id, 'price_difference')
        operation = {'id': op_id, 'appointmentId': appointment_id, 'kind': 'reschedule', 'reason': reason, 'actorId': actor['uid'],
                     'patientConsentAttestedBy': actor['uid'], 'before': {k: old.get(k) for k in ('date', 'time', 'feeQuote')},
                     'after': quote, 'refundIds': [r['id'] for r in prepared[0]], 'createdAt': now().isoformat(), 'mode': 'sandbox'}
        write_refunds(db, tx, prepared); tx.create(op_ref, operation); tx.update(quote_ref, {'usedBy': op_id})
        tx.set(ref, row); write_locks(tx, locks)
        enqueue(db, tx, row, appointment_id, actor['uid'], old)
        return operation
    result = atomic(db, commit)
    for refund_id in result['refundIds']:
        dispatch_refund(db, refund_id)
    return result
