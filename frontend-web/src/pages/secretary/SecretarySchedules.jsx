import LoadingRows from '../../components/ui/LoadingRows';
import { useCallback, useEffect, useRef, useState } from 'react';
import { CalendarOff, Clock, LoaderCircle, Pencil, RefreshCw, X } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../components/ui/ToastProvider';
import { formatDoctorName } from '../../utils/clinicalFormatters';
import { appointmentTime, clinicToday, displayAppointmentDate } from '../../utils/appointmentPresentation';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const LENGTHS = [15, 20, 30, 45, 60];
const box = 'rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const field = 'min-h-11 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-2 focus:ring-blue-500/20 dark:border-slate-600 dark:bg-slate-900';
const quiet = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700';
const primary = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const muted = 'text-slate-500 dark:text-slate-400';
const clock = value => appointmentTime(value).label;

/** "Mon, Wed · 1:00 PM to 3:00 PM · every 30 minutes", or null when no schedule is saved. */
function scheduleSummary(schedule) {
  if (!schedule) return null;
  return `${schedule.workingDays.map(day => day.slice(0, 3)).join(', ')} · ${clock(schedule.startTime)} to ${clock(schedule.endTime)} · every ${schedule.slotMinutes} minutes`;
}

export default function SecretarySchedules({ own = false }) {
  const { currentUser } = useAuth();
  return <Schedules key={currentUser?.uid} own={own} />;
}

function Schedules({ own }) {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(null);
  const [clinic, setClinic] = useState('');
  const alive = useRef(true);
  const request = useRef(0);
  const load = useCallback(async () => {
    const version = ++request.current;
    setLoading(true); setError(''); setEditing(null);
    try { const result = await FrontendAPI.getDoctorSchedules(clinic); if (alive.current && request.current === version) setData(result); }
    catch (failure) { if (alive.current && request.current === version) setError(failure.message || 'Doctor schedules could not be loaded.'); }
    finally { if (alive.current && request.current === version) setLoading(false); }
  }, [clinic]);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, [load]);
  const saved = row => {
    setData(previous => previous?.clinic === data.clinic
      ? { ...previous, doctors: previous.doctors.map(item => item.doctorId === row.doctorId ? row : item) }
      : previous);
    setEditing(null); addToast('Schedule saved.', 'success');
  };
  const hours = data?.clinicHours;
  return <div className="mx-auto max-w-4xl space-y-6">
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl dark:text-slate-100">{own ? 'My availability' : 'Doctor schedules'}</h1>
        <p className={'mt-1 text-sm ' + muted}>{own ? 'Set the days and hours you see patients' : 'Manage the days and hours each doctor sees patients'}{data?.clinic ? ` at ${data.clinic}` : ''}. Patients can only request these times.</p></div>
      <button type="button" className={quiet} disabled={loading} onClick={load}><RefreshCw size={16} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button>
    </header>
    {own && data?.clinics?.length > 1 && <label className="inline-flex items-center gap-3 text-sm font-medium">Clinic
      <select className={field} value={clinic || data.clinic} onChange={event => {setEditing(null);setClinic(event.target.value);}}>
        {data.clinics.map(name => <option key={name}>{name}</option>)}
      </select>
    </label>}
    {data && <p className={'flex items-start gap-2 text-sm ' + muted}><Clock size={16} className="mt-0.5 shrink-0" aria-hidden="true" />{hours ? `Clinic hours: ${clock(hours.startTime)} to ${clock(hours.endTime)}. Doctor hours stay inside them.` : 'The clinic has no opening hours set. A doctor without a schedule can be booked 9:00 AM to 5:00 PM, Monday to Friday.'}</p>}
    {error && <p role="alert" className="rounded-xl bg-rose-50 p-3 text-sm text-rose-800 dark:bg-rose-950/40 dark:text-rose-200">{error} <button type="button" className="font-semibold underline" onClick={load}>Retry</button></p>}
    {loading && !data ? <><p role="status" className={'flex items-center gap-2 text-sm ' + muted}><LoaderCircle size={16} className="animate-spin" aria-hidden="true" />Loading schedules…</p><LoadingRows /></>
      : data && !data.doctors.length ? <p className={box + ' p-6 text-sm ' + muted}>No doctors work at this clinic yet.</p>
      : data && <ul className="space-y-3">{data.doctors.map(row => <li key={row.doctorId} className={box + ' p-5'}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0"><p className="font-semibold">{formatDoctorName(row.name)}</p><p className={'text-sm ' + muted}>{row.specialty}</p>
            <p className="mt-2 text-sm">{scheduleSummary(row.schedule) || <span className={muted}>Not set. Waiting for the doctor to publish availability.</span>}</p>
            {row.schedule?.blockedDates?.length > 0 && <p className={'mt-1 flex items-center gap-1.5 text-xs ' + muted}><CalendarOff size={14} aria-hidden="true" />Days off: {row.schedule.blockedDates.map(day => displayAppointmentDate(day)).join(', ')}</p>}</div>
          {(own || row.schedule) && editing !== row.doctorId && <button type="button" className={quiet} disabled={loading} onClick={() => setEditing(row.doctorId)}><Pencil size={15} aria-hidden="true" />{row.schedule ? 'Edit' : 'Set schedule'}</button>}
        </div>
        {editing === row.doctorId && <ScheduleForm row={row} clinic={data.clinic} hours={hours} onCancel={() => setEditing(null)} onSaved={saved} />}
      </li>)}</ul>}
  </div>;
}

