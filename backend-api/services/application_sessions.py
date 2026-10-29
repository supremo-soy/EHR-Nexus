"""Server-owned application sessions: bounded leases and sign-in generations."""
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

def sign_in_time(token,now):
    stamp=token.get('auth_time')
    if type(stamp) is not int or not -10<=now-stamp<ABSOLUTE_SECONDS:
        raise SessionError('Sign in again. This sign-in has expired.','SESSION_SIGN_IN_REQUIRED')
    return stamp

def validate(db,uid,token,profile,key,now=None):
    now=time.time() if now is None else now
    stamp=sign_in_time(token,now)
    if profile.get('applicationSessionVersion')!=1:
        raise SessionError('Sign in again to establish the updated application session.','SESSION_SIGN_IN_REQUIRED')
    if not key:raise SessionError('Confirm your sign-in to establish an application session.','SESSION_REQUIRED')
    try:digest=session_digest(uid,key)
    except ClinicalError:raise SessionError('The application session is invalid. Sign in again.','SESSION_INVALID') from None
    row=read(db.collection('accountSessions').document(digest)).to_dict() or {}
    active=profile.get('activeWebSessions',{})
    if (row.get('ownerId')!=uid or row.get('revoked') is not False
        or not future(row.get('expiresAt'),now) or not future(active.get(digest),now)):
        raise SessionError('Your application session expired or was signed out. Confirm your sign-in.')
    if (row.get('authTime')!=stamp or stamp<=profile.get('sessionAuthAfter',-1) or row.get('accessRevision')!=profile.get('accessRevision',0)
        or row.get('role')!=profile.get('role') or not future(row.get('absoluteExpiresAt'),now)):
        raise SessionError('Your sign-in or account access changed. Confirm your sign-in.','SESSION_GENERATION_CHANGED')
    return digest,row

def register(db,actor,key,label,now=None):
    from services.clinical_contract import atomic
    now=time.time() if now is None else now;stamp=sign_in_time(actor,now)
    uid=actor['uid'];digest=session_digest(uid,key)
    user_ref=db.collection('users').document(uid);ref=db.collection('accountSessions').document(digest)
    def commit(tx):
        profile=read(user_ref,tx).to_dict() or {};row=read(ref,tx).to_dict() or {}
        if (profile.get('role')!=actor.get('role') or profile.get('isActive',True) is not True
            or profile.get('pendingInvitationId') or stamp in profile.get('revokedWebAuthTimes',[])
            or stamp<=profile.get('sessionAuthAfter',-1) or row.get('revoked')
            or row and row.get('ownerId')!=uid):
            raise SessionError('This sign-in cannot establish a session. Sign in again.','SESSION_REVOKED')
        same=(row.get('authTime')==stamp and row.get('role')==profile.get('role')
              and row.get('accessRevision')==profile.get('accessRevision',0))
        # A fresh registration performs the cutover atomically. Legacy leases
        # cannot fill every slot and lock the user out of the new policy.
        active={k:v for k,v in profile.get('activeWebSessions',{}).items() if future(v,now)} if profile.get('applicationSessionVersion')==1 else {}
        existing=same and row.get('revoked') is False and future(row.get('expiresAt'),now) and future(row.get('absoluteExpiresAt'),now) and future(active.get(digest),now)
        if not existing and (now-stamp>FRESH_SECONDS or row and not same and stamp<=row.get('authTime',stamp)):
            raise SessionError('Confirm your password to establish or recover this application session.','SESSION_SIGN_IN_REQUIRED')
        if digest not in active and len(active)>=20:raise ClinicalError('Too many sessions. Sign out an older session first.',409)
        absolute=stamp+ABSOLUTE_SECONDS;expiry=min(now+IDLE_SECONDS,absolute)
        active[digest]=expiry
        tx.set(ref,{'ownerId':uid,'label':label,'authTime':stamp,'role':profile['role'],
            'accessRevision':profile.get('accessRevision',0),'createdAt':row.get('createdAt',now),
            'lastSeenAt':now,'expiresAt':expiry,'absoluteExpiresAt':absolute,'revoked':False})
        tx.update(user_ref,{'activeWebSessions':active,'applicationSessionVersion':1})
        return {'status':'success','expiresAt':expiry,'absoluteExpiresAt':absolute,'idleSeconds':IDLE_SECONDS}
    return atomic(db,commit)
