import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, FileCheck2, History, LoaderCircle, RefreshCw, Search, Stethoscope, UserRound } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { displayAppointmentDate } from '../../utils/appointmentPresentation';
import { finalizedDiagnosisRecords } from '../../utils/patientDiagnoses';

const panel = 'overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const button = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700';
const muted = 'text-slate-500 dark:text-slate-400';

function DiagnosisCard({ record }) {
  return <article className="space-y-4 p-4 sm:p-5" aria-label={'Diagnosis record from ' + displayAppointmentDate(record.day)}>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><p className="flex items-center gap-2 text-sm font-semibold"><CalendarDays size={16} className="text-blue-500 dark:text-blue-300" aria-hidden="true" />{displayAppointmentDate(record.day)}</p><p className={'mt-1.5 text-xs ' + muted}>{record.completedAt ? `Completed and saved: ${record.completedAt} (Asia/Manila)` : 'Completion time not recorded'}</p><p className={'mt-1.5 flex items-center gap-1.5 text-xs ' + muted}><UserRound size={13} aria-hidden="true" />{record.doctor}</p></div>
      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-900/25 dark:text-emerald-300"><CheckCircle2 size={13} aria-hidden="true" />Finalized visit</span>
    </div>
    <div className="rounded-xl border border-blue-100 bg-blue-50/50 p-4 dark:border-blue-800/70 dark:bg-blue-900/10"><h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-blue-700 dark:text-blue-300">Recorded diagnosis</h3><p className="whitespace-pre-wrap break-words text-sm font-medium leading-relaxed">{record.diagnosis}</p></div>
    {(record.assessment || record.plan) && <details className="rounded-xl border border-slate-200 p-3 sm:p-4 dark:border-slate-600"><summary className="cursor-pointer text-xs font-semibold">Assessment &amp; care instructions</summary><div className="mt-4 space-y-4">{[['Doctor assessment', record.assessment], ['Care instructions', record.plan]].filter(([, text]) => text).map(([title, text]) => <div key={title}><h4 className={'mb-2 text-xs font-semibold ' + muted}>{title}</h4><p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{text}</p></div>)}</div></details>}
    {record.updates.length > 0 && <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4 dark:border-amber-800 dark:bg-amber-900/10"><h4 className="text-xs font-semibold text-amber-800 dark:text-amber-200">Updates from your doctor</h4><ul className="mt-3 space-y-3">{record.updates.map((update, position) => <li key={position}><p className={'text-[11px] ' + muted}>{displayAppointmentDate(update.day)}</p><p className="mt-1 whitespace-pre-wrap break-words text-sm leading-relaxed">{update.text}</p></li>)}</ul></div>}
  </article>;
}
function Diagnoses() {
  const { currentUser } = useAuth();
  const uid = currentUser?.uid;
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [year, setYear] = useState('');
  const [page, setPage] = useState(0);
  const active = useRef(false);
  const pending = useRef(false);
  const lastRead = useRef(0);
  const load = useCallback(async () => {
    if (!uid || pending.current) return;
    pending.current = true; setBusy(true); setError('');
    try {
      const result = await FrontendAPI.getConsultations(uid);
      if (!Array.isArray(result)) throw new Error('These records could not be read.');
      const records = finalizedDiagnosisRecords(result);
      if (active.current) { setRows(records); setLoaded(true); lastRead.current = Date.now(); }
    } catch {
      if (active.current) setError('Your diagnosis records could not be loaded. Please try again.');
    } finally {
      pending.current = false;
      if (active.current) setBusy(false);
    }
  }, [uid]);
  useEffect(() => {
    active.current = true; load();
    // Refresh when the patient returns, without polling the addenda-heavy history API.
    const refreshOnReturn = () => { if (!document.hidden && Date.now() - lastRead.current >= 30000) load(); };
    window.addEventListener('focus', refreshOnReturn);
    document.addEventListener('visibilitychange', refreshOnReturn);
    return () => { active.current = false; window.removeEventListener('focus', refreshOnReturn); document.removeEventListener('visibilitychange', refreshOnReturn); };
  }, [load]);
  const years = [...new Set(rows.map(row => row.day.slice(0, 4)).filter(Boolean))].sort().reverse();
  const needle = search.trim().toLowerCase();
  const filtered = rows.filter(row => (!year || row.day.startsWith(year)) && (!needle || [row.diagnosis, row.doctor, row.assessment, row.plan, ...row.updates.map(update => update.text)].some(value => value.toLowerCase().includes(needle))));
  const currentPage = Math.min(page, Math.max(0, Math.ceil(filtered.length / 5) - 1));
  const shown = filtered.slice(currentPage * 5, currentPage * 5 + 5);
  const history = () => navigate('/patient/history');
  return <div className="space-y-6 text-slate-900 dark:text-slate-100">
    <header className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
      <div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><Stethoscope size={16} aria-hidden="true" />Your clinical records</p><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Clinical diagnoses</h1><p className={'mt-2 max-w-xl text-sm leading-relaxed ' + muted}>Diagnoses and assessments recorded when your doctor finalizes a visit.</p></div>
      <div className="flex flex-wrap gap-2"><button type="button" onClick={history} className={button}><History size={15} aria-hidden="true" />Visit history</button><button type="button" disabled={busy} onClick={load} className={button}><RefreshCw size={15} className={busy ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />{busy && loaded ? 'Refreshing...' : 'Refresh records'}</button></div>
    </header>
    {error && <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-900/20 dark:text-amber-200"><p className="flex items-start gap-2"><AlertCircle size={18} className="shrink-0" aria-hidden="true" />{error}</p>{loaded && <p className="mt-2 text-xs">Previously loaded records are shown below and may not include the latest changes.</p>}<button type="button" disabled={busy} onClick={load} className="mt-3 font-semibold underline">Retry loading records</button></div>}
    {busy && !loaded ? <div role="status" className={panel + ' flex min-h-64 items-center justify-center gap-2 p-6 text-sm ' + muted}><LoaderCircle size={19} className="motion-safe:animate-spin" aria-hidden="true" />Loading your diagnosis records...</div>
      : !loaded ? null : !rows.length ? <section className={panel + ' p-6 sm:p-8'} aria-label="No finalized diagnoses">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start"><span className="inline-flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-900/20 dark:text-blue-300"><FileCheck2 size={27} aria-hidden="true" /></span><div className="max-w-lg"><h2 className="text-lg font-semibold">No finalized diagnoses yet</h2><p className={'mt-2 text-sm leading-relaxed ' + muted}>Your diagnosis records will appear here after your doctor finalizes a consultation. Draft notes and AI suggestions are not shown as diagnoses.</p><button type="button" onClick={history} className="mt-5 inline-flex min-h-10 items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">Review visit history<ArrowRight size={15} aria-hidden="true" /></button></div></div>
        <div className="mt-7 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-3 dark:border-slate-700">{[['Diagnosis','The assessment recorded by your doctor.'],['Visit details','The visit date and clinician, when recorded.'],['Care instructions','The plan and later updates from your doctor.']].map(([title, text]) => <div key={title}><p className="text-xs font-semibold">{title}</p><p className={'mt-1 text-xs leading-relaxed ' + muted}>{text}</p></div>)}</div>
      </section> : <>
        <div className="grid gap-3 sm:grid-cols-2" aria-label="Diagnosis record summary">
          {[[FileCheck2, 'Finalized visits', rows.length, 'One visit may include more than one diagnosis.'], [CalendarDays, 'Latest recorded visit', displayAppointmentDate(rows.find(row => row.day)?.day), 'Based on the recorded visit date.']].map(([Icon, title, value, detail]) => <div className={panel + ' p-4'} key={title}><p className={'flex items-center gap-2 text-xs ' + muted}><Icon size={16} className="shrink-0 text-blue-500 dark:text-blue-300" aria-hidden="true" />{title}</p><p className="mt-2 text-xl font-semibold">{value}</p><p className={'mt-1 text-[11px] leading-relaxed ' + muted}>{detail}</p></div>)}
        </div>
        <section className={panel} aria-label="Diagnosis records">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-4 sm:px-5 dark:border-slate-700"><h2 className="text-sm font-semibold">Diagnosis records <span className="ml-1 rounded-md bg-blue-50 px-2 py-0.5 text-xs text-blue-600 dark:bg-blue-900/20 dark:text-blue-300">{rows.length}</span></h2><p className={'text-[11px] ' + muted}>Newest visits first &middot; Asia/Manila</p></div>
          <div className="grid gap-3 border-b border-slate-100 bg-slate-50/50 p-4 sm:grid-cols-[1fr_180px] sm:px-5 dark:border-slate-700 dark:bg-slate-900/20"><label className="relative"><span className="sr-only">Search diagnosis records</span><Search size={17} className="absolute left-3 top-3 text-slate-400" aria-hidden="true" /><input type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} placeholder="Search diagnosis, code, clinician, or notes..." className="min-h-11 w-full rounded-xl border border-slate-200 bg-white py-2 pl-10 pr-3 text-sm dark:border-slate-600 dark:bg-slate-900" /></label><label><span className="sr-only">Filter by visit year</span><select value={year} onChange={event => { setYear(event.target.value); setPage(0); }} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900"><option value="">All years</option>{years.map(value => <option key={value}>{value}</option>)}</select></label></div>
          {!shown.length ? <div className="px-5 py-10 text-center"><h3 className="text-sm font-semibold">No matching diagnosis records</h3><p className={'mt-2 text-xs ' + muted}>Try a different search or clear your filters.</p><button type="button" onClick={() => { setSearch(''); setYear(''); setPage(0); }} className="mt-4 text-xs font-semibold text-blue-600 dark:text-blue-300">Clear filters</button></div>
            : <div className="divide-y divide-slate-100 dark:divide-slate-700">{shown.map((record, index) => <DiagnosisCard key={record.key || index} record={record} />)}</div>}
          <footer className={'flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs sm:px-5 dark:border-slate-700 ' + muted}><p>{filtered.length ? 'Showing ' + (currentPage * 5 + 1) + '-' + Math.min(currentPage * 5 + 5, filtered.length) + ' of ' + filtered.length + ' records' : '0 matching records'}</p><div className="flex gap-2"><button type="button" aria-label="Previous diagnosis page" onClick={() => setPage(currentPage - 1)} disabled={currentPage === 0} className={button}><ChevronLeft size={14} aria-hidden="true" />Previous</button><button type="button" aria-label="Next diagnosis page" onClick={() => setPage(currentPage + 1)} disabled={(currentPage + 1) * 5 >= filtered.length} className={button}>Next<ChevronRight size={14} aria-hidden="true" /></button></div></footer>
        </section>
      </>}
    <p className={'flex items-start gap-2 text-xs leading-relaxed ' + muted}><FileCheck2 size={15} className="shrink-0" aria-hidden="true" />These records describe past visits. For questions or corrections, contact your care team.</p>
  </div>;
}
export default function PatientDiagnosis() {
  const { currentUser } = useAuth();
  return <Diagnoses key={currentUser?.uid} />;
}
