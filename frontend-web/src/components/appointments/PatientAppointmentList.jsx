import useSteadyHeight from '../../hooks/useSteadyHeight';
import LoadingRows from '../ui/LoadingRows';
import { useState } from 'react';
import { AlertCircle, ArrowRight, CalendarDays, CalendarClock, ChevronLeft, ChevronRight, Clock, History, LoaderCircle, Lock, Plus, RefreshCw, Search } from 'lucide-react';
import { displayAppointmentDate } from '../../utils/appointmentPresentation';
import { patientAppointment, isUpcomingAppointment, isHistoricalAppointment, withinChangeWindow, noticeDays, patientAppointmentList, unpaidRequest } from '../../utils/patientAppointments';
import StatusPill from '../ui/StatusPill';

const panel = 'overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const secondary = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700';
const tones = {
  confirmed: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/25 dark:text-emerald-300',
  awaiting_payment: 'bg-violet-50 text-violet-800 dark:bg-violet-900/25 dark:text-violet-200',
  payment_review: 'bg-slate-50 text-slate-800 dark:bg-slate-900/25 dark:text-slate-200',
  expired: 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300',
  pending: 'bg-slate-50 text-slate-800 dark:bg-slate-900/25 dark:text-slate-200',
  completed: 'bg-blue-50 text-blue-700 dark:bg-blue-900/25 dark:text-blue-300',
  cancelled: 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300',
  declined: 'bg-red-50 text-red-700 dark:bg-red-900/25 dark:text-red-300',
};
function Status({ status, paid }) {
  const labels = { confirmed: 'Confirmed', pending: paid ? 'Paid · waiting for clinic' : 'Under review', awaiting_payment: 'Awaiting payment', expired: 'Expired', payment_review: 'Payment needs review', completed: 'Completed', cancelled: 'Cancelled', declined: 'Declined' };
  return <StatusPill tone={{ confirmed: 'done', completed: 'done', pending: 'waiting', awaiting_payment: 'waiting', payment_review: 'review', declined: 'problem', cancelled: 'neutral', expired: 'neutral' }[status] || 'neutral'} className="whitespace-nowrap">{labels[status] || 'Status not recorded'}</StatusPill>;
}

