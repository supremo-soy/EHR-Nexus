import LoadingRows from '../../components/ui/LoadingRows';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CalendarPlus, ClipboardList, Download, MapPin, RefreshCw, Stethoscope, Users } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import Modal from '../../components/ui/Modal';
import PagedList from '../../components/ui/PagedList';
import RecordRow from '../../components/ui/RecordRow';
import RecordTabs from '../../components/ui/RecordTabs';
import StatusPill from '../../components/ui/StatusPill';
import { adminButton, adminDate, adminInput, adminPanel, adminRoles } from '../../utils/adminPresentation';
import { clinicAdminStates } from '../../utils/clinicRegistration';
import { dayText, intervalText, peso, subscriptionStates } from '../../utils/subscriptions';
import { Notices } from '../clinic/ClinicStaff';

const primary = 'inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const muted = 'text-xs text-slate-500 dark:text-slate-400';
const ROLE_TABS = [['', 'All'], ['Doctor', 'Doctors'], ['ClinicAdmin', 'Clinic administrators'], ['Secretary', 'Secretaries'], ['Patient', 'Patients']];
const accessOf = row => row.invitationPending ? ['Setup pending', 'waiting'] : row.isActive ? ['Active', 'done'] : ['Inactive', 'neutral'];
const statusFilters = [['active', 'Active'], ['pending', 'Setup pending'], ['inactive', 'Inactive']].map(([value, label]) => ({ value, label, matches: row => accessOf(row)[0] === label }));

export default function ClinicDetail() {
  const { currentUser } = useAuth();
  const { clinicId } = useParams();
  return <Detail key={`${currentUser?.uid}:${clinicId}`} clinicId={clinicId} uid={currentUser?.uid} />;
}

