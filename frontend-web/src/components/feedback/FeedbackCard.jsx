import { useState } from 'react';
import { ArrowUpRight, Check, CheckCircle2, ChevronDown, Clock3, FileText, MessageSquare, PencilLine, UserRound, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { feedbackDate, feedbackStatus, patientLabel } from '../../utils/feedbackPresentation';

const statuses = {
  pending: { label: 'Awaiting review', style: 'bg-amber-50 text-amber-800 ring-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:ring-amber-800', Icon: Clock3 },
  reviewed: { label: 'Reviewed', style: 'bg-emerald-50 text-emerald-700 ring-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:ring-emerald-800', Icon: CheckCircle2 },
  legacy: { label: 'Needs reconciliation', style: 'bg-slate-100 text-slate-600 ring-slate-200 dark:bg-slate-700 dark:text-slate-300 dark:ring-slate-600', Icon: FileText },
  other: { label: 'Review status unavailable', style: 'bg-slate-100 text-slate-600 ring-slate-200 dark:bg-slate-700 dark:text-slate-300 dark:ring-slate-600', Icon: FileText }
};
const actions = {
  accepted: { label: 'Accepted suggestion', Icon: Check, style: 'text-emerald-700 dark:text-emerald-300' },
  rejected: { label: 'Rejected suggestion', Icon: X, style: 'text-rose-700 dark:text-rose-300' },
  modified: { label: 'Modified suggestion', Icon: PencilLine, style: 'text-blue-700 dark:text-blue-300' }
};

export function FeedbackBadge({ row }) {
  const { label, style, Icon } = statuses[feedbackStatus(row)];
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${style}`}><Icon size={13} aria-hidden="true" />{label}</span>;
}

export default function FeedbackCard({ row, onReview, canReview=true }) {
  const [expanded, setExpanded] = useState(false);
  const status = feedbackStatus(row);
  const action = actions[row.action] || { label: 'Action not recorded', Icon: MessageSquare, style: 'text-slate-500' };
  const ActionIcon = action.Icon;
  const { date, time } = feedbackDate(row.timestamp);
  return <article aria-label={row.condition || 'Finding not recorded'} className="rounded-2xl border border-slate-200 bg-white shadow-xs transition-shadow hover:shadow-md dark:border-slate-700 dark:bg-slate-800">
    <div className="p-5 sm:p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2 mb-3">
            <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${action.style}`}><ActionIcon size={14} aria-hidden="true" />{action.label}</span>
            <span className="h-3 w-px bg-slate-200 dark:bg-slate-600 hidden sm:block" />
            <span className="text-xs text-slate-500 dark:text-slate-400">{date}{time && <> &middot; {time}</>}</span>
          </div>
          <h3 className="text-base sm:text-lg font-semibold text-slate-900 dark:text-slate-100 leading-snug break-words">{row.condition || 'Finding not recorded'}</h3>
          <p className="mt-2 flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400"><UserRound size={15} className="shrink-0" aria-hidden="true" /><span className="break-words">{patientLabel(row)}</span></p>
        </div>
        <div className="flex items-center gap-3 sm:flex-col sm:items-end sm:gap-4">
          <FeedbackBadge row={row} />
          {canReview && status === 'pending' && <button type="button" onClick={() => onReview(row)} className="inline-flex items-center justify-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"><PencilLine size={15} aria-hidden="true" />Review outcome</button>}
        </div>
      </div>
      {status === 'reviewed' && row.outcome && <div className="mt-4 rounded-xl bg-emerald-50/70 dark:bg-emerald-950/30 px-4 py-3 text-sm"><span className="font-semibold text-emerald-800 dark:text-emerald-300">Documented outcome</span><p className="mt-1 text-slate-700 dark:text-slate-200 whitespace-pre-wrap break-words">{row.outcome}</p></div>}
      {row.notes && <p className="mt-3 text-sm text-slate-500 dark:text-slate-400 line-clamp-2 break-words">{row.notes}</p>}
    </div>
    <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 dark:border-slate-700 sm:px-6">
      {row.patientId ? <Link to={canReview?`/workspace/${encodeURIComponent(row.patientId)}/overview`:'/dashboard/patients'} className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-primary dark:text-slate-400 dark:hover:text-blue-400">Open patient chart<ArrowUpRight size={14} aria-hidden="true" /></Link>
        : <span className="text-xs text-slate-400">No patient chart linked</span>}
      <button type="button" aria-expanded={expanded} aria-controls={`feedback-details-${row.id}`} onClick={() => setExpanded(value => !value)} className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:text-primary dark:text-slate-300">{expanded ? 'Hide details' : 'Details'}<ChevronDown size={15} className={`transition-transform ${expanded ? 'rotate-180' : ''}`} aria-hidden="true" /></button>
    </div>
    {expanded && <div id={`feedback-details-${row.id}`} className="border-t border-slate-100 bg-slate-50/60 px-5 py-4 dark:border-slate-700 dark:bg-slate-900/30 sm:px-6 space-y-4">
      {status === 'legacy' && <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">This record is not linked to its original analysis. Reconcile it with the source record before using it for evaluation.</p>}
      {row.notes && <div><h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Recorded feedback</h4><p className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-700 dark:text-slate-200">{row.notes}</p></div>}
      {row.reviewReason && <div><h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Review rationale</h4><p className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-700 dark:text-slate-200">{row.reviewReason}</p></div>}
      <dl className="grid gap-4 text-sm sm:grid-cols-3">
        {[['Analysis source', row.predictionLinked ? 'Linked to original analysis' : 'Not linked'], ['Clinical engine', row.metadata?.coreVersion || row.metadata?.engineVersion || row.engineVersion || 'Not recorded'], ['Review recorded', row.reviewedAt ? feedbackDate(row.reviewedAt).date : 'Not recorded']].map(([label, value]) => <div key={label}><dt className="text-xs text-slate-500 dark:text-slate-400">{label}</dt><dd className="mt-1 font-medium text-slate-700 dark:text-slate-200 break-words">{value}</dd></div>)}
      </dl>
    </div>}
  </article>;
}
