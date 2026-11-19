import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, Ban, CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, ClipboardList, Clock3, FileText, LoaderCircle, Pill, RefreshCw, Search, UserRound } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { displayAppointmentDate } from '../../utils/appointmentPresentation';
import { medicationRecords } from '../../utils/patientMedications';

const panel = 'overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const button = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700';
const muted = 'text-slate-500 dark:text-slate-400';
const statuses = { active: 'Active', completed: 'Completed', discontinued: 'Discontinued', unknown: 'Status not recorded' };
const dots = { active: 'bg-emerald-500', completed: 'bg-blue-500', discontinued: 'bg-red-500', unknown: 'bg-slate-400' };

function MedicationCard({ medication }) {
  return <article className="flex gap-4 p-4 transition-colors hover:bg-slate-50/60 sm:p-5 dark:hover:bg-slate-700/20" aria-label={'Medication: ' + medication.name}>
    <span aria-hidden="true" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><Pill size={20} /></span>
    <div className="min-w-0 flex-1 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0"><h3 className="break-words text-base font-semibold text-slate-900 dark:text-slate-100">{medication.name}</h3>{medication.generic && medication.generic !== medication.name && <p className={'mt-0.5 break-words text-xs ' + muted}>{medication.generic}</p>}</div>
        <span className="inline-flex shrink-0 items-center gap-2 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-700 dark:bg-slate-700/60 dark:text-slate-200"><span aria-hidden="true" className={'h-1.5 w-1.5 rounded-full ' + dots[medication.status]} />{statuses[medication.status]}</span>
      </div>
      <dl className="flex flex-wrap gap-2">{[['Dosage', medication.dosage], ['How often', medication.frequency], ['Duration', medication.duration]].map(([label, value]) => <div key={label} className="rounded-lg border border-slate-200 px-3 py-1.5 dark:border-slate-600"><dt className={'text-[10px] font-semibold uppercase tracking-wider ' + muted}>{label}</dt><dd className="whitespace-pre-wrap break-words text-sm font-semibold text-slate-800 dark:text-slate-100">{value || 'Not recorded'}</dd></div>)}{medication.quantity && <div className="rounded-lg border border-slate-200 px-3 py-1.5 dark:border-slate-600"><dt className={'text-[10px] font-semibold uppercase tracking-wider ' + muted}>Prescribed quantity</dt><dd className="break-words text-sm font-semibold text-slate-800 dark:text-slate-100">{medication.quantity}</dd></div>}</dl>
      {medication.instructions && <div className="rounded-xl bg-slate-50 px-4 py-3 dark:bg-slate-900/30"><h4 className={'mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider ' + muted}><ClipboardList size={13} aria-hidden="true" />Prescription instructions</h4><p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{medication.instructions}</p></div>}
      <dl className={'flex flex-wrap items-center gap-x-4 gap-y-1 text-xs ' + muted}>
        <div className="flex items-center gap-1.5"><dt className="inline-flex items-center gap-1.5"><UserRound size={13} aria-hidden="true" /><span className="sr-only sm:not-sr-only">Prescriber:</span></dt><dd className="break-words font-medium text-slate-700 dark:text-slate-200">{medication.clinician}</dd></div>
        <div className="flex items-center gap-1.5"><dt className="inline-flex items-center gap-1.5"><CalendarDays size={13} aria-hidden="true" /><span className="sr-only sm:not-sr-only">Prescribed date:</span></dt><dd className="font-medium text-slate-700 dark:text-slate-200">{displayAppointmentDate(medication.day)}</dd></div>
        {medication.refillDay && <div className="flex items-center gap-1.5"><dt>Recorded refill date:</dt><dd className="font-medium text-slate-700 dark:text-slate-200">{displayAppointmentDate(medication.refillDay)}</dd></div>}
      </dl>
      {medication.ingredients.length > 0 && <details className="group rounded-xl border border-slate-200 dark:border-slate-600"><summary className="flex cursor-pointer list-none items-center justify-between px-4 py-2 text-xs font-semibold [&::-webkit-details-marker]:hidden">Recorded ingredients<ChevronRight size={15} aria-hidden="true" className="text-slate-400 transition-transform group-open:rotate-90" /></summary><p className="border-t border-slate-100 px-4 py-3 break-words text-sm leading-relaxed dark:border-slate-700">{medication.ingredients.join(', ')}</p></details>}
      {['completed','discontinued'].includes(medication.status) && medication.reason && <p className={'rounded-lg bg-slate-50 p-3 text-xs leading-relaxed dark:bg-slate-900/30 ' + muted}><span className="font-semibold">Clinic status note: </span>{medication.reason}</p>}
    </div>
  </article>;
}