function Detail({ clinicId, uid }) {
  const { data, loading, busy, error, notice, load, perform } = useClinicLoad(async () => {
    const result = await FrontendAPI.getClinicDetail(clinicId);
    if (!result?.clinic || !Array.isArray(result.accounts) || !Array.isArray(result.payments)) throw new Error('This clinic could not be read. Refresh to try again.');
    return { ...result, loadedAt: Date.now() };
  });
  const [tab, setTab] = useState('profile');
  const [role, setRole] = useState('');
  const [extending, setExtending] = useState(false);
  const [days, setDays] = useState('7');
  const [reason, setReason] = useState('');
  const [changing, setChanging] = useState(null);

  const subscription = data?.subscription;
  const act = (body, done) => perform(() => FrontendAPI.changeSubscription(clinicId, { ...body, expectedRevision: subscription.revision }), done);
  const extend = async event => {
    event.preventDefault();
    if (await act({ action: 'extend', days: Number(days), reason }, 'Days added.')) { setExtending(false); setReason(''); setDays('7'); }
  };
  const receipt = id => perform(async () => {
    const file = await FrontendAPI.adminSubscriptionReceipt(id);
    const url = URL.createObjectURL(file);
    Object.assign(document.createElement('a'), { href: url, download: `subscription-${id}.pdf` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }, 'Receipt downloaded.');
  const access = async () => {
    const target = changing;
    if (await perform(async () => {
      const result = await FrontendAPI.adminUpdateUser(target.id, { isActive: !target.isActive, expectedRevision: target.accessRevision ?? 0 });
      if (result?.data?.id !== target.id || result.data.isActive !== !target.isActive) throw new Error('The access change was not confirmed. Refresh before trying again.');
    }, target.isActive ? 'Account deactivated. Existing sessions will lose access.' : 'Account activated.')) setChanging(null);
  };

  const clinic = data?.clinic;
  const admin = clinic?.clinicAdmin || { state: 'none' };
  const [adminLabel, adminTone] = clinicAdminStates[admin.state] || clinicAdminStates.none;
  const [planLabel, planTone] = subscriptionStates[subscription?.status] || subscriptionStates['not-started'];
  const accounts = data?.accounts || [];
  const shown = accounts.filter(row => !role || row.role === role);

  const daysLeft = subscription?.plan && subscription.periodEnd ? Math.ceil((new Date(subscription.periodEnd).getTime() - data.loadedAt) / 86400000) : null;
  const count = value => accounts.filter(row => row.role === value).length;
  const openRole = value => { setRole(value); setTab('users'); };
  const link = 'text-blue-700 hover:underline dark:text-blue-300';

  return <div className="space-y-5">
    <Link to="/admin/clinics" className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 hover:underline dark:text-blue-300"><ArrowLeft size={15} aria-hidden="true" />All clinics</Link>
    <header className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0">
      <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{clinic?.name || (loading ? 'Loading clinic…' : 'Clinic')}</h1>
      {clinic?.address && <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500 dark:text-slate-400"><MapPin size={14} aria-hidden="true" />{clinic.address}</p>}
      {clinic && <div className="mt-3 flex flex-wrap gap-2"><StatusPill tone={planTone}>Subscription: {planLabel}</StatusPill><StatusPill tone={adminTone}>Administrator: {adminLabel}</StatusPill></div>}</div>
      <button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} notice={notice} />
    {loading && !data && <><p role="status" className="text-sm">Loading clinic…</p><LoadingRows /></>}
    {data && <RecordTabs label="Clinic sections" tabs={[['profile', 'Profile and subscription'], ['users', 'Users', accounts.length]]} open={tab} onOpen={key => { setTab(key); setRole(''); }} />}

    {data && tab === 'profile' && <div className="space-y-5">
      <section aria-label="People at this clinic" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[['Doctor', 'Doctors', Stethoscope], ['Secretary', 'Secretaries', ClipboardList], ['Patient', 'Patient accounts', Users]].map(([value, label, Icon]) =>
          <button key={value} type="button" onClick={() => openRole(value)} className={adminPanel + ' flex items-center justify-between gap-3 p-4 text-left hover:border-blue-300 dark:hover:border-blue-500'}>
            <span><span className={muted}>{label}</span><span className="mt-1 block text-2xl font-semibold tabular-nums">{count(value)}</span></span><Icon size={18} className="text-slate-400" aria-hidden="true" /></button>)}
        <div className={adminPanel + ' p-4'}><span className={muted}>{daysLeft === null ? 'Subscription' : daysLeft > 0 ? 'Plan days left' : 'Plan ended'}</span>
          <span className="mt-1 block text-2xl font-semibold tabular-nums">{daysLeft === null ? 'None' : daysLeft > 0 ? daysLeft : dayText(subscription.periodEnd)}</span></div>
      </section>

      <div className="grid gap-5 lg:grid-cols-5">
        <section aria-label="Clinic information" className={adminPanel + ' p-5 lg:col-span-3'}><h2 className="text-base font-semibold">Clinic information</h2>
          {[['Contact', [['Phone', clinic.phone && <a href={`tel:${clinic.phone.replace(/[^\d+]/g, '')}`} className={link}>{clinic.phone}</a>], ['Email', clinic.email && <a href={`mailto:${clinic.email}`} className={link}>{clinic.email}</a>], ['Address', clinic.address]]],
            ['Registration', [['Registered', clinic.registeredAt && adminDate(clinic.registeredAt)], ['Business permit', clinic.businessPermitNumber], ['DOH license', clinic.dohLicenseNumber], ['Clinic hours', clinic.hours ? `${clinic.hours.startTime} to ${clinic.hours.endTime}` : 'Not set']]],
            ['Clinic administrator', [['Name', admin.name || 'None yet'], ['Email', admin.email && <a href={`mailto:${admin.email}`} className={link}>{admin.email}</a>], ['Access', <StatusPill key="access" tone={adminTone}>{adminLabel}</StatusPill>]]]].map(([group, rows]) =>
            <div key={group} className="mt-4 border-t border-slate-100 pt-4 first-of-type:border-0 dark:border-slate-700"><h3 className="text-xs font-semibold text-slate-500 dark:text-slate-400">{group}</h3>
              <dl className="mt-2 space-y-2 text-sm">{rows.map(([label, value]) => <div key={label} className="grid grid-cols-[8.5rem_minmax(0,1fr)] gap-2"><dt className={muted + ' pt-0.5'}>{label}</dt><dd className="min-w-0 break-words font-medium">{value || 'Not recorded'}</dd></div>)}</dl></div>)}
        </section>

        <section aria-label="Subscription" className={adminPanel + ' flex flex-col p-5 lg:col-span-2'}><div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-base font-semibold">Subscription</h2><StatusPill tone={planTone}>{planLabel}</StatusPill></div>
          <p className="mt-4 text-2xl font-semibold">{subscription.plan ? subscription.planLabel : 'No plan'}{subscription.plan && intervalText(subscription.interval) && <span className="ml-2 text-sm font-medium text-slate-500 dark:text-slate-400">{intervalText(subscription.interval)}</span>}</p>
          {!subscription.plan && <p className={muted + ' mt-1'}>No limits apply until a plan starts.</p>}
          <dl className="mt-4 space-y-2 text-sm">{(subscription.plan ? [[['grace', 'read-only'].includes(subscription.status) ? 'Ended' : 'Paid until', dayText(subscription.periodEnd)],
            ...(subscription.readOnlyOn && subscription.status !== 'read-only' ? [['Becomes read-only', dayText(subscription.readOnlyOn)]] : [])] : []).map(([label, value]) =>
            <div key={label} className="grid grid-cols-[8.5rem_minmax(0,1fr)] gap-2"><dt className={muted + ' pt-0.5'}>{label}</dt><dd className="font-medium">{value}</dd></div>)}</dl>
          <div className="mt-auto flex flex-wrap gap-2 pt-5">{subscription.status === 'not-started'
            ? <button type="button" disabled={busy} className={adminButton} onClick={() => { if (window.confirm(`Start the free trial for ${clinic.name}? When it ends, the clinic must choose a plan or it becomes read-only.`)) act({ action: 'start-trial' }, 'Free trial started.'); }}>Start trial</button>
            : <button type="button" disabled={busy} className={adminButton} onClick={() => setExtending(true)}><CalendarPlus size={14} aria-hidden="true" />Add days</button>}</div></section>
      </div>

      <PagedList key="payments" columns={['Paid on', 'Plan and period', '', 'Receipt']} label="Payments and receipts" rows={data.payments} size={5} empty="No payments yet." placeholder="Search plan" searchText={row => [row.plan, row.interval]}>{row =>
        <RecordRow key={row.id} title={dayText(row.paidAt)} detail={peso(row.amountMinor)} middle={`${row.plan === 'pro' ? 'Pro' : 'Basic'}, ${intervalText(row.interval).toLowerCase()} · until ${dayText(row.periodEnd)}`}>
          <button type="button" disabled={busy} className={adminButton} onClick={() => receipt(row.id)}><Download size={14} aria-hidden="true" />Receipt</button></RecordRow>}</PagedList>
    </div>}

    {data && tab === 'users' && <div className="space-y-4">
      <RecordTabs label="Filter by role" tabs={ROLE_TABS.map(([value, label]) => [value, label, value ? accounts.filter(row => row.role === value).length : accounts.length])} open={role} onOpen={setRole} />
      <PagedList key={'users' + role} columns={['Account', 'Role', 'Access', 'Action']} label="Clinic accounts" rows={shown} filters={statusFilters} placeholder="Search name or email"
        empty={accounts.length ? 'No accounts with this role.' : 'No accounts at this clinic yet.'} searchText={row => [row.name, row.email, row.specialty]}>{row => { const [label, tone] = accessOf(row);
        return <RecordRow key={row.id} title={row.name || 'Name not recorded'} detail={row.email || 'Email not recorded'} label={label} tone={tone}
          middle={<><p className="font-medium">{adminRoles[row.role] || row.role}</p>{row.specialty && <p className={muted}>{row.specialty}</p>}</>}>
          {row.id === uid ? <span className={muted}>Your account</span> : row.invitationPending ? <span className={muted}>Awaiting setup</span>
            : <button type="button" disabled={busy} className={adminButton + (row.isActive ? ' text-rose-600 dark:text-rose-300' : '')} onClick={() => setChanging(row)}>{row.isActive ? 'Deactivate' : 'Activate'}</button>}
        </RecordRow>; }}</PagedList>
      <p className={muted}>Accounts only. Patient records and clinical information are not shown here.</p>
    </div>}

    <Modal isOpen={extending} onClose={() => { if (!busy) setExtending(false); }} title="Add days" width="max-w-md"><form onSubmit={extend} className="space-y-4 p-5" aria-label="Add days"><p className="text-sm">Clinic: <strong>{clinic?.name}</strong></p>
      <label className="block text-sm font-medium">Days (1 to 90)<input name="days" type="number" min="1" max="90" required disabled={busy} className={adminInput + ' mt-1 w-full'} value={days} onChange={event => setDays(event.target.value)} /></label>
      <label className="block text-sm font-medium">Reason, kept in the audit log<input name="reason" required maxLength={300} disabled={busy} className={adminInput + ' mt-1 w-full'} value={reason} onChange={event => setReason(event.target.value)} /></label>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={() => setExtending(false)}>Close</button><button className={primary} disabled={busy}>{busy ? 'Working…' : 'Add days'}</button></div></form></Modal>
    <Modal isOpen={Boolean(changing)} onClose={() => { if (!busy) setChanging(null); }} title={changing?.isActive ? 'Deactivate account' : 'Activate account'} width="max-w-lg"><div className="space-y-4 p-5">
      <p className="text-sm">{changing?.isActive ? 'Remove portal access for' : 'Restore access for'} <strong>{changing?.name || changing?.email || 'this account'}</strong>?</p>
      <p className={muted}>Historical records are kept. Access changes are recorded in the audit log.{changing?.isActive && ' Existing sessions will be signed out.'}</p>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={() => setChanging(null)}>Keep current access</button><button type="button" className={primary} disabled={busy} onClick={access}>{busy ? 'Updating…' : changing?.isActive ? 'Confirm deactivation' : 'Confirm activation'}</button></div></div></Modal>
  </div>;
}
