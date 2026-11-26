/** Placeholder rows shown under a loading message while a list loads. */
const bar = 'animate-pulse rounded-md bg-slate-200 dark:bg-slate-700';
const widths = [['w-1/3', 'w-1/2'], ['w-2/5', 'w-2/3'], ['w-1/4', 'w-1/2'], ['w-1/3', 'w-3/5']];

export default function LoadingRows({ rows = 4, className = '' }) {
  return <div aria-hidden="true" className={`space-y-4 p-5 ${className}`}>
    {Array.from({ length: rows }, (_, i) => <div key={i} className="flex items-center gap-3">
      <div className={bar + ' h-9 w-9 shrink-0 rounded-full'} />
      <div className="flex-1 space-y-2"><div className={`${bar} h-3.5 ${widths[i % 4][0]}`} /><div className={`${bar} h-3 ${widths[i % 4][1]}`} /></div>
    </div>)}
  </div>;
}
