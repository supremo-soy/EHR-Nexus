import { createContext, useContext, useEffect, useState, useCallback, useRef } from 'react';
import { onAuthStateChanged, signOut } from 'firebase/auth';
import Modal from '../components/ui/Modal';
import { signIn } from '../services/sessionAuth';
import { profileSignInError } from '../services/signInErrors';
import { auth } from '../lib/firebase';
import { FrontendAPI } from '../services/api';
import { clearLegacyClinicalDrafts } from '../utils/draftPrivacy';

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

  // Login function
  const login = useCallback((...args) => {
    setSignInError('');
    return signIn(...args);
  }, []);

  // Logout function
  const logout = useCallback(() => {
    clearLegacyClinicalDrafts();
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
          const profile = await FrontendAPI.getProfile();
          if (generation !== authGeneration.current) return;
          setUserRole(profile.role || 'Patient');
          setUserProfile(profile);
        } catch (error) {
          console.error("Failed to fetch user profile:", error);
          if (generation !== authGeneration.current) return;
          setSignInError(profileSignInError(error));
          setCurrentUser(null);
          await logout();
        }
      } else {
        setUserRole(null);
      }

      if (generation === authGeneration.current) setLoading(false);
    });

    return unsubscribe;
  }, [logout]);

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
        logout().then(() => {
          window.location.href = '/';
        });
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
