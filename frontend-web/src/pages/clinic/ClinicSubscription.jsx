import LoadingRows from '../../components/ui/LoadingRows';
import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Check, RefreshCw } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import PlanUsage from '../../components/ui/PlanUsage';
import StatusPill from '../../components/ui/StatusPill';
import { adminButton, adminPanel } from '../../utils/adminPresentation';
import { dayText, intervalText, peso, planAction, safeCheckout, subscriptionSentence, subscriptionStates } from '../../utils/subscriptions';
import { Notices } from './ClinicStaff';

const primary = 'inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const whole = value => Number(value).toLocaleString('en-PH');

export default function ClinicSubscription() {
  const { currentUser } = useAuth();
  return <Subscription key={currentUser?.uid} userId={currentUser?.uid} />;
}

function Subscription({ userId }) {
  const checkoutKey = userId ? `subscriptionCheckout:${userId}` : null;
  const { data, loading, busy, error, notice, load, perform } = useClinicLoad(() => FrontendAPI.getClinicSubscription());
  const [picked, setInterval] = useState('');
  // Opens on what the clinic pays now.
  const interval = picked || data?.interval || 'monthly';
  const [pressed, setPressed] = useState('');
  const [params, setParams] = useSearchParams();
  const request = useRef(null), checked = useRef(false);
  const returned = params.get('checkout');

  const downloadReceipt = id => perform(async () => {
    const file = await FrontendAPI.subscriptionReceipt(id);
    const url = URL.createObjectURL(file);
    const link = Object.assign(document.createElement('a'),{href:url,download:`subscription-${id}.pdf`});
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }, 'Receipt downloaded.');
  const check = (returning = false) => perform(async () => {
    let attemptId;
    try { if (returning && checkoutKey) attemptId = sessionStorage.getItem(checkoutKey) || undefined; } catch { /* Manual check remains available. */ }
    const forgetCheckout = () => {
      try { sessionStorage.removeItem(checkoutKey); } catch { /* The manual check can still find other checkouts. */ }
    };
    let result;
    try { result = await FrontendAPI.checkSubscriptionPayment(attemptId); }
    catch (error) {
      if (attemptId && error.status === 404) forgetCheckout();
      throw error;
    }
    if (attemptId && (result?.paymentFound || result?.checkoutState === 'closed')) forgetCheckout();
    return result;
  }, result => result?.paymentFound ? 'Payment confirmed. Your subscription has been updated.'
    : result?.checkoutState === 'closed' ? 'This checkout is closed. Use Check pending payments if you paid through another checkout.'
    : result?.paymentWaiting ? 'This checkout is still awaiting payment confirmation.'
    : 'There is no checkout awaiting payment confirmation.');
  useEffect(() => {
    if (returned !== 'returned' || !data || checked.current) return;
    // The page address never proves a payment: ask the server, which asks PayMongo.
    checked.current = true;
    setParams({}, { replace: true });
    check(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [returned, data]);

  const choose = async plan => {
    const choice = plan.id + interval;
    if (request.current?.choice !== choice) request.current = { choice, key: crypto.randomUUID() };
    let url = '';
    setPressed(plan.id);
    const ok = await perform(async () => {
      const result = await FrontendAPI.startSubscriptionCheckout({ plan: plan.id, interval, idempotencyKey: request.current.key });
      url = safeCheckout(result?.checkoutUrl);
      if (!url) throw new Error('The checkout page could not be confirmed. Nothing was charged.');
      if (checkoutKey && result?.attemptId) {
        try { sessionStorage.setItem(checkoutKey, result.attemptId); } catch { /* The server can check the clinic's saved attempts. */ }
      }
    }, 'Opening the payment page…');
    setPressed('');
    if (ok && url) window.location.assign(url); else request.current = null;
  };

  const [label, tone] = subscriptionStates[data?.status] || subscriptionStates['not-started'];
  return <div className="mx-auto max-w-5xl space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Clinic administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Subscription</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Choose or renew your clinic’s subscription plan.</p></div>
      <button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} notice={notice} />
    {returned === 'cancelled' && <p role="status" className="text-sm">Checkout was cancelled. Your plan did not change.</p>}
    {loading && !data && <><p role="status" className="text-sm">Loading the subscription…</p><LoadingRows /></>}

    {data && <section className={adminPanel + ' space-y-4 p-5'} aria-label="Current subscription">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-lg font-bold">{data.planLabel || 'No plan'}{intervalText(data.interval) && <span className="font-normal text-slate-500 dark:text-slate-400"> · {intervalText(data.interval)}</span>}</h2><p className="mt-1 text-sm">{subscriptionSentence(data)}</p></div><StatusPill tone={tone}>{label}</StatusPill></div>
      {data.limits && <PlanUsage data={data} />}
      {data.limits && <p className="text-xs text-slate-500 dark:text-slate-400">{data.plan === 'trial' ? `AI and lab usage limits cover the whole ${data.trialDays}-day trial.` : `AI and lab usage limits reset every 30 days${data.usage?.resetsOn ? `, next on ${dayText(data.usage.resetsOn)}` : ''}.`} Staff limits include pending invitations.</p>}
      {data.paymentWaiting && <button type="button" className={adminButton} disabled={busy} onClick={() => check()}>Check pending payments</button>}
    </section>}

    {data && <section aria-label="Plans" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-bold">Plans</h2><div role="radiogroup" aria-label="Billing" className="inline-flex rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-800">{[['monthly', 'Monthly'], ['yearly', 'Yearly']].map(([value, text]) => <button key={value} type="button" role="radio" aria-checked={interval === value} onClick={() => setInterval(value)} className={'min-h-10 rounded-lg px-4 text-sm font-semibold ' + (interval === value ? 'bg-blue-600 text-white' : 'text-slate-600 dark:text-slate-300')}>{text}</button>)}</div></div>
      {interval === 'yearly' && <p className="text-sm text-slate-600 dark:text-slate-300">Annual billing costs the same as 10 monthly payments.</p>}
      <div className="grid gap-4 md:grid-cols-3">{data.plans.map(plan => { const paid = plan.id !== 'trial', current = plan.id === data.plan && (!paid || !data.interval || data.interval === interval); return <article key={plan.id} className={adminPanel + ' flex flex-col p-5 ' + (current ? 'ring-2 ring-blue-500' : '')} aria-label={plan.label}>
        <h3 className="flex items-center justify-between gap-2 text-base font-bold">{plan.label}{current && <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs text-blue-700 dark:bg-blue-900/40 dark:text-blue-200">Current</span>}</h3>
        <p className="mt-2 text-2xl font-bold">{paid ? peso(plan[interval + 'Minor']) : 'Free'}<span className="text-sm font-normal text-slate-500 dark:text-slate-400">{paid ? (interval === 'yearly' ? ' / year' : ' / month') : ` for ${data.trialDays} days`}</span></p>
        <ul className="mb-5 mt-4 flex-1 space-y-2 text-sm">{[`Up to ${plan.doctors} ${plan.doctors === 1 ? 'doctor' : 'doctors'}`, `Up to ${plan.secretaries} ${plan.secretaries === 1 ? 'secretary' : 'secretaries'}`, `${whole(plan.aiUses)} AI-assisted analyses ${paid ? 'every 30 days' : `for ${data.trialDays} days`}`, `${whole(plan.labReads)} lab reports ${paid ? 'every 30 days' : `for ${data.trialDays} days`}`, 'Records, appointments, prescriptions and the patient portal', 'Allergy and drug interaction warnings'].map(text => <li key={text} className="flex gap-2"><Check size={16} className="mt-0.5 shrink-0 text-emerald-600" aria-hidden="true" />{text}</li>)}</ul>
        {paid && <button type="button" className={primary} disabled={busy || !data.checkoutAvailable} onClick={() => choose(plan)}>{busy && pressed === plan.id ? 'Working…' : planAction(plan.id, data.plan, interval, data.interval)}</button>}
      </article>; })}</div>
      {!data.checkoutAvailable && <p className="text-sm text-slate-600 dark:text-slate-300">Contact your EHR Nexus administrator to set up online payments.</p>}
      <p className="text-xs text-slate-500 dark:text-slate-400">Renewing extends your current subscription. A plan change takes effect immediately, and the value of your remaining time is applied to the new plan. When a subscription ends, the clinic keeps full access for {data.graceDays} more days. The workspace then becomes read-only.</p>
    </section>}

    {data?.payments.length > 0 && <section className={adminPanel + ' overflow-hidden'} aria-label="Payment history"><h2 className="border-b border-slate-100 px-5 py-4 text-base font-semibold dark:border-slate-700">Payment history</h2><ul className="divide-y divide-slate-100 dark:divide-slate-700">{data.payments.map(row => <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm"><span>{dayText(row.paidAt)} · {row.plan === 'pro' ? 'Pro' : 'Basic'}, {intervalText(row.interval).toLowerCase()} · until {dayText(row.periodEnd)}</span><strong>{peso(row.amountMinor)}</strong><button className={adminButton} disabled={busy} onClick={()=>downloadReceipt(row.id)}>Download receipt</button></li>)}</ul></section>}
  </div>;
}
