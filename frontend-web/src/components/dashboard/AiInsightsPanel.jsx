import { Link } from 'react-router-dom';
import { ArrowUpRight, CheckCheck, ClipboardList, FlaskConical } from 'lucide-react';

export default function AiInsightsPanel({ alerts = [] }) {
  return (
    <section aria-labelledby="worklist-heading" className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-700 dark:bg-slate-800">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 p-5 dark:border-slate-700">
        <div>
          <h2 id="worklist-heading" className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white"><ClipboardList size={18} className="text-primary" />Review worklist</h2>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Pending orders and results in your scope</p>
        </div>
        <span className="shrink-0 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600 dark:bg-slate-700 dark:text-slate-200">{alerts.length} shown</span>
      </div>
      <div className="divide-y divide-slate-100 dark:divide-slate-700">
        {alerts.length === 0 && <div className="px-6 py-10 text-center"><CheckCheck size={24} className="mx-auto mb-3 text-emerald-600 dark:text-emerald-400" /><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Nothing waiting for review</p><p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">Pending orders and results will appear here.</p></div>}
        {alerts.map(alert => (
          <Link key={alert.id} to={alert.href} aria-label={`Open ${alert.title.toLowerCase()} for ${alert.patient}: ${alert.message}`}
            className="group block px-5 py-4 transition-colors hover:bg-slate-50 focus-visible:relative focus-visible:z-10 focus-visible:outline-offset-[-3px] dark:hover:bg-slate-700/40">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <span className={`rounded-md px-2 py-0.5 text-[11px] font-semibold ${alert.type === 'critical' ? 'bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300' : alert.type === 'warning' ? 'bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-300' : 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300'}`}>{alert.title}</span>
              <span className="text-xs tabular-nums text-slate-500 dark:text-slate-400">{alert.time}</span>
            </div>
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0"><p className="break-words text-sm font-semibold text-slate-900 dark:text-slate-100">{alert.patient}</p><p className="mt-1 break-words text-xs leading-5 text-slate-500 dark:text-slate-400">{alert.message}</p></div>
              <ArrowUpRight size={18} className="shrink-0 text-slate-400 group-hover:text-primary" aria-hidden="true" />
            </div>
          </Link>
        ))}
      </div>
      <div className="grid gap-2 border-t border-slate-100 bg-slate-50/70 p-4 dark:border-slate-700 dark:bg-slate-900/30">
        <Link to="/dashboard/orders" className="flex min-h-10 items-center justify-between rounded-lg px-3 text-sm font-semibold text-slate-700 hover:bg-white dark:text-slate-200 dark:hover:bg-slate-700">View all clinical orders<ArrowUpRight size={16} /></Link>
        <Link to="/dashboard/laboratories" className="flex min-h-10 items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm font-semibold text-primary hover:bg-blue-50 dark:border-slate-600 dark:bg-slate-800 dark:text-blue-300 dark:hover:bg-slate-700"><FlaskConical size={16} />Review laboratory results</Link>
      </div>
    </section>
  );
}
