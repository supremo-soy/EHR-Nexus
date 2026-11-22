import { Sparkles } from 'lucide-react';
import { AI_NOTICES } from '../../utils/aiNotices';

/** A short reminder that an AI-assisted feature can make mistakes. */
export default function AiNotice({ kind, className = '' }) {
  const text = AI_NOTICES[kind];
  if (!text) return null;
  return <p role="note" className={`flex items-start gap-1.5 text-xs text-slate-500 dark:text-slate-400 ${className}`}>
    <Sparkles size={13} className="mt-0.5 shrink-0" aria-hidden="true" />{text}
  </p>;
}
