import StatusPill from './StatusPill';

const muted = 'text-xs text-slate-500 dark:text-slate-400';

/** One record on one line: who, details, status, actions. Stacks on a phone. */
export default function RecordRow({ title, detail, middle, label, tone, children }) {
  return <li className="grid items-center gap-x-4 gap-y-2 px-5 py-3 text-sm lg:grid-cols-[minmax(0,2fr)_minmax(0,2fr)_9rem_minmax(0,auto)]">
    <div className="min-w-0 break-words"><p className="font-semibold">{title}</p><p className={muted}>{detail}</p></div><div className="min-w-0 break-words text-xs max-lg:empty:hidden">{middle}</div>
    <div className="max-lg:empty:hidden">{label && <StatusPill tone={tone}>{label}</StatusPill>}</div><div className="flex flex-wrap gap-2 max-lg:empty:hidden lg:w-80 lg:justify-end">{children}</div></li>;
}
