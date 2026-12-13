import AppLoader from '../components/ui/AppLoader';
import AppSkeleton from '../components/ui/AppSkeleton';
import { clearViews, markSignedIn, rememberViews, wasSignedIn } from '../utils/viewCache';
import {reportClientFailure} from '../services/clientDiagnostics';
import { portalForRole } from '../utils/portalRoles';
import { createContext, useContext, useEffect, useState, useCallback, useRef } from 'react';
import { onAuthStateChanged, signOut } from 'firebase/auth';
import Modal from '../components/ui/Modal';
import { signIn } from '../services/sessionAuth';
import { profileSignInError } from '../services/signInErrors';
import { auth } from '../lib/firebase';
import { FrontendAPI } from '../services/api';
import { clearLegacyClinicalDrafts } from '../utils/draftPrivacy';
import { beginBrowserSession, activateBrowserSession, browserSessionKey, browserSessionHeader, resetBrowserSession } from '../services/browserSessions';
import { applyReadingPreferences } from '../utils/accountPreferences';
import { useTheme } from '../hooks/useTheme';
import { createScreenTimeout, screenSyncKey, acceptsSessionPolicy } from '../services/screenTimeout';
import {requestRecentAuthentication} from '../services/recentAuth';

const AuthContext = createContext();

export const useAuth = () => {
  return useContext(AuthContext);
};

