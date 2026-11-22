import { Info } from 'lucide-react';
import { AI_NOTICES, AI_PRINCIPLES } from '../../utils/aiNotices';

/** A short statement of what an AI-assisted feature can get wrong, with the clinic's AI principles one tap away. */
export default function AiNotice({ kind, className = '' }) {
  const notice = AI_NOTICES[kind];
  if (!notice) return null;
  return <aside aria-label={notice.title} className={`rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-700 dark:border-slate-700 dark:bg-slate-900/40 dark:text-slate-300 ${className}`}>
    <p className="flex items-start gap-2"><Info size={15} className="mt-0.5 shrink-0 text-slate-500 dark:text-slate-400" aria-hidden="true" />
      <span><span className="font-semibold text-slate-900 dark:text-slate-100">{notice.title}.</span> {notice.text}</span></p>
    {!notice.patient && <details className="mt-1.5 pl-6">
      <summary className="inline-flex min-h-8 cursor-pointer items-center font-semibold text-slate-600 underline-offset-2 hover:underline dark:text-slate-300">How EHR Nexus uses AI</summary>
      <ul className="mt-1 space-y-1">{AI_PRINCIPLES.map(([title, text]) => <li key={title}><span className="font-semibold">{title}:</span> {text}</li>)}</ul>
    </details>}
  </aside>;
}
