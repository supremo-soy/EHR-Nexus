"""Shared, fail-closed budgets before expensive upload and document operations.

Firestore transactions, rather than a per-process counter, coordinate API workers.
Counters contain a hashed actor key and expire after two days for operator cleanup.
"""
import hashlib
from datetime import datetime, timedelta, timezone
from functools import wraps
from firebase_admin import firestore
from flask import request, jsonify
from services.clinical_contract import ClinicalError

# 'upload' allows one batch of 10 files and a second attempt within the same minute.
POLICIES = {'upload': (20, 60), 'extract': (10, 60), 'scan-retry': (5, 30), 'join': (6, 30), 'clinic-registration': (5, 30)}


def consume(db, uid, operation, at=None):
    from services.clinical_contract import atomic, read
    minute, hour = POLICIES[operation]
    at = at or datetime.now(timezone.utc)
    identity = hashlib.sha256(uid.encode()).hexdigest()
    windows = [(60, minute), (3600, hour)]
    refs = [(db.collection('operation_budgets').document(
        f'{operation}-{identity}-{seconds}-{int(at.timestamp())//seconds}'), limit)
        for seconds, limit in windows]

    def reserve(tx):
        counts = [(ref, limit, (read(ref, tx).to_dict() or {}).get('count', 0)) for ref, limit in refs]
        if any(count >= limit for _, limit, count in counts):
            raise ClinicalError('Operation limit reached. Wait before retrying.', 429)
        for ref, _, count in counts:
            tx.set(ref, {'count': count + 1, 'expiresAt': at + timedelta(days=2)})
    atomic(db, reserve)


def budget(operation):
    if operation not in POLICIES:
        raise ValueError('Unknown operation budget')
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            try:
                consume(firestore.client(), request.user['uid'], operation)
            except ClinicalError as exc:
                from services.public_errors import expected_error
                response = expected_error(exc)
                return response
            except Exception:
                return jsonify(message='Operation limits could not be verified. Please retry later.'), 503
            return function(*args, **kwargs)
        return wrapped
    return decorate
