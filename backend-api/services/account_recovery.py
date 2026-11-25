"""Durable Auth/Firestore boundary journal; no passwords or tokens are stored.

An unfinished operation holds a per-account lock. Recovery always reconciles Auth
to the authoritative profile, and only deletes an orphan UID reserved by a create
operation. An ambiguous database response is never evidence of a failed commit.
"""
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from firebase_admin import auth, firestore
from services.clinical_contract import ClinicalError, read


def transact(db, operation):
    from services.clinical_contract import atomic
    return atomic(db, operation)


def begin(db, uid, actor_id, kind, expected=None, authorize=None):
    op_id = uuid4().hex
    ref = db.collection('account_operations').document(op_id)
    lock = db.collection('account_operation_locks').document(uid)
    def reserve(tx):
        actor = read(db.collection('users').document(actor_id), tx).to_dict() or {}
        current = read(db.collection('users').document(uid), tx)
        occupied = read(lock, tx)
        if authorize is not None:
            authorize(tx)
        elif actor.get('role') != 'Administrator' or actor.get('isActive', True) is not True:
            raise ClinicalError('Administrator access changed. Sign in again.', 403)
        if occupied.exists:
            raise ClinicalError('This account has an unfinished access operation. Reconcile it before retrying.', 409)
        if kind == 'create' and current.exists:
            raise ClinicalError('Account identity already exists', 409)
        if kind == 'update' and (not current.exists or current.to_dict().get('accessRevision', 0) != expected):
            raise ClinicalError('This account changed. Refresh users before retrying.', 409)
        tx.create(ref, {'uid': uid, 'actorId': actor_id, 'kind': kind, 'state': 'pending',
                        'revision': 0, 'expectedRevision': expected, 'recoveryToken': op_id,
                        'recoveryLeaseUntil': datetime.now(timezone.utc) + timedelta(minutes=5),
                        'createdAt': firestore.SERVER_TIMESTAMP, 'updatedAt': firestore.SERVER_TIMESTAMP})
        tx.create(lock, {'operationId': op_id})
    transact(db, reserve)
    return op_id


def assert_primary(db, tx, op_id):
    row = read(db.collection('account_operations').document(op_id), tx).to_dict() or {}
    lock = read(db.collection('account_operation_locks').document(row.get('uid', 'missing')), tx).to_dict() or {}
    if (row.get('state') != 'pending' or row.get('recoveryToken') != op_id
            or lock.get('operationId') != op_id
            or not row.get('recoveryLeaseUntil') or row['recoveryLeaseUntil'] <= datetime.now(timezone.utc)):
        raise ClinicalError('This account operation requires reconciliation. Refresh its recovery status.', 409)


def complete(db, op_id, state, actor_id=None, reason=None, token=None):
    ref = db.collection('account_operations').document(op_id)
    def finish(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Recovery operation not found', 404)
        row = snap.to_dict()
        if row.get('recoveryToken') != (token or op_id):
            raise ClinicalError('Recovery ownership changed. Refresh before retrying.', 409)
        lock = db.collection('account_operation_locks').document(row['uid'])
        held = read(lock, tx)
        if not held.exists or held.to_dict().get('operationId') != op_id:
            raise ClinicalError('Recovery ownership changed. Refresh before retrying.', 409)
        changes = {'state': state, 'revision': row.get('revision', 0) + 1, 'updatedAt': firestore.SERVER_TIMESTAMP,
                   'recoveryLeaseUntil': None}
        tx.update(ref, changes)
        if state in ('complete', 'compensated'):
            tx.delete(lock)
        if actor_id:
            tx.create(db.collection('auditLogs').document(), {'action': 'ACCOUNT_RECONCILED',
                'actorId': actor_id, 'userId': actor_id, 'resource': ref.path,
                'reason': reason, 'outcome': state, 'timestamp': firestore.SERVER_TIMESTAMP})
    transact(db, finish)


def synchronize_auth(uid, profile):
    record = auth.get_user(uid)
    claims = record.custom_claims if isinstance(record.custom_claims, dict) else {}
    # Disable before changing claims, then restore the authoritative active state.
    auth.update_user(uid, disabled=True)
    auth.set_custom_user_claims(uid, {**claims, 'role': profile['role']})
    auth.revoke_refresh_tokens(uid)
    auth.update_user(uid, disabled=profile.get('isActive', True) is not True)


def recover(db, op_id, actor_id=None, expected=None, reason=None):
    ref = db.collection('account_operations').document(op_id)
    token = uuid4().hex
    def claim(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Recovery operation not found', 404)
        row = snap.to_dict()
        if actor_id:
            actor = read(db.collection('users').document(actor_id), tx).to_dict() or {}
            if actor.get('role') != 'Administrator' or actor.get('isActive', True) is not True:
                raise ClinicalError('Administrator access changed. Sign in again.', 403)
            if row.get('revision', 0) != expected:
                raise ClinicalError('Recovery operation changed. Refresh before retrying.', 409)
        if row['state'] in ('complete', 'compensated'): return row
        now = datetime.now(timezone.utc)
        if row.get('recoveryLeaseUntil') and row['recoveryLeaseUntil'] > now and (actor_id or row.get('recoveryToken') != op_id):
            raise ClinicalError('Account reconciliation is already running. Refresh its status.', 409)
        tx.update(ref, {'recoveryToken': token, 'recoveryLeaseUntil': now + timedelta(minutes=5)})
        return row
    row = transact(db, claim)
    if row['state'] in ('complete', 'compensated'): return row['state']
    try:
        profile = db.collection('users').document(row['uid']).get()
        if profile.exists:
            from utils.auth import KNOWN_ROLES
            data = profile.to_dict()
            if row['kind'] == 'create' and data.get('creationOperationId') != op_id:
                raise ClinicalError('The created account profile does not match this operation; investigate before recovery', 409)
            if data.get('role') not in KNOWN_ROLES:
                raise ClinicalError('Unsupported profile requires an explicit account review', 409)
            synchronize_auth(row['uid'], data)
            state = 'complete' if row['kind'] == 'create' or data.get('accessRevision', 0) > row.get('expectedRevision', 0) else 'compensated'
        elif row['kind'] == 'create':
            try: auth.delete_user(row['uid'])
            except auth.UserNotFoundError: pass
            state = 'compensated'
        else:
            raise ClinicalError('The authoritative account profile is missing; manual investigation is required', 409)
        complete(db, op_id, state, actor_id, reason, token=token)
        return state
    except Exception:
        # If Firestore is unavailable this write can also fail; the original
        # durable pending journal and lock still survive for explicit recovery.
        try: complete(db, op_id, 'needs-review', token=token)
        except Exception: pass
        raise


def pending(db, limit=50):
    from google.cloud.firestore_v1.base_query import FieldFilter
    docs = list(db.collection('account_operations').where(filter=FieldFilter('state', 'in', ['pending', 'needs-review']))
                .order_by('createdAt').order_by('__name__').limit(limit + 1).stream())
    return {'items': [{'id': d.id, **{k: v for k, v in d.to_dict().items()
                       if k in ('uid', 'actorId', 'kind', 'state', 'revision', 'createdAt', 'updatedAt')}} for d in docs[:limit]],
            'hasMore': len(docs) > limit}
