import { useState } from 'react';
import { RefreshCw, Search } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import Modal from '../../components/ui/Modal';
import StatusPill from '../../components/ui/StatusPill';
import { adminButton, adminInput, adminPanel } from '../../utils/adminPresentation';
import { dayText, intervalText, peso, subscriptionStates } from '../../utils/subscriptions';
import { Notices } from '../clinic/ClinicStaff';

const primary = 'inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';

export default function Subscriptions() {
  const { currentUser } = useAuth();
  return <SubscriptionList key={currentUser?.uid} />;
}

function SubscriptionList() {
  const { data, loading, busy, error, notice, load, perform } = useClinicLoad(async () => {
    const result = await FrontendAPI.getSubscriptions();
    if (!Array.isArray(result?.clinics) || !Array.isArray(result?.payments)) throw new Error('Subscriptions could not be read. Refresh to try again.');
    return result;
  });
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [extending, setExtending] = useState(null);
  const [days, setDays] = useState('7');
  const [reason, setReason] = useState('');
  const act = (row, body, done) => perform(() => FrontendAPI.changeSubscription(row.clinicId, { ...body, expectedRevision: row.revision }), done);
  const extend = async event => {
    event.preventDefault();
    if (await act(extending, { action: 'extend', days: Number(days), reason }, 'Days added.')) { setExtending(null); setReason(''); setDays('7'); }
  };
  const needle = search.trim().toLowerCase();
  const rows = (data?.clinics || []).filter(row => (!needle || row.clinicName.toLowerCase().includes(needle)) && (!status || row.status === status));
  const count = value => data ? data.clinics.filter(row => row.status === value).length : '-';

  return <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Subscriptions</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Plans and test payments of each clinic. No real money is charged.</p></div>
      <button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} notice={notice} />
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">{Object.entries(subscriptionStates).map(([value, [label]]) => <button key={value} type="button" aria-pressed={status === value} onClick={() => setStatus(status === value ? '' : value)} className={adminPanel + ' p-4 text-left hover:border-blue-300 aria-pressed:border-blue-500'}><p className="text-xs text-slate-500 dark:text-slate-400">{label}</p><p className="mt-2 text-2xl font-bold">{count(value)}</p></button>)}</div>
    {loading && !data && <p role="status" className="text-sm">Loading subscriptions…</p>}
    {data && <section className={adminPanel + ' overflow-hidden'} aria-label="Clinic subscriptions">
      <div className="border-b border-slate-100 p-4 dark:border-slate-700"><label className="relative block max-w-sm"><span className="sr-only">Search clinics</span><Search size={16} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input type="search" className={adminInput + ' w-full pl-10'} placeholder="Search clinic" value={search} onChange={event => setSearch(event.target.value)} /></label></div>
      {!rows.length && <p className="p-5 text-sm text-slate-500 dark:text-slate-400">{data.clinics.length ? 'No clinic matches.' : 'No clinics yet.'}</p>}
      <ul className="divide-y divide-slate-100 dark:divide-slate-700">{rows.map(row => { const [label, tone] = subscriptionStates[row.status] || subscriptionStates['not-started']; return <li key={row.clinicId} className="flex flex-wrap items-center gap-3 px-5 py-4 text-sm">
        <div className="min-w-0 flex-1 basis-56"><p className="break-words font-semibold">{row.clinicName}</p><p className="text-xs text-slate-500 dark:text-slate-400">{row.plan ? [row.planLabel, intervalText(row.interval), `${row.status === 'grace' || row.status === 'read-only' ? 'ended' : 'until'} ${dayText(row.periodEnd)}`].filter(Boolean).join(' · ') : 'No limits apply'}</p></div>
        <StatusPill tone={tone}>{label}</StatusPill>
        {row.status === 'not-started' ? <button type="button" disabled={busy} className={adminButton} onClick={() => { if (window.confirm(`Start the free trial for ${row.clinicName}? When it ends, the clinic must choose a plan or becomes read-only.`)) act(row, { action: 'start-trial' }, 'Free trial started.'); }}>Start trial</button>
          : <button type="button" disabled={busy} className={adminButton} onClick={() => setExtending(row)}>Add days</button>}
      </li>; })}</ul></section>}
    {data && <section className={adminPanel + ' overflow-hidden'} aria-label="Test payments"><h2 className="border-b border-slate-100 px-5 py-4 text-base font-semibold dark:border-slate-700">Test payments</h2>{!data.payments.length && <p className="p-5 text-sm text-slate-500 dark:text-slate-400">No test payments yet.</p>}
      <ul className="divide-y divide-slate-100 dark:divide-slate-700">{data.payments.map(row => <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm"><span className="min-w-0 break-words">{dayText(row.paidAt)} · {row.clinicName} · {row.plan === 'pro' ? 'Pro' : 'Basic'}, {intervalText(row.interval).toLowerCase()}</span><strong>{peso(row.amountMinor)}</strong></li>)}</ul></section>}
    <Modal isOpen={Boolean(extending)} onClose={() => { if (!busy) setExtending(null); }} title="Add days" width="max-w-md"><form onSubmit={extend} className="space-y-4 p-5" aria-label="Add days"><p className="text-sm">Clinic: <strong>{extending?.clinicName}</strong></p>
      <label className="block text-sm font-medium">Days (1 to 90)<input name="days" type="number" min="1" max="90" required disabled={busy} className={adminInput + ' mt-1 w-full'} value={days} onChange={event => setDays(event.target.value)} /></label>
      <label className="block text-sm font-medium">Reason, kept in the audit log<input name="reason" required maxLength={300} disabled={busy} className={adminInput + ' mt-1 w-full'} value={reason} onChange={event => setReason(event.target.value)} /></label>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={() => setExtending(null)}>Close</button><button className={primary} disabled={busy}>{busy ? 'Working…' : 'Add days'}</button></div></form></Modal>
  </div>;
}
