import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, CheckCircle2, Clock3, CreditCard, Download, ExternalLink, LoaderCircle, LockKeyhole, RefreshCw, ShieldCheck, Wallet } from 'lucide-react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { consultationMoney, safeCheckoutUrl } from '../../utils/appointmentPayments';
import PaymentHistory from './PaymentHistory';

const button = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold dark:border-slate-600';

export default function AppointmentCheckoutModal({ appointmentId, onClose, onUpdated }) {
  const [details, setDetails] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(true), [busy, setBusy] = useState(false);
  const [clock, setClock] = useState(() => Date.now());
  const [acceptedChange, setAcceptedChange] = useState(false);
  const quoteVersion = useRef(null);
  const active = useRef(true), lock = useRef(false), requestVersion = useRef(0), key = useRef(null);
  const updated = useRef(onUpdated);
  useEffect(() => { updated.current = onUpdated; }, [onUpdated]);
  const load = useCallback(async (verify = false) => {
    const version = ++requestVersion.current;
    try {
      const result = await FrontendAPI.getAppointmentPayment(appointmentId, verify);
      if (!active.current || version !== requestVersion.current) return;
      if (result?.appointmentId !== appointmentId || result.mode !== 'sandbox') throw new Error('Payment status could not be read.');
      if (quoteVersion.current !== result.quoteId) { setAcceptedChange(false); quoteVersion.current = result.quoteId; }
      setDetails(result); setClock(Date.now()); setError('');
      if (result.paymentStatus === 'paid') updated.current();
    } catch (failure) { if (active.current && version === requestVersion.current) setError(failure.message || 'Payment status could not be loaded.'); }
    finally { if (active.current && version === requestVersion.current) setLoading(false); }
  }, [appointmentId]);
  useEffect(() => {
    active.current = true;
    let timer, stopped = false;
    const poll = async (verify) => {
      await load(verify);
      if (!stopped) timer = setTimeout(() => poll(false), 5000);
    };
    poll(true);
    const version = requestVersion;
    return () => { active.current = false; ++version.current; stopped = true; clearTimeout(timer); };
  }, [load]);
  const pay = async () => {
    if (lock.current || !details?.checkoutAvailable || details.status !== 'awaiting_payment' || details.paymentStatus === 'paid') return;
    lock.current = true; setBusy(true); setError('');
    try {
      key.current ||= crypto.randomUUID();
      if (details.changeRequiresAcceptance && !acceptedChange) return;
      const result = await FrontendAPI.createAppointmentCheckout({ appointmentId, quoteId: details.quoteId, idempotencyKey: key.current,
        ...(details.changeRequiresAcceptance ? { acceptedPolicyVersion: details.feeQuote.policyVersion } : {}) });
      if (!active.current) return;
      if (result?.appointmentId !== appointmentId || result.mode !== 'sandbox' || !safeCheckoutUrl(result.checkoutUrl)) throw new Error('The checkout address could not be verified.');
      try { sessionStorage.setItem('appointmentCheckoutReturn', appointmentId); } catch { /* Storage may be disabled. */ }
      window.location.assign(result.checkoutUrl);
    } catch (failure) { if (active.current) setError(failure.message || 'Checkout is unconfirmed. Refresh payment status before trying again.'); }
    finally { lock.current = false; if (active.current) setBusy(false); }
  };
  const fee = details?.feeQuote;
  const counting = details?.status === 'awaiting_payment' && details?.paymentStatus !== 'paid' && Boolean(details?.paymentDueAt);
  useEffect(() => {
    if (!counting) return undefined;
    const timer = setInterval(() => setClock(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [counting]);
  const receipt = async () => {
    try {
      const url = URL.createObjectURL(await FrontendAPI.downloadPaymentReceipt(appointmentId));
      const link = Object.assign(document.createElement('a'), { href: url, download: `receipt-${appointmentId.slice(0, 8)}.pdf` });
      link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) { setError(failure.message || 'The receipt could not be downloaded.'); }
  };
  const deadline = details?.paymentDueAt && Number.isFinite(Date.parse(details.paymentDueAt)) ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(new Date(details.paymentDueAt)) : null;
  const isPaid = details?.paymentStatus === 'paid';
  const expired = deadline && Date.parse(details.paymentDueAt) <= clock;
  const validFee = fee && Number.isSafeInteger(fee.amountMinor) && fee.amountMinor > 0 && fee.currency === 'PHP';
  const recoverable = details?.attemptStatus === 'unconfirmed' && details?.checkoutRecoverable === true;
  const reconciling = ['creating', 'unconfirmed', 'expiring'].includes(details?.attemptStatus) && !recoverable;
  const payable = !isPaid && details?.status === 'awaiting_payment';
  const amount = payable ? details?.amountDueMinor ?? fee?.amountMinor : fee?.amountMinor;
  const amountValid = Number.isSafeInteger(amount) && amount > 0 && fee?.currency === 'PHP';
  return <Modal isOpen onClose={() => { if (!lock.current) onClose(); }} title="Appointment payment" width="max-w-lg" bodyClassName="flex min-h-0 flex-col overflow-hidden">
    <div className="min-h-0 space-y-5 overflow-y-auto px-5 py-5 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs"><span className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400"><LockKeyhole size={12} aria-hidden="true"/>PayMongo checkout</span></div>
      {loading && <p role="status" className="flex items-center gap-2 py-8 text-sm text-slate-500"><LoaderCircle size={16} className="animate-spin" aria-hidden="true"/>Loading payment details...</p>}
      {error && <p role="alert" className="rounded-xl border border-red-100 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200">{error}</p>}
      {details && <>
        <section aria-label="Consultation fee" className={`rounded-2xl border p-5 ${isPaid ? 'border-emerald-200 bg-emerald-50/60 dark:border-emerald-800 dark:bg-emerald-950/20' : 'border-slate-200 bg-slate-50/70 dark:border-slate-700 dark:bg-slate-900/40'}`}>
          <div className="flex items-start justify-between gap-4"><div><p className="text-xs font-medium text-slate-500 dark:text-slate-400">{isPaid ? 'Accepted consultation fee' : 'Amount to pay now'}</p><p className="mt-2 text-4xl font-bold tracking-tight text-slate-900 dark:text-white">{isPaid && validFee ? consultationMoney(fee.amountMinor, fee.currency) : amountValid ? consultationMoney(amount, fee.currency) : 'Fee unavailable'}</p></div><span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${isPaid ? 'border-emerald-200 bg-white text-emerald-600 dark:border-emerald-800 dark:bg-emerald-950' : 'border-white bg-white text-blue-600 shadow-xs dark:border-slate-700 dark:bg-slate-800'}`}>{isPaid ? <CheckCircle2 size={24} aria-hidden="true"/> : <Wallet size={23} aria-hidden="true"/>}</span></div>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/80 pt-3 text-xs dark:border-slate-700"><span className="font-medium text-slate-700 dark:text-slate-200">EHR Nexus <span className="px-1 text-slate-400">/</span> Consultation</span><span className={isPaid ? 'inline-flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-300' : 'text-slate-500 dark:text-slate-400'}>{isPaid ? <><Check size={13} aria-hidden="true"/>Payment verified</> : 'PHP'}</span></div>
          {payable && deadline && !expired && <TimeLeft due={Date.parse(details.paymentDueAt)} now={clock} deadline={deadline} payFirst={details.payFirst} />}
          {!isPaid && details.remainingCreditMinor > 0 && <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">Existing verified credit: {consultationMoney(details.remainingCreditMinor)}</p>}
        </section>
        {isPaid ? <div role="status" className={`rounded-xl border p-4 text-sm leading-relaxed ${details.status === 'confirmed' ? 'border-emerald-100 text-emerald-800 dark:border-emerald-900 dark:text-emerald-200' : 'border-slate-200 text-slate-800 dark:border-slate-800 dark:text-slate-200'}`}><p className="font-semibold">{details.status === 'confirmed' ? 'Payment verified. Your appointment is confirmed.' : details.status === 'pending' && details.payFirst ? 'Payment verified. The clinic will now confirm your visit. If it can’t take you, you get a full refund.' : details.status === 'declined' ? 'The clinic could not take this visit. Your full refund is shown below.' : details.status === 'cancelled' ? 'This appointment was cancelled. Refund progress is shown below.' : 'Payment verified; the reservation needs clinic review. Please contact the clinic.'}</p>{details.status === 'confirmed' && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">You can close this receipt and return to your appointments.</p>}</div> : details.status !== 'awaiting_payment' ? <p className="rounded-xl border border-slate-200 p-4 text-sm leading-relaxed dark:border-slate-700">{details.status === 'pending' ? 'The clinic must approve this request before you can pay.' : details.status === 'expired' ? 'The 15 minutes to pay have passed, so the time was released. Request a new appointment to book again.' : 'This reservation is no longer payable. Refresh your appointments or contact the clinic.'}</p> : expired ? <p role="status" className="rounded-xl bg-slate-50 p-4 text-sm text-slate-800 dark:bg-slate-950/30 dark:text-slate-200">The payment deadline has passed. The clinic is checking the reservation; do not start another payment.</p> : <>
          <section aria-label="Available payment methods"><div className="mb-3 flex items-center justify-between gap-2"><h3 className="text-sm font-semibold">E-wallets first</h3><span className="text-[11px] text-slate-500 dark:text-slate-400">Choose at checkout</span></div><div className="grid grid-cols-2 gap-3">{[['GCash','G','bg-blue-600','border-blue-100 bg-blue-50/60 dark:border-blue-900 dark:bg-blue-950/20'],['Maya','m','bg-emerald-700','border-emerald-100 bg-emerald-50/60 dark:border-emerald-900 dark:bg-emerald-950/20']].map(([name,letter,color,tone]) => <div key={name} className={`flex items-center gap-2.5 rounded-xl border p-3 ${tone}`}><span aria-hidden="true" className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-base font-bold text-white ${color}`}>{letter}</span><span className="text-sm font-semibold text-slate-800 dark:text-slate-100">{name}</span></div>)}</div><p className="mt-3 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400"><CreditCard size={15} aria-hidden="true"/>Cards are also available in hosted checkout.</p></section>
          <ol aria-label="Payment steps" className="grid grid-cols-3 gap-2 border-y border-slate-100 py-4 text-[11px] dark:border-slate-700">{['Review fee','Pay on PayMongo','Return & verify'].map((label,index) => <li key={label} className="flex items-start gap-1.5"><span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold ${index === 0 ? 'bg-blue-600 text-white' : 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-300'}`}>{index + 1}</span><span className="pt-0.5 text-slate-600 dark:text-slate-300">{label}</span></li>)}</ol>
          {details.creditReturnMinor > 0 && <p className="rounded-xl bg-slate-50 p-3 text-sm leading-relaxed text-slate-800 dark:bg-slate-900/25 dark:text-slate-200">The fee difference is below the provider's checkout minimum. Pay the new fee shown above; after payment is verified, {consultationMoney(details.creditReturnMinor)} of earlier credit will be requested as a refund. The refund will not arrive immediately.</p>}
          {reconciling && <p role="status" className="rounded-xl bg-slate-50 p-3 text-sm leading-relaxed text-slate-800 dark:bg-slate-900/25 dark:text-slate-200">{details.attemptStatus === 'creating' ? 'Checkout creation is not yet confirmed. Refresh status shortly. If this persists, the clinic must check the existing attempt.' : details.attemptStatus === 'expiring' ? 'The clinic is checking that the existing checkout is closed. Do not start another payment.' : 'The earlier checkout could not be confirmed. The clinic must recover its PayMongo session before payment can continue. Refreshing alone will not resolve this.'}</p>}
          {recoverable && <p role="status" className="rounded-xl bg-blue-50 p-3 text-sm text-blue-800 dark:bg-blue-900/25 dark:text-blue-200">Your checkout reference was saved. Resume to verify and reopen the same PayMongo checkout; no second checkout will be created.</p>}
          {details.changeRequiresAcceptance && <label className="flex items-start gap-3 text-sm"><input type="checkbox" className="mt-1 accent-blue-600" checked={acceptedChange} onChange={event=>setAcceptedChange(event.target.checked)} />I accept the updated fee and policy for this rescheduled visit.</label>}
          {!details.checkoutAvailable && <p role="status" className="rounded-xl bg-slate-50 p-3 text-sm text-slate-800 dark:bg-slate-900/25 dark:text-slate-200">Online payment is not set up by the clinic yet. No payment can be collected here yet.</p>}
          <details className="text-xs text-slate-500 dark:text-slate-400"><summary className="cursor-pointer font-medium text-slate-600 dark:text-slate-300">About this payment</summary><p className="mt-2 leading-relaxed">Returning from checkout does not confirm payment; we wait for verified provider notification.</p></details>
        </>}
        <PaymentHistory details={details}/>
      </>}
    </div>
    <footer className="shrink-0 space-y-3 border-t border-slate-200 bg-white px-5 py-4 dark:border-slate-700 dark:bg-slate-800 sm:px-6"><div className="flex flex-col gap-2 sm:flex-row"><button type="button" className={`${quiet} order-2 sm:order-none ${!payable && !isPaid ? 'w-full' : ''}`} disabled={busy} onClick={() => load(true)}><RefreshCw size={15} aria-hidden="true"/>Refresh status</button>{payable && <button type="button" className={`${button} flex-1`} disabled={busy || !details.checkoutAvailable || Boolean(expired) || !validFee || !amountValid || reconciling || (details.changeRequiresAcceptance && !acceptedChange)} onClick={pay}>{busy ? <LoaderCircle size={16} className="animate-spin" aria-hidden="true"/> : <ExternalLink size={16} aria-hidden="true"/>}{details.attemptStatus === 'ready' || recoverable ? 'Resume payment' : 'Continue to payment'}</button>}{isPaid && <button type="button" className={`${quiet} flex-1`} onClick={receipt}><Download size={16} aria-hidden="true"/>Download receipt</button>}{isPaid && <button type="button" className={`${button} flex-1`} onClick={onClose}>Done<ArrowRight size={16} aria-hidden="true"/></button>}</div>{payable && <p className="flex items-center justify-center gap-1.5 text-center text-[11px] text-slate-400 dark:text-slate-500"><ShieldCheck size={12} aria-hidden="true"/>Payment details are entered on PayMongo.</p>}</footer>
  </Modal>;
}

/** Minutes and seconds left to pay; a reminder shows in the last 10 minutes. */
function TimeLeft({ due, now, deadline, payFirst }) {
  const left = Math.max(0, Math.floor((due - now) / 1000));
  if (!payFirst || left > 3600) return <p className="mt-3 flex items-start gap-1.5 text-xs leading-relaxed text-slate-500 dark:text-slate-400"><Clock3 size={13} className="mt-0.5 shrink-0" aria-hidden="true"/><span>Pay by {deadline} &middot; Asia/Manila</span></p>;
  const text = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
  const soon = left <= 600;
  return <p role={soon ? 'alert' : undefined} className={'mt-3 flex items-start gap-1.5 rounded-lg px-3 py-2 text-sm leading-relaxed ' + (soon ? 'bg-blue-50 text-blue-900 dark:bg-blue-950/40 dark:text-blue-100' : 'text-slate-600 dark:text-slate-300')}><Clock3 size={15} className="mt-0.5 shrink-0" aria-hidden="true"/><span><span className="font-semibold tabular-nums">{text}</span> left to pay.{soon ? ' Finish soon or the time is released for other patients.' : ' Your time is held until then.'}</span></p>;
}