export default function PatientAppointmentList({ appointments, today, loading, error, busy, onRefresh, onRequest, onReschedule, onCancel, onPay }) {
  const [steadyRef, steady] = useSteadyHeight({ paused: loading, clear: Boolean(error) });
  const [view, setView] = useState('upcoming');
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(0);
  const rows = appointments.map(patientAppointment);
  const upcoming = rows.filter(item => isUpcomingAppointment(item, today));
  const history = rows.filter(item => isHistoricalAppointment(item, today));
  const pending = upcoming.filter(item => item.statusKey === 'pending');
  const confirmed = upcoming.filter(item => item.statusKey === 'confirmed');
  const undated = rows.filter(item => !item.dateKey && !isHistoricalAppointment(item, today));
  const filtered = patientAppointmentList(rows, { today, view, search, status });
  const currentPage = Math.min(page, Math.max(0, Math.ceil(filtered.length / 6) - 1));
  const shown = filtered.slice(currentPage * 6, (currentPage + 1) * 6);
  const unavailable = loading ? '...' : error ? '--' : null;
  const selectView = next => { setView(next); setStatus(''); setPage(0); };

  return <div className="space-y-6 text-slate-900 dark:text-slate-100">
    <header className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
      <div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><CalendarDays size={16} aria-hidden="true" />Your care schedule</p><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">My appointments</h1><p className="mt-2 text-sm leading-relaxed text-slate-500 dark:text-slate-400">Keep track of your next visit, requests, and appointment history.</p></div>
      <div className="flex flex-wrap gap-2"><button type="button" disabled={loading || busy} onClick={onRefresh} className={secondary}><RefreshCw size={16} className={loading ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />Refresh</button><button type="button" disabled={busy} onClick={onRequest} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50"><Plus size={18} aria-hidden="true" />Request New Appointment</button></div>
    </header>

    <div className="grid grid-cols-3 gap-2 sm:gap-3">
      {[
        [CalendarDays, 'Confirmed visits', confirmed.length, 'Today and upcoming', 'upcoming', tones.confirmed],
        [CalendarClock, 'Pending requests', pending.length, 'Awaiting clinic approval', 'pending', tones.pending],
        [History, 'Appointment history', history.length, 'Past and closed bookings', 'history', tones.completed],
      ].map(([Icon, label, count, detail, destination, tone]) => <button key={label} type="button" disabled={loading || Boolean(error)} onClick={() => { selectView(destination === 'pending' ? 'upcoming' : destination); if (destination !== 'history') setStatus(destination === 'pending' ? 'pending' : 'confirmed'); }} className={panel + ' flex flex-col items-start gap-2 p-3 text-left hover:border-blue-300 dark:hover:border-blue-600 sm:flex-row sm:gap-3 sm:p-4'}>
        <span className={'hidden rounded-xl p-2.5 sm:inline-flex ' + tone}><Icon size={19} aria-hidden="true" /></span><span className="min-w-0 flex-1"><span className="block min-h-8 text-[11px] text-slate-500 sm:min-h-0 sm:text-xs dark:text-slate-400">{label}</span><span className="mt-1 block text-2xl font-bold">{unavailable ?? count}</span><span className="mt-1 hidden text-xs text-slate-500 sm:block dark:text-slate-400">{detail}</span></span><ArrowRight size={15} className="hidden text-slate-400 sm:block" aria-hidden="true" />
      </button>)}
    </div>

    <section ref={steadyRef} style={steady} className={panel} aria-label="Appointment list" aria-busy={loading}>
      <div className="flex flex-col justify-between gap-3 border-b border-slate-100 px-4 pt-4 sm:flex-row sm:items-center sm:px-5 dark:border-slate-700">
        <nav aria-label="Appointment views" className="flex gap-4 sm:gap-6">{[['upcoming', 'Upcoming', upcoming.length], ['history', 'History', history.length], ['all', 'All appointments', rows.length]].map(([key, label, count]) => <button type="button" key={key} aria-pressed={view === key} onClick={() => selectView(key)} className={'flex min-h-11 items-center gap-1.5 border-b-2 pb-3 text-xs font-semibold sm:text-sm ' + (view === key ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-300' : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-100')}>{label}<span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500 dark:bg-slate-700 dark:text-slate-300">{unavailable ?? count}</span></button>)}</nav><span className="pb-3 text-[11px] text-slate-500 dark:text-slate-400">Times shown in Asia/Manila</span>
      </div>
      <div className="grid gap-3 border-b border-slate-100 bg-slate-50/50 p-4 sm:grid-cols-[1fr_200px] sm:px-5 dark:border-slate-700 dark:bg-slate-900/20">
        <label className="relative"><span className="sr-only">Search appointments</span><Search size={17} className="absolute left-3 top-3 text-slate-400" aria-hidden="true" /><input type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} placeholder="Search clinician, visit type, or reason..." className="min-h-11 w-full rounded-xl border border-slate-200 bg-white py-2 pl-10 pr-3 text-sm outline-hidden focus:border-blue-500 dark:border-slate-600 dark:bg-slate-900" /></label>
        <label><span className="sr-only">Filter by appointment status</span><select value={status} onChange={event => { setStatus(event.target.value); setPage(0); }} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900"><option value="">All statuses</option>{(view === 'upcoming' ? [['confirmed', 'Confirmed'], ['pending', 'Under review'], ['awaiting_payment', 'Awaiting payment'], ['payment_review', 'Payment needs review']] : [['confirmed', 'Confirmed'], ['pending', 'Under review'], ['awaiting_payment', 'Awaiting payment'], ['payment_review', 'Payment needs review'], ['completed', 'Completed'], ['cancelled', 'Cancelled'], ['declined', 'Declined'], ['expired', 'Expired']]).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      </div>
      {loading ? <><div role="status" className="flex min-h-56 items-center justify-center gap-2 p-6 text-sm text-slate-500 dark:text-slate-400"><LoaderCircle size={19} className="motion-safe:animate-spin" aria-hidden="true" />Loading your appointments...</div><LoadingRows /></>
        : error ? <div role="alert" className="m-5 rounded-xl bg-slate-50 p-5 text-sm text-slate-800 dark:bg-slate-900/20 dark:text-slate-200"><p className="flex items-center gap-2"><AlertCircle size={18} aria-hidden="true" />{error}</p><button type="button" onClick={onRefresh} className="mt-3 font-semibold underline">Retry appointments</button></div>
          : !shown.length ? <div className="flex min-h-56 flex-col items-center justify-center px-5 py-8 text-center"><span className="mb-3 rounded-2xl bg-blue-50 p-3 text-blue-500 dark:bg-blue-900/20 dark:text-blue-300">{view === 'history' ? <History size={25} aria-hidden="true" /> : <CalendarDays size={25} aria-hidden="true" />}</span><h2 className="text-sm font-semibold">{search || status ? 'No matching appointments' : view === 'upcoming' ? 'No upcoming appointments' : view === 'history' ? 'No appointment history yet' : 'No appointments yet'}</h2><p className="mt-2 max-w-sm text-xs leading-relaxed text-slate-500 dark:text-slate-400">{search || status ? 'Try another search or clear your filters.' : view === 'upcoming' ? 'Request a visit when you are ready. Your past appointments are available in History.' : 'Your bookings will appear here after you request a visit.'}</p>{search || status ? <button type="button" onClick={() => { setSearch(''); setStatus(''); setPage(0); }} className="mt-4 text-sm font-semibold text-blue-600 dark:text-blue-300">Clear filters</button> : view === 'upcoming' ? <button type="button" onClick={onRequest} className="mt-4 text-sm font-semibold text-blue-600 dark:text-blue-300">Request a visit <ArrowRight size={14} className="inline" aria-hidden="true" /></button> : null}</div>
            : <ul className="divide-y divide-slate-100 dark:divide-slate-700">{shown.map((item, index) => {
              const upcomingVisit = isUpcomingAppointment(item, today);
              const noticeHours = noticeDays(item) * 24;
              const editable = upcomingVisit && withinChangeWindow(item) && ['pending', 'confirmed'].includes(item.statusKey) && (!item.checkoutAttemptId || item.paymentStatus === 'paid');
              const withdrawable = upcomingVisit && unpaidRequest(item);
              return <li key={item.id || index} className="flex flex-col gap-4 p-4 sm:p-5 xl:flex-row xl:items-center xl:justify-between">
                <div className="flex min-w-0 items-start gap-3 sm:gap-4">
                  <div aria-hidden="true" className={'flex h-16 w-14 shrink-0 flex-col items-center justify-center rounded-xl border ' + (upcomingVisit ? 'border-blue-100 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-900/20 dark:text-blue-300' : 'border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-600 dark:bg-slate-900/30 dark:text-slate-400')}><span className="text-[10px] font-semibold uppercase tracking-wider">{item.dateKey ? displayAppointmentDate(item.dateKey, {month: 'short'}) : '--'}</span><span className="text-xl font-bold leading-tight">{item.dateKey ? item.dateKey.slice(8) : '--'}</span><span className="text-[10px]">{item.dateKey ? item.dateKey.slice(0, 4) : ''}</span></div>
                  <div className="min-w-0"><h2 className="break-words text-sm font-semibold sm:text-base">{item.doctorLabel === 'Clinician not recorded' ? item.doctorLabel : item.doctorLabel.match(/^dr\.?\s/i) ? item.doctorLabel : 'Dr. ' + item.doctorLabel}</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{item.typeLabel}</p><p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600 dark:text-slate-300"><span>{displayAppointmentDate(item.dateKey, {weekday: 'short', month: 'short', day: 'numeric', year: 'numeric'})}</span><span className="flex items-center gap-1.5"><Clock size={13} aria-hidden="true" />{item.clock.label}</span>{item.dateKey === today && upcomingVisit && <span className="font-semibold text-blue-600 dark:text-blue-300">Today</span>}</p></div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3 pl-[68px] sm:pl-[72px] xl:justify-end xl:pl-0">
                  <Status status={item.statusKey} paid={item.paymentStatus === 'paid'} />
                  {item.paymentVersion === 1 && <button type="button" disabled={busy} onClick={() => onPay(item)} className="min-h-10 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">{item.statusKey === 'awaiting_payment' ? 'Pay now' : 'View payment'}</button>}
                  {editable || withdrawable ? <div className="flex flex-wrap gap-2">{editable && <button type="button" disabled={busy || !item.doctorId || (item.paymentStatus === 'paid' && item.statusKey !== 'confirmed')} onClick={() => onReschedule(item)} className={secondary} title={!item.doctorId ? 'Contact the clinic to reschedule this booking.' : undefined}>Reschedule</button>}<button type="button" disabled={busy} onClick={() => onCancel(item)} className="min-h-10 rounded-xl px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 disabled:opacity-50 dark:text-red-300 dark:hover:bg-red-900/20">Cancel</button></div>
                    : upcomingVisit && !['awaiting_payment', 'payment_review'].includes(item.statusKey) ? <span className="flex max-w-56 items-start gap-1.5 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400"><Lock size={13} className="mt-0.5 shrink-0" aria-hidden="true" />{item.paymentStatus === 'paid' ? `Within ${noticeHours} hours of the visit, cancellations are not accepted and late cancellation charges apply. Contact the clinic.` : `Contact the clinic for changes within ${noticeHours} hours.`}</span> : null}
                </div>
              </li>;
            })}</ul>}
      {!loading && !error && <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-500 sm:px-5 dark:border-slate-700 dark:text-slate-400"><p>{filtered.length ? 'Showing ' + (currentPage * 6 + 1) + '-' + Math.min((currentPage + 1) * 6, filtered.length) + ' of ' + filtered.length : '0 appointments'}</p><div className="flex items-center gap-2"><button type="button" aria-label="Previous appointment page" className={secondary} disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}><ChevronLeft size={15} aria-hidden="true" />Previous</button><button type="button" aria-label="Next appointment page" className={secondary} disabled={(currentPage + 1) * 6 >= filtered.length} onClick={() => setPage(currentPage + 1)}>Next<ChevronRight size={15} aria-hidden="true" /></button></div></footer>}
    </section>
    {!loading && !error && undated.length > 0 && view !== 'all' && <p className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400"><AlertCircle size={14} aria-hidden="true" />{undated.length} {undated.length === 1 ? 'booking has' : 'bookings have'} no usable date.<button type="button" onClick={() => selectView('all')} className="font-semibold text-blue-600 dark:text-blue-300">View all appointments</button></p>}
    <p className="flex items-start gap-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400"><CalendarClock size={15} className="shrink-0" aria-hidden="true" />Book any open time. Once confirmed, cancel at least 48 hours (2 days) before your consultation; later cancellations are not accepted and late cancellation charges apply.</p>
  </div>;
}
