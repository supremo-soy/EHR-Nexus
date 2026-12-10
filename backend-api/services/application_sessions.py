"""Server-owned sessions: per-account timeout policy and enforced sign-in generations."""
import time
import math
from services.clinical_contract import ClinicalError,read
from services.account_settings import session_digest

IDLE_SECONDS=900
ABSOLUTE_SECONDS=28800
FRESH_SECONDS=300
BOOTSTRAP_ENDPOINTS={'account.register_session'}

def future(value,now):
    return type(value) in (int,float) and math.isfinite(value) and value>now

class SessionError(ClinicalError):
    def __init__(self,message,code='SESSION_EXPIRED'):
        super().__init__(message,401);self.code=code

def timeouts_disabled(profile):
    value = (profile.get('preferences') or {}).get('screenTimeoutMinutes')
    return type(value) is int and value == 0


def active_lease(row, active_expiry, now, disabled=False):
    if disabled and row.get('timeoutsDisabled') is True:
        return 'expiresAt' in row and 'absoluteExpiresAt' in row and row['expiresAt'] is None and row['absoluteExpiresAt'] is None and active_expiry is None
    return future(row.get('expiresAt'), now) and future(row.get('absoluteExpiresAt'), now) and future(active_expiry, now)


def session_policy(row, policy_revision=None):
    disabled = row.get('timeoutsDisabled') is True
    return {'expiresAt': row.get('expiresAt'), 'absoluteExpiresAt': row.get('absoluteExpiresAt'),
            'idleSeconds': None if disabled else IDLE_SECONDS, 'timeoutsDisabled': disabled, 'authTime': row.get('authTime'),
            'policyRevision': row.get('policyRevision', 0) if policy_revision is None else policy_revision}


def live_session_identity(uid, profile, row):
    stamp = row.get('authTime')
    return (row.get('ownerId') == uid and row.get('revoked') is False
            and row.get('role') == profile.get('role') and row.get('accessRevision') == profile.get('accessRevision', 0)
            and type(stamp) is int and stamp > profile.get('sessionAuthAfter', -1)
            and stamp not in profile.get('revokedWebAuthTimes', []))


def prepare_timeout_change(db, tx, uid, profile, preferences, now=None):
    """Read every affected lease before writes; never revive expired/revoked sessions."""
    now = time.time() if now is None else now
    old_disabled = timeouts_disabled(profile)
    new_disabled = timeouts_disabled({'preferences': preferences})
    if old_disabled == new_disabled and not new_disabled:
        return None, []
    current = profile.get('activeWebSessions') or {}
    if len(current) > 20:
        raise ClinicalError('Session list needs review before changing timeout policy', 409)
    active, writes = {}, []
    for digest, expiry in current.items():
        ref = db.collection('accountSessions').document(digest)
        row = read(ref, tx).to_dict() or {}
        stamp = row.get('authTime')
        if not live_session_identity(uid, profile, row) or not active_lease(row, expiry, now, old_disabled):
            continue
        absolute = None if new_disabled else stamp + ABSOLUTE_SECONDS
        deadline = None if new_disabled else min(now + IDLE_SECONDS, absolute)
        active[digest] = deadline
        writes.append((ref, {'expiresAt': deadline, 'absoluteExpiresAt': absolute, 'timeoutsDisabled': new_disabled}))
    return active, writes


def sign_in_time(token,now,disabled=False):
    stamp=token.get('auth_time')
    if type(stamp) is not int or now-stamp < -10 or (not disabled and now-stamp >= ABSOLUTE_SECONDS):
        raise SessionError('Sign in again. This sign-in has expired.','SESSION_SIGN_IN_REQUIRED')
    return stamp

