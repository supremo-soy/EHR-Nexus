const whole = value => Number(value).toLocaleString('en-PH');
const rows = [['doctors', 'Doctors', 'seats'], ['secretaries', 'Secretaries', 'seats'], ['aiUses', 'AI diagnosis support', 'usage'], ['labReads', 'Lab reports read', 'usage']];

/** How much of the plan is used. Shown on the Overview and on the Subscription page. */
export default function PlanUsage({ data, className = 'grid gap-4 sm:grid-cols-2 lg:grid-cols-4' }) {
  return <dl className={className}>{rows.map(([key, name, source]) => { const used = data[source]?.[key] ?? 0, limit = data.limits[key]; return <div key={key}><dt className="text-xs text-slate-500 dark:text-slate-400">{name}</dt><dd className="mt-1 text-sm font-semibold">{whole(used)} of {whole(limit)}</dd>
    <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-700" aria-hidden="true"><div className={'h-full rounded-full ' + (used >= limit ? 'bg-rose-500' : 'bg-blue-500')} style={{ width: `${Math.min(100, limit ? used / limit * 100 : 0)}%` }} /></div></div>; })}</dl>;
}
