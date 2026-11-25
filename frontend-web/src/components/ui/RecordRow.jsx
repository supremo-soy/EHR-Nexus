import StatusPill from './StatusPill';

const muted = 'text-xs text-slate-500 dark:text-slate-400';

const grid = 'grid items-center gap-x-4 gap-y-2 px-5 text-sm lg:grid-cols-[minmax(0,2fr)_minmax(0,2fr)_9rem_minmax(0,auto)]';

/** Column names above the records. A phone stacks the records, so it has no columns to name. */
export function RecordHeader({ columns: [title, middle, status, actions] }) {
  return <div className={grid + ' border-b border-slate-100 bg-slate-50 py-2.5 text-xs font-semibold text-slate-600 max-lg:hidden dark:border-slate-700 dark:bg-slate-900/40 dark:text-slate-300'}><span>{title}</span><span>{middle}</span><span>{status}</span><span className="lg:w-80 lg:text-right">{actions}</span></div>;
}

/** One record on one line: who, details, status, actions. Stacks on a phone. */
export default function RecordRow({ title, detail, middle, label, tone, children }) {
  return <li className={grid + ' py-3'}>
    <div className="min-w-0 break-words"><p className="font-semibold">{title}</p><p className={muted}>{detail}</p></div><div className="min-w-0 break-words text-xs max-lg:empty:hidden">{middle}</div>
    <div className="max-lg:empty:hidden">{label && <StatusPill tone={tone}>{label}</StatusPill>}</div><div className="flex flex-wrap gap-2 max-lg:empty:hidden lg:w-80 lg:justify-end">{children}</div></li>;
}
