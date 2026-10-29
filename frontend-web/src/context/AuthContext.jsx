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
  const [sessionBlocked,setSessionBlocked]=useState(false),[recovering,setRecovering]=useState(false),[recoveryError,setRecoveryError]=useState('');
  const { setTheme } = useTheme();

  // Login function
  const login = useCallback((...args) => {
    setSignInError('');
    resetBrowserSession();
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
    clearLegacyClinicalDrafts();
    if(unconfirmed)setSignInError('Signed out locally. Server session revocation was not confirmed. Review active sessions after signing in again.');
    resetBrowserSession(); applyReadingPreferences();
    return signOut(auth);
  }, []);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      const generation = ++authGeneration.current;
      setLoading(true);
      setUserRole(null);
      setUserProfile(null);
      clearLegacyClinicalDrafts();
      setCurrentUser(user);

      if (user) {
        setSignInError('');
        try {
          const key = beginBrowserSession(user.uid);
          await FrontendAPI.registerBrowserSession(key);
          if (generation !== authGeneration.current) return;
          activateBrowserSession(user.uid, key);
          const profile = await FrontendAPI.getProfile();
          if (generation !== authGeneration.current) return;
          if (!portalForRole(profile.role || 'Patient')) throw Object.assign(new Error('This account role is no longer supported.'), {status: 403});
          setSessionBlocked(false);activityAt.current=Date.now();
          applyReadingPreferences(profile.preferences);
          if (profile.preferences?.theme) setTheme(profile.preferences.theme);
          setUserRole(profile.role || 'Patient');
          setUserProfile(profile);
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
  useEffect(()=>{
    const expired=event=>{if(event.detail?.uid===auth.currentUser?.uid)setSessionBlocked(true);};
    const activity=()=>{activityAt.current=Date.now();};
    window.addEventListener('ehr-session-expired',expired);
    for(const name of ['keydown','pointerdown','touchstart'])window.addEventListener(name,activity,{passive:true});
    return()=>{window.removeEventListener('ehr-session-expired',expired);for(const name of ['keydown','pointerdown','touchstart'])window.removeEventListener(name,activity);};
  },[]);
  useEffect(() => {
    if (!currentUser?.uid || loading) return;
    const generation = authGeneration.current;
    const timer = setInterval(async () => {
      const key = browserSessionKey(currentUser.uid);
      if (!key || sessionBlocked || Date.now()-activityAt.current>300000 || document.visibilityState!=='visible') return;
      try { await FrontendAPI.registerBrowserSession(key); }
      catch (error) { if (generation === authGeneration.current && error.status === 401) setSessionBlocked(true); }
    }, 300000);
    return () => clearInterval(timer);
  }, [currentUser, loading, sessionBlocked]);

  const recoverSession=async()=>{
    if(recovering)return;
    const owner=auth.currentUser;setRecovering(true);setRecoveryError('');
    try{
      await requestRecentAuthentication();
      if(!owner||auth.currentUser!==owner)throw new Error('Account changed. Sign in again.');
      const key=beginBrowserSession(owner.uid,true);
      await FrontendAPI.registerBrowserSession(key);
      if(auth.currentUser!==owner)return;
      activateBrowserSession(owner.uid,key);
      const profile=await FrontendAPI.getProfile();
      if(auth.currentUser!==owner)return;
      setUserRole(profile.role);setUserProfile(profile);setSessionBlocked(false);activityAt.current=Date.now();
      window.dispatchEvent(new Event('session-extend'));
    }catch{setRecoveryError('Sign-in could not be confirmed. Your form is still open. Try again or explicitly sign out.');}
    finally{setRecovering(false);}
  };

  const [sessionExpiring, setSessionExpiring] = useState(false);
  const [countdown, setCountdown] = useState(60);

  // Idle timeout detection with 60-second warning
  useEffect(() => {
    let warningTimeoutId;
    let logoutTimeoutId;
    let countdownIntervalId;
    const WARNING_TIME = 14 * 60 * 1000; // 14 minutes
    const LOGOUT_TIME = 15 * 60 * 1000;  // 15 minutes

    const handleLogout = () => {
      if (auth.currentUser) {
        setSessionExpiring(false);setSessionBlocked(true);
      }
    };

    const handleWarning = () => {
      if (auth.currentUser) {
        setSessionExpiring(true);
        setCountdown(60);
        countdownIntervalId = setInterval(() => {
          setCountdown(prev => {
            if (prev <= 1) {
              clearInterval(countdownIntervalId);
              return 0;
            }
            return prev - 1;
          });
        }, 1000);
      }
    };

    let lastActivityTime = Date.now();

    const resetTimer = (force = false) => {
      const now = Date.now();
      // Throttle rapid mousemove/keydown events to at most once per 2000ms unless forced
      if (!force && now - lastActivityTime < 2000) {
        return;
      }
      lastActivityTime = now;

      setSessionExpiring(false);
      setCountdown(60);
      if (countdownIntervalId) clearInterval(countdownIntervalId);
      if (warningTimeoutId) clearTimeout(warningTimeoutId);
      if (logoutTimeoutId) clearTimeout(logoutTimeoutId);

      warningTimeoutId = setTimeout(handleWarning, WARNING_TIME);
      logoutTimeoutId = setTimeout(handleLogout, LOGOUT_TIME);
    };

    const handleActivity = () => resetTimer(false);
    const forceExtend = () => resetTimer(true);
    window.addEventListener('session-extend', forceExtend);
    window.addEventListener('mousemove', handleActivity, { passive: true });
    window.addEventListener('keydown', handleActivity, { passive: true });

    resetTimer(true);

    return () => {
      if (countdownIntervalId) clearInterval(countdownIntervalId);
      if (warningTimeoutId) clearTimeout(warningTimeoutId);
      if (logoutTimeoutId) clearTimeout(logoutTimeoutId);
      window.removeEventListener('session-extend', forceExtend);
      window.removeEventListener('mousemove', handleActivity);
      window.removeEventListener('keydown', handleActivity);
    };
  }, [logout]);

  const extendSession = () => {
    setSessionExpiring(false);
    setCountdown(60);
    window.dispatchEvent(new Event('session-extend'));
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
    extendSession
  };

  return (
    <AuthContext.Provider value={value}>
      {!loading && children}
      <Modal isOpen={sessionBlocked&&Boolean(currentUser)} onClose={()=>{}} title="Confirm your sign-in" width="max-w-md"><div className="p-6 space-y-4">
        <p>Your application session needs confirmation. Your open form and unsaved notes are kept here. No failed action will be repeated automatically.</p>
        {recoveryError&&<p role="alert" className="text-red-700">{recoveryError}</p>}
        <button type="button" disabled={recovering} onClick={recoverSession} className="min-h-11 rounded-xl bg-blue-700 px-4 text-white disabled:opacity-50">{recovering?'Confirming sign-in...':'Confirm sign-in and keep working'}</button>
        <button type="button" disabled={recovering} onClick={()=>{if(window.confirm('Sign out and leave this workspace? Unsaved changes may be lost.'))logout();}} className="ml-2 min-h-11 rounded-xl border px-4">Sign out</button>
      </div></Modal>
      <Modal isOpen={sessionExpiring} onClose={extendSession} title="Session expiring soon" width="max-w-sm">
        <div className="p-6 space-y-4">
          <p role="status">You will be signed out in {countdown} seconds due to inactivity.</p>
          <div className="flex gap-3">
            <button type="button" onClick={extendSession} className="px-4 py-2 rounded-lg bg-blue-700 text-white">Stay logged in</button>
            <button type="button" onClick={logout} className="px-4 py-2 rounded-lg border">Sign out</button>
          </div>
        </div>
      </Modal>
    </AuthContext.Provider>
  );
};
