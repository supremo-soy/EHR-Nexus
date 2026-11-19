/**
 * Status pill with one meaning per color, used the same way everywhere:
 *   done     green  - finished, verified, finalized, released, active treatment
 *   waiting  blue   - waiting for someone to act (upload, approval, doctor review)
 *   review   indigo - submitted and being processed or reviewed
 *   problem  rose   - declined, failed, discontinued
 *   neutral  slate  - cancelled, historical, unknown
 * Colors are fixed in index.css (.status-pill-*) because theme.css remaps most
 * Tailwind palettes to neutral tones. No yellow or amber.
 */
const ALIASES = { green: 'done', amber: 'waiting', blue: 'review', red: 'problem' };
const TONES = new Set(['done', 'waiting', 'review', 'problem', 'neutral']);

export default function StatusPill({ tone = 'neutral', children, className = '' }) {
  const key = TONES.has(tone) ? tone : ALIASES[tone] || 'neutral';
  return <span className={'status-pill status-pill-' + key + ' inline-flex shrink-0 items-center gap-2 rounded-full px-2.5 py-1 text-[11px] font-semibold ' + className}><i aria-hidden="true" className="h-1.5 w-1.5 rounded-full" />{children}</span>;
}
