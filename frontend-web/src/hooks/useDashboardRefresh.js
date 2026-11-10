import { useEffect, useRef } from 'react';
import { useAuth } from '../context/AuthContext';

const MIN_FOCUS_REFRESH_INTERVAL = 60_000;

export default function useDashboardRefresh(refresh) {
  const { currentUser, sessionBlocked } = useAuth();
  const uid = currentUser?.uid;
  const wasBlocked = useRef(false);

  useEffect(() => {
    const resumed = wasBlocked.current && !sessionBlocked;
    wasBlocked.current = Boolean(sessionBlocked);
    if (!uid || sessionBlocked) return;

    let lastRefresh = Date.now();
    const refreshVisibleDashboard = (force = false) => {
      const now = Date.now();
      if (document.hidden || (!force && now - lastRefresh < MIN_FOCUS_REFRESH_INTERVAL)) return;
      lastRefresh = now;
      refresh();
    };
    const onReturn = () => refreshVisibleDashboard();
    const onPatientChange = () => refreshVisibleDashboard(true);
    if (resumed) refreshVisibleDashboard(true);
    window.addEventListener('focus', onReturn);
    document.addEventListener('visibilitychange', onReturn);
    window.addEventListener('ehr-patients-changed', onPatientChange);
    return () => {
      window.removeEventListener('focus', onReturn);
      document.removeEventListener('visibilitychange', onReturn);
      window.removeEventListener('ehr-patients-changed', onPatientChange);
    };
  }, [uid, sessionBlocked, refresh]);
}
