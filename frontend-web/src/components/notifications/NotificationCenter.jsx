import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Bell } from 'lucide-react';
import { useNotifications } from '../../hooks/useNotifications';
import NotificationPanel from './NotificationPanel';

export default function NotificationCenter() {
  const state = useNotifications();
  const [position, setPosition] = useState(null);
  const trigger = useRef(null);
  const panel = useRef(null);
  const headingId = useId();
  const panelId = useId();
  const open = Boolean(position);
  const close = useCallback(() => { setPosition(null); trigger.current?.focus(); }, []);
  const locate = useCallback(() => {
    const rect = trigger.current.getBoundingClientRect();
    const width = Math.min(420, window.innerWidth - 24);
    const top = Math.min(rect.bottom + 12, Math.max(12, window.innerHeight - 300));
    setPosition({ top, left: Math.max(12, Math.min(rect.right - width, window.innerWidth - width - 12)), width, maxHeight: Math.max(180, window.innerHeight - top - 12) });
  }, []);
  const toggle = () => {
    if (open) close();
    else { locate(); state.refresh(); }
  };
  useEffect(() => {
    if (!open) return;
    panel.current?.querySelector('button')?.focus();
    const outside = event => { if (!panel.current?.contains(event.target) && !trigger.current?.contains(event.target)) setPosition(null); };
    const escape = event => { if (event.key === 'Escape') { event.preventDefault(); close(); } };
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    document.addEventListener('keydown', escape);
    window.addEventListener('resize', locate);
    return () => { document.removeEventListener('pointerdown', outside); document.removeEventListener('focusin', outside); document.removeEventListener('keydown', escape); window.removeEventListener('resize', locate); };
  }, [open, close, locate]);
  return <>
    <button ref={trigger} type="button" aria-label={state.unreadCount ? `Notifications, ${state.unreadCount} unread` : 'Notifications'} title="Notifications" aria-haspopup="dialog" aria-expanded={Boolean(position)} aria-controls={position ? panelId : undefined} onClick={toggle} className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition ${position ? 'bg-blue-50 text-blue-600 dark:bg-blue-900/40 dark:text-blue-300' : 'text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-300 dark:hover:bg-slate-700 dark:hover:text-white'}`}><Bell size={22} aria-hidden="true" />{state.unreadCount > 0 && <span aria-hidden="true" className="absolute -right-0.5 -top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-blue-600 px-1 text-[10px] font-bold text-white ring-2 ring-white dark:ring-slate-800">{state.unreadCount > 99 ? '99+' : state.unreadCount}</span>}</button>
    {position && createPortal(<div ref={panel} id={panelId} role="dialog" aria-labelledby={headingId} style={position} className="fixed z-50 flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl shadow-slate-900/15 dark:border-slate-700 dark:bg-slate-800 dark:[color-scheme:dark]"><NotificationPanel {...state} headingId={headingId} onClose={close} onRefresh={state.refresh} onReadAll={state.markAllRead} onRead={item => state.markAsRead(item.id, { open: false })} onOpen={async item => { if (await state.markAsRead(item.id)) close(); }} /></div>, document.body)}
  </>;
}
