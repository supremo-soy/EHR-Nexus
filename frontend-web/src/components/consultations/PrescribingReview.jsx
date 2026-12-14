import { useEffect, useState } from 'react';
import { FrontendAPI } from '../../services/api';
import { AlertTriangle, CheckCircle2, Info, LoaderCircle, Pill, RefreshCw, ShieldCheck, ShieldQuestion } from 'lucide-react';
import AiNotice from '../ui/AiNotice';

// Fixed colours: the theme remaps Tailwind palettes to slate, so meaning colours use hex values.
const tone = {
  review: 'border-[#c7d2fe] bg-[#eef2ff] text-[#3730a3] dark:border-[#3730a3] dark:bg-[#1e1b4b]/60 dark:text-[#c7d2fe]',
  problem: 'border-[#fecdd3] bg-[#fff1f2] text-[#9f1239] dark:border-[#9f1239] dark:bg-[#4c0519]/50 dark:text-[#fecdd3]',
  done: 'text-[#047857] dark:text-[#6ee7b7]',
};
const chip = 'inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium';
const check = 'mt-0.5 h-4 w-4 shrink-0 accent-blue-600';

export default function PrescribingReview({ patientId, medications, patientUpdate, onChange }) {
  const [revision, setRevision] = useState(0);
  const key = JSON.stringify([patientId, medications, patientUpdate, revision]);
  return <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800" aria-label="Prescribing review">
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><ShieldCheck size={20}/></span>
        <div><h3 className="font-semibold text-slate-900 dark:text-slate-100">Review proposed prescriptions</h3><p className="text-xs text-slate-500 dark:text-slate-400">Safety screening before signing</p></div>
      </div>
      <button type="button" aria-label="Refresh medication and allergy record" className="inline-flex min-h-9 items-center gap-2 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700" onClick={() => setRevision(value => value + 1)}><RefreshCw size={14} aria-hidden="true"/><span className="hidden sm:inline">Refresh record</span><span className="sm:hidden">Refresh</span></button>
    </div>
    <div className="space-y-4 p-5"><AiNotice kind="interactions" /><ReviewRecord key={key} patientId={patientId} medications={medications} patientUpdate={patientUpdate} onChange={onChange} /></div>
  </section>;
}

