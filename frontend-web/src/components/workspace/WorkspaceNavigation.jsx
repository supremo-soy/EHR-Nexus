import { NavLink } from 'react-router-dom';
import { Check, ChevronRight } from 'lucide-react';
import { workspaceStepStates } from '../../utils/workspaceFlow';

const shortLabels = { consultation: 'Clinical notes', 'diagnostic-engine': 'AI support', assessment: 'Assessment & plan', orders: 'Rx prescriptions & labs' };
export default function WorkspaceNavigation({ steps, search, formData, aiData }) {
  const states = workspaceStepStates(formData, aiData);
  return <div className="p-3"><div className="px-2 pb-3 pt-1"><p className="text-[10px] font-semibold uppercase tracking-widest text-slate-400">Consultation steps</p><p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">All steps share this visit's draft.</p></div><nav aria-label="Consultation steps" className="space-y-1">{steps.map(step => {
    const key = step.path.split('/').at(-1), status = states[key];
    return <NavLink key={step.path} aria-label={step.label} to={step.path + search} className={({ isActive }) => `group flex min-h-12 items-center gap-2.5 rounded-xl border px-2.5 py-1.5 transition-colors ${isActive ? 'border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-200' : 'border-transparent text-slate-600 hover:border-slate-200 hover:bg-slate-50 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:bg-slate-700/40'}`}>{({ isActive }) => <><span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${isActive ? 'bg-blue-600 text-white' : 'border border-slate-200 bg-white text-slate-400 dark:border-slate-600 dark:bg-slate-800'}`}><step.icon size={16}/></span><span className="min-w-0 flex-1"><span className="block text-[13px] font-semibold leading-5">{shortLabels[key] || step.label}</span><span className={`block text-[10px] leading-4 ${isActive ? 'text-blue-600 dark:text-blue-300' : 'text-slate-400 dark:text-slate-500'}`}>{status.text}</span></span>{isActive ? <ChevronRight size={14} className="shrink-0"/> : status.done ? <Check size={13} className="shrink-0 text-emerald-600" aria-label="Inputs entered"/> : null}</>}</NavLink>;
  })}</nav></div>;
}
