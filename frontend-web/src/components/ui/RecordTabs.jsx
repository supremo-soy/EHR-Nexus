/** Tabs of record lists, each with its count. `tabs` is [[key, label, count]]; leave the count out for a tab without one. */
export default function RecordTabs({ label, tabs, open, onOpen }) {
  return <div role="group" aria-label={label} className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-800">{tabs.map(([key, text, count]) => <button key={key} type="button" aria-pressed={open === key} onClick={() => onOpen(key)}
    className={'inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-semibold sm:px-4 ' + (open === key ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700')}>{text}{count != null && <span className={'rounded-full px-2 py-0.5 text-xs ' + (open === key ? 'bg-white/20' : 'bg-slate-100 dark:bg-slate-700')}>{count}</span>}</button>)}</div>;
}
