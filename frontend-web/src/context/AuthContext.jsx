import React, { createContext, useContext, useEffect, useState } from 'react';
import { onAuthStateChanged, signInWithEmailAndPassword, signOut, setPersistence, browserSessionPersistence } from 'firebase/auth';
import { auth } from '../lib/firebase';
import { FrontendAPI } from '../services/api';

const AuthContext = createContext();

export const useAuth = () => {
  return useContext(AuthContext);
};

export const AuthProvider = ({ children }) => {
  const [currentUser, setCurrentUser] = useState(null);
  const [userRole, setUserRole] = useState(null); // Will fetch from Flask/Firestore later
  const [userProfile, setUserProfile] = useState(null);
  const [loading, setLoading] = useState(true);

  // Login function with per-tab session isolation
  const login = async (email, password) => {
    try {
      await setPersistence(auth, browserSessionPersistence);
    } catch (e) {
      console.warn('Session persistence error:', e);
    }
    return signInWithEmailAndPassword(auth, email, password);
  };

  // Logout function
  const logout = () => {
    return signOut(auth);
  };

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      setCurrentUser(user);
      
      if (user) {
        try {
          const profile = await FrontendAPI.getProfile();
          console.log("User logged in:", user.email, "Role:", profile.role);
          setUserRole(profile.role || 'Patient');
          setUserProfile(profile);
        } catch (error) {
          console.error("Failed to fetch user profile:", error);
          setUserRole('Patient'); // Safe default
          setUserProfile(null);
        }
      } else {
        setUserRole(null);
      }
      
      setLoading(false);
    });

    return unsubscribe;
  }, []);

  const [sessionExpiring, setSessionExpiring] = useState(false);
  const [countdown, setCountdown] = useState(60);

  // Automatic idle logout is disabled so background tabs (e.g., Doctor, Patient, Secretary)
  // remain logged in while testing and do not get automatically kicked out.
  const extendSession = () => {
    setSessionExpiring(false);
  };

  const value = {
    currentUser,
    userRole,
    userProfile,
    loading,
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
      {sessionExpiring && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-800 rounded-2xl p-6 max-w-sm w-full mx-4 shadow-2xl border border-slate-200 dark:border-slate-700 text-center space-y-4">
            <div className="w-12 h-12 rounded-full bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400 mx-auto flex items-center justify-center text-xl font-bold">
              ⏳
            </div>
            <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100">Session Expiring Soon</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              You will be signed out in <span className="font-bold text-rose-500">{countdown}s</span> due to inactivity.
            </p>
            <div className="flex gap-3 pt-2">
              <button
                onClick={extendSession}
                className="flex-1 py-2.5 px-4 bg-primary hover:bg-primary/90 text-white font-semibold rounded-xl transition-all shadow-md shadow-primary/20"
              >
                Stay Logged In
              </button>
              <button
                onClick={logout}
                className="py-2.5 px-4 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 font-semibold rounded-xl transition-all"
              >
                Logout
              </button>
            </div>
          </div>
        </div>
      )}
    </AuthContext.Provider>
  );
};