def validate(db,uid,token,profile,key,now=None,transaction=None,session=None):
    now=time.time() if now is None else now
    disabled=timeouts_disabled(profile)
    stamp=sign_in_time(token,now,disabled)
    if profile.get('applicationSessionVersion')!=1:
        raise SessionError('Sign in again to establish the updated application session.','SESSION_SIGN_IN_REQUIRED')
    if not key:raise SessionError('Confirm your sign-in to establish an application session.','SESSION_REQUIRED')
    try:digest=session_digest(uid,key)
    except ClinicalError:raise SessionError('The application session is invalid. Sign in again.','SESSION_INVALID') from None
    # `session` is a copy from services.auth_cache; every check below still runs on it.
    row=session if session is not None else (read(db.collection('accountSessions').document(digest),transaction).to_dict() or {})
    active=profile.get('activeWebSessions',{})
    if (row.get('ownerId')!=uid or row.get('revoked') is not False
        or digest not in active or not active_lease(row, active.get(digest), now, disabled)):
        raise SessionError('Your application session expired or was signed out. Confirm your sign-in.')
    if (row.get('authTime')!=stamp or stamp<=profile.get('sessionAuthAfter',-1) or row.get('accessRevision')!=profile.get('accessRevision',0)
        or row.get('role')!=profile.get('role')):
        raise SessionError('Your sign-in or account access changed. Confirm your sign-in.','SESSION_GENERATION_CHANGED')
    return digest,row

def register(db,actor,key,label,now=None):
    from services.clinical_contract import atomic
    now=time.time() if now is None else now
    uid=actor['uid'];digest=session_digest(uid,key)
    user_ref=db.collection('users').document(uid);ref=db.collection('accountSessions').document(digest)
    def commit(tx):
        profile=read(user_ref,tx).to_dict() or {};row=read(ref,tx).to_dict() or {}
        disabled=timeouts_disabled(profile);stamp=sign_in_time(actor,now,disabled)
        if (profile.get('role')!=actor.get('role') or profile.get('isActive',True) is not True
            or profile.get('pendingInvitationId') or stamp in profile.get('revokedWebAuthTimes',[])
            or stamp<=profile.get('sessionAuthAfter',-1) or row.get('revoked')
            or row and row.get('ownerId')!=uid):
            raise SessionError('This sign-in cannot establish a session. Sign in again.','SESSION_REVOKED')
        same=(row.get('authTime')==stamp and row.get('role')==profile.get('role')
              and row.get('accessRevision')==profile.get('accessRevision',0))
        # A fresh registration performs the cutover atomically. Legacy leases
        # cannot fill every slot and lock the user out of the new policy.
        active={k:v for k,v in profile.get('activeWebSessions',{}).items() if future(v,now) or (disabled and v is None)} if profile.get('applicationSessionVersion')==1 else {}
        if disabled:
            nonexpiring = [key for key, expiry in active.items() if expiry is None]
            if len(nonexpiring) > 20: raise ClinicalError('Session list needs review', 409)
            for key in nonexpiring:
                saved = row if key == digest else read(db.collection('accountSessions').document(key), tx).to_dict() or {}
                if not live_session_identity(uid, profile, saved) or not active_lease(saved, None, now, True): active.pop(key, None)
        existing=same and row.get('revoked') is False and digest in active and active_lease(row, active.get(digest), now, disabled)
        if not existing and (now-stamp>FRESH_SECONDS or row and not same and stamp<=row.get('authTime',stamp)):
            raise SessionError('Confirm your password to establish or recover this application session.','SESSION_SIGN_IN_REQUIRED')
        # At the 20-session limit a new sign-in signs out the oldest session
        # (earliest expiry; non-expiring sessions first) instead of locking the user out.
        while digest not in active and len(active)>=20:
            oldest=min(active,key=lambda key:(active[key] is not None,active[key] or 0))
            active.pop(oldest)
            tx.set(db.collection('accountSessions').document(oldest),{'revoked':True,'revokedAt':now,'revokedReason':'session-limit'},merge=True)
        absolute=None if disabled else stamp+ABSOLUTE_SECONDS
        expiry=None if disabled else min(now+IDLE_SECONDS,absolute)
        active[digest]=expiry
        tx.set(ref,{'ownerId':uid,'label':label,'authTime':stamp,'role':profile['role'],
            'accessRevision':profile.get('accessRevision',0),'createdAt':row.get('createdAt',now),
            'lastSeenAt':now,'expiresAt':expiry,'absoluteExpiresAt':absolute,'timeoutsDisabled':disabled,'revoked':False})
        tx.update(user_ref,{'activeWebSessions':active,'applicationSessionVersion':1})
        return {'status':'success', **session_policy({'expiresAt':expiry,'absoluteExpiresAt':absolute,'timeoutsDisabled':disabled,'authTime':stamp}, profile.get('settingsRevision', 0))}
    return atomic(db,commit)
