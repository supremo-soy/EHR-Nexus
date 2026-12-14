import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, LoaderCircle } from 'lucide-react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { appointmentDate, clinicToday, appointmentTime, displayAppointmentDate } from '../../utils/appointmentPresentation';
import { consultationMoney } from '../../utils/appointmentPayments';

const input = 'mt-1.5 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold dark:border-slate-600';
const primary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50';

function normalizeSlots(value) {
  if (!Array.isArray(value)) throw new Error('Invalid times');
  const times = value.map(slot => {
    const { minutes } = appointmentTime(slot);
    if (minutes === 1440) throw new Error('Invalid time');
    return [Math.floor(minutes / 60), minutes % 60].map(part => String(part).padStart(2, '0')).join(':');
  });
  return [...new Set(times)];
}

export default function PaymentOperationModal({ row, kind, onClose, onSaved, patient=false }) {
  const [policy, setPolicy] = useState('patient_cancellation'), [date, setDate] = useState(''), [time, setTime] = useState('');
  const [slots, setSlots] = useState(null), [slotError, setSlotError] = useState(''), [retry, setRetry] = useState(0);
  const [quote, setQuote] = useState(null), [reason, setReason] = useState(''), [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [uncertain, setUncertain] = useState(false);
  const active = useRef(true), locked = useRef(false), command = useRef(null);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  useEffect(() => {
    let current = true;
    if (kind !== 'reschedule' || !date || date < clinicToday()) return;
    setSlots(null); setSlotError('');
    FrontendAPI.getDoctorAvailability(row.doctorId, date, {excludeAppointmentId:row.id,durationMinutes:row.durationMinutes || 30,clinicName:patient ? undefined : row.feeQuote?.clinicName || row.clinicName})
      .then(value => {
        if (!current) return;
        const times = normalizeSlots(value);
        const currentMinutes = appointmentTime(row.time).minutes;
        setSlots(date === appointmentDate(row.date)
          ? times.filter(slot => appointmentTime(slot).minutes !== currentMinutes)
          : times);
      })
      .catch(failure => {
        if (current) setSlotError(failure.status >= 400 && failure.status < 500
          ? failure.message : 'Available times could not be loaded.');
      });
    return () => { current = false; };
  }, [row.id, row.doctorId, row.durationMinutes, row.clinicName, row.feeQuote?.clinicName, row.date, row.time, date, kind, patient, retry]);
  const close = () => { if (!locked.current) onClose(); };
  const review = async event => {
    event.preventDefault(); if (locked.current) return;
    if (!reason.trim()) { setError('Add a short billing reason.'); return; }
    if (kind === 'reschedule' && (!date || date < clinicToday() || !time || !slots?.includes(time))) { setError('Choose an available future visit time.'); return; }
    locked.current = true; setBusy(true); setError('');
    try {
      const result = kind === 'reschedule' ? await FrontendAPI.createPaidRescheduleQuote(row.id, {date,time}) : await FrontendAPI.getAppointmentRefundPreview(row.id,policy);
      if (!active.current) return;
      if (result?.appointmentId !== row.id || !Number.isSafeInteger(kind === 'reschedule' ? result.feeQuote?.amountMinor : result.amountMinor)) throw new Error('The financial quote could not be read.');
      setQuote(result); setConsent(false); command.current = crypto.randomUUID();
    } catch (failure) { if (active.current) setError(failure.message || 'The quote could not be prepared.'); }
    finally { locked.current = false; if (active.current) setBusy(false); }
  };
  const confirm = async event => {
    event.preventDefault(); if (locked.current || uncertain || !quote || !consent) return;
    if (kind === 'reschedule' && Date.parse(quote.expiresAt) <= Date.now()) { setQuote(null); setError('The reschedule quote expired. Review again.'); return; }
    locked.current = true; setBusy(true); setError('');
    try {
      const result = kind === 'reschedule'
        ? await FrontendAPI.reschedulePaidAppointment({quoteId:quote.id,idempotencyKey:command.current,reason:reason.trim(),patientConsentConfirmed:true})
        : await FrontendAPI.requestAppointmentRefund({appointmentId:row.id,kind:policy,expectedRevision:quote.revision,expectedRefundMinor:quote.amountMinor,reason:reason.trim(),idempotencyKey:command.current});
      if (!active.current) return;
      if (result?.appointmentId !== row.id || !result.id) throw new Error('Unconfirmed operation');
      onSaved();
    } catch (failure) {
      if (active.current) {
        setError(failure.message || 'Result unconfirmed. Close and refresh the worklist before repeating.');
        setUncertain(!failure.status || failure.status === 408 || failure.status >= 500);
        if (kind === 'reschedule' && failure.code === 'SLOT_UNAVAILABLE') {
          setQuote(null); setConsent(false); setTime(''); setRetry(value => value + 1);
        }
      }
    } finally { locked.current = false; if (active.current) setBusy(false); }
  };
  return <Modal isOpen onClose={close} title={kind === 'reschedule' ? 'Reschedule a paid visit' : 'Cancel & request a refund'} width="max-w-xl" bodyClassName="flex min-h-0 flex-col overflow-hidden">
    <form onSubmit={quote ? confirm : review} className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 space-y-4 overflow-y-auto p-5">
        
        <div><h3 className="font-semibold">{row.patientName}</h3><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Current visit: {displayAppointmentDate(row.date)} · {appointmentTime(row.time).label}</p></div>
        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950 dark:text-red-200">{error}</p>}
        {!quote ? <fieldset disabled={busy} className="space-y-4">
          {kind === 'refund' ? <label className="block text-sm font-semibold">Refund policy<select disabled={patient} aria-label="Refund policy" value={policy} onChange={event=>setPolicy(event.target.value)} className={input}><option value="patient_cancellation">Patient cancellation · accepted percentage</option><option value="clinic_cancellation">Clinic cancellation · full remaining credit</option></select><span className="mt-2 block text-xs font-normal leading-relaxed text-slate-500 dark:text-slate-400">Patient cancellations use the saved notice period and percentage, not today’s policy. At least three days of notice are required for patient changes.</span></label> : <>
            <label className="block text-sm font-semibold">New visit date<input aria-label="New paid visit date" type="date" min={clinicToday()} value={date} onChange={event=>{setDate(event.target.value);setTime('');}} className={input} /></label>
            <fieldset><legend className="text-sm font-semibold">Available times · Asia/Manila</legend>{!date ? <p className="mt-2 text-xs text-slate-500">Choose a date first.</p> : date < clinicToday() ? <p className="mt-2 text-sm">Choose today or a future date.</p> : slotError ? <p role="alert" className="mt-2 text-sm text-red-700">{slotError}<button type="button" className="ml-2 underline" onClick={()=>setRetry(value=>value+1)}>Retry times</button></p> : slots === null ? <p role="status" className="mt-2 text-sm">Checking times…</p> : slots.length ? <div className="mt-2 grid grid-cols-3 gap-2">{slots.map(slot=><label key={slot} className={'cursor-pointer rounded-xl border p-2.5 text-center text-xs font-semibold focus-within:ring-2 focus-within:ring-teal-500 '+(time===slot?'border-teal-700 bg-teal-700 text-white':'border-slate-200 dark:border-slate-600')}><input type="radio" name="paid-time" value={slot} checked={time===slot} onChange={()=>setTime(slot)} className="sr-only" />{appointmentTime(slot).label}</label>)}</div> : <p className="mt-2 text-sm">No available times. Choose another date.</p>}</fieldset>
          </>}
          <label className="block text-sm font-semibold">Billing reason<textarea aria-label="Billing reason" value={reason} onChange={event=>setReason(event.target.value)} maxLength={500} rows={2} className={input} placeholder="Record the agreed billing change. Avoid clinical notes." /></label>
        </fieldset> : <>
          <dl className="space-y-3 rounded-xl border border-slate-200 p-4 text-sm dark:border-slate-600">
            {kind === 'reschedule' ? <><div><dt className="text-slate-500 dark:text-slate-400">New visit</dt><dd className="mt-1 font-semibold">{displayAppointmentDate(quote.date)} · {appointmentTime(quote.time).label}</dd></div>{[['New fee',quote.feeQuote.amountMinor],['Existing verified credit',quote.creditMinor],['Payment needed',quote.chargeMinor],['Refund requested',quote.refundMinor]].map(([label,amount])=><div key={label} className="flex justify-between gap-4"><dt>{label}</dt><dd className="font-semibold">{consultationMoney(amount)}</dd></div>)}</> : <><div className="flex justify-between gap-4"><dt>Eligible refund · {quote.refundPercent}%</dt><dd className="text-lg font-bold">{consultationMoney(quote.amountMinor)}</dd></div><div className="flex justify-between gap-4"><dt>Verified credit</dt><dd>{consultationMoney(quote.creditMinor)}</dd></div></>}
          </dl>
          {quote.replacementCharge && <p className="rounded-xl bg-slate-50 p-3 text-sm leading-relaxed text-slate-800 dark:bg-slate-900/25 dark:text-slate-200">The fee difference is below the provider’s checkout minimum. The patient pays the new fee shown above, then the old credit is refunded after verified payment. Confirm the patient understands both amounts.</p>}
          <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">{kind==='reschedule' ? 'Confirming releases the old slot and reserves the new time. Extra payment must be verified before the new visit is confirmed. Any refund remains pending until the provider processes it.' : 'Confirming cancels the visit and releases its time slot. The refund may queue or remain pending; this does not claim the patient has received funds.'}</p>
          <label className="flex items-start gap-3 text-sm leading-relaxed"><input type="checkbox" checked={consent} disabled={busy} onChange={event=>setConsent(event.target.checked)} className="mt-1 accent-teal-700" />{kind==='reschedule' ? 'The patient agreed to this date, fee, extra charge and/or refund.' : 'I have reviewed the reason, the accepted policy and the exact refund amount.'}</label>
        </>}
      </div>
      <footer className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-slate-200 p-4 dark:border-slate-600"><button type="button" disabled={busy} onClick={quote&&!uncertain?()=>{setQuote(null);setConsent(false);}:close} className={quiet}>{quote&&!uncertain?<><ArrowLeft size={16}/>Edit</>:'Close'}</button><button type="submit" disabled={busy||uncertain||Boolean(quote&&!consent)} className={primary}>{busy?<LoaderCircle size={16} className="animate-spin"/>:!quote?<ArrowRight size={16}/>:null}{busy?'Saving…':!quote?'Review amounts':kind==='reschedule'?'Confirm paid reschedule':'Cancel & request refund'}</button></footer>
    </form>
  </Modal>;
}