function Medications() {
  const { currentUser } = useAuth();
  const uid = currentUser?.uid;
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(0);
  const active = useRef(false), pending = useRef(false), lastRead = useRef(0);
  const load = useCallback(async () => {
    if (!uid || pending.current) return;
    pending.current = true; setBusy(true); setError('');
    try {
      const result = await FrontendAPI.getMedications(uid);
      if (!Array.isArray(result)) throw new Error('These medication records could not be read.');
      const records = medicationRecords(result);
      if (active.current) { setRows(records); setLoaded(true); lastRead.current = Date.now(); }
    } catch {
      if (active.current) setError('Your medication records could not be loaded. Please try again.');
    } finally { pending.current = false; if (active.current) setBusy(false); }
  }, [uid]);
  useEffect(() => {
    active.current = true; load();
    const refreshOnReturn = () => { if (!document.hidden && Date.now() - lastRead.current >= 30000) load(); };
    window.addEventListener('focus', refreshOnReturn); document.addEventListener('visibilitychange', refreshOnReturn);
    return () => { active.current = false; window.removeEventListener('focus', refreshOnReturn); document.removeEventListener('visibilitychange', refreshOnReturn); };
  }, [load]);
  const needle = search.trim().toLowerCase();
  const filtered = rows.filter(row => (!status || row.status === status) && (!needle || [row.name, row.generic, row.clinician, row.instructions, ...row.ingredients].some(value => value.toLowerCase().includes(needle))));
  const currentPage = Math.min(page, Math.max(0, Math.ceil(filtered.length / 6) - 1));
  const shown = filtered.slice(currentPage * 6, currentPage * 6 + 6);
  const orders = () => navigate('/patient/orders');
  return <div className="space-y-6 text-slate-900 dark:text-slate-100">
    <header className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><Pill size={16} aria-hidden="true" />Your prescription records</p><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Your medications</h1><p className={'mt-2 max-w-xl text-sm leading-relaxed ' + muted}>Review medicines and instructions recorded by your care team.</p></div><div className="flex flex-wrap gap-2"><button type="button" onClick={orders} className={button}><FileText size={15} aria-hidden="true" />Doctor's orders</button><button type="button" disabled={busy} onClick={load} className={button}><RefreshCw size={15} className={busy ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />{busy && loaded ? 'Refreshing...' : 'Refresh medications'}</button></div></header>
    {error && <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-900/20 dark:text-amber-200"><p className="flex items-start gap-2"><AlertCircle size={18} className="shrink-0" aria-hidden="true" />{error}</p>{loaded && <p className="mt-2 text-xs">Previously loaded records are shown below and may not include the latest changes.</p>}<button type="button" disabled={busy} onClick={load} className="mt-3 font-semibold underline">Retry medications</button></div>}
    {busy && !loaded ? <div role="status" className={panel + ' flex min-h-64 items-center justify-center gap-2 p-6 text-sm ' + muted}><LoaderCircle size={19} className="motion-safe:animate-spin" aria-hidden="true" />Loading your medication records...</div>
      : !loaded ? null : !rows.length ? <section className={panel + ' p-6 sm:p-8'} aria-label="No medication records"><div className="flex flex-col gap-5 sm:flex-row sm:items-start"><span className="inline-flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-teal-50 text-teal-600 dark:bg-teal-900/20 dark:text-teal-300"><Pill size={27} aria-hidden="true" /></span><div className="max-w-lg"><h2 className="text-lg font-semibold">No prescriptions recorded yet</h2><p className={'mt-2 text-sm leading-relaxed ' + muted}>Prescribed medicines will appear here after your doctor finalizes a prescription. You can find prescription documents and other instructions in Doctor's Orders.</p><button type="button" onClick={orders} className="mt-5 inline-flex min-h-10 items-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-700">View doctor's orders<ArrowRight size={15} aria-hidden="true" /></button></div></div><div className="mt-7 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-3 dark:border-slate-700">{[['Medicine details','The prescribed medicine, dosage, and frequency.'],['Instructions','Duration and directions recorded by your doctor.'],['Prescription history','Active, completed, or discontinued records.']].map(([title,text]) => <div key={title}><p className="text-xs font-semibold">{title}</p><p className={'mt-1 text-xs leading-relaxed ' + muted}>{text}</p></div>)}</div></section> : <>
      <div className="grid grid-cols-2 gap-3" aria-label="Medication summary">{[[CheckCircle2,'Active in your record',rows.filter(row => row.status === 'active').length,'As recorded by the clinic.'],[Clock3,'Previous prescriptions',rows.filter(row => ['completed','discontinued'].includes(row.status)).length,'Completed or discontinued.']].map(([Icon,title,count,note]) => <div key={title} className={panel + ' p-4'}><p className={'flex items-center gap-2 text-xs ' + muted}><Icon size={16} className="shrink-0 text-teal-500 dark:text-teal-300" aria-hidden="true" />{title}</p><p className="mt-2 text-2xl font-semibold">{count}</p><p className={'mt-1 text-[11px] leading-relaxed ' + muted}>{note}</p></div>)}</div>
      <section className={panel} aria-label="Medication records"><div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-4 sm:px-5 dark:border-slate-700"><h2 className="text-sm font-semibold">Prescription list <span className="ml-1 rounded-md bg-teal-50 px-2 py-0.5 text-xs text-teal-700 dark:bg-teal-900/20 dark:text-teal-300">{rows.length}</span></h2><p className={'text-[11px] ' + muted}>Newest prescriptions first &middot; Asia/Manila</p></div>
        <div className="grid gap-3 border-b border-slate-100 bg-slate-50/50 p-4 sm:grid-cols-[1fr_200px] sm:px-5 dark:border-slate-700 dark:bg-slate-900/20"><label className="relative"><span className="sr-only">Search medications</span><Search size={17} className="absolute left-3 top-3 text-slate-400" aria-hidden="true" /><input type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} placeholder="Search medicine, prescriber, or instructions..." className="min-h-11 w-full rounded-xl border border-slate-200 bg-white py-2 pl-10 pr-3 text-sm dark:border-slate-600 dark:bg-slate-900" /></label><label><span className="sr-only">Medication status</span><select value={status} onChange={event => { setStatus(event.target.value); setPage(0); }} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900"><option value="">All prescriptions</option>{Object.entries(statuses).map(([key,label]) => <option key={key} value={key}>{label}</option>)}</select></label></div>
        {!shown.length ? <div className="px-5 py-10 text-center"><h3 className="text-sm font-semibold">No matching medications</h3><p className={'mt-2 text-xs ' + muted}>Try another search or select a different status.</p><button type="button" onClick={() => { setSearch(''); setStatus(''); setPage(0); }} className="mt-4 text-xs font-semibold text-teal-600 dark:text-teal-300">Clear filters</button></div> : <div className="divide-y divide-slate-100 dark:divide-slate-700">{shown.map((medication,index) => <MedicationCard key={medication.key || index} medication={medication} />)}</div>}
        <footer className={'flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs sm:px-5 dark:border-slate-700 ' + muted}><p>{filtered.length ? 'Showing ' + (currentPage * 6 + 1) + '-' + Math.min(currentPage * 6 + 6,filtered.length) + ' of ' + filtered.length : '0 matching records'}</p><div className="flex gap-2"><button type="button" aria-label="Previous medication page" onClick={() => setPage(currentPage - 1)} disabled={currentPage === 0} className={button}><ChevronLeft size={14} aria-hidden="true" />Previous</button><button type="button" aria-label="Next medication page" onClick={() => setPage(currentPage + 1)} disabled={(currentPage + 1) * 6 >= filtered.length} className={button}>Next<ChevronRight size={14} aria-hidden="true" /></button></div></footer>
      </section>
    </>}
    <p className={'flex items-start gap-2 text-xs leading-relaxed ' + muted}><ClipboardList size={15} className="shrink-0" aria-hidden="true" />Medication statuses reflect the clinic record. Contact your care team about changes or missing instructions.</p>
  </div>;
}
export default function PatientMedications() {
  const { currentUser } = useAuth();
  return <Medications key={currentUser?.uid} />;
}
