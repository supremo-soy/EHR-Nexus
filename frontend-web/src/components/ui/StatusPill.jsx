/**
 * Status pill with one meaning per color, used the same way everywhere:
 *   done     green  - finished, verified, finalized, released, active treatment
 *   waiting  blue   - waiting for someone to act (upload, approval, doctor review)
 *   review   indigo - submitted and being processed or reviewed
 *   problem  rose   - declined, failed, discontinued
 *   neutral  slate  - cancelled, historical, unknown
 * No yellow or amber (see the no-yellow rule).
 */
const TONES = {
  done: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-200 [&>i]:bg-emerald-500',
  waiting: 'bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-200 [&>i]:bg-blue-500',
  review: 'bg-indigo-50 text-indigo-700 dark:bg-indigo-900/30 dark:text-indigo-200 [&>i]:bg-indigo-500',
  problem: 'bg-rose-50 text-rose-700 dark:bg-rose-900/30 dark:text-rose-200 [&>i]:bg-rose-500',
  neutral: 'bg-slate-100 text-slate-700 dark:bg-slate-700/60 dark:text-slate-200 [&>i]:bg-slate-400',
};
// Older tone names used by page utilities.
const ALIASES = { green: 'done', amber: 'waiting', blue: 'review', red: 'problem' };

export default function StatusPill({ tone = 'neutral', children, className = '' }) {
  const key = TONES[tone] ? tone : ALIASES[tone] || 'neutral';
  return <span className={'inline-flex shrink-0 items-center gap-2 rounded-full px-2.5 py-1 text-[11px] font-semibold ' + TONES[key] + ' ' + className}><i aria-hidden="true" className="h-1.5 w-1.5 rounded-full" />{children}</span>;
}
