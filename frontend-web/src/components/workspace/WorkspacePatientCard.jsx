import { ShieldAlert, UserRound } from 'lucide-react';
import { formatClinicalAge } from '../../utils/clinicalFormatters';
import { workspacePatientContext } from '../../utils/workspaceFlow';

export default function WorkspacePatientCard({ patient, formData }) {
  const context = workspacePatientContext(patient, formData);
  const initials = String(patient.name || '').trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase();
  return <section aria-label="Patient context" className="border-b border-slate-100 p-3 dark:border-slate-700">
    <div className="flex items-start gap-3"><span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-50 font-semibold text-blue-600 dark:bg-blue-950 dark:text-blue-300">{initials || <UserRound size={19}/>}</span><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><h3 className="break-words text-sm font-semibold leading-5 text-slate-900 dark:text-white">{patient.name}</h3>{patient.bloodType && <span aria-label={`Blood type ${patient.bloodType}`} title="Recorded blood type" className="rounded-sm bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-700 dark:text-slate-300">{patient.bloodType}</span>}</div><p className="mt-0.5 text-[11px] leading-4 text-slate-500 dark:text-slate-400">{formatClinicalAge(patient)}{patient.gender ? ` / ${patient.gender}` : ''}</p></div></div>
    <div className="mt-2 flex items-start gap-2 rounded-lg border border-slate-200 p-2 dark:border-slate-700"><ShieldAlert size={15} className={`mt-0.5 shrink-0 ${context.hasAllergies ? 'text-orange-600 dark:text-orange-300' : 'text-slate-400'}`}/><div className="min-w-0"><p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">Allergies {context.allergyChanged && <span className="font-normal normal-case">/ updated draft</span>}</p><p className={`mt-0.5 break-words text-[11px] leading-4 ${context.hasAllergies ? 'font-medium text-orange-700 dark:text-orange-300' : 'text-slate-600 dark:text-slate-300'}`}>{context.allergyText}</p></div></div>
    <dl className="mt-2 grid grid-cols-3 gap-2">{context.measurements.map(item => <div key={item.key} className="min-w-0"><dt className="text-[10px] leading-4 font-medium text-slate-500 dark:text-slate-400">{item.key === 'bp' ? 'BP' : item.label}</dt><dd className="mt-1 break-words text-[11px] font-semibold leading-4 text-slate-700 dark:text-slate-200">{item.text}</dd><dd className="mt-0.5 text-[8px] leading-3 text-slate-400 dark:text-slate-500">{item.source}</dd></div>)}</dl>

  </section>;
}