function ScheduleForm({ row, clinic, hours, onCancel, onSaved }) {
  const initial = row.schedule || { workingDays: DAYS.slice(0, 5), startTime: hours?.startTime || '09:00', endTime: hours?.endTime || '17:00', slotMinutes: 30, blockedDates: [] };
  const [form, setForm] = useState({ ...initial, blockedDates: [...initial.blockedDates] });
  const [dayOff, setDayOff] = useState('');
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const toggle = day => setForm(previous => ({ ...previous, workingDays: previous.workingDays.includes(day) ? previous.workingDays.filter(item => item !== day) : DAYS.filter(item => item === day || previous.workingDays.includes(item)) }));
  const addDayOff = () => {
    if (dayOff && !form.blockedDates.includes(dayOff)) setForm(previous => ({ ...previous, blockedDates: [...previous.blockedDates, dayOff].sort() }));
    setDayOff('');
  };
  const submit = async event => {
    event.preventDefault();
    if (!form.workingDays.length) return setProblem('Choose at least one day.');
    if (!form.startTime || !form.endTime || form.startTime >= form.endTime) return setProblem('The start time must be before the end time.');
    if (hours && (form.startTime < hours.startTime || form.endTime > hours.endTime)) return setProblem(`Keep the hours inside the clinic hours (${clock(hours.startTime)} to ${clock(hours.endTime)}).`);
    setProblem(''); setBusy(true);
    try {
      onSaved(await FrontendAPI.saveDoctorSchedule(row.doctorId, { workingDays: form.workingDays, startTime: form.startTime, endTime: form.endTime,
        clinicName: clinic, slotMinutes: Number(form.slotMinutes), blockedDates: form.blockedDates, expectedRevision: row.schedule?.revision || 0 }));
    } catch (failure) { setProblem(failure.message || 'The schedule could not be saved.'); }
    finally { setBusy(false); }
  };
  return <form aria-label={`Schedule for ${formatDoctorName(row.name)}`} noValidate onSubmit={submit} className="mt-4 space-y-5 border-t border-slate-100 pt-4 dark:border-slate-700">
    <fieldset><legend className="text-sm font-medium">Days</legend>
      <div className="mt-2 flex flex-wrap gap-2">{DAYS.map(day => { const on = form.workingDays.includes(day); return <label key={day} className={'min-w-14 cursor-pointer rounded-lg border px-3 py-2 text-center text-sm font-medium focus-within:ring-2 focus-within:ring-blue-500 ' + (on ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-200 text-slate-700 hover:border-blue-400 dark:border-slate-600 dark:text-slate-200')}><input type="checkbox" className="sr-only" name="day" value={day} checked={on} onChange={() => toggle(day)} />{day.slice(0, 3)}</label>; })}</div></fieldset>
    <div className="grid gap-4 sm:grid-cols-3">
      <label className="text-sm font-medium">Start<input type="time" name="startTime" className={field + ' mt-1 w-full'} value={form.startTime} onChange={event => setForm({ ...form, startTime: event.target.value })} /></label>
      <label className="text-sm font-medium">End<input type="time" name="endTime" className={field + ' mt-1 w-full'} value={form.endTime} onChange={event => setForm({ ...form, endTime: event.target.value })} /></label>
      <label className="text-sm font-medium">Time between visits<select name="slotMinutes" className={field + ' mt-1 w-full'} value={form.slotMinutes} onChange={event => setForm({ ...form, slotMinutes: Number(event.target.value) })}>{LENGTHS.map(value => <option key={value} value={value}>{value} minutes</option>)}</select></label>
    </div>
    <div><p className="text-sm font-medium">Days off</p><p className={'text-xs ' + muted}>Leave, holidays or conferences. Patients cannot request these dates.</p>
      <div className="mt-2 flex flex-wrap gap-2"><input type="date" aria-label="Day off" min={clinicToday()} className={field} value={dayOff} onChange={event => setDayOff(event.target.value)} /><button type="button" className={quiet} disabled={!dayOff} onClick={addDayOff}>Add day off</button></div>
      {form.blockedDates.length > 0 && <ul className="mt-2 flex flex-wrap gap-2">{form.blockedDates.map(day => <li key={day} className="inline-flex items-center gap-1 rounded-lg bg-slate-100 py-1 pl-3 pr-1 text-sm dark:bg-slate-700">{displayAppointmentDate(day)}<button type="button" aria-label={`Remove ${displayAppointmentDate(day)}`} className="rounded p-1 hover:bg-slate-200 dark:hover:bg-slate-600" onClick={() => setForm(previous => ({ ...previous, blockedDates: previous.blockedDates.filter(item => item !== day) }))}><X size={14} aria-hidden="true" /></button></li>)}</ul>}</div>
    {problem && <p role="alert" className="text-sm text-rose-700 dark:text-rose-300">{problem}</p>}
    <div className="flex flex-wrap justify-end gap-2"><button type="button" className={quiet} disabled={busy} onClick={onCancel}>Cancel</button><button className={primary} disabled={busy}>{busy && <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />}Save schedule</button></div>
  </form>;
}