export const AuthProvider = ({ children }) => {
  const [currentUser, setCurrentUser] = useState(null);
  const [userRole, setUserRole] = useState(null); // Will fetch from Flask/Firestore later
  const [userProfile, setUserProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [signInError, setSignInError] = useState('');
  const authGeneration = useRef(0);
  const activityAt=useRef(0);
  const screen = useRef(null), lease = useRef({}), recoveryBusy = useRef(false);
  const [screenState, setScreenState] = useState({ warning: false, countdown: 60, reason: 'screen' });
  const [extending, setExtending] = useState(false);
  const [sessionBlocked,setSessionBlocked]=useState(false),[recovering,setRecovering]=useState(false),[recoveryError,setRecoveryError]=useState('');
  const { setTheme } = useTheme();

  const applySessionPolicy = useCallback((policy, uid) => {
    if (!policy || !uid || auth.currentUser?.uid !== uid || !acceptsSessionPolicy(lease.current, policy)) return;
    lease.current = policy; screen.current?.updateLease(policy);
  }, []);

  // Login function
  const login = useCallback((...args) => {
    setSignInError('');
    resetBrowserSession();
    rememberViews(args[2] === true);
    return signIn(...args);
  }, []);

  // Logout function
  const logout = useCallback(async (options = {}) => {
    const owner=auth.currentUser;
    let unconfirmed=false;
    if (!options.sessionRevoked && browserSessionHeader(owner?.uid)) {
      try{await FrontendAPI.endCurrentBrowserSession();}catch{unconfirmed=true;}
    }
    // A delayed sign-out acknowledgement must not clear a replacement account.
    if(auth.currentUser!==owner)return;
    clearLegacyClinicalDrafts(); clearViews(); markSignedIn(false);
    if(unconfirmed)setSignInError(previous => previous
      ? `${previous} Server session revocation was not confirmed.`
      : 'Signed out locally. Server session revocation was not confirmed. Review active sessions after signing in again.');
    resetBrowserSession(); applyReadingPreferences();
    try { if (owner?.uid) localStorage.removeItem(screenSyncKey(owner.uid)); } catch { /* In-memory sign-out still completes. */ }
    return signOut(auth);
  }, []);

  useEffect(() => {
    // Temporary failures (backend starting, tunnel hiccup, brief database error) are retried
    // with short waits before the user sees an error. Permission and session denials are not retried.
    const transient = error => !error?.status || error.status === 408 || error.status === 429 || error.status >= 500;
    const withRetry = async (call, generation) => {
      const waits = [800, 1600, 3200, 5000];
      for (let attempt = 0; ; attempt += 1) {
        try { return await call(); }
        catch (error) {
          if (attempt >= waits.length || !transient(error) || generation !== authGeneration.current) throw error;
          await new Promise(resolve => setTimeout(resolve, waits[attempt]));
        }
      }
    };
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      const generation = ++authGeneration.current;
      setLoading(true);
      setUserRole(null);
      setUserProfile(null);
      clearLegacyClinicalDrafts();
      setCurrentUser(user);

      if (user) {
        clearViews(user.uid); // another account's remembered screens never show
        setSignInError('');
        try {
          const key = beginBrowserSession(user.uid);
          const initialLease = await withRetry(() => FrontendAPI.registerBrowserSession(key), generation);
          if (generation !== authGeneration.current) return;
          lease.current = initialLease;
          activateBrowserSession(user.uid, key);
          const profile = await withRetry(() => FrontendAPI.getProfile(), generation);
          if (generation !== authGeneration.current) return;
          if (!portalForRole(profile.role || 'Patient')) throw Object.assign(new Error('This account role is no longer supported.'), {status: 403});
          setSessionBlocked(false);activityAt.current=Date.now();
          applyReadingPreferences(profile.preferences);
          if (profile.preferences?.theme) setTheme(profile.preferences.theme);
          setUserRole(profile.role || 'Patient');
          setUserProfile(profile); markSignedIn(true);
        } catch (error) {
          reportClientFailure('AuthContext',error);
          if (generation !== authGeneration.current) return;
          setSignInError(profileSignInError(error));
          setCurrentUser(null);
          await logout();
        }
      } else {
        resetBrowserSession(); applyReadingPreferences();
        setUserRole(null);
      }

      if (generation === authGeneration.current) setLoading(false);
    });

    return unsubscribe;
  }, [logout, setTheme]);
  useEffect(() => {
    const expired = event => {
      if (event.detail?.uid === auth.currentUser?.uid) {
        screen.current?.lock('server'); setSessionBlocked(true);
      }
    };
    window.addEventListener('ehr-session-expired', expired);
    return () => window.removeEventListener('ehr-session-expired', expired);
  }, []);
  useEffect(() => {
    if (!currentUser?.uid || loading) return;
    const owner = currentUser, generation = authGeneration.current;
    let live = true, peerRecovering = false;
    const controller = createScreenTimeout({
      uid: owner.uid, minutes: userProfile?.preferences?.screenTimeoutMinutes,
      onChange: state => { if (live) {
        const next = { ...state, countdown: state.warning ? state.countdown : 60 };
        setScreenState(previous => Object.keys(next).every(key => previous[key] === next[key]) ? previous : next);
        setSessionBlocked(state.locked);
      } },
      onActivity: at => { activityAt.current = at; },
      onPreference: minutes => {
        if (!live || auth.currentUser !== owner) return;
        setUserProfile(previous => ({ ...previous, preferences: { ...previous?.preferences, screenTimeoutMinutes: minutes } }));
        const key = browserSessionKey(owner.uid);
        // A storage notification cannot disable server deadlines on its own.
        // Obtain this tab's policy from an authenticated server response.
        FrontendAPI.registerBrowserSession(key).then(confirmed => {
          if (live && auth.currentUser === owner) applySessionPolicy(confirmed, owner.uid);
        }).catch(error => { if (live && error.status === 401) controller.lock('server'); });
      },
      onPeerUnlock: async confirmedAt => {
        if (peerRecovering || recoveryBusy.current || !live || auth.currentUser !== owner) return;
        peerRecovering = true; recoveryBusy.current = true;
        try {
          // A peer's message is only a hint. Verify Firebase and this tab's own
          // server lease before clearing the overlay; session keys stay tab-local.
          const token = await owner.getIdTokenResult(true);
          const authenticatedAt = Number(token.claims?.auth_time);
          const previousAuthTime = Number.isFinite(lease.current.authTime) ? lease.current.authTime : Number.isFinite(lease.current.absoluteExpiresAt) ? lease.current.absoluteExpiresAt - 28800 : NaN;
          if (!Number.isFinite(authenticatedAt) || !Number.isFinite(previousAuthTime) || authenticatedAt < confirmedAt / 1000 - 5 || authenticatedAt <= previousAuthTime) return;
          if (!live || auth.currentUser !== owner) return;
          const key = beginBrowserSession(owner.uid, true);
          const confirmed = await FrontendAPI.registerBrowserSession(key);
          if (!live || auth.currentUser !== owner) return;
          activateBrowserSession(owner.uid, key);
          const profile = await FrontendAPI.getProfile();
          if (!live || auth.currentUser !== owner) return;
          applySessionPolicy(confirmed, owner.uid); setUserProfile(profile); setUserRole(profile.role);
          controller.unlock(false); setRecoveryError('');
        } catch { if (live) controller.lock('server', false); }
        finally { peerRecovering = false; recoveryBusy.current = false; }
      },
    });
    screen.current = controller; controller.updateLease(lease.current);
    const timer = setInterval(async () => {
      const key = browserSessionKey(owner.uid);
      if (!key || Date.now() - activityAt.current > 300000) return;
      // The overlay pauses background renewal even when its controls are used.
      if (screen.current !== controller || controller.isLocked()) return;
      try {
        const confirmed = await FrontendAPI.registerBrowserSession(key);
        if (live && generation === authGeneration.current) applySessionPolicy(confirmed, owner.uid);
      } catch (error) { if (live && generation === authGeneration.current && error.status === 401) controller.lock('server'); }
    }, 300000);
    return () => { live = false; clearInterval(timer); controller.destroy(); if (screen.current === controller) screen.current = null; };
    // Preferences update the running timer below, without resetting inactivity.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentUser, loading, applySessionPolicy]);
  useEffect(() => { screen.current?.updateMinutes(userProfile?.preferences?.screenTimeoutMinutes); }, [userProfile?.preferences?.screenTimeoutMinutes]);

  const recoverSession=async()=>{
    if(recoveryBusy.current)return;
    recoveryBusy.current=true;
    const owner=auth.currentUser;setRecovering(true);setRecoveryError('');
    try{
      await requestRecentAuthentication();
      if(!owner||auth.currentUser!==owner)throw new Error('Account changed. Sign in again.');
      const key=beginBrowserSession(owner.uid,true);
      const confirmed = await FrontendAPI.registerBrowserSession(key);
      if(auth.currentUser!==owner)return;
      activateBrowserSession(owner.uid,key);
      const profile=await FrontendAPI.getProfile();
      if(auth.currentUser!==owner)return;
      setUserRole(profile.role);setUserProfile(profile);setSessionBlocked(false);activityAt.current=Date.now();
      applySessionPolicy(confirmed, owner.uid); screen.current?.unlock();
    }catch{setRecoveryError('Sign-in could not be confirmed. Your form is still open. Try again or explicitly sign out.');}
    finally{recoveryBusy.current=false;setRecovering(false);}
  };

  const sessionExpiring = screenState.warning && !sessionBlocked && Boolean(currentUser) && !loading;
  const countdown = screenState.countdown;
  const extendSession = async () => {
    if (extending || !currentUser || sessionBlocked) return;
    const owner = currentUser, key = browserSessionKey(owner.uid);
    setExtending(true); setRecoveryError('');
    try {
      // Explicit user activity renews only a still-valid server session.
      const confirmed = await FrontendAPI.registerBrowserSession(key);
      if (auth.currentUser !== owner) return;
      applySessionPolicy(confirmed, owner.uid); screen.current?.activity(true);
    } catch {
      if (auth.currentUser === owner) { screen.current?.lock('server'); setRecoveryError('Your session could not be renewed. Confirm your sign-in to continue.'); }
    } finally { setExtending(false); }
  };

  const value = {
    currentUser,
    userRole,
    userProfile,
    loading,
    signInError,
    login,
    logout,
    setUserRole,
    setUserProfile,
    sessionExpiring,
    sessionBlocked,
    extendSession,
    applySessionPolicy
  };

  return (
    <AuthContext.Provider value={value}>
      {loading ? (wasSignedIn() ? <AppSkeleton /> : <AppLoader message="Checking your sign-in..." />) : children}
      <Modal isOpen={sessionBlocked&&Boolean(currentUser)} onClose={()=>{}} title="Confirm your sign-in" width="max-w-md"><div className="p-6 space-y-4">
        <p>{screenState.reason === 'screen' ? 'Your screen is locked due to inactivity. Confirm your sign-in to unlock.' : 'Your server session requires confirmation. This can happen after sign-out, revoked access, or a session-policy change.'} Your open form and unsaved notes are kept here. No failed action will be repeated automatically.</p>
        {recoveryError&&<p role="alert" className="text-red-700">{recoveryError}</p>}
        <button type="button" disabled={recovering} onClick={recoverSession} className="min-h-11 rounded-xl bg-blue-700 px-4 text-white disabled:opacity-50">{recovering?'Confirming sign-in...':'Confirm sign-in and keep working'}</button>
        <button type="button" disabled={recovering} onClick={()=>{if(window.confirm('Sign out and leave this workspace? Unsaved changes may be lost.'))logout();}} className="ml-2 min-h-11 rounded-xl border px-4">Sign out</button>
      </div></Modal>
      <Modal isOpen={sessionExpiring} onClose={extendSession} title={screenState.reason === 'server' ? 'Session expiring soon' : 'Screen locking soon'} width="max-w-sm">
        <div className="p-6 space-y-4">
          <p role="status">{screenState.reason === 'server' ? 'Your server session needs confirmation' : 'Your screen will lock'} in {countdown} seconds due to inactivity. Your unsaved work stays open.</p>
          <div className="flex gap-3">
            <button type="button" disabled={extending} onClick={extendSession} className="min-h-11 px-4 py-2 rounded-lg bg-blue-700 text-white disabled:opacity-50">{extending ? 'Checking session...' : 'Stay signed in'}</button>
            <button type="button" onClick={() => { if (window.confirm('Sign out and leave this workspace? Unsaved changes may be lost.')) logout(); }} className="min-h-11 px-4 py-2 rounded-lg border">Sign out</button>
          </div>
        </div>
      </Modal>
    </AuthContext.Provider>
  );
};
