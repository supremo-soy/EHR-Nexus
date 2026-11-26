import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, CalendarDays, CalendarCheck2, Check, ChevronLeft, ChevronRight, Clock3, LoaderCircle, Plus, RefreshCw, Search, Stethoscope, UserRound, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/ToastProvider';
import { FrontendAPI } from '../services/api';
import Modal from '../components/ui/Modal';
import NewAppointmentModal from '../components/appointments/NewAppointmentModal';
import ScheduleAppointmentModal from '../components/appointments/ScheduleAppointmentModal';
import { appointmentDate, clinicToday, displayAppointmentDate } from '../utils/appointmentPresentation';
import { clinicalNoteText } from '../utils/patientDiagnoses';
import { consultationPath } from '../utils/consultationQueue';
import { calendarDays, confirmedAppointmentResponse, movePeriod, orderedSchedule, periodDays, periodLabel, scheduleAppointment, scheduleStatuses } from '../utils/doctorSchedule';
import StatusPill from '../components/ui/StatusPill';

const panel = 'rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-700 dark:bg-slate-800';
const muted = 'text-slate-500 dark:text-slate-400';
const input = 'min-h-11 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
const button = 'inline-flex min-h-10 items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition-colors focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-40 dark:focus-visible:ring-offset-slate-800';
const quiet = `${button} border-slate-200 hover:bg-slate-50 dark:border-slate-600 dark:hover:bg-slate-700`;
const blue = `${button} border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 dark:border-blue-700 dark:bg-blue-900/30 dark:text-blue-200`;
const primary = `${button} border-blue-600 bg-blue-600 text-white hover:bg-blue-700`;
const approve = `${button} border-emerald-700 bg-emerald-700 text-white hover:bg-emerald-800`;
const danger = `${button} border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100 dark:border-rose-700 dark:bg-rose-900/30 dark:text-rose-200`;

