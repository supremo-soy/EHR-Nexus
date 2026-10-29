import { ChevronDown, ClipboardList, Stethoscope } from 'lucide-react';
const muted = 'text-slate-500 dark:text-slate-400';

export default function CareNote({ label, text, kind }) {
  const assessment = kind === 'assessment';
  const Icon = assessment ? Stethoscope : ClipboardList;
  return <details data-care-note={kind} className="group/note min-w-0 self-start overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-600 dark:bg-slate-800">
    <summary aria-label={label} className="list-none cursor-pointer rounded-xl p-4 transition-colors hover:bg-slate-50 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500 dark:hover:bg-slate-700/40 [&::-webkit-details-marker]:hidden">
      <span className="flex items-center gap-3">
        <span className={'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ' + (assessment ? 'bg-blue-50 text-blue-600 dark:bg-blue-900/25 dark:text-blue-300' : 'bg-teal-50 text-teal-700 dark:bg-teal-900/25 dark:text-teal-300')}><Icon size={18} aria-hidden="true" /></span>
        <span className="min-w-0 flex-1"><span className="block text-sm font-semibold">{label}</span><span className={'mt-1 block text-xs ' + muted}><span className="group-open/note:hidden">Read full {assessment ? 'assessment' : 'care plan'}</span><span className="hidden group-open/note:inline">Collapse note</span></span></span>
        <ChevronDown size={17} aria-hidden="true" className="shrink-0 text-slate-400 transition-transform motion-reduce:transition-none group-open/note:rotate-180" />
      </span>
      <span className={'mt-3 line-clamp-2 whitespace-pre-wrap break-words text-sm leading-relaxed group-open/note:hidden ' + muted}>{text}</span>
    </summary>
    <div role="region" aria-label={'Full ' + label.toLowerCase()} tabIndex={0} className="max-h-80 overflow-y-auto overscroll-contain border-t border-slate-100 px-4 py-4 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500 dark:border-slate-700">
      <p className="whitespace-pre-wrap break-words text-sm leading-7 [overflow-wrap:anywhere]">{text}</p>
    </div>
  </details>;
}
