import { useEffect, useState } from 'react';
import { FrontendAPI } from '../../services/api';
import { LoaderCircle, RefreshCw, ShieldCheck } from 'lucide-react';

export default function PrescribingReview({ patientId, medications, patientUpdate, onChange }) {
  const [revision, setRevision] = useState(0);
  const key = JSON.stringify([patientId, medications, patientUpdate, revision]);
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 space-y-4 dark:border-slate-700 dark:bg-slate-800" aria-label="Prescribing review">
    <div className="flex flex-wrap items-center justify-between gap-3"><h3 className="flex items-center gap-2 font-semibold"><ShieldCheck size={20} className="text-emerald-600"/>Review proposed prescriptions</h3>
    <button type="button" className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold hover:bg-slate-50 dark:border-slate-600 dark:hover:bg-slate-700" onClick={() => setRevision(value => value + 1)}><RefreshCw size={14}/>Refresh medication and allergy record</button></div>
    <ReviewRecord key={key} patientId={patientId} medications={medications} patientUpdate={patientUpdate} onChange={onChange} />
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
  return <>
    {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-800 dark:bg-red-950 dark:text-red-200">{error}</p>}
    {!report && !error && <p role="status" className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400"><LoaderCircle size={16} className="animate-spin"/>Loading the current medication and allergy record...</p>}
    {report && <>
      <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">{report.coverage}</p>
      <p className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-900">Active medications: {report.activeMedications.map(m => `${m.name} ${m.dosage || ''}`).join(', ') || 'No active medication entries recorded'}</p>
      {report.unsupportedIngredients.length > 0 && <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">Unsupported ingredients: {report.unsupportedIngredients.join(', ')}. Consult a current drug reference.</p>}
      <label className="flex items-start gap-3 rounded-xl border border-slate-200 p-3 text-sm leading-relaxed dark:border-slate-600"><input className="mt-1 h-4 w-4 shrink-0 accent-blue-600" type="checkbox" checked={approval.coverageAcknowledged} onChange={e => change({ coverageAcknowledged: e.target.checked })} /> I reviewed the regimen and acknowledge the limited screening coverage.</label>
      {report.allergyStatus === 'unknown' && <label className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm leading-relaxed text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200"><input className="mt-1 h-4 w-4 shrink-0 accent-blue-600" type="checkbox" checked={approval.unknownAllergiesAcknowledged} onChange={e => change({ unknownAllergiesAcknowledged: e.target.checked })} /> Allergy history remains unknown. I reviewed and documented this uncertainty.</label>}
      {report.conflicts.map(conflict => <div key={conflict.id} className="rounded-xl border border-orange-300 bg-orange-50 p-4 text-sm leading-relaxed text-orange-900 dark:border-orange-800 dark:bg-orange-950 dark:text-orange-200">
        <strong>{conflict.severity}: {conflict.title}</strong><p>{conflict.description}</p>{conflict.source && <p className="text-xs opacity-80">Source: {conflict.source}</p>}
        <label><input type="checkbox" checked={approval.overrideConflictIds.includes(conflict.id)} onChange={e => change({ overrideConflictIds: e.target.checked ? [...approval.overrideConflictIds, conflict.id] : approval.overrideConflictIds.filter(id => id !== conflict.id) })} /> I reviewed this conflict and explicitly override it for the documented reason.</label>
      </div>)}
      {Array.isArray(report.cautions) && report.cautions.length > 0 && <details open className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200" aria-label="Prescribing cautions">
        <summary className="cursor-pointer font-semibold">Cautions ({report.cautions.length}): review, no override needed</summary>
        <ul className="mt-2 space-y-2">{report.cautions.map(caution => <li key={caution.id}><strong>{caution.title}</strong>. {caution.description}{caution.source && <span className="block text-xs opacity-80">Source: {caution.source}</span>}</li>)}</ul>
      </details>}
      {report.patientContext?.egfr != null && <p className="text-xs text-slate-500 dark:text-slate-400">Kidney function used for dose checks: eGFR {report.patientContext.egfr} ({report.patientContext.egfrSource}).</p>}
      <label className="block text-sm font-semibold">Clinical review rationale (required)
        <textarea value={approval.reason} onChange={e => change({ reason: e.target.value })} className="mt-2 block w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-normal dark:border-slate-600 dark:bg-slate-900" rows={3} minLength={10} maxLength={20000} placeholder="Document your review of the regimen and any uncertainty or overrides." />
        <span className="mt-1 block text-xs font-normal text-slate-500 dark:text-slate-400">At least 10 characters. {approval.reason.trim().length} entered.</span>
      </label>
      <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">Signing rechecks the current record. A changed medication or allergy history requires a fresh review.</p>
    </>}
  </>;
}
