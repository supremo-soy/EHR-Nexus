"""Durable doctor-owned invitations. Raw setup links/tokens never enter storage."""
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from firebase_admin import auth
from services.clinical_contract import ClinicalError, object_payload, text, read, atomic
from services import invitation_mail

def now(): return datetime.now(timezone.utc)
def fingerprint(value): return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

def audit(tx, db, actor, key, action, outcome):
    from services.audit_events import event
    tx.create(db.collection('auditLogs').document(), event(actor, 'SECRETARY_INVITATION_'+action,
              ['secretary_invitations/'+key], outcome))
def reference(value):
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value):
        raise ClinicalError('Invalid invitation reference')
    return value

def clinics(profile):
    values = [a.get('name') for a in profile.get('affiliations', []) if isinstance(a, dict) and isinstance(a.get('name'), str)]
    return values or [profile.get('clinic') or 'General Clinic']

def actor_profile(db, actor, tx=None):
    row = read(db.collection('users').document(actor['uid']), tx).to_dict() or {}
    if row.get('role') not in ('Doctor', 'Administrator') or row.get('role') != actor.get('role') or row.get('isActive', True) is not True:
        raise ClinicalError('Staff invitation access changed. Sign in again.', 403)
    return row

def owned(db, actor, row, tx=None):
    profile = actor_profile(db, actor, tx)
    if profile['role'] != 'Administrator' and row.get('inviterId') != actor['uid']:
        raise ClinicalError('Invitation is unavailable to this account', 403)
    return profile

def view(row, key):
    status = row.get('state', 'needs-review')
    if status == 'pending' and row['expiresAt'] <= now(): status = 'expired'
    return {**{k: row.get(k) for k in ('name', 'email', 'clinic', 'revision', 'deliveryState')},
            'id': key, 'state': status, 'expiresAt': row['expiresAt'].isoformat(),
            'canResend': status in ('pending', 'expired', 'preparing', 'needs-review') and row.get('deliveryCount', 0) < 5,
            'canRevoke': status not in ('active', 'revoked', 'blocked')}