function Status({ row }) {
  return <StatusPill tone={{ confirmed: 'done', completed: 'done', pending: 'waiting', awaiting_payment: 'waiting', payment_review: 'review', declined: 'problem', cancelled: 'neutral', expired: 'neutral' }[row.statusKey] || 'neutral'}>{scheduleStatuses[row.statusKey] || 'Status not recorded'}</StatusPill>;
}
function Pager({ page, count, onChange, label }) {
  const last = Math.max(0, Math.ceil(count / 6) - 1), current = Math.min(page, last);
  return count > 6 && <div className="flex items-center justify-between gap-2 border-t border-slate-100 px-4 py-3 dark:border-slate-700">
    <span className={`text-xs ${muted}`}>{current * 6 + 1}–{Math.min(count, current * 6 + 6)} of {count}</span>
    <div className="flex gap-1"><button className={quiet} disabled={!current} aria-label={`Previous ${label} page`} onClick={() => onChange(current - 1)}><ChevronLeft size={15} /></button><button className={quiet} disabled={current === last} aria-label={`Next ${label} page`} onClick={() => onChange(current + 1)}><ChevronRight size={15} /></button></div>
  </div>;
}
export default function Appointments() {
  const { currentUser, userRole } = useAuth();
  return <SchedulingSession key={`${currentUser?.uid}:${userRole}`} />;
}
function SchedulingSession() {
  const { currentUser } = useAuth(), { addToast } = useToast(), navigate = useNavigate();
  const [records, setRecords] = useState(null), [loading, setLoading] = useState(true), [error, setError] = useState('');
  const [day, setDay] = useState(clinicToday), [view, setView] = useState('daily'), [search, setSearch] = useState(''), [status, setStatus] = useState('all');
  const [page, setPage] = useState(0), [requestPage, setRequestPage] = useState(0), [requestSearch, setRequestSearch] = useState(''), [undated, setUndated] = useState(false);
  const [book, setBook] = useState(false), [selected, setSelected] = useState(null), [edit, setEdit] = useState(null), [confirmation, setConfirmation] = useState(null);
  const [busy, setBusy] = useState(false), [actionError, setActionError] = useState(''), [uncertain, setUncertain] = useState(false);
  const live = useRef(false), generation = useRef(0), fetching = useRef(0), locked = useRef(false), lastRead = useRef(0);
  const load = useCallback(async (force = false) => {
    if (fetching.current && !force) return;
    const run = ++generation.current; fetching.current = run; lastRead.current = Date.now(); setLoading(true);
    try {
      const data = await FrontendAPI.getAppointments();
      if (!Array.isArray(data) || data.some(row => !row || typeof row.id !== 'string' || !row.id)) throw new Error('Appointment records could not be read. Please retry.');
      if (live.current && run === generation.current) { setRecords([...new Map(data.map(row => [row.id, row])).values()]); setError(''); }
    } catch (cause) { if (live.current && run === generation.current) setError(cause.message || 'Appointments could not load.'); }
    finally { if (live.current && run === generation.current) { fetching.current = 0; setLoading(false); } }
  }, []);
  useEffect(() => {
    const active = live, sequence = generation, pendingRead = fetching;
    active.current = true; load();
    return () => { active.current = false; sequence.current++; pendingRead.current = 0; };
  }, [load]);
  useEffect(() => {
    const refresh = () => { if (document.visibilityState === 'visible' && !book && !selected && !edit && !confirmation && !locked.current && Date.now() - lastRead.current > 15000) load(); };
    window.addEventListener('focus', refresh); const timer = window.setInterval(refresh, 60000);
    return () => { window.removeEventListener('focus', refresh); window.clearInterval(timer); };
  }, [load, book, selected, edit, confirmation]);
  const rows = orderedSchedule((records || []).map(scheduleAppointment)), today = clinicToday();
  const days = periodDays(day, view), periodRows = rows.filter(row => days.includes(row.dateKey));
  const filtered = rows.filter(row => row.search.includes(search.trim().toLowerCase()) && (status === 'all' || row.statusKey === status));
  const visible = filtered.filter(row => undated ? !row.dateKey : days.includes(row.dateKey));
  const pending = rows.filter(row => row.statusKey === 'pending'), requests = pending.filter(row => row.search.includes(requestSearch.trim().toLowerCase()));
  const agendaPage = Math.min(page, Math.max(0, Math.ceil(visible.length / 6) - 1)), inboxPage = Math.min(requestPage, Math.max(0, Math.ceil(requests.length / 6) - 1));
  const current = rows.find(row => row.id === selected);
  const setDate = value => { if (appointmentDate(value)) { setDay(value); setPage(0); setUndated(false); } };
  const chooseDay = value => { setDate(value); setView('daily'); };
  const clearFilters = () => { setSearch(''); setStatus('all'); setPage(0); };
  const canEdit = row => row.open && (row.unassigned || row.doctorId === currentUser?.uid);
  const canStart = row => row.patientId && row.id && row.statusKey === 'confirmed' && !row.unassigned && row.doctorId === currentUser?.uid;
  const saved = (row, notify = true) => {
    if (!live.current) return;
    generation.current++; fetching.current = 0; setLoading(false);
    setRecords(old => [row, ...(old || []).filter(value => value.id !== row.id)]);
    if (notify) addToast('Appointment updated.', 'success');
    load(true);
  };
  const beginConfirmation = (row, value) => { setConfirmation({ row, status: value }); setActionError(''); setUncertain(false); };
  const confirm = async () => {
    if (locked.current || uncertain) return;
    locked.current = true; setBusy(true); setActionError('');
    generation.current++; fetching.current = 0; setLoading(false);
    try {
      const { row, status: nextStatus } = confirmation;
      const result = await FrontendAPI.updateAppointment(row.id, { status: nextStatus, expectedRevision: row.raw.revision ?? 0 });
      const updated = confirmedAppointmentResponse(result, row.id);
      if (updated.status !== nextStatus && !(nextStatus === 'confirmed' && updated.status === 'awaiting_payment' && row.raw.paymentVersion === 1)) throw new Error('The requested status could not be confirmed. Refresh appointments.');
      if (live.current) { saved(updated); setConfirmation(null); }
    } catch (cause) { if (live.current) { setActionError(cause.message || 'This change could not be saved.'); setUncertain(!cause.status || cause.status === 409 || cause.status >= 500); } }
    finally { locked.current = false; if (live.current) setBusy(false); }
  };
  const requestActions = row => <div className="mt-3 flex flex-wrap gap-2">
    <button className={blue} onClick={() => setSelected(row.id)}>Details</button>
    {canEdit(row) && <button className={approve} onClick={() => setEdit({ row: row.raw, intent: 'approve' })}><Check size={14} />{row.dateKey && row.dateKey >= today ? row.unassigned ? 'Assign & approve' : 'Review & approve' : 'Reschedule & approve'}</button>}
  </div>;
  const agendaItem = row => <li key={row.id} className="flex flex-wrap items-start gap-4 border-b border-slate-100 p-5 last:border-0 dark:border-slate-700">
    <div className="w-24 shrink-0"><p className="text-sm font-semibold">{row.clock.label}</p>{Number.isInteger(row.durationMinutes) && <p className={`mt-1 text-xs ${muted}`}>{row.durationMinutes} min</p>}</div>
    <div className="min-w-0 w-full sm:w-auto sm:flex-1"><div className="flex flex-wrap items-center gap-2"><p className="break-words text-sm font-semibold">{row.patientLabel}</p><Status row={row} /></div><p className={`mt-1 text-xs ${muted}`}>{row.typeLabel}</p><p className={`mt-2 flex items-start gap-1.5 text-xs ${muted}`}><UserRound size={13} className="shrink-0" />{row.unassigned ? 'Doctor assignment needed' : row.doctorLabel}</p>{row.reason && <p className={`mt-2 line-clamp-2 break-words text-xs ${muted}`}>{row.reason}</p>}{undated && <p className="mt-2 text-xs text-slate-700 dark:text-slate-300">Date needs scheduling review</p>}</div>
    <div className="flex w-full flex-wrap gap-2 sm:w-auto"><button className={blue} aria-label={`Appointment details for ${row.patientLabel}`} onClick={() => setSelected(row.id)}>Details<ArrowRight size={13} /></button>{canStart(row) && <button className={primary} onClick={() => navigate(consultationPath(row.patientId, row.id))}><Stethoscope size={14} />Start consultation</button>}</div>
  </li>;
  return <div className="mx-auto w-full max-w-[1600px] min-w-0 space-y-6 pb-6 text-slate-800 dark:text-slate-100">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><CalendarDays size={16} />Your clinic schedule</p><h1 className="text-3xl font-bold tracking-tight">Appointments</h1><p className={`mt-2 text-sm ${muted}`}>Plan your day, review requests, and manage upcoming visits.</p></div>
      <div className="flex flex-wrap gap-2"><button className={quiet} disabled={loading || busy} onClick={() => load(true)}><RefreshCw size={15} className={loading ? 'motion-safe:animate-spin' : ''} />Refresh appointments</button><button className={primary} onClick={() => setBook(true)}><Plus size={16} />Book appointment</button></div>
    </header>
    {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"><p>{error}{records !== null && <span className="mt-1 block text-xs">Previously loaded appointments remain visible.</span>}</p><button className={quiet} disabled={loading} onClick={() => load(true)}>Retry</button></div>}
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Selected period summary">
      {[[CalendarDays, 'Appointments', periodRows.length, 'text-blue-600'], [CalendarCheck2, 'Confirmed', periodRows.filter(row => row.statusKey === 'confirmed').length, 'text-emerald-600'], [Clock3, 'Pending', periodRows.filter(row => row.statusKey === 'pending').length, 'text-slate-600'], [Check, 'Completed', periodRows.filter(row => row.statusKey === 'completed').length, 'text-violet-600']].map(([Icon, label, count]) => <div key={label} className={`${panel} p-3 sm:p-4`}><div className="flex items-center justify-between gap-2"><p className={`text-xs ${muted}`}>{label}</p><span className="hidden rounded-xl p-2 bg-blue-50 text-blue-600 sm:inline-flex dark:bg-blue-900/30 dark:text-blue-300"><Icon size={18} aria-hidden="true" /></span></div><p className="mt-1 text-xl font-bold sm:mt-3 sm:text-2xl">{records === null ? '—' : count}</p><p className={`mt-1 hidden text-[11px] sm:block ${muted}`}>In the selected {view === 'daily' ? 'day' : view === 'weekly' ? 'week' : 'month'}</p></div>)}
    </div>
    <div className="grid min-w-0 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
      <section className={`${panel} min-w-0 overflow-hidden`} aria-label="Appointment calendar">
        <div className="space-y-4 border-b border-slate-100 p-4 sm:p-5 dark:border-slate-700">
          <div className="flex flex-wrap items-center justify-between gap-3"><div className="flex gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-900" aria-label="Calendar view">{['daily', 'weekly', 'monthly'].map(value => <button key={value} aria-pressed={view === value && !undated} onClick={() => { setView(value); setUndated(false); setPage(0); }} className={`min-h-10 rounded-lg px-4 text-xs font-semibold ${view === value && !undated ? 'bg-blue-600 text-white shadow-xs' : muted}`}>{value[0].toUpperCase() + value.slice(1)}</button>)}</div><div className="flex items-center gap-1"><button className={quiet} aria-label={`Previous ${view === 'daily' ? 'day' : view === 'weekly' ? 'week' : 'month'}`} onClick={() => setDate(movePeriod(day, view, -1))}><ChevronLeft size={16} /></button><button className={quiet} onClick={() => setDate(today)}>Today</button><button className={quiet} aria-label={`Next ${view === 'daily' ? 'day' : view === 'weekly' ? 'week' : 'month'}`} onClick={() => setDate(movePeriod(day, view, 1))}><ChevronRight size={16} /></button></div></div>
          <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-base font-semibold" aria-live="polite">{undated ? 'Date needs review' : periodLabel(day, view)}</h2><p className={`mt-1 text-[11px] ${muted}`}>Asia/Manila · {visible.length} {visible.length === 1 ? 'appointment' : 'appointments'}{search || status !== 'all' ? ' matching filters' : ''}</p></div><input className={`${input} max-w-full`} type="date" aria-label="Go to date" value={day} onChange={event => setDate(event.target.value)} /></div>
          <div className="flex flex-wrap gap-2"><label className="relative min-w-0 flex-1 basis-48"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" /><span className="sr-only">Search appointments</span><input className={`${input} w-full pl-9`} type="search" placeholder="Search patient, visit type, or reason…" value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} /></label><select className={`${input} max-w-full`} aria-label="Appointment status" value={status} onChange={event => { setStatus(event.target.value); setPage(0); }}><option value="all">All statuses</option>{Object.entries(scheduleStatuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>{(search || status !== 'all') && <button className={quiet} onClick={clearFilters}>Clear filters</button>}</div>
          {!!rows.filter(row => !row.dateKey).length && <button className="text-xs font-semibold text-slate-700 underline dark:text-slate-300" aria-pressed={undated} onClick={() => { setUndated(value => !value); setPage(0); }}>Date not recorded ({rows.filter(row => !row.dateKey).length})</button>}
        </div>
        {loading && <p role="status" className={`flex items-center gap-2 px-5 py-4 text-xs ${muted}`}><LoaderCircle size={15} className="motion-safe:animate-spin" />{records === null ? 'Loading appointments…' : 'Refreshing appointments…'}</p>}
        {records !== null && (view === 'daily' || undated ? visible.length ? <><ul aria-label="Daily appointment agenda">{visible.slice(agendaPage * 6, agendaPage * 6 + 6).map(agendaItem)}</ul><Pager page={agendaPage} count={visible.length} onChange={setPage} label="agenda" /></> : <div className="px-6 py-12 text-center"><CalendarDays size={28} className="mx-auto text-blue-500" /><h3 className="mt-4 font-semibold">{search || status !== 'all' ? 'No appointments match these filters' : 'No appointments scheduled'}</h3><p className={`mt-2 text-sm ${muted}`}>{search || status !== 'all' ? 'Try a different name or status.' : 'Choose another day or book a visit for a registered patient.'}</p><button className={`${blue} mt-5`} onClick={search || status !== 'all' ? clearFilters : () => setBook(true)}>{search || status !== 'all' ? 'Clear filters' : 'Book appointment'}</button></div> : <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={`${view === 'weekly' ? 'Weekly' : 'Monthly'} calendar, scroll horizontally for all days`}><div className="grid min-w-[700px] grid-cols-7">
          {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(label => <div key={label} className={`border-b border-slate-100 py-3 text-center text-xs font-semibold dark:border-slate-700 ${muted}`}>{label}</div>)}
          {calendarDays(day, view).map(value => {
            const items = filtered.filter(row => row.dateKey === value), outside = view === 'monthly' && value.slice(0, 7) !== day.slice(0, 7);
            return <div key={value} className={`min-w-0 border-b border-r border-slate-100 p-2 dark:border-slate-700 ${view === 'weekly' ? 'min-h-80' : 'min-h-36'} ${outside ? 'bg-slate-50 dark:bg-slate-900/50' : ''}`}>
              <button aria-label={`${displayAppointmentDate(value)}, ${items.length} appointments`} onClick={() => chooseDay(value)} className={`flex min-h-9 w-full items-center justify-between gap-1 rounded-lg p-1 text-xs font-semibold hover:bg-blue-50 dark:hover:bg-slate-700 ${outside ? muted : ''}`}><span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${value === today ? 'bg-blue-600 text-white' : ''}`}>{Number(value.slice(-2))}</span><span className={`text-[10px] ${muted}`}>{items.length || '—'}</span></button>
              <div className="mt-2 space-y-2">{items.slice(0, view === 'weekly' ? 6 : 2).map(row => <button key={row.id} onClick={() => setSelected(row.id)} className="block w-full rounded-lg border border-slate-200 p-2 text-left hover:border-blue-400 dark:border-slate-600"><span className="block truncate text-[11px] font-semibold">{row.patientLabel}</span><span className={`mt-1 block text-[10px] ${muted}`}>{row.clock.label}</span><span className={`mt-1 block truncate text-[10px] ${row.statusKey === 'pending' ? 'text-slate-700 dark:text-slate-300' : row.statusKey === 'confirmed' ? 'text-blue-600 dark:text-blue-300' : muted}`}>{scheduleStatuses[row.statusKey] || 'Status not recorded'}</span></button>)}{items.length > (view === 'weekly' ? 6 : 2) && <button className="min-h-8 text-[11px] font-semibold text-blue-600 dark:text-blue-300" onClick={() => chooseDay(value)}>+{items.length - (view === 'weekly' ? 6 : 2)} more</button>}</div>
            </div>;
          })}
        </div></div>)}
      </section>
      <aside className={`${panel} min-w-0 overflow-hidden`} aria-label="Pending appointment requests">
        <div className="border-b border-slate-100 p-4 dark:border-slate-700"><div className="flex items-center justify-between gap-2"><h2 className="flex items-center gap-2 text-sm font-semibold"><Clock3 size={18} className="text-slate-600" />Pending requests</h2><span className="rounded-full bg-slate-50 px-2 py-1 text-xs font-semibold text-slate-800 dark:bg-slate-900/30 dark:text-slate-200">{records === null ? '—' : pending.length}</span></div><p className={`mt-2 text-xs ${muted}`}>Across all loaded dates</p>{pending.length > 0 && <input className={`${input} mt-3 w-full`} type="search" aria-label="Search pending requests" placeholder="Find a request…" value={requestSearch} onChange={event => { setRequestSearch(event.target.value); setRequestPage(0); }} />}</div>
        {records === null ? <p className={`p-5 text-sm ${muted}`}>{error ? 'Requests are unavailable. Retry loading appointments.' : 'Loading requests…'}</p> : requests.length ? <><ul className="divide-y divide-slate-100 dark:divide-slate-700">{requests.slice(inboxPage * 6, inboxPage * 6 + 6).map(row => <li key={row.id} className="p-4"><p className="break-words text-sm font-semibold">{row.patientLabel}</p><p className={`mt-2 text-xs ${muted}`}>{displayAppointmentDate(row.dateKey)} · {row.clock.label}</p><p className={`mt-1 text-xs ${muted}`}>{row.typeLabel}</p>{(row.unassigned || !row.dateKey || row.dateKey < today) && <p className="mt-2 text-[11px] font-medium text-slate-700 dark:text-slate-300">{row.unassigned ? 'Doctor assignment needed' : !row.dateKey ? 'Date needs review' : 'Requested date has passed'}</p>}{requestActions(row)}</li>)}</ul><Pager page={inboxPage} count={requests.length} onChange={setRequestPage} label="requests" /></> : <div className="p-6"><CalendarCheck2 size={28} className="text-emerald-600" /><h3 className="mt-3 text-sm font-semibold">{requestSearch ? 'No matching requests' : 'No pending requests'}</h3><p className={`mt-2 text-xs leading-relaxed ${muted}`}>{requestSearch ? 'Try another patient name.' : 'New appointment requests will appear here for review.'}</p></div>}
        <div className="border-t border-slate-100 p-4 dark:border-slate-700"><button className={`${blue} w-full`} onClick={() => navigate('/dashboard/consultations')}><Stethoscope size={15} />Open consultations<ArrowRight size={14} /></button></div>
      </aside>
    </div>
    {current && !edit && !confirmation && <Modal isOpen onClose={() => setSelected(null)} title="Appointment details" width="max-w-2xl"><div className="space-y-5 p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><p className="break-words text-xl font-semibold">{current.patientLabel}</p><p className={`mt-1 text-sm ${muted}`}>{current.typeLabel}</p></div><Status row={current} /></div>
      <dl className="grid gap-4 rounded-xl border border-slate-200 p-4 sm:grid-cols-2 dark:border-slate-600">{[['Date', displayAppointmentDate(current.dateKey)], ['Time', `${current.clock.label} · Asia/Manila`], ['Clinician', current.unassigned ? 'Not assigned' : current.doctorLabel], ['Duration', Number.isInteger(current.durationMinutes) ? `${current.durationMinutes} minutes` : 'Not recorded']].map(([label, value]) => <div key={label}><dt className={`text-xs ${muted}`}>{label}</dt><dd className="mt-1 break-words text-sm font-semibold">{value}</dd></div>)}</dl>
      {[['Reason for visit', current.reason], ['Request notes', clinicalNoteText(current.notes)], ['Reported symptoms', clinicalNoteText(current.symptoms)]].filter(([, value]) => value).map(([label, value]) => <details key={label} className="rounded-xl border border-slate-200 p-4 dark:border-slate-600"><summary className="cursor-pointer text-sm font-semibold">{label}</summary><p className={`mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed ${muted}`}>{value}</p></details>)}
      {canEdit(current) && <div className="flex flex-wrap gap-2">{current.statusKey === 'pending' && <button className={approve} onClick={() => setEdit({ row: current.raw, intent: 'approve' })}><Check size={15} />Review & approve</button>}<button className={blue} onClick={() => setEdit({ row: current.raw, intent: 'edit' })}><CalendarDays size={15} />Reschedule</button><button className={danger} onClick={() => beginConfirmation(current, current.statusKey === 'pending' ? 'declined' : 'cancelled')}><X size={15} />{current.statusKey === 'pending' ? 'Decline request' : 'Cancel appointment'}</button></div>}
      <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-4 dark:border-slate-700">{current.patientId && <button className={quiet} onClick={() => navigate('/dashboard/patients', { state: { patientRecordId: current.patientId } })}><UserRound size={15} />Open patient record</button>}{canStart(current) && <button className={primary} onClick={() => navigate(consultationPath(current.patientId, current.id))}><Stethoscope size={15} />Start consultation</button>}</div>
    </div></Modal>}
    {edit && <ScheduleAppointmentModal key={`${edit.row.id}:${edit.intent}`} appointment={edit.row} intent={edit.intent} onClose={() => setEdit(null)} onSaved={saved} />}
    {confirmation && <Modal isOpen onClose={() => { if (!locked.current) setConfirmation(null); }} title={confirmation.status === 'declined' ? 'Decline this request?' : 'Cancel this appointment?'} width="max-w-lg"><div className="space-y-4 p-5"><p className="font-semibold break-words">{confirmation.row.patientLabel}</p><p className={`text-sm ${muted}`}>{displayAppointmentDate(confirmation.row.dateKey)} · {confirmation.row.clock.label}</p><p className={`text-sm leading-relaxed ${muted}`}>This booking will be closed and its reserved time released. The appointment remains in the records.{confirmation.status === 'declined' && confirmation.row.raw?.paymentStatus === 'paid' ? ' The patient already paid, so the full amount is refunded automatically.' : ''}</p>{actionError && <p role="alert" className="rounded-xl bg-rose-50 p-3 text-sm text-rose-800 dark:bg-rose-900/30 dark:text-rose-200">{actionError}{uncertain && <span className="mt-2 block">Close this window and refresh appointments before trying again.</span>}</p>}<div className="flex flex-wrap justify-end gap-2"><button className={quiet} disabled={busy} onClick={() => setConfirmation(null)}>Keep appointment</button><button className={`${button} border-rose-700 bg-rose-700 text-white hover:bg-rose-800`} disabled={busy || uncertain} onClick={confirm}>{busy ? 'Saving…' : confirmation.status === 'declined' ? 'Confirm decline' : 'Confirm cancellation'}</button></div></div></Modal>}
    {book && <NewAppointmentModal isOpen onClose={() => setBook(false)} onAppointmentCreated={row => { saved(row, false); if (appointmentDate(row.date)) chooseDay(row.date); }} />}
  </div>;
}
