import { useEffect, useRef, useState } from 'react';
import { AlertCircle, CalendarDays, Check, Clock3, LoaderCircle } from 'lucide-react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { appointmentDate, appointmentTime, clinicToday, displayAppointmentDate } from '../../utils/appointmentPresentation';
import { canonicalTime, confirmedAppointmentResponse, scheduleAppointment } from '../../utils/doctorSchedule';

const input = 'mt-2 block min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm dark:border-slate-600 dark:bg-slate-900';
const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';

export default function ScheduleAppointmentModal({ appointment, intent = 'edit', fixedDuration = false, onClose, onSaved }) {
  const { currentUser, userProfile } = useAuth();
  const row = scheduleAppointment(appointment);
  const [form, setForm] = useState(() => ({ date: row.dateKey || clinicToday(), time: canonicalTime(row.time), duration: Number.isInteger(row.durationMinutes) ? row.durationMinutes : 30 }));
  const [availability, setAvailability] = useState({ key: '', state: 'loading', slots: [] });
  const [attempt, setAttempt] = useState(0), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [uncertain, setUncertain] = useState(false);
  const active = useRef(false), locked = useRef(false);
  const doctorId = row.unassigned ? currentUser?.uid : row.doctorId;
  const clinicName = appointment.feeQuote?.clinicName || appointment.clinicName;
  const key = `${doctorId}:${form.date}:${form.duration}:${clinicName || ''}`;
  const validDate = Boolean(appointmentDate(form.date)) && form.date >= clinicToday();
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  // The visit length follows the doctor's own slot setting (My availability), and is not edited here.
  const [slotMinutes, setSlotMinutes] = useState(null);
  const hasLength = Number.isInteger(row.durationMinutes);
  useEffect(() => {
    let live = true;
    // A booking keeps the length it was made (and quoted or paid) for; the doctor's slot length only
    // fills in a booking that has none recorded. A paid visit never changes length.
    if (!doctorId || hasLength || appointment.paymentStatus === 'paid') return () => { live = false; };
    FrontendAPI.getDoctorSchedules(clinicName).then(data => {
      const minutes = data?.doctors?.find(item => item?.doctorId === doctorId)?.schedule?.slotMinutes;
      if (live && Number.isInteger(minutes) && minutes > 0) {
        setSlotMinutes(minutes);
        setForm(old => old.duration === minutes ? old : { ...old, duration: minutes, time: '' });
      }
    }).catch(() => {});
    return () => { live = false; };
  }, [doctorId, clinicName, appointment.paymentStatus, hasLength]);
  const durationLocked = fixedDuration || hasLength || slotMinutes !== null || appointment.paymentStatus === 'paid';
  // An older paid booking with no recorded length: leave the length out; the server saves its standard 30 minutes,
  // which is also the length the available times are checked with.
  const sendLength = hasLength || appointment.paymentStatus !== 'paid';
  useEffect(() => {
    let live = true;
    if (!doctorId || !validDate) return () => { live = false; };
    setAvailability({ key, state: 'loading', slots: [] });
    FrontendAPI.getDoctorAvailability(doctorId, form.date, { excludeAppointmentId: appointment.id, durationMinutes: form.duration, clinicName }).then(values => {
      if (!Array.isArray(values) || values.some(value => !canonicalTime(value))) throw new Error('Available times could not be read.');
      const slots = [...new Set(values.map(canonicalTime))].sort();
      if (live) setAvailability({ key, state: 'ready', slots });
    }).catch(cause => { if (live) setAvailability({ key, state: 'error', slots: [], error: cause.message || 'Unable to check available times.' }); });
    return () => { live = false; };
  }, [doctorId, form.date, form.duration, appointment.id, clinicName, validDate, key, attempt]);
  const ready = validDate && availability.key === key && availability.state === 'ready' && availability.slots.includes(form.time) && !uncertain;
  const change = (field, value) => { setForm(old => ({ ...old, [field]: value, ...(field !== 'time' ? { time: '' } : {}) })); setError(''); };
  const save = async event => {
    event.preventDefault();
    if (locked.current || !ready) return;
    locked.current = true; setBusy(true); setError('');
    try {
      const result = await FrontendAPI.updateAppointment(appointment.id, { doctorId, date: form.date, time: form.time, ...(sendLength ? { durationMinutes: form.duration } : {}), expectedRevision: appointment.revision ?? 0, ...(intent === 'approve' ? { status: 'confirmed' } : {}) });
      const saved = confirmedAppointmentResponse(result, appointment.id);
      if (saved.doctorId !== doctorId || saved.date !== form.date || canonicalTime(saved.time) !== form.time || (sendLength && saved.durationMinutes !== form.duration) || saved.revision <= (appointment.revision ?? 0) || (intent === 'approve' && saved.status !== 'confirmed' && !(appointment.paymentVersion === 1 && saved.status === 'awaiting_payment'))) {
        throw new Error('The saved booking does not match these selections. Close this window and refresh appointments.');
      }
      if (active.current) { onSaved(saved); onClose(); }
    } catch (cause) {
      if (active.current) {
        const unknown = !cause.status || cause.status === 408 || cause.status >= 500;
        const slotTaken = cause.code === 'SLOT_UNAVAILABLE';
        setUncertain(unknown || (cause.status === 409 && !slotTaken));
        if (slotTaken) setAttempt(value => value + 1);
        setError(unknown ? 'The change could not be confirmed. Close this window and refresh appointments before retrying.' : cause.message || 'Unable to save this booking.');
      }
    } finally { locked.current = false; if (active.current) setBusy(false); }
  };
  const close = () => { if (!locked.current) onClose(); };
  const durationOptions = [...new Set([15, 30, 45, 60, 90, 120, form.duration])].sort((a, b) => a - b);
  return <Modal isOpen onClose={close} title={intent === 'approve' ? appointment.paymentVersion === 1 ? 'Review & approve request' : 'Review & confirm request' : 'Reschedule appointment'} width="max-w-2xl" bodyClassName="flex min-h-0 flex-col overflow-hidden">
    <form onSubmit={save} className="flex min-h-0 flex-col">
      <div className="space-y-5 overflow-y-auto p-5 sm:p-6">
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-600 dark:bg-slate-900/40"><p className="font-semibold break-words">{row.patientLabel}</p><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Current: {displayAppointmentDate(row.dateKey)} · {row.clock.label}</p><p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{row.unassigned ? `Assigning to ${userProfile?.name || 'you'}.` : row.doctorLabel} {intent !== 'approve' && row.statusKey === 'pending' ? 'This request will remain pending.' : ''}</p></div>
        {error && <div role="alert" className="flex gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800 dark:border-rose-700 dark:bg-rose-900/30 dark:text-rose-200"><AlertCircle size={18} className="shrink-0" /><p>{error}{uncertain && <span className="mt-2 block">Close this window and use Refresh appointments to review the latest booking.</span>}</p></div>}
        <fieldset disabled={busy || uncertain} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2"><label className="block text-sm font-semibold">New appointment date<input className={input} aria-label="New appointment date" type="date" min={clinicToday()} required value={form.date} onChange={event => change('date', event.target.value)} /></label><label className="block text-sm font-semibold">Duration<select className={input} aria-label="Appointment duration" value={form.duration} disabled={durationLocked} title={durationLocked ? "Set by the doctor's availability" : undefined} onChange={event => change('duration', Number(event.target.value))}>{sendLength ? (durationLocked ? [form.duration] : durationOptions).map(duration => <option key={duration} value={duration}>{duration} minutes</option>) : <option value={form.duration}>{form.duration} minutes (standard; not recorded)</option>}</select></label></div>
          <fieldset><legend className="flex items-center gap-2 text-sm font-semibold"><Clock3 size={17} className="text-blue-600" />Available start times</legend><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Asia/Manila · Checked for the selected duration.</p>
            {!validDate ? <p role="status" className="mt-3 text-sm text-slate-700 dark:text-slate-300">Choose today or a future date to continue.</p> : availability.key !== key || availability.state === 'loading' ? <p role="status" className="mt-4 flex items-center gap-2 text-sm text-slate-500"><LoaderCircle size={16} className="motion-safe:animate-spin" />Checking available times…</p> : availability.state === 'error' ? <div role="alert" className="mt-3 text-sm text-rose-700 dark:text-rose-300">{availability.error}<button className={`${quiet} mt-3`} type="button" onClick={() => setAttempt(value => value + 1)}>Retry availability</button></div> : !availability.slots.length ? <p role="status" className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-500 dark:bg-slate-900">No available times. Try a different date or duration.</p> : <div className="mt-3 grid max-h-56 grid-cols-3 gap-2 overflow-y-auto p-1 sm:grid-cols-4">{availability.slots.map(time => <label key={time} className="cursor-pointer"><input type="radio" name="reschedule-time" aria-label={appointmentTime(time).label} checked={form.time === time} onChange={() => change('time', time)} className="peer sr-only" /><span className={`flex min-h-11 items-center justify-center gap-1 rounded-xl border px-1 text-xs font-semibold peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-blue-600 ${form.time === time ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-200 hover:border-blue-400 dark:border-slate-600'}`}>{form.time === time && <Check size={13} />}{appointmentTime(time).label}</span></label>)}</div>}
          </fieldset>
        </fieldset>
        {intent === 'approve' && appointment.paymentVersion === 1 && <p className="rounded-xl bg-violet-50 p-3 text-sm text-violet-800 dark:bg-violet-900/25 dark:text-violet-200">Approval opens payment for the patient. The visit is confirmed only after verified payment.</p>}
        <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">The booking is checked again when saved. Patient details and the original request notes are kept.</p>
      </div>
      <footer className="flex flex-wrap justify-end gap-2 border-t border-slate-200 bg-white p-4 dark:border-slate-600 dark:bg-slate-800"><button type="button" disabled={busy} onClick={close} className={quiet}>Close</button><button type="submit" disabled={busy || !ready} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{busy ? <LoaderCircle size={16} className="motion-safe:animate-spin" /> : <CalendarDays size={16} />}{busy ? 'Saving…' : intent === 'approve' ? appointment.paymentVersion === 1 ? 'Approve for payment' : 'Confirm appointment' : 'Save changes'}</button></footer>
    </form>
  </Modal>;
}