def create_invitation(db, actor, payload):
    data = object_payload(payload, {'f_name', 'm_name', 'l_name', 'email', 'clinic', 'idempotencyKey'})
    profile = actor_profile(db, actor)
    fields = {}
    for field in ('f_name', 'm_name', 'l_name'):
        fields[field] = text(data.get(field, ''), field, field != 'm_name')
        if len(fields[field]) > 150: raise ClinicalError('Names must contain at most 150 characters')
    email = data.get('email')
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email.strip()):
        raise ClinicalError('Enter a valid secretary email address')
    email = email.strip().lower()
    clinic = data.get('clinic') or clinics(profile)[0]
    if not isinstance(clinic, str) or clinic not in clinics(profile):
        raise ClinicalError('Choose one of your existing clinics')
    key = data.get('idempotencyKey')
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', key):
        raise ClinicalError('An invitation request key is required')
    config = invitation_mail.configuration()  # Refuse before any account mutation.
    identity = fingerprint([actor['uid'], key]); uid = 'invite-'+identity[:48]
    content = {**fields, 'email': email, 'clinic': clinic}
    ref = db.collection('secretary_invitations').document(identity)
    email_ref = db.collection('secretary_invitation_emails').document(fingerprint(email))
    at = now()
    budget_ref = db.collection('secretary_invitation_limits').document(fingerprint([actor['uid'], int(at.timestamp())//3600]))
    def reserve(tx):
        current_actor = actor_profile(db, actor, tx)
        existing = read(ref, tx); reserved = read(email_ref, tx); budget = read(budget_ref, tx).to_dict() or {}
        if clinic not in clinics(current_actor): raise ClinicalError('Clinic access changed', 403)
        if existing.exists:
            old = existing.to_dict()
            if old.get('requestHash') != fingerprint(content): raise ClinicalError('This request key was already used. Refresh before inviting different details.', 409)
            return old, False
        if reserved.exists: raise ClinicalError('This email has an invitation. Refresh invitations or contact the administrator.', 409)
        if budget.get('count', 0) >= 10: raise ClinicalError('Invitation limit reached. Try again next hour.', 429)
        row = {**content, 'name': ' '.join(v for v in fields.values() if v), 'uid': uid, 'inviterId': actor['uid'],
               'requestHash': fingerprint(content), 'state': 'preparing', 'deliveryState': 'not-sent', 'revision': 0,
               'deliveryCount': 0, 'createdAt': at, 'expiresAt': at+timedelta(hours=48)}
        tx.create(ref, row); tx.create(email_ref, {'invitationId': identity})
        tx.set(budget_ref, {'count': budget.get('count', 0)+1, 'expiresAt': at+timedelta(days=2)})
        audit(tx, db, actor, identity, 'CREATE', 'preparing')
        return row, True
    row, fresh = atomic(db, reserve)
    if not fresh: return view(row, identity)
    try:
        prepare_account(db, actor, identity)
        return deliver(db, actor, identity, 0, config)
    except ClinicalError: raise
    except Exception:
        raise ClinicalError('Invitation preparation is unconfirmed. Refresh invitations before retrying; use resend for the reserved invitation.', 503) from None

def prepare_account(db, actor, key):
    ref = db.collection('secretary_invitations').document(key)
    row = ref.get().to_dict() or {}
    owned(db, actor, row)
    if row.get('state') not in ('preparing', 'pending', 'needs-review'):
        raise ClinicalError('This invitation cannot prepare an account', 409)
    try: record = auth.get_user(row['uid'])
    except auth.UserNotFoundError:
        try: record = auth.create_user(uid=row['uid'], email=row['email'], display_name=row['name'], disabled=False)
        except auth.EmailAlreadyExistsError:
            def blocked(tx):
                current = read(ref, tx).to_dict() or {}
                if current.get('state') == 'preparing': tx.update(ref, {'state': 'blocked', 'deliveryState': 'existing-account', 'revision': current['revision']+1})
            atomic(db, blocked)
            raise ClinicalError('An account already uses this email. No existing account was changed; contact the administrator.', 409) from None
    if record.email.lower() != row['email'] or record.disabled:
        raise ClinicalError('Reserved account needs administrator review', 409)
    user_ref = db.collection('users').document(row['uid'])
    def persist(tx):
        current = read(ref, tx).to_dict() or {}; user = read(user_ref, tx)
        owned(db, actor, current, tx)
        if current.get('state') not in ('preparing', 'pending', 'needs-review'):
            raise ClinicalError('Invitation changed before account preparation', 409)
        if user.exists:
            profile = user.to_dict()
            if profile.get('pendingInvitationId') != key or profile.get('isActive') is not False or profile.get('role') != 'Secretary':
                raise ClinicalError('Reserved profile needs administrator review', 409)
        else:
            tx.create(user_ref, {k: row[k] for k in ('uid', 'email', 'name', 'f_name', 'm_name', 'l_name', 'clinic')} | {
                'role': 'Secretary', 'isActive': False, 'pendingInvitationId': key, 'accessRevision': 0, 'createdAt': row['createdAt']})
    atomic(db, persist)

def deliver(db, actor, key, expected, config=None):
    config = config or invitation_mail.configuration()
    ref = db.collection('secretary_invitations').document(reference(key))
    token = secrets.token_urlsafe(32); lease = secrets.token_hex(16); at = now()
    def claim(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Invitation not found', 404)
        row = snap.to_dict(); owned(db, actor, row, tx)
        if row['revision'] != expected: raise ClinicalError('Invitation changed. Refresh before resending.', 409)
        if row['state'] not in ('preparing', 'pending', 'needs-review') or row['deliveryCount'] >= 5:
            raise ClinicalError('Invitation cannot be resent. Contact the administrator.', 409)
        if row.get('lastDeliveryAt') and (at-row['lastDeliveryAt']).total_seconds() < 60:
            raise ClinicalError('Wait one minute before resending this invitation.', 429)
        if row.get('deliveryLeaseUntil') and row['deliveryLeaseUntil'] > at:
            raise ClinicalError('Invitation delivery is still being reconciled. Refresh later.', 409)
        changes = {'state': 'pending', 'deliveryState': 'sending', 'deliveryCount': row['deliveryCount']+1,
                   'revision': expected+1, 'tokenHash': fingerprint(token), 'tokenIssuedAt': int(at.timestamp()),
                   'lastDeliveryAt': at, 'expiresAt': at+timedelta(hours=48), 'deliveryLease': lease,
                   'deliveryLeaseUntil': at+timedelta(minutes=2)}
        tx.update(ref, changes)
        audit(tx, db, actor, key, 'DELIVERY_CLAIM', 'sending')
        return {**row, **changes}
    row = atomic(db, claim)
    outcome = 'unconfirmed'
    try:
        continuation = config['origin']+'/staff/activate#'+urlencode({'invitation': key, 'token': token})
        link = auth.generate_password_reset_link(row['email'], auth.ActionCodeSettings(url=continuation))
        invitation_mail.send_invitation(row['email'], link, continuation)
        outcome = 'sent'
    except Exception:
        # SMTP may accept before a lost acknowledgement: never automatically
        # replay mail, persist its URL, or claim a confirmed delivery failure.
        pass
    def finish(tx):
        current = read(ref, tx).to_dict() or {}
        if current.get('deliveryLease') != lease or current.get('state') != 'pending': return current
        changes = {'deliveryState': outcome, 'deliveryLeaseUntil': None, 'revision': current['revision']+1}
        tx.update(ref, changes)
        audit(tx, db, actor, key, 'DELIVERY_RESULT', outcome)
        return {**current, **changes}
    try: saved = atomic(db, finish)
    except Exception:
        raise ClinicalError('Invitation delivery is unconfirmed. Refresh its status before resending.', 503) from None
    return view(saved, key)

def manage(db, actor, key, payload):
    data = object_payload(payload, {'action', 'expectedRevision'})
    if type(data.get('expectedRevision')) is not int or data['expectedRevision'] < 0:
        raise ClinicalError('Refresh invitations and supply expectedRevision')
    action = data.get('action'); ref = db.collection('secretary_invitations').document(reference(key))
    if action == 'resend':
        snapshot = ref.get()
        if not snapshot.exists: raise ClinicalError('Invitation not found', 404)
        row = snapshot.to_dict(); owned(db, actor, row)
        if row['revision'] != data['expectedRevision']:
            raise ClinicalError('Invitation changed. Refresh before resending.', 409)
        # Preparation is idempotent; a prior lost account-create response does
        # not create a second account. Delivery claim rechecks all permissions.
        prepare_account(db, actor, key)
        return deliver(db, actor, key, data['expectedRevision'])
    if action != 'revoke': raise ClinicalError('Choose resend or revoke')
    def cancel(tx):
        snap = read(ref, tx)
        if not snap.exists: raise ClinicalError('Invitation not found', 404)
        row = snap.to_dict(); owned(db, actor, row, tx)
        if row['revision'] != data['expectedRevision']: raise ClinicalError('Invitation changed. Refresh before cancelling.', 409)
        if row['state'] in ('active', 'revoked', 'blocked'): raise ClinicalError('Invitation is already closed', 409)
        changes = {'state': 'revoked', 'revision': row['revision']+1, 'tokenHash': None, 'deliveryLease': None}
        tx.update(ref, changes)
        audit(tx, db, actor, key, 'REVOKE', 'revoked')
        return {**row, **changes}
    return view(atomic(db, cancel), key)

def activate(db, decoded, payload):
    data = object_payload(payload, {'invitationId', 'token'})
    key = reference(data.get('invitationId')); token = data.get('token')
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token): raise ClinicalError('Invalid invitation', 403)
    at = now(); stamp = decoded.get('auth_time')
    provider = decoded.get('firebase', {})
    if type(stamp) is not int or not -10 <= at.timestamp()-stamp <= 300 or not isinstance(provider, dict) or provider.get('sign_in_provider') != 'password':
        raise ClinicalError('Sign in with your newly set password to activate the invitation.', 401)
    uid = decoded.get('uid') or decoded.get('user_id')
    if not isinstance(uid, str) or not uid or '/' in uid: raise ClinicalError('Invalid invitation identity', 401)
    record = auth.get_user(uid)
    if record.disabled: raise ClinicalError('Account is disabled', 403)
    ref = db.collection('secretary_invitations').document(key); user_ref = db.collection('users').document(uid)
    def commit(tx):
        snap = read(ref, tx); profile = read(user_ref, tx)
        row = snap.to_dict() if snap.exists else {}; user = profile.to_dict() if profile.exists else {}
        inviter = read(db.collection('users').document(row.get('inviterId') or 'missing'), tx).to_dict() or {}
        if (row.get('state') == 'active' and user.get('isActive') is True and user.get('activatedInvitationId') == key
            and row.get('uid') == uid and row.get('email') == str(decoded.get('email', '')).lower()
            and row.get('email') == str(record.email).lower() and hmac.compare_digest(row.get('activationProofHash') or '', fingerprint(token))):
            return  # Lost activation acknowledgement: confirm, never activate twice.
        if (row.get('state') != 'pending' or row.get('expiresAt', at) <= at or row.get('uid') != uid
            or row.get('email') != str(decoded.get('email', '')).lower() or row.get('email') != str(record.email).lower()
            or not hmac.compare_digest(row.get('tokenHash') or '', fingerprint(token))
            or stamp < row.get('tokenIssuedAt', stamp+20)-10
            or user.get('role') != 'Secretary' or user.get('isActive') is not False or user.get('pendingInvitationId') != key
            or inviter.get('role') not in ('Doctor', 'Administrator') or inviter.get('isActive', True) is not True):
            raise ClinicalError('Invitation is expired, changed or unavailable. Ask the clinic for help.', 403)
        if row['clinic'] not in clinics(inviter): raise ClinicalError('The inviting clinic changed. Contact the administrator.', 403)
        tx.update(ref, {'state': 'active', 'activationProofHash': row['tokenHash'], 'tokenHash': None, 'revision': row['revision']+1, 'activatedAt': at, 'deliveryLease': None})
        tx.update(user_ref, {'isActive': True, 'pendingInvitationId': None, 'activatedInvitationId': key,
                            'accessRevision': user.get('accessRevision', 0)+1})
        audit(tx, db, {'uid': uid, 'role': 'Secretary'}, key, 'ACTIVATE', 'active')
    atomic(db, commit)
    return {'state': 'active', 'message': 'Your secretary account is ready. Sign in through the main login page.'}

def list_invitations(db, actor):
    from services.operations import bounded_rows
    profile = actor_profile(db, actor)
    query = db.collection('secretary_invitations')
    if profile['role'] != 'Administrator': query = query.where('inviterId', '==', actor['uid'])
    return [view(s.to_dict(), s.id) for s in bounded_rows(query)]
