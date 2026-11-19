import { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { LogOut, Menu, Settings, X } from 'lucide-react';
import BrandLogo from './BrandLogo';

/**
 * Phone navigation (below the lg breakpoint): a bottom tab bar with the first four
 * pages and a Menu button that opens a drawer with every page, Settings and Sign out.
 */
const shortLabel = label => ({ 'Clinical Diagnosis': 'Diagnosis', 'Records & Certificates': 'Records', "Doctor's Orders": 'Orders', 'Clinical Orders': 'Orders', 'Payments & Refunds': 'Payments', 'Uploaded Documents': 'Documents', 'Record Requests': 'Requests', 'User Management': 'Users', 'Document Approvals': 'Approvals' }[label] || label.split(' ')[0]);

export default function MobileNavigation({ items, onSettings, onLogout }) {
  const location = useLocation();
  const [open, setOpen] = useState(false);
  useEffect(() => { setOpen(false); }, [location.pathname]);
  useEffect(() => {
    if (!open) return undefined;
    const close = event => { if (event.key === 'Escape') setOpen(false); };
    document.addEventListener('keydown', close);
    return () => document.removeEventListener('keydown', close);
  }, [open]);
  const root = items[0]?.path;
  const tabs = items.slice(0, 4);
  const tabClass = active => 'flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 text-[10px] font-semibold ' + (active ? 'text-blue-600 dark:text-blue-300' : 'text-slate-500 dark:text-slate-400');
  return <>
    <nav aria-label="Portal tabs" className="mobile-tabbar fixed inset-x-0 bottom-0 z-40 flex border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgba(15,23,42,0.06)] lg:hidden dark:border-slate-700 dark:bg-slate-800">
      {tabs.map(item => { const Icon = item.icon; return <NavLink key={item.path} to={item.path} end={item.path === root} className={({ isActive }) => tabClass(isActive)}>
        {({ isActive }) => <><span className={'flex h-7 w-12 items-center justify-center rounded-full ' + (isActive ? 'bg-blue-50 dark:bg-blue-900/40' : '')}>{Icon && <Icon size={19} aria-hidden="true" />}</span>{shortLabel(item.label)}</>}
      </NavLink>; })}
      <button type="button" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen(true)} className={tabClass(open)}><span className="flex h-7 w-12 items-center justify-center rounded-full"><Menu size={19} aria-hidden="true" /></span>Menu</button>
    </nav>
    <div className={'fixed inset-0 z-50 lg:hidden ' + (open ? '' : 'pointer-events-none')} aria-hidden={!open}>
      <div onClick={() => setOpen(false)} className={'absolute inset-0 bg-slate-900/50 transition-opacity ' + (open ? 'opacity-100' : 'opacity-0')} />
      <aside id="mobile-menu" role={open ? "dialog" : undefined} aria-modal={open ? "true" : undefined} aria-label="Menu" className={'absolute inset-y-0 left-0 flex w-[82%] max-w-xs flex-col bg-white shadow-2xl transition-transform dark:bg-slate-800 ' + (open ? 'translate-x-0' : '-translate-x-full')}>
        <div className="flex items-center justify-between border-b border-slate-100 p-4 dark:border-slate-700"><BrandLogo className="w-36" /><button type="button" aria-label="Close menu" onClick={() => setOpen(false)} className="flex h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-700"><X size={20} aria-hidden="true" /></button></div>
        <nav aria-label="Portal page" className="flex-1 space-y-1 overflow-y-auto p-3">
          {items.map(item => { const Icon = item.icon; return <NavLink key={item.path} to={item.path} end={item.path === root} tabIndex={open ? 0 : -1} className={({ isActive }) => 'flex min-h-12 items-center gap-3 rounded-xl px-3 text-sm font-medium ' + (isActive ? 'bg-blue-50 text-blue-700 dark:bg-blue-900/40 dark:text-blue-200' : 'text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-700')}>{Icon && <Icon size={19} aria-hidden="true" />}{item.label}</NavLink>; })}
        </nav>
        <div className="space-y-1 border-t border-slate-100 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] dark:border-slate-700">
          {onSettings && <button type="button" tabIndex={open ? 0 : -1} onClick={() => { setOpen(false); onSettings(); }} className="flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-700"><Settings size={19} aria-hidden="true" />Settings</button>}
          <button type="button" tabIndex={open ? 0 : -1} onClick={() => { setOpen(false); onLogout(); }} className="flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-sm font-medium text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-950/40"><LogOut size={19} aria-hidden="true" />Sign out</button>
        </div>
      </aside>
    </div>
  </>;
}
