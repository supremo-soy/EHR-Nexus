import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, CalendarDays, Check, Clock, Info, LoaderCircle } from 'lucide-react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { appointmentDate, appointmentTime, clinicToday, displayAppointmentDate } from '../../utils/appointmentPresentation';
import { consultationMoney, doctorClinics, validPaymentPreview, validAppointmentQuote } from '../../utils/appointmentPayments';
import { formatDoctorName } from '../../utils/clinicalFormatters';

const input = 'mt-1.5 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-900 outline-hidden focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
const secondary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';
const primary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50';
const muted = 'text-sm text-slate-500 dark:text-slate-400';
const errorStyle = 'rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200';

const PARTS = [['Morning', 0, 720], ['Afternoon', 720, 1020], ['Evening', 1020, 1440]];
const slotMinute = time => { const [, hour, minute, half] = /^(\d{1,2}):(\d{2})\s*(AM|PM)$/i.exec(time) || []; return hour ? (Number(hour) % 12 + (half.toUpperCase() === 'PM' ? 12 : 0)) * 60 + Number(minute) : 0; };
/** Times grouped into morning, afternoon and evening, leaving out empty parts. */
function dayParts(slots) {
  return PARTS.map(([part, from, to]) => [part, slots.filter(time => slotMinute(time) >= from && slotMinute(time) < to)]).filter(([, times]) => times.length);
}
const firstBookingDate = () => clinicToday();
const walletNames = fee => fee.methods.filter(method => method.kind === 'ewallet').map(method => method.label).join(' or ');