function ReviewRecord({ patientId, medications, patientUpdate, onChange }) {
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [approval, setApproval] = useState({ coverageAcknowledged: false, unknownAllergiesAcknowledged: false, overrideConflictIds: [], reason: '' });
  useEffect(() => {
    let active = true;
    onChange(undefined);
    FrontendAPI.reviewPrescribing(patientId, medications, patientUpdate).then(result => {
      if (!result || typeof result.fingerprint !== 'string' || !result.fingerprint || !Array.isArray(result.activeMedications) || !Array.isArray(result.unsupportedIngredients) || !Array.isArray(result.conflicts)) throw new Error('The prescribing review could not be read. Refresh to try again; signing remains blocked.');
      if (active) setReport(result);
    }).catch(err => { if (active) setError(err.message || 'Prescribing review unavailable. Signing is blocked.'); });
    return () => { active = false; };
  }, [patientId, medications, patientUpdate, onChange]);
  const change = fields => {
    const next = { ...approval, ...fields };
    setApproval(next);
    onChange({ ...next, fingerprint: report.fingerprint });
  };
  if (error) return <p role="alert" className={'rounded-xl border p-4 text-sm ' + tone.problem}>{error}</p>;
  if (!report) return <p role="status" className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400"><LoaderCircle size={16} className="animate-spin"/>Loading the current medication and allergy record...</p>;
  const cautions = Array.isArray(report.cautions) ? report.cautions : [];
  const length = approval.reason.trim().length;
  const stats = [
    ['Active medications', report.activeMedications.length, ''],
    ['Not screened', report.unsupportedIngredients.length, report.unsupportedIngredients.length ? tone.review : ''],
    ['Conflicts', report.conflicts.length, report.conflicts.length ? tone.problem : ''],
  ];
  return <>
    <div className="grid grid-cols-3 gap-2">{stats.map(([label, value, colour]) => <div key={label} className={'rounded-xl border px-3 py-2.5 ' + (colour || 'border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-900/40 dark:text-slate-200')}><p className="text-xl font-semibold tabular-nums">{value}</p><p className="text-[11px] font-medium leading-tight opacity-80">{label}</p></div>)}</div>

    <div>
      <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-500 dark:text-slate-400"><Pill size={14} aria-hidden="true"/>Active medications</p>
      {report.activeMedications.length
        ? <div className="flex flex-wrap gap-1.5">{report.activeMedications.map((m, index) => <span key={index} className={chip + ' border-slate-200 bg-white text-slate-700 dark:border-slate-600 dark:bg-slate-900/40 dark:text-slate-200'}>{m.name}{m.dosage ? <span className="ml-1 text-slate-400">{m.dosage}</span> : null}</span>)}</div>
        : <p className="text-sm text-slate-500 dark:text-slate-400">No active medication entries recorded</p>}
      {report.finishedCourses > 0 && <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{report.finishedCourses} finished {report.finishedCourses === 1 ? 'course is' : 'courses are'} hidden (duration has ended).</p>}
    </div>

    {Array.isArray(report.interpretedNames) && report.interpretedNames.length > 0 && <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-700">
      <p className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100"><Info size={16} className="text-blue-600 dark:text-blue-300" aria-hidden="true"/>Read as generic names</p>
      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Brand names and likely misspellings were screened as the ingredients below. Confirm each is the intended product.</p>
      <ul className="mt-3 space-y-1.5 text-sm">{report.interpretedNames.map(note => <li key={note.entered + note.readAs.join()} className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-medium text-slate-800 dark:text-slate-100">{note.entered}</span><span aria-hidden="true" className="text-slate-400">&rarr;</span><span className="sr-only">read as</span>
        <span className="text-slate-700 dark:text-slate-200">{note.readAs.join(' + ')}</span>
        <span className={'status-pill rounded-full px-2 py-0.5 text-[10px] font-semibold ' + (note.kind === 'brand' ? 'status-pill-neutral' : 'status-pill-review')}>{note.kind === 'brand' ? 'Brand name' : 'Spelling corrected'}</span>
      </li>)}</ul>
    </div>}

    {report.unsupportedIngredients.length > 0 && <div role="alert" className={'rounded-xl border p-4 ' + tone.review}>
      <p className="flex items-center gap-2 text-sm font-semibold"><ShieldQuestion size={16} aria-hidden="true"/>Not recognized by the screener</p>
      <p className="mt-1 text-xs opacity-90">These could not be checked. Consult a current drug reference.</p>
      <p className="mt-3 flex flex-wrap items-center gap-1.5 text-sm"><span className="sr-only">Unsupported ingredients: </span>{report.unsupportedIngredients.map(name => <span key={name} className={chip + ' border-current/20 bg-white/70 dark:bg-transparent'}>{name}</span>)}</p>
    </div>}

    {report.conflicts.map(conflict => <div key={conflict.id} className={'rounded-xl border p-4 text-sm leading-relaxed ' + tone.problem}>
      <p className="flex items-start gap-2 font-semibold"><AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden="true"/><span><span className="mr-1.5 rounded bg-white/70 px-1.5 py-0.5 text-[10px] uppercase tracking-wide dark:bg-transparent">{conflict.severity}</span>{conflict.title}</span></p>
      <p className="mt-1">{conflict.description}</p>{conflict.source && <p className="mt-1 text-xs opacity-80">Source: {conflict.source}</p>}
    </div>)}

    {cautions.length > 0 && <details open className={'rounded-xl border p-4 text-sm leading-relaxed ' + tone.review} aria-label="Prescribing cautions">
      <summary className="cursor-pointer font-semibold">Cautions ({cautions.length}): review, no override needed</summary>
      <ul className="mt-2 space-y-2">{cautions.map(caution => <li key={caution.id}><strong>{caution.title}</strong>. {caution.description}{caution.source && <span className="block text-xs opacity-80">Source: {caution.source}</span>}</li>)}</ul>
    </details>}

    <details className="group rounded-xl bg-slate-50 px-4 py-3 text-xs leading-relaxed text-slate-500 dark:bg-slate-900/40 dark:text-slate-400">
      <summary className="flex cursor-pointer items-center gap-1.5 font-semibold text-slate-600 dark:text-slate-300"><Info size={14} aria-hidden="true"/>What this screening covers</summary>
      <p className="mt-2">{report.coverage}</p>
      {report.patientContext?.egfr != null && <p className="mt-2">Kidney function used for dose checks: eGFR {report.patientContext.egfr} ({report.patientContext.egfrSource}).</p>}
    </details>

    <div className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-700">
      <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">Doctor sign-off</p>
      <label className="flex items-start gap-3 text-sm leading-relaxed"><input className={check} type="checkbox" checked={approval.coverageAcknowledged} onChange={e => change({ coverageAcknowledged: e.target.checked })} /> I have reviewed the regimen and acknowledge that the safety screening has limited coverage.</label>
      {report.allergyStatus === 'unknown' && <label className="flex items-start gap-3 text-sm leading-relaxed"><input className={check} type="checkbox" checked={approval.unknownAllergiesAcknowledged} onChange={e => change({ unknownAllergiesAcknowledged: e.target.checked })} /> The allergy history is still unknown. I have reviewed and documented this uncertainty.</label>}
      {report.conflicts.map(conflict => <label key={conflict.id} className="flex items-start gap-3 text-sm leading-relaxed"><input className={check} type="checkbox" checked={approval.overrideConflictIds.includes(conflict.id)} onChange={e => change({ overrideConflictIds: e.target.checked ? [...approval.overrideConflictIds, conflict.id] : approval.overrideConflictIds.filter(id => id !== conflict.id) })} /> I reviewed &ldquo;{conflict.title}&rdquo; and explicitly override it for the documented reason.</label>)}
      <label className="block pt-1 text-sm font-semibold">Clinical review rationale <span className="font-normal text-slate-500 dark:text-slate-400">(required)</span>
        <textarea value={approval.reason} onChange={e => change({ reason: e.target.value })} className="mt-2 block w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-normal focus:border-blue-400 dark:border-slate-600 dark:bg-slate-900" rows={3} minLength={10} maxLength={20000} placeholder="Document your review of the regimen and any uncertainty or overrides." />
        <span className={'mt-1.5 flex items-center gap-1 text-xs font-normal ' + (length >= 10 ? tone.done : 'text-slate-500 dark:text-slate-400')}>{length >= 10 && <CheckCircle2 size={13} aria-hidden="true"/>}At least 10 characters. {length} entered.</span>
      </label>
    </div>
    <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">Signing rechecks the current record. A changed medication or allergy history requires a fresh review.</p>
  </>;
}
