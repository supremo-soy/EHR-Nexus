"""Read-only chronological ordering for heterogeneous historical financial dates."""
import base64
import heapq
import json
from datetime import datetime, timezone
from services.clinical_contract import ClinicalError
from services.appointment_billing import reference
from services.operations import record_reads


def timestamp(value):
    try:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if not isinstance(value, datetime):
            return None
        # Legacy naive datetimes are UTC, never the execution host's timezone.
        return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value).astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        return None


def payment_time(row):
    # verifiedAt is the creation time of older verified ledger rows that have
    # neither a provider transaction time nor an explicit creation timestamp.
    return next((parsed for field in ('paidAt', 'createdAt', 'verifiedAt') if (parsed := timestamp(row.get(field))) is not None), None)


def refund_time(row):
    return timestamp(row.get('createdAt'))


def order_key(stamp, identity):
    return (stamp is None, -(stamp - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds() if stamp is not None else 0, identity)


def sorted_history(rows, kind):
    choose = payment_time if kind == 'payment' else refund_time
    return sorted(rows, key=lambda pair: order_key(choose(pair[1]), pair[0]))


def chronological_bookings(db, actor, cursor=None, page_size=25):
    """Select the newest page globally, rather than sorting an ID-ordered page.

    Legacy dates have mixed types and missing values. Read projected metadata
    without changing financial records or requiring an unexecuted backfill.
    Retain only each appointment's latest event and the next page of bookings.
    """
    after = None
    if cursor:
        try:
            if not isinstance(cursor, str) or len(cursor) > 2048:
                raise ValueError()
            row = json.loads(base64.b64decode(cursor + '=' * (-len(cursor) % 4), altchars=b'-_', validate=True))
            if not isinstance(row, dict) or row.get('v') != 2 or row.get('uid') != actor['uid'] or row.get('role') != actor['role']:
                raise ValueError()
            identity = reference(row.get('id'), 'payment cursor')
            at = timestamp(row.get('at'))
            if row.get('at') is not None and (at is None or at.isoformat() != row['at']):
                raise ValueError()
            after = order_key(at, identity)
        except (ValueError, TypeError, KeyError, UnicodeError):
            raise ClinicalError('Invalid payment cursor. Refresh the first page.') from None
    activity = {}
    for collection, fields, choose in (
        ('appointment_payments', ['appointmentId', 'paidAt', 'createdAt', 'verifiedAt'], payment_time),
        ('appointment_refunds', ['appointmentId', 'createdAt'], refund_time),
    ):
        for snap in db.collection(collection).select(fields).stream():
            record_reads(1)
            row = snap.to_dict(); appointment_id = row.get('appointmentId'); at = choose(row)
            if isinstance(appointment_id, str) and at is not None and (appointment_id not in activity or at > activity[appointment_id]):
                activity[appointment_id] = at
    fields = ['patientName', 'patient', 'doctorName', 'doctor', 'date', 'time', 'status', 'doctorId', 'durationMinutes',
              'paymentStatus', 'revision', 'feeQuote', 'paymentDueAt', 'paymentDueMinor', 'checkoutAttemptId', 'deferredCreditRefundMinor']
    query = db.collection('appointments').where('paymentVersion', '==', 1).select(fields)
    def candidates():
        for snap in query.stream():
            record_reads(1)
            at = activity.get(snap.id); key = order_key(at, snap.id)
            if after is None or key > after:
                yield key, snap.id, snap.to_dict(), at
    selected = heapq.nsmallest(page_size + 1, candidates(), key=lambda item: item[0])
    has_more = len(selected) > page_size
    rows = selected[:page_size]
    next_cursor = None
    if has_more:
        _, identity, _, at = rows[-1]
        value = {'v': 2, 'uid': actor['uid'], 'role': actor['role'], 'id': identity, 'at': at.isoformat() if at else None}
        next_cursor = base64.urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).decode().rstrip('=')
    return [(identity, row, at.isoformat() if at else None) for _, identity, row, at in rows], has_more, next_cursor
