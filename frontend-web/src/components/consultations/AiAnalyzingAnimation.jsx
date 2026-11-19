import { useEffect, useState } from 'react';
import { BrainCircuit, Check } from 'lucide-react';

const STEPS = [
  'Reading clinical notes (S&O)',
  'Extracting symptoms and findings',
  'Matching findings to the condition library',
  'Ranking suggestions by supporting evidence',
];

/** Animated panel shown while diagnostic support runs after Clinical Notes. */
export default function AiAnalyzingAnimation() {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setStep(value => Math.min(value + 1, STEPS.length - 1)), 1100);
    return () => clearInterval(timer);
  }, []);
  return <div role="status" aria-live="polite" className="ai-analyzing overflow-hidden rounded-2xl border border-blue-100 bg-linear-to-br from-blue-50/80 to-white p-5 sm:p-6 dark:border-blue-900/50 dark:from-blue-950/30 dark:to-slate-800">
    <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-start">
      <div className="relative flex h-24 w-24 shrink-0 items-center justify-center" aria-hidden="true">
        <span className="ai-ring absolute inset-0 rounded-full border-2 border-blue-300/70 dark:border-blue-500/50" />
        <span className="ai-ring ai-ring-delay absolute inset-0 rounded-full border-2 border-blue-300/70 dark:border-blue-500/50" />
        <span className="ai-orbit absolute inset-1"><span className="absolute left-1/2 top-0 h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-blue-600 shadow-[0_0_10px_rgba(37,99,235,0.7)] dark:bg-blue-400" /></span>
        <span className="ai-core flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-600 text-white shadow-lg shadow-blue-600/30"><BrainCircuit size={28} /></span>
      </div>
      <div className="min-w-0 flex-1 text-center sm:text-left">
        <p className="text-base font-semibold text-slate-900 dark:text-slate-100">AI is analyzing the documented findings<span className="ai-dots" aria-hidden="true" /></p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">You can continue to Assessment &amp; Plan while this runs.</p>
        <div className="ai-progress mt-4 h-1.5 overflow-hidden rounded-full bg-blue-100 dark:bg-blue-900/40" aria-hidden="true"><span className="block h-full w-1/3 rounded-full bg-blue-600 dark:bg-blue-400" /></div>
        <ol className="mt-4 space-y-2 text-left">
          {STEPS.map((label, index) => {
            const done = index < step, active = index === step;
            return <li key={label} className={'flex items-center gap-2.5 text-sm transition-opacity duration-500 ' + (index > step ? 'opacity-40' : 'opacity-100')}>
              <span aria-hidden="true" className={'flex h-5 w-5 shrink-0 items-center justify-center rounded-full ' + (done ? 'bg-blue-600 text-white dark:bg-blue-500' : active ? 'border-2 border-blue-600 dark:border-blue-400' : 'border-2 border-slate-300 dark:border-slate-600')}>
                {done ? <Check size={12} strokeWidth={3} /> : active ? <span className="ai-pulse h-2 w-2 rounded-full bg-blue-600 dark:bg-blue-400" /> : null}
              </span>
              <span className={active ? 'font-semibold text-slate-900 dark:text-slate-100' : 'text-slate-600 dark:text-slate-300'}>{label}</span>
            </li>;
          })}
        </ol>
      </div>
    </div>
  </div>;
}
