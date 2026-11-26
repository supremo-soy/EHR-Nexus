import LoadingRows from '../../components/ui/LoadingRows';
import { useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import Modal from '../../components/ui/Modal';
import PagedList from '../../components/ui/PagedList';
import RecordRow from '../../components/ui/RecordRow';
import RecordTabs from '../../components/ui/RecordTabs';
import { adminButton, adminInput, adminPanel } from '../../utils/adminPresentation';
import { dayText, intervalText, peso, subscriptionStates } from '../../utils/subscriptions';
import { Notices } from '../clinic/ClinicStaff';

const primary = 'inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';

const planName = plan => plan === 'pro' ? 'Pro' : 'Basic';
const paymentFilters = ['basic', 'pro'].map(value => ({ value, label: planName(value), matches: row => row.plan === value }));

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
  const [tab, setTab] = useState('clinics');
  const [status, setStatus] = useState('');
  const [extending, setExtending] = useState(null);
  const [days, setDays] = useState('7');
  const [reason, setReason] = useState('');
  const act = (row, body, done) => perform(() => FrontendAPI.changeSubscription(row.clinicId, { ...body, expectedRevision: row.revision }), done);
  const extend = async event => {
    event.preventDefault();
    if (await act(extending, { action: 'extend', days: Number(days), reason }, 'Days added.')) { setExtending(null); setReason(''); setDays('7'); }
  };
  const rows = (data?.clinics || []).filter(row => !status || row.status === status);
  const count = value => data ? data.clinics.filter(row => row.status === value).length : '-';

  return <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Subscriptions</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Plans and payments of each clinic. No real money is charged.</p></div>
      <button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} notice={notice} />
    {data && <RecordTabs label="Subscription records" tabs={[['clinics', 'Clinics', data.clinics.length], ['payments', 'Payments', data.payments.length]]} open={tab} onOpen={setTab} />}
    {tab === 'clinics' && <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">{Object.entries(subscriptionStates).map(([value, [label]]) => <button key={value} type="button" aria-pressed={status === value} onClick={() => setStatus(status === value ? '' : value)} className={adminPanel + ' p-4 text-left hover:border-blue-300 aria-pressed:border-blue-500'}><p className="text-xs text-slate-500 dark:text-slate-400">{label}</p><p className="mt-2 text-2xl font-bold">{count(value)}</p></button>)}</div>}
    {loading && !data && <><p role="status" className="text-sm">Loading subscriptions…</p><LoadingRows /></>}
    {data && tab === 'clinics' && <PagedList key={'clinics' + status} columns={['Clinic and plan', 'Paid or trial period', 'Status', 'Actions']} label="Clinic subscriptions" rows={rows} empty={data.clinics.length ? 'No clinic has this status.' : 'No clinics yet.'} placeholder="Search clinic" searchText={row => [row.clinicName, row.planLabel]}>{row => { const [label, tone] = subscriptionStates[row.status] || subscriptionStates['not-started'];
      return <RecordRow key={row.clinicId} title={row.clinicName} detail={row.plan ? [row.planLabel, intervalText(row.interval)].filter(Boolean).join(' · ') : 'No limits apply'} label={label} tone={tone}
        middle={row.plan && `${row.status === 'grace' || row.status === 'read-only' ? 'Ended' : 'Until'} ${dayText(row.periodEnd)}`}>
        {row.status === 'not-started' ? <button type="button" disabled={busy} className={adminButton} onClick={() => { if (window.confirm(`Start the free trial for ${row.clinicName}? When it ends, the clinic must choose a plan or becomes read-only.`)) act(row, { action: 'start-trial' }, 'Free trial started.'); }}>Start trial</button>
          : <button type="button" disabled={busy} className={adminButton} onClick={() => setExtending(row)}>Add days</button>}
      </RecordRow>; }}</PagedList>}
    {data && tab === 'payments' && <PagedList key="payments" columns={['Clinic and date', 'Plan', '', 'Amount']} label="Payments" rows={data.payments} empty="No payments yet." placeholder="Search clinic" filters={paymentFilters} searchText={row => [row.clinicName]}>{row =>
      <RecordRow key={row.id} title={row.clinicName} detail={dayText(row.paidAt)} middle={`${planName(row.plan)}, ${intervalText(row.interval).toLowerCase()} · until ${dayText(row.periodEnd)}`}><strong>{peso(row.amountMinor)}</strong></RecordRow>}</PagedList>}
    <Modal isOpen={Boolean(extending)} onClose={() => { if (!busy) setExtending(null); }} title="Add days" width="max-w-md"><form onSubmit={extend} className="space-y-4 p-5" aria-label="Add days"><p className="text-sm">Clinic: <strong>{extending?.clinicName}</strong></p>
      <label className="block text-sm font-medium">Days (1 to 90)<input name="days" type="number" min="1" max="90" required disabled={busy} className={adminInput + ' mt-1 w-full'} value={days} onChange={event => setDays(event.target.value)} /></label>
      <label className="block text-sm font-medium">Reason, kept in the audit log<input name="reason" required maxLength={300} disabled={busy} className={adminInput + ' mt-1 w-full'} value={reason} onChange={event => setReason(event.target.value)} /></label>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={() => setExtending(null)}>Close</button><button className={primary} disabled={busy}>{busy ? 'Working…' : 'Add days'}</button></div></form></Modal>
  </div>;
}
