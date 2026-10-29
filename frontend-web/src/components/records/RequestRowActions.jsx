import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ChevronDown, Eye } from 'lucide-react';

export default function RequestRowActions({ primary, secondary, onAction, onDetails, disabled }) {
  const [position, setPosition] = useState(null);
  const trigger = useRef(null);
  const menu = useRef(null);
  const menuId = useId();
  const close = () => { setPosition(null); trigger.current?.focus(); };
  useEffect(() => {
    if (!position) return;
    menu.current?.querySelector('button')?.focus();
    const dismiss = event => {
      if (!menu.current?.contains(event.target) && !trigger.current?.contains(event.target)) setPosition(null);
    };
    const reposition = () => setPosition(null);
    document.addEventListener('pointerdown', dismiss);
    window.addEventListener('resize', reposition);
    window.addEventListener('scroll', reposition, true);
    return () => {
      document.removeEventListener('pointerdown', dismiss);
      window.removeEventListener('resize', reposition);
      window.removeEventListener('scroll', reposition, true);
    };
  }, [position]);
  const toggle = () => {
    if (position) { close(); return; }
    const rect = trigger.current.getBoundingClientRect();
    const height = secondary.length * 44 + 16;
    setPosition({ left: Math.max(8, Math.min(rect.right - 240, window.innerWidth - 248)), top: rect.bottom + height + 8 > window.innerHeight ? Math.max(8, rect.top - height - 6) : rect.bottom + 6 });
  };
  const keyboard = event => {
    const items = [...menu.current.querySelectorAll('button')];
    const index = items.indexOf(document.activeElement);
    if (event.key === 'Escape') { event.preventDefault(); close(); }
    if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
      event.preventDefault();
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1 : (index + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
      items[next]?.focus();
    }
    if (event.key === 'Tab') close();
  };
  return <div className="flex flex-wrap items-center gap-2">
    {primary && <button type="button" disabled={disabled} onClick={() => onAction(primary)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-teal-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-teal-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600 disabled:cursor-not-allowed disabled:opacity-50"><primary.icon size={16} aria-hidden="true" />{primary.label}</button>}
    <button type="button" onClick={onDetails} className="inline-flex min-h-11 items-center gap-1.5 rounded-lg px-2 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 hover:text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-600 dark:text-slate-300 dark:hover:bg-slate-700"><Eye size={15} aria-hidden="true" />View details</button>
    {secondary.length > 0 && <button ref={trigger} type="button" disabled={disabled} aria-haspopup="menu" aria-expanded={Boolean(position)} aria-controls={position ? menuId : undefined} onClick={toggle} className="inline-flex min-h-11 items-center gap-1 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700">More<ChevronDown size={14} aria-hidden="true" /></button>}
    {position && createPortal(<div ref={menu} id={menuId} role="menu" aria-label="Request actions" onKeyDown={keyboard} style={position} className="fixed z-[60] w-60 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-600 dark:bg-slate-800">{secondary.map(action => <button type="button" role="menuitem" key={action.label} onClick={() => { close(); onAction(action); }} className={`flex min-h-11 w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-600 ${action.danger ? 'border-t border-slate-100 text-red-600 hover:bg-red-50 dark:border-slate-700 dark:hover:bg-red-950' : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-700'}`}><action.icon size={16} aria-hidden="true" />{action.label}</button>)}</div>, document.body)}
  </div>;
}