export default function RequestAppointmentModal({ doctors, doctorError, onRetryDoctors, patientId: primaryPatientId, clinicRecords, onClose, onCreated }) {
  const [form, setForm] = useState(() => ({ doctorId: '', date: firstBookingDate(), time: '', reason: '' }));
  const [step, setStep] = useState(0);
  const [touched, setTouched] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [policyOpen, setPolicyOpen] = useState(false);
  const [fee, setFee] = useState(null);
  const [acceptedQuote, setAcceptedQuote] = useState(null);
  const [feeError, setFeeError] = useState('');
  const [slots, setSlots] = useState([]);
  const [slotsError, setSlotsError] = useState('');
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [retryFee, setRetryFee] = useState(0);
  const [retrySlots, setRetrySlots] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const alive = useRef(true);
  const mutation = useRef(false);
  const reviewHeading = useRef(null);
  const today = firstBookingDate();
  // Patients book only at the clinic where they are registered; they do not choose one.
  const record = (clinicRecords || []).find(row => row.id === primaryPatientId) || (clinicRecords?.length === 1 ? clinicRecords[0] : null);
  const clinic = record?.clinic || '';
  const patientId = record?.id || '';
  const choices = clinic ? doctors.filter(row => doctorClinics(row).includes(clinic)) : [];
  const doctor = choices.find(row => row.id === form.doctorId);
  const currentFee = validPaymentPreview(fee, form.doctorId, clinic) ? fee : null;
  const dateValid = Boolean(appointmentDate(form.date) && form.date >= today);
  const valid = Boolean(patientId && doctor && dateValid && form.time && slots.includes(form.time) && !loadingSlots && !slotsError && currentFee);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => { if (step === 1) reviewHeading.current?.focus(); }, [step]);

  useEffect(() => {
    let active = true;
    setFee(null); setFeeError(''); setAccepted(false);
    if (form.doctorId && clinic) {
      FrontendAPI.getAppointmentPaymentPreview({ doctorId: form.doctorId, clinicName: clinic }).then(value => {
        if (!active) return;
        if (!validPaymentPreview(value, form.doctorId, clinic)) throw new Error('Invalid fee response');
        setFee(value);
      }).catch(() => { if (active) setFeeError('The consultation fee could not be loaded. Retry before continuing.'); });
    }
    return () => { active = false; };
  }, [form.doctorId, clinic, retryFee]);

  useEffect(() => {
    let active = true;
    setSlots([]); setSlotsError(''); setLoadingSlots(false);
    if (form.doctorId && appointmentDate(form.date) && form.date >= firstBookingDate()) {
      setLoadingSlots(true);
      FrontendAPI.getDoctorAvailability(form.doctorId, form.date, {clinicName:clinic}).then(value => {
        if (!active) return;
        if (!Array.isArray(value) || value.some(slot => typeof slot !== 'string' || appointmentTime(slot).minutes === 1440)) throw new Error('Invalid availability');
        const times = [...new Set(value)].sort((a, b) => appointmentTime(a).minutes - appointmentTime(b).minutes);
        setSlots(times);
        setForm(previous => ({ ...previous, time: times.includes(previous.time) ? previous.time : '' }));
      }).catch(() => { if (active) setSlotsError('Available times could not be loaded. Please retry.'); })
        .finally(() => { if (active) setLoadingSlots(false); });
    }
    return () => { active = false; };
  }, [form.doctorId, form.date, clinic, retrySlots]);

  const change = values => {
    if (mutation.current || uncertain) return;
    setForm(previous => ({ ...previous, ...values })); setAccepted(false); setAcceptedQuote(null); setError('');
  };
  const close = () => { if (!mutation.current) onClose(); };
  const submit = async event => {
    event.preventDefault();
    if (mutation.current || uncertain) return;
    setTouched(true);
    if (!valid) { setStep(0); return; }
    if (step === 0) {
      mutation.current = true; setBusy(true); setError('');
      try {
        const quote = await FrontendAPI.createAppointmentQuote({ doctorId: form.doctorId, clinicName: clinic, serviceId: 'consultation', patientId });
        if (!alive.current) return;
        if (!validAppointmentQuote(quote, form.doctorId, clinic)) throw new Error('Invalid fee quote');
        setAcceptedQuote(quote); setFee({ ...quote, estimateOnly: true }); setStep(1); setAccepted(false);
      } catch {
        if (alive.current) setError('Your fee quote could not be prepared. Retry the review step.');
      } finally { mutation.current = false; if (alive.current) setBusy(false); }
      return;
    }
    if (!accepted) return;
    if (!validAppointmentQuote(acceptedQuote, form.doctorId, clinic)) {
      setStep(0); setAccepted(false); setError('Your fee quote expired. Review the current fee again.'); return;
    }
    mutation.current = true; setBusy(true); setError('');
    try {
      const result = await FrontendAPI.createAppointment({
        patientId, doctorId: form.doctorId, date: form.date, time: form.time,
        type: acceptedQuote.service.appointmentType, reason: form.reason.trim(), status: 'pending',
        quoteId: acceptedQuote.id, acceptedPolicyVersion: acceptedQuote.policyVersion,
      });
      if (!alive.current) return;
      if (!result?.appointment?.id || !['pending', 'awaiting_payment'].includes(result.appointment.status)) throw new Error('Unconfirmed request');
      onCreated(result.appointment);
    } catch (failure) {
      if (!alive.current) return;
      if (failure.status === 409) {
        setError(failure.message || 'That time was just reserved. Please choose another time.');
        setStep(0); setAccepted(false); setForm(previous => ({ ...previous, time: '' })); setRetrySlots(previous => previous + 1);
      } else if (failure.status >= 400 && failure.status < 500 && failure.status !== 408) {
        setError(failure.message || 'Check your request and try again.'); setStep(0); setAccepted(false);
      } else {
        setUncertain(true); setError('The request result is unconfirmed. Close this form and refresh your appointments before starting another request.');
      }
    } finally {
      mutation.current = false;
      if (alive.current) setBusy(false);
    }
  };

  return <>
    <Modal isOpen onClose={close} title="Request an appointment" width="max-w-2xl" bodyClassName="flex min-h-0 flex-col overflow-hidden">
      <form noValidate onSubmit={submit} className="flex min-h-0 flex-1 flex-col">
        <div className="shrink-0 space-y-3 border-b border-slate-100 px-5 pb-3 pt-4 dark:border-slate-700 sm:px-6">
          
          <ol aria-label="Request steps" className="grid grid-cols-2 gap-3 text-sm font-semibold">{['Visit details', 'Review request'].map((label, index) => <li key={label} aria-current={step === index ? 'step' : undefined} className={'flex items-center gap-2 border-b-2 pb-3 ' + (step === index ? 'border-blue-600 text-blue-600 dark:text-blue-300' : 'border-slate-200 text-slate-500 dark:border-slate-600 dark:text-slate-400')}><span className={'flex h-6 w-6 items-center justify-center rounded-full text-xs ' + (step === index ? 'bg-blue-600 text-white' : 'bg-slate-100 dark:bg-slate-700')}>{step > index ? <Check size={14} /> : index + 1}</span>{label}</li>)}</ol>
        </div>
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-5 sm:p-6">
          {error && <p role="alert" className={errorStyle}>{error}</p>}
          {step === 0 ? <fieldset disabled={busy || uncertain} className="space-y-5">
            <div><h3 className="font-semibold">Choose your visit</h3><p className={'mt-1 ' + muted}>Choose any open time. Times are shown in Asia/Manila.</p></div>
            {doctorError && <p role="alert" className={errorStyle}>The doctor directory could not be loaded. <button type="button" onClick={onRetryDoctors} className="font-semibold underline">Retry directory</button></p>}
            <div className="grid gap-4 sm:grid-cols-2">
              <div><p id="request-clinic-label" className="text-sm font-semibold">Clinic</p><p id="request-clinic" aria-labelledby="request-clinic-label" className="mt-1.5 flex min-h-11 items-center rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm text-slate-900 dark:border-slate-600 dark:bg-slate-900/60 dark:text-slate-100">{clinic || 'Not found'}</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{clinic ? 'Visits are booked at the clinic where you are registered.' : 'Your registered clinic could not be found. Refresh the page, or contact your clinic.'}</p></div>
              <div><label htmlFor="request-doctor" className="text-sm font-semibold">Doctor</label><select id="request-doctor" value={form.doctorId} disabled={!clinic} onChange={e => change({ doctorId: e.target.value, time: '' })} className={input} aria-invalid={touched && !doctor}><option value="">Choose a doctor</option>{choices.map(row => <option key={row.id} value={row.id}>{formatDoctorName(row.name)} · {row.specialty || 'General Practice'}</option>)}</select>{clinic && !doctorError && !choices.length && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">No doctors at your clinic are taking requests right now.</p>}{touched && clinic && !doctor && <p className="mt-1 text-xs text-red-600">Choose your doctor.</p>}</div>
            </div>
            <div><label htmlFor="request-date" className="text-sm font-semibold">Preferred date</label><input id="request-date" type="date" min={today} value={form.date} onChange={e => change({ date: e.target.value, time: '' })} className={input} aria-invalid={touched && !dateValid} />{touched && !dateValid && <p className="mt-1 text-xs text-red-600">Choose today or a later date.</p>}</div>
            <fieldset><legend className="mb-2 text-sm font-semibold">Available times</legend>
              {!doctor || !dateValid ? <p className={'rounded-xl bg-slate-50 p-3 dark:bg-slate-900 ' + muted}>Choose a doctor and date to see available times.</p> : loadingSlots ? <p role="status" className={'flex items-center gap-2 ' + muted}><LoaderCircle size={16} className="animate-spin" />Checking available times…</p> : slotsError ? <p role="alert" className={errorStyle}>{slotsError} <button type="button" className="font-semibold underline" onClick={() => setRetrySlots(value => value + 1)}>Retry times</button></p> : slots.length ? <div className="space-y-3">{dayParts(slots).map(([part, times]) => <div key={part}><p className={'mb-1.5 text-xs font-medium ' + muted}>{part}</p><div className="grid grid-cols-3 gap-2 sm:grid-cols-5">{times.map(time => <label key={time} className={'relative cursor-pointer rounded-lg border px-2 py-2 text-center text-sm font-medium tabular-nums focus-within:ring-2 focus-within:ring-blue-500 ' + (form.time === time ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-200 hover:border-blue-400 dark:border-slate-600')}><input type="radio" className="sr-only" name="request-time" value={time} checked={form.time === time} onChange={() => change({ time })} />{appointmentTime(time).label}</label>)}</div></div>)}</div> : <p className={'rounded-xl bg-slate-50 p-3 dark:bg-slate-900 ' + muted}>No available times on this date. Please choose another date.</p>}
              {touched && !form.time && !slotsError && <p className="mt-2 text-xs text-red-600">Select an available time.</p>}
            </fieldset>
            <div><label htmlFor="request-reason" className="text-sm font-semibold">Reason for visit <span className="font-normal text-slate-500">(optional)</span></label><textarea id="request-reason" rows={2} maxLength={20000} value={form.reason} onChange={e => change({ reason: e.target.value })} className={input} placeholder="What would you like to discuss with your doctor?" /></div>
          </fieldset> : <section aria-label="Review appointment" className="space-y-4">
            <h3 ref={reviewHeading} tabIndex={-1} className="font-semibold outline-hidden">Check your visit details</h3>
            <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-600"><p className="font-semibold">{formatDoctorName(doctor?.name)}</p><p className={'mt-1 ' + muted}>{clinic}</p><p className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm"><span className="flex items-center gap-2"><CalendarDays size={16} className="text-blue-600" />{displayAppointmentDate(form.date)}</span><span className="flex items-center gap-2"><Clock size={16} className="text-blue-600" />{appointmentTime(form.time).label} · Asia/Manila</span></p>{form.reason.trim() && <p className="mt-4 whitespace-pre-wrap break-words border-t border-slate-100 pt-3 text-sm dark:border-slate-600">{form.reason.trim()}</p>}</div>
            <p className={'flex items-start gap-2 ' + muted}><Info size={17} className="mt-0.5 shrink-0" />Your visit is confirmed as soon as your payment goes through. Other patients may request the same time, and the first payment gets it.</p>
          </section>}

          {step === 0 ? <div aria-label="Consultation fee" className="border-t border-slate-100 pt-4 dark:border-slate-700"><div className="flex items-baseline justify-between gap-3"><p className="text-sm font-semibold">Consultation fee</p><strong className="text-base tabular-nums">{currentFee ? consultationMoney(currentFee.service.amountMinor) : '—'}</strong></div>{currentFee && <p className={'mt-1 ' + muted}>Paid when you book. Fully refunded if another patient pays for this time first.</p>}{feeError ? <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-300">{feeError} <button type="button" onClick={() => setRetryFee(value => value + 1)} className="font-semibold underline">Retry fee</button></p> : !currentFee && <p role="status" className={'mt-2 ' + muted}>{form.doctorId ? 'Loading the clinic’s fee…' : 'Choose your doctor to see the fee.'}</p>}</div>
          : <section aria-label="Consultation fee" className="rounded-xl border border-slate-200 p-4 dark:border-slate-600"><div className="flex items-baseline justify-between gap-3"><h3 className="text-sm font-semibold">Consultation fee</h3><strong className="text-xl tabular-nums tracking-tight">{currentFee ? consultationMoney(currentFee.service.amountMinor) : '—'}</strong></div>{feeError ? <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-300">{feeError} <button type="button" onClick={() => setRetryFee(value => value + 1)} className="font-semibold underline">Retry fee</button></p> : !currentFee && <p role="status" className={'mt-2 ' + muted}>{form.doctorId ? 'Loading the clinic’s fee…' : 'Choose your doctor to see the fee.'}</p>}
            {currentFee && <p className={'mt-2 leading-relaxed ' + muted}>Pay now online{walletNames(currentFee) ? ` with ${walletNames(currentFee)}` : ''}. The first payment verified by EHR Nexus secures the time. If the slot is unavailable after you pay, a full refund is requested.</p>}
          </section>}
          {step === 1 && currentFee && <label className="flex items-start gap-3 text-sm leading-relaxed"><input type="checkbox" checked={accepted} disabled={busy || uncertain} onChange={e => setAccepted(e.target.checked)} className="mt-1 h-4 w-4 shrink-0 accent-blue-600" /><span>I accept the <button type="button" onClick={() => setPolicyOpen(true)} className="font-semibold text-blue-600 underline dark:text-blue-300">appointment policy</button> and understand that I pay now and get a full refund if this time is taken first.</span></label>}
        </div>
        <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-white px-5 py-4 dark:border-slate-600 dark:bg-slate-800 sm:px-6"><button type="button" disabled={busy} onClick={step === 1 && !uncertain ? () => { setStep(0); setAccepted(false); } : close} className={secondary}>{step === 1 && !uncertain ? <><ArrowLeft size={16} />Edit details</> : 'Cancel'}</button><button type="submit" disabled={busy || uncertain || (step === 1 && (!valid || !accepted))} className={primary}>{busy ? <><LoaderCircle size={16} className="animate-spin" />Requesting…</> : step === 0 ? <>Review request<ArrowRight size={16} /></> : 'Continue to payment'}</button></footer>
      </form>
    </Modal>
    <Modal isOpen={policyOpen} onClose={() => setPolicyOpen(false)} title="Appointment policy" width="max-w-md"><div className="space-y-4 p-6 text-sm leading-relaxed">{currentFee && <><p>You may book any open time. Pay when you book; the first payment verified by EHR Nexus secures the time. If the slot is unavailable after you pay, a full refund is requested.</p><p>Once your appointment is confirmed, cancel at least 48 hours (2 days) before the consultation. Cancellations within 48 hours are not accepted, and the clinic’s no-show or late cancellation charges apply. Cancellations made in time are refunded {currentFee.refundPercent}%. No-shows receive {currentFee.noShowRefundPercent}%.</p><p>Check the payment screen for your appointment and refund status.</p><p className="text-xs text-slate-500">Policy version: {currentFee.policyVersion}</p></>}<button type="button" onClick={() => setPolicyOpen(false)} className={primary}>Return to review</button></div></Modal>
  </>;
}
