import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { FrontendAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { notificationVisible } from '../utils/accountPreferences';
import { documentNotificationTarget } from '../utils/documentNotifications';
import { isIdle, RESUMED } from '../utils/userActivity';

function notificationPage(value) {
  if (Array.isArray(value)) return {notifications:value,nextCursor:null};
  if (!Array.isArray(value?.notifications) || !(value.nextCursor === null || typeof value.nextCursor === 'string')) throw new Error('Notifications could not be read. Please retry.');
  return value;
}

export function useNotifications() {
  const { currentUser, userRole, userProfile, sessionBlocked } = useAuth();
  const navigate = useNavigate();
  const uid = currentUser?.uid;
  const owner = useRef(uid);
  const generation = useRef(0);
  const [error, setError] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [nextCursor, setNextCursor] = useState(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const paging = useRef(false);
  const latest = useRef(null);
  const fetching = useRef(null);
  const fetchNotifications = useCallback(async (history = true) => {
    if (!uid || paging.current || (!history && fetching.current)) return;
    const run = ++generation.current;
    fetching.current = run;
    if (history) setLoading(true);
    const anchor = history ? null : latest.current;
    try {
      const data = notificationPage(await FrontendAPI.getNotifications({
        pageSize: history || anchor ? 50 : 10,
        ...(anchor ? { newerThan: anchor } : {}),
      }));
      if (owner.current !== uid || generation.current !== run) return;
      setError(null);
      if (data.notifications.length || !anchor) latest.current = data.notifications[0]?.id ?? null;
      if (!anchor || data.nextCursor) {
        setNotifications(data.notifications);
        setNextCursor(data.nextCursor);
      } else if (data.notifications.length) {
        const newIds = new Set(data.notifications.map(item => item.id));
        setNotifications(previous => [...data.notifications, ...previous.filter(item => !newIds.has(item.id))]);
      }
    } catch (cause) {
      if (owner.current === uid && generation.current === run) {
        if (anchor && cause.status === 400) latest.current = null;
        else setError(cause);
      }
    } finally {
      if (fetching.current === run) fetching.current = null;
      if (owner.current === uid && generation.current === run) setLoading(false);
    }
  }, [uid]);
  useEffect(() => {
    const actor = owner, requests = generation;
    actor.current = uid; paging.current=false; fetching.current=null; latest.current=null; setNextCursor(null); setLoadingMore(false); setNotifications([]); setError(null); setLoading(Boolean(uid));
    return () => { actor.current = undefined; requests.current++; };
  }, [uid, fetchNotifications]);
  useEffect(() => {
    if (!uid || sessionBlocked) return;
    let last = 0;
    const poll = () => { if (!document.hidden && !isIdle()) { last = Date.now(); fetchNotifications(false); } };
    // Returning to the tab checks at once, unless the last check was under 30 seconds ago.
    const returned = () => { if (Date.now() - last >= 30000) poll(); };
    poll();
    // Check every 2 minutes (Firestore read quota).
    const interval = setInterval(poll, 120000);
    document.addEventListener('visibilitychange', returned); window.addEventListener(RESUMED, returned);
    return () => { clearInterval(interval); document.removeEventListener('visibilitychange', returned); window.removeEventListener(RESUMED, returned); };
  }, [uid, sessionBlocked, fetchNotifications]);
  const loadMore = async () => {
    if (!uid || !nextCursor || paging.current) return;
    const run=++generation.current;
    paging.current=run; setLoadingMore(true);
    try {
      const page=notificationPage(await FrontendAPI.getNotifications({pageSize:50,cursor:nextCursor}));
      if (owner.current !== uid || generation.current !== run) return;
      setNotifications(previous=>[...new Map([...previous,...page.notifications].map(item=>[item.id,item])).values()]);
      setNextCursor(page.nextCursor); setError(null);
    } catch(cause) { if(owner.current===uid && generation.current===run)setError(cause); }
    finally { if(owner.current===uid && paging.current===run) {paging.current=false;setLoadingMore(false);} }
  };
  const markAsRead = async (id, { open = true } = {}) => {
    const notification = notifications.find(item => item.id === id);
    if (!notification) return false;
    try {
      if (!notification.read) await FrontendAPI.markNotificationRead(id);
      if (owner.current !== uid) return false;
      generation.current++;
      setLoading(false);
      setNotifications(previous => previous.map(item => item.id === id ? { ...item, read: true } : item));
      const path = { Patient: '/patient/records', Secretary: '/secretary/requests', Doctor: '/dashboard/requests' }[userRole];
      if (open && path && notification.kind === 'record-request' && notification.href === path) navigate(path);
      const appointmentPath = {Patient:'/patient/appointments',Doctor:'/dashboard/appointments',Secretary:'/secretary/appointments'}[userRole];
      if (open && appointmentPath && notification.kind === 'appointment-update' && notification.href === appointmentPath) navigate(appointmentPath);
      if (open && userRole === 'ClinicAdmin' && notification.kind === 'doctor-invitation' && notification.href === '/clinic/doctors') navigate('/clinic/doctors');
      if (open && userRole === 'Patient' && notification.kind === 'doctor-order' && notification.href === '/patient/orders') navigate('/patient/orders');
      const documentTarget=documentNotificationTarget(notification,userRole);
      if(open&&documentTarget)navigate(documentTarget.path,{state:{uploadedDocument:{id:documentTarget.id,ownerId:uid,notificationId:notification.id}}});
      return true;
    } catch (cause) { if (owner.current === uid) setError(cause); return false; }
  };
  const markAllRead = async () => {
    try { await FrontendAPI.markAllNotificationsRead(); if (owner.current !== uid) return; generation.current++; await fetchNotifications(); }
    catch (cause) { if (owner.current === uid) setError(cause); }
  };
  const visible = notifications.filter(item => notificationVisible(item, userProfile?.preferences));
  return { error, notifications: visible, unreadCount: visible.filter(item => !item.read).length, loading, loadingMore, hasMore:Boolean(nextCursor), loadMore, refresh: fetchNotifications, markAsRead, markAllRead };
}
