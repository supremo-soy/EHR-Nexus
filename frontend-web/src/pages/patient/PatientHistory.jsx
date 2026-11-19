import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Activity, AlertCircle, ArrowRight, CalendarDays, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, ClipboardList, Clock3, History, LoaderCircle, RefreshCw, Search, UserRound } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import StatusPill from '../../components/ui/StatusPill';
import { useAuth } from '../../context/AuthContext';
import CareNote from '../../components/patients/PatientCareNote';
import { displayAppointmentDate } from '../../utils/appointmentPresentation';
import { patientVisitRecords, visitSearchText } from '../../utils/patientHistory';

const muted = 'text-slate-500 dark:text-slate-400';
const panel = 'overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const button = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700';
const input = 'min-h-11 rounded-xl border border-slate-200 bg-white px-3 text-xs dark:border-slate-600 dark:bg-slate-900';
const tones = { green: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/25 dark:text-emerald-300', amber: 'bg-amber-50 text-amber-800 dark:bg-amber-900/25 dark:text-amber-200', neutral: 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300' };

function DayTile({ day }) {
  const date = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(String(day || '')) ? new Date(day + 'T00:00:00Z') : null;
  const part = options => date.toLocaleDateString('en-US', { ...options, timeZone: 'UTC' });
  return <span aria-hidden="true" className="flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-2xl bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-200">{date ? <><span className="text-[10px] font-semibold uppercase tracking-wider">{part({ month: 'short' })}</span><span className="text-lg font-bold leading-none tabular-nums">{part({ day: 'numeric' })}</span></> : <CalendarDays size={18} />}</span>;
}
const stateTone = { finalized: 'done', progress: 'waiting', completed: 'neutral', cancelled: 'neutral' };
function Vital({ label, value, unit }) {
  return <div className="rounded-xl border border-slate-200 px-3 py-2 dark:border-slate-600"><dt className={'text-[10px] font-semibold uppercase tracking-wider ' + muted}>{label}</dt><dd className="mt-0.5 text-sm font-semibold text-slate-900 dark:text-slate-100">{value}<span className={'text-xs font-normal ' + muted}>{' ' + unit}</span></dd></div>;
}
function Visit({ record, expanded, selected, selectedRef }) {
  const finalized = record.state.key === 'finalized';
  const measurement = record.measurements;
  const vitals = measurement ? [['Blood pressure', measurement.systolic !== null ? measurement.systolic + '/' + measurement.diastolic : null, 'mmHg'], ['Heart rate', measurement.hr !== null ? measurement.hr : null, 'beats/min'], ['Temperature', measurement.temp !== null ? measurement.temp.toFixed(1) : null, '°C']].filter(([, value]) => value !== null) : [];
  return <details ref={selectedRef} data-visit-record open={expanded} className={'group/visit ' + (selected ? 'border-l-4 border-l-blue-500 bg-blue-50/20 dark:bg-blue-900/10' : '')}>
    <summary className="list-none cursor-pointer p-4 transition-colors hover:bg-slate-50/70 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-500 dark:hover:bg-slate-700/25 sm:p-5 [&::-webkit-details-marker]:hidden">
      <span className="flex items-center gap-4"><DayTile day={record.day} /><span className="min-w-0 flex-1"><span className="flex flex-wrap items-center justify-between gap-2"><span className="min-w-0"><span className="block text-sm font-semibold text-slate-900 dark:text-slate-100">{displayAppointmentDate(record.day)} <span className={'font-normal ' + muted}>&middot; {record.type}</span></span>{finalized && record.diagnosis && <span className="mt-0.5 block truncate text-sm text-slate-700 dark:text-slate-200">{record.diagnosis}</span>}</span><StatusPill tone={stateTone[record.state.key] || 'neutral'}>{record.state.label}</StatusPill></span>{selected && <span className="mt-1 block text-[11px] font-semibold text-blue-700 dark:text-blue-200">Selected visit from Doctor&apos;s Orders</span>}<span className={'mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs ' + muted}><span className="inline-flex items-center gap-1.5"><UserRound size={13} aria-hidden="true" />{record.doctor}</span>{record.time && <span className="inline-flex items-center gap-1.5"><Clock3 size={13} aria-hidden="true" />{record.time}</span>}<span className="sr-only"><span className="group-open/visit:hidden">View visit details</span><span className="hidden group-open/visit:inline">Hide visit details</span></span></span></span><ChevronDown size={18} className="shrink-0 text-slate-400 transition-transform motion-reduce:transition-none group-open/visit:rotate-180" aria-hidden="true" /></span>
    </summary>
    <div className="space-y-4 border-t border-slate-100 p-4 dark:border-slate-700 sm:p-5 lg:pl-[5.75rem]">
      {finalized ? <>
        <div><h3 className={'mb-1 text-[11px] font-semibold uppercase tracking-wider ' + muted}>Recorded diagnosis</h3><p className={'whitespace-pre-wrap break-words text-base leading-relaxed ' + (!record.diagnosis ? muted : 'font-semibold text-slate-900 dark:text-slate-100')}>{record.diagnosis || 'No final diagnosis recorded for this visit.'}</p></div>
        {vitals.length > 0 && <section aria-label="Recorded measurements"><h3 className={'mb-2 text-[11px] font-semibold uppercase tracking-wider ' + muted}>Recorded measurements</h3><dl className="flex flex-wrap gap-2">{vitals.map(([label, value, unit]) => <Vital key={label} label={label} value={value} unit={unit} />)}</dl></section>}
        {(record.assessment || record.plan) && <section aria-label="Visit notes"><div className="mb-2 flex flex-wrap items-center justify-between gap-2"><h3 className={'text-[11px] font-semibold uppercase tracking-wider ' + muted}>Assessment &amp; care plan</h3><p className={'text-[11px] ' + muted}>Select a note to read more</p></div><div className="grid items-start gap-3 lg:grid-cols-2">{record.assessment && <CareNote label="Doctor assessment" kind="assessment" text={record.assessment} />}{record.plan && <CareNote label="Care plan" kind="plan" text={record.plan} />}</div></section>}
        {record.updates.length > 0 && <details className="group/updates rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-600 dark:bg-slate-900/30"><summary className="flex cursor-pointer list-none items-center justify-between px-4 py-2.5 text-xs font-semibold [&::-webkit-details-marker]:hidden">Doctor updates ({record.updates.length})<ChevronRight size={15} aria-hidden="true" className="text-slate-400 transition-transform group-open/updates:rotate-90" /></summary><div className="max-h-80 space-y-4 overflow-y-auto overscroll-contain border-t border-slate-200 px-4 py-3 dark:border-slate-600" role="region" aria-label="Doctor updates" tabIndex={0}>{record.updates.map((note, index) => <div key={index}><p className={'mb-1 text-xs ' + muted}>{displayAppointmentDate(note.day)}</p><p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{note.text}</p></div>)}</div></details>}
      </> : <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-900/40"><p className="text-sm font-medium">{record.state.key === 'progress' ? 'Visit notes are not finalized yet' : record.state.key === 'completed' ? 'Historical completed visit' : record.state.key === 'cancelled' ? 'Cancelled visit record' : 'Visit status is not recorded'}</p><p className={'mt-2 text-xs leading-relaxed ' + muted}>{record.state.key === 'progress' ? 'Your doctor’s finalized diagnosis and care instructions will appear once the visit is signed.' : 'This entry retains the recorded visit details. Finalized clinical notes are not available for this record.'}</p></div>}
    </div>
  </details>;
}
function HistoryRecords() {
  const { currentUser } = useAuth();
  const uid = currentUser?.uid, navigate = useNavigate();
  const { state: navigationState } = useLocation();
  const [selectionDismissed, setSelectionDismissed] = useState(false);
  const selectedKey = !selectionDismissed && navigationState?.visitOwner === uid && typeof navigationState?.visitKey === 'string' ? navigationState.visitKey : '';
  const selectedVisitRef = useRef(null), focusedKey = useRef('');
  const [rows, setRows] = useState([]), [loaded, setLoaded] = useState(false), [busy, setBusy] = useState(true), [error, setError] = useState('');
  const [search, setSearch] = useState(''), [year, setYear] = useState(''), [status, setStatus] = useState(''), [page, setPage] = useState(0);
  const active = useRef(false), pending = useRef(false), lastRead = useRef(0);
  const load = useCallback(async () => {
    if (!uid || pending.current) return;
    pending.current = true; setBusy(true); setError('');
    try {
      const result = await FrontendAPI.getConsultations(uid);
      if (!Array.isArray(result)) throw new Error('Unreadable history');
      if (active.current) { setRows(patientVisitRecords(result)); setLoaded(true); lastRead.current = Date.now(); }
    } catch { if (active.current) setError('Your visit history could not be loaded. Please try again.'); }
    finally { pending.current = false; if (active.current) setBusy(false); }
  }, [uid]);
  useEffect(() => {
    active.current = true; load();
    const refresh = () => { if (!document.hidden && Date.now() - lastRead.current >= 30000) load(); };
    window.addEventListener('focus', refresh); document.addEventListener('visibilitychange', refresh);
    return () => { active.current = false; window.removeEventListener('focus', refresh); document.removeEventListener('visibilitychange', refresh); };
  }, [load]);
  const years = [...new Set(rows.map(row => row.day.slice(0, 4)).filter(Boolean))].sort().reverse();
  const needle = search.trim().toLowerCase();
  const filtered = rows.filter(row => (!year || row.day.startsWith(year)) && (!status || row.state.key === status) && (!needle || visitSearchText(row).includes(needle)));
  const selectedIndex = selectedKey ? filtered.findIndex(row => row.key === selectedKey) : -1;
  const currentPage = Math.min(selectedIndex >= 0 ? Math.floor(selectedIndex / 5) : page, Math.max(0, Math.ceil(filtered.length / 5) - 1)), shown = filtered.slice(currentPage * 5, currentPage * 5 + 5);
  useEffect(() => {
    if (!loaded || !selectedKey || selectedIndex < 0 || focusedKey.current === selectedKey) return;
    const node = selectedVisitRef.current;
    if (!node) return;
    focusedKey.current = selectedKey;
    node.scrollIntoView?.({ block: 'start' });
    node.querySelector('summary')?.focus({ preventScroll: true });
  }, [loaded, selectedKey, selectedIndex]);
  const clear = () => { setSelectionDismissed(true); setSearch(''); setYear(''); setStatus(''); setPage(0); };
  return <div className="space-y-6 pb-6 text-slate-900 dark:text-slate-100">
    <header className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><History size={16} aria-hidden="true" />Your visit records</p><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Visit history</h1><p className={'mt-2 max-w-xl text-sm leading-relaxed ' + muted}>Review past consultations, finalized findings, and updates from your care team.</p></div><div className="flex flex-wrap gap-2"><button type="button" className={button} onClick={() => navigate('/patient/orders')}><ClipboardList size={15} aria-hidden="true" />Doctor&apos;s orders</button><button type="button" className={button} disabled={busy} onClick={load}><RefreshCw size={15} className={busy ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />{busy && loaded ? 'Refreshing...' : 'Refresh history'}</button></div></header>
    {error && <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-900/20 dark:text-amber-200"><p className="flex items-center gap-2"><AlertCircle size={17} aria-hidden="true" />{error}</p>{loaded && <p className="mt-2 text-xs">Previously loaded records remain visible and may be out of date.</p>}<button type="button" className="mt-3 font-semibold underline" disabled={busy} onClick={load}>Retry history</button></div>}
    {loaded && selectedKey && <div role="status" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-100 bg-blue-50 p-4 text-xs text-blue-700 dark:border-blue-800 dark:bg-blue-900/20 dark:text-blue-200"><p>{selectedIndex >= 0 ? 'The visit linked to your order is open below.' : 'The linked visit is not available in your history. Your other visit records are shown below.'}</p><button type="button" className="font-semibold underline" onClick={clear}>Show all visits</button></div>}
    {busy && !loaded ? <div role="status" className={panel + ' flex min-h-64 items-center justify-center gap-2 p-6 text-sm ' + muted}><LoaderCircle size={18} className="motion-safe:animate-spin" aria-hidden="true" />Loading your visit history...</div> : !loaded ? null : rows.length === 0 ? <section className={panel + ' p-6 sm:p-8'}><History size={28} className="mb-4 text-blue-500" aria-hidden="true" /><h2 className="text-lg font-semibold">No visit records yet</h2><p className={'mt-2 max-w-lg text-sm leading-relaxed ' + muted}>Recorded clinic visits will appear here. You can request a visit or check existing bookings in Appointments.</p><button type="button" className={button + ' mt-5'} onClick={() => navigate('/patient/appointments')}>View appointments<ArrowRight size={14} aria-hidden="true" /></button></section> : <>
      <section aria-label="History summary" className="grid grid-cols-2 gap-3 sm:grid-cols-3">{[['Visit records', rows.length, 'All recorded visit entries', History], ['Finalized visits', rows.filter(row => row.state.key === 'finalized').length, 'Notes signed by your doctor', CheckCircle2], ['Most recent record', displayAppointmentDate(rows.find(row => row.day)?.day), 'By recorded visit date', CalendarDays]].map(([label, value, description, Icon], index) => <div key={label} className={panel + ' p-4 ' + (index === 2 ? 'col-span-2 sm:col-span-1' : '')}><div className="flex items-center justify-between gap-2"><p className={'text-xs font-medium ' + muted}>{label}</p><Icon size={17} className="text-blue-500 dark:text-blue-300" aria-hidden="true" /></div><p className={'mt-2 font-semibold ' + (index === 2 ? 'text-lg' : 'text-2xl')}>{value}</p><p className={'mt-1 text-xs ' + muted}>{description}</p></div>)}</section>
      <section className={panel} aria-label="Visit records"><div className="space-y-4 border-b border-slate-200 p-4 dark:border-slate-700 sm:p-5"><div className="flex items-center justify-between gap-2"><h2 className="text-sm font-semibold">Browse your visits</h2><span className={'text-xs ' + muted}>Newest first</span></div><div className="flex flex-col gap-3 lg:flex-row"><label className="relative min-w-0 flex-1"><span className="sr-only">Search visit history</span><Search size={16} className="absolute left-3 top-3.5 text-slate-400" aria-hidden="true" /><input type="search" value={search} onChange={event => { setSelectionDismissed(true); setSearch(event.target.value); setPage(0); }} placeholder="Search doctor, diagnosis, or care instructions" className={input + ' w-full py-3 pl-10'} /></label><div className="grid grid-cols-2 gap-3 lg:w-80"><label><span className="sr-only">Visit year</span><select value={year} onChange={event => { setSelectionDismissed(true); setYear(event.target.value); setPage(0); }} className={input + ' w-full'}><option value="">All years</option>{years.map(value => <option key={value} value={value}>{value}</option>)}</select></label><label><span className="sr-only">Visit status</span><select value={status} onChange={event => { setSelectionDismissed(true); setStatus(event.target.value); setPage(0); }} className={input + ' w-full'}><option value="">All statuses</option><option value="finalized">Finalized</option><option value="progress">Draft / in progress</option><option value="completed">Completed (historical)</option><option value="cancelled">Cancelled</option><option value="unknown">Status not recorded</option></select></label></div></div></div>
        {shown.length === 0 ? <div className="p-8 text-center"><h3 className="text-sm font-semibold">No matching visits</h3><p className={'mt-2 text-xs ' + muted}>Try another search, year, or status.</p><button type="button" className={button + ' mt-4'} onClick={clear}>Clear filters</button></div> : <div className="divide-y divide-slate-200 dark:divide-slate-700">{shown.map((record, index) => <Visit key={record.key + '-' + currentPage + '-' + year + '-' + status + '-' + needle} record={record} expanded={selectedKey ? record.key === selectedKey : index === 0} selected={record.key === selectedKey} selectedRef={record.key === selectedKey ? selectedVisitRef : undefined} />)}</div>}
        <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-4 py-3 dark:border-slate-700"><p role="status" className={'text-xs ' + muted}>{filtered.length ? 'Showing ' + (currentPage * 5 + 1) + '–' + Math.min(currentPage * 5 + 5, filtered.length) + ' of ' + filtered.length + ' visits' : '0 matching visits'}</p><div className="flex gap-2"><button type="button" className={button} aria-label="Previous visit page" disabled={currentPage === 0} onClick={() => { setSelectionDismissed(true); setPage(currentPage - 1); }}><ChevronLeft size={15} aria-hidden="true" />Previous</button><button type="button" className={button} aria-label="Next visit page" disabled={(currentPage + 1) * 5 >= filtered.length} onClick={() => { setSelectionDismissed(true); setPage(currentPage + 1); }}>Next<ChevronRight size={15} aria-hidden="true" /></button></div></footer>
      </section><p className={'flex items-start gap-2 text-xs leading-relaxed ' + muted}><Activity size={15} className="shrink-0" aria-hidden="true" />Clinical notes and structured measurements are shown for finalized visits. Historical completed entries retain their recorded status.</p>
    </>}
  </div>;
}
export default function PatientHistory() {
  const { currentUser } = useAuth();
  return <HistoryRecords key={currentUser?.uid} />;
}
