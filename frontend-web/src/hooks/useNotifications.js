import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { FrontendAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { notificationVisible } from '../utils/accountPreferences';
import { documentNotificationTarget } from '../utils/documentNotifications';

function notificationPage(value) {
  if (Array.isArray(value)) return {notifications:value,nextCursor:null};
  if (!Array.isArray(value?.notifications) || !(value.nextCursor === null || typeof value.nextCursor === 'string')) throw new Error('Notifications could not be read. Please retry.');
  return value;
}

export function useNotifications() {
  const { currentUser, userRole, userProfile } = useAuth();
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
  const historyLoaded = useRef(false);
  const fetchNotifications = useCallback(async (reset = true) => {
    if (!uid || paging.current) return;
    const run = ++generation.current;
    try {
      const data = notificationPage(await FrontendAPI.getNotifications({pageSize:50}));
      if (owner.current !== uid || generation.current !== run) return;
      setError(null);
      if (reset || !historyLoaded.current) {
        setNotifications(data.notifications); setNextCursor(data.nextCursor); historyLoaded.current=false;
      } else {
        setNotifications(previous => [...new Map([...previous,...data.notifications].map(item=>[item.id,item])).values()]);
      }
    } catch (cause) { if (owner.current === uid && generation.current === run) setError(cause); }
    finally { if (owner.current === uid && generation.current === run) setLoading(false); }
  }, [uid]);
  useEffect(() => {
    const actor = owner, requests = generation;
    actor.current = uid; paging.current=false; historyLoaded.current=false; setNextCursor(null); setLoadingMore(false); setNotifications([]); setError(null); setLoading(Boolean(uid));
    fetchNotifications();
    const interval = setInterval(() => fetchNotifications(false), 30000);
    return () => { actor.current = undefined; requests.current++; clearInterval(interval); };
  }, [uid, fetchNotifications]);
  const loadMore = async () => {
    if (!uid || !nextCursor || paging.current) return;
    const run=++generation.current;
    paging.current=run; setLoadingMore(true);
    try {
      const page=notificationPage(await FrontendAPI.getNotifications({pageSize:50,cursor:nextCursor}));
      if (owner.current !== uid || generation.current !== run) return;
      setNotifications(previous=>[...new Map([...previous,...page.notifications].map(item=>[item.id,item])).values()]);
      setNextCursor(page.nextCursor); setError(null); historyLoaded.current=true;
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
      setNotifications(previous => previous.map(item => item.id === id ? { ...item, read: true } : item));
      const path = { Patient: '/patient/records', Secretary: '/secretary/requests', Doctor: '/dashboard/requests', Administrator: '/admin/requests' }[userRole];
      if (open && path && notification.kind === 'record-request' && notification.href === path) navigate(path);
      const appointmentPath = {Patient:'/patient/appointments',Doctor:'/dashboard/appointments',Secretary:'/secretary/appointments'}[userRole];
      if (open && appointmentPath && notification.kind === 'appointment-update' && notification.href === appointmentPath) navigate(appointmentPath);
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
