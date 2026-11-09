import { useEffect, useRef } from 'react';
import { useAuth } from '../context/AuthContext';

const REFRESH_INTERVAL = 30_000;

export default function useDashboardRefresh(refresh) {
  const { currentUser, sessionBlocked } = useAuth();
  const uid = currentUser?.uid;
  const wasBlocked = useRef(false);

  useEffect(() => {
    const resumed = wasBlocked.current && !sessionBlocked;
    wasBlocked.current = Boolean(sessionBlocked);
    if (!uid || sessionBlocked) return;

    let lastRefresh = -Infinity;
    const refreshVisibleDashboard = () => {
      const now = Date.now();
      if (document.hidden || now - lastRefresh < 1000) return;
      lastRefresh = now;
      refresh();
    };
    if (resumed) refreshVisibleDashboard();
    const timer = window.setInterval(refreshVisibleDashboard, REFRESH_INTERVAL);
    window.addEventListener('focus', refreshVisibleDashboard);
    document.addEventListener('visibilitychange', refreshVisibleDashboard);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', refreshVisibleDashboard);
      document.removeEventListener('visibilitychange', refreshVisibleDashboard);
    };
  }, [uid, sessionBlocked, refresh]);
}
