import LoadingRows from '../../components/ui/LoadingRows';
import { useState, useEffect } from 'react';
import { useOutletContext, useNavigate, useLocation } from 'react-router-dom';
import { ArrowRight, Calendar, ShieldAlert, History, RefreshCw } from 'lucide-react';
import RequestState from '../../components/ui/RequestState';
import PatientTimeline from '../../components/ui/PatientTimeline';
import VitalsChart from '../../components/dashboard/VitalsChart';
import ClinicalSummary from '../../components/workspace/ClinicalSummary';
import { FrontendAPI } from '../../services/api';
import { consultationVitalHistory } from '../../utils/clinicalHistory';
import { workspaceHistoryEvents, workspacePatientContext } from '../../utils/workspaceFlow';

export default function WorkspaceOverview() {
  const { patient, formData = {} } = useOutletContext();
  const navigate = useNavigate(), location = useLocation();
  const [history, setHistory] = useState({ loading: true, consultations: [], error: null });
  const [retry, setRetry] = useState(0), [showSummary, setShowSummary] = useState(false);
  useEffect(() => {
    let active = true;
    FrontendAPI.getConsultations(patient.id).then(rows => {
      if (!Array.isArray(rows)) throw new Error('Consultation history could not be read. Please retry.');
      if (active) setHistory({ loading: false, consultations: rows, error: null });
    }).catch(error => { if (active) setHistory(previous => ({ ...previous, loading: false, error })); });
    return () => { active = false; };
  }, [patient.id, retry]);
  const events = workspaceHistoryEvents(history.consultations, patient);
  const context = workspacePatientContext(patient, formData);
  const problems = typeof formData.problems === 'string' ? formData.problems.split(',').map(value => value.trim()).filter(Boolean) : patient.activeProblems || patient.chronicConditions || [];
  const activeDraft = Boolean(formData.subjective || formData.objective || formData.assessment || formData.plan);
  return <div className="mx-auto max-w-5xl space-y-6 pb-4 text-slate-800 dark:text-slate-100">
    <header className="flex flex-wrap items-start justify-between gap-4"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Patient context</p><h1 className="text-3xl font-bold tracking-tight">Patient overview</h1><p className="mt-2 text-sm leading-relaxed text-slate-500 dark:text-slate-400">Review signed visits and recorded history, then continue this consultation.</p></div><button type="button" onClick={() => navigate(`/workspace/${patient.id}/consultation${location.search}`)} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700">{activeDraft ? 'Continue clinical notes' : 'Begin consultation'}<ArrowRight size={17}/></button></header>
    <section aria-label="Current patient context" className="grid gap-4 sm:grid-cols-2"><div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800"><h2 className="flex items-center gap-2 text-sm font-semibold"><ShieldAlert size={18} className="text-orange-500"/>Allergy history{context.allergyChanged && <span className="text-xs font-normal text-blue-600">Updated in draft</span>}</h2><p className="mt-3 break-words text-sm leading-relaxed">{context.allergyText}</p><p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Confirm the recorded history in Clinical notes.</p></div><div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800"><h2 className="flex items-center gap-2 text-sm font-semibold"><History size={18} className="text-blue-600"/>Recorded problems</h2>{problems.length ? <ul className="mt-3 list-disc space-y-1 pl-4 text-sm">{problems.map((problem, index) => <li key={index}>{problem}</li>)}</ul> : <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">No problem entries recorded.</p>}</div></section>
    <section aria-label="Clinical history" className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 dark:border-slate-700 dark:bg-slate-800"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="flex items-center gap-2 font-semibold"><Calendar size={18} className="text-blue-600"/>Clinical history</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Signed consultations with the recorded doctor and clinic date.</p></div><button type="button" disabled={history.loading} onClick={() => { setHistory(previous => ({ ...previous, loading: true, error: null })); setRetry(value => value + 1); }} className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-200 px-3 text-xs font-semibold disabled:opacity-50 dark:border-slate-600"><RefreshCw size={14} className={history.loading ? 'animate-spin' : ''}/>Refresh history</button></div>{history.error && <RequestState error={history.error} onRetry={() => { setHistory(previous => ({ ...previous, loading: true, error: null })); setRetry(value => value + 1); }}/>} {history.loading ? <><p role="status" className="py-8 text-center text-sm text-slate-500">Loading signed visit history...</p><LoadingRows /></> : events.length ? <PatientTimeline events={events}/> : !history.error && <p className="mt-5 rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500 dark:border-slate-700 dark:text-slate-400">No signed consultation history is available.</p>}</section>
    {!history.error && !history.loading && <VitalsChart vitalsHistory={consultationVitalHistory(history.consultations)}/>}
    <div><button type="button" aria-expanded={showSummary} onClick={() => setShowSummary(value => !value)} className="min-h-11 rounded-xl border border-slate-200 px-4 text-sm font-medium dark:border-slate-600">{showSummary ? 'Hide optional AI summaries' : 'Show optional AI summaries'}</button>{showSummary && <div className="mt-4"><ClinicalSummary patientId={patient.id}/></div>}</div>
  </div>;
}
