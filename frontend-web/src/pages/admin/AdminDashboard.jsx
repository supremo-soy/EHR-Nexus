import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowUpRight, Bell, Building2, CheckCircle2, ClipboardCheck, ClipboardList, Clock3, CreditCard, RefreshCw, Server, ShieldCheck, Stethoscope, Users } from 'lucide-react';
import OperationalAlerts from '../../components/ui/OperationalAlerts';
import StatusPill from '../../components/ui/StatusPill';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { adminButton, adminDate, adminPanel } from '../../utils/adminPresentation';
import { accountCounts, accountNote, adminAttention, planBreakdown } from '../../utils/adminOverview';

const muted = 'text-slate-500 dark:text-slate-400';
const linkText = 'inline-flex items-center gap-1 text-sm font-semibold text-blue-700 hover:underline dark:text-blue-300';
const shortcuts = [['/admin/clinics', 'Clinics', 'Verify and add clinics', Building2], ['/admin/subscriptions', 'Subscriptions', 'Plans and payments', CreditCard], ['/admin/users', 'User accounts', 'Access and recovery', Users], ['/admin/audit-logs', 'Audit logs', 'Access and activity', ShieldCheck]];
const services = [['database', 'Database'], ['worker', 'Background worker'], ['uploadStorage', 'Upload storage'], ['rateLimiter', 'Rate limiter']];
const isList = Array.isArray;
// Each read is checked before it replaces what is shown.
const reads = [
  ['users', () => FrontendAPI.adminGetUsers(), isList, 'Account counts could not be refreshed.'],
  ['operations', () => FrontendAPI.adminGetOperations(), value => Boolean(value?.queue) && services.every(([key]) => typeof value?.readiness?.[key] === 'boolean'), 'Operational checks are unavailable. No healthy status can be confirmed.'],
  ['clinics', () => FrontendAPI.getRegisteredClinics(), isList, 'Clinics could not be refreshed.'],
  ['registrations', () => FrontendAPI.getClinicRegistrations(), isList, 'Clinic registrations could not be refreshed.'],
  ['subscriptions', () => FrontendAPI.getSubscriptions(), value => isList(value?.clinics), 'Subscriptions could not be refreshed.'],
];

export default function AdminDashboard() {
  const { currentUser } = useAuth();
  const uid = currentUser?.uid;
  const [data, setData] = useState({}), [errors, setErrors] = useState({}), [loading, setLoading] = useState(true);
  const active = useRef(false), generation = useRef(0);
  const load = useCallback(async () => {
    const run = ++generation.current;
    setLoading(true);
    const results = await Promise.allSettled(reads.map(async ([, read]) => read()));
    if (!active.current || run !== generation.current) return;
    const fresh = {}, issues = {};
    results.forEach((result, index) => { const [key, , valid, message] = reads[index]; if (result.status === 'fulfilled' && valid(result.value)) fresh[key] = result.value; else issues[key] = message; });
    setData(previous => ({ ...previous, ...fresh })); setErrors(issues); setLoading(false);
  }, []);
  useEffect(() => {
    const current = active, sequence = generation;
    current.current = true; setData({}); load();
    return () => { current.current = false; sequence.current++; };
  }, [uid, load]);

  const { users, operations, clinics, registrations, subscriptions } = data;
  const problems = errors.operations || !operations ? 0 : Object.values(operations.readiness).filter(value => value !== true).length;
  const attention = adminAttention({ registrations, clinics, subscriptions, problems });
  const waiting = registrations?.filter(row => row.state === 'pending-review');
  const role = name => users && accountCounts(users, name);
  const doctors = role('Doctor'), secretaries = role('Secretary'), patients = role('Patient');
  const managed = clinics?.filter(row => row.clinicAdmin?.state === 'active').length;

  return <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><ShieldCheck size={14} aria-hidden="true" />System administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Administration overview</h1><p className={'mt-1 text-sm ' + muted}>Verify clinics, manage access and check the services.</p></div>
      <button type="button" className={adminButton} disabled={loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh overview</button></header>
    {Object.entries(errors).map(([key, message]) => <p role="alert" key={key} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-950/30 dark:text-slate-200">{message}{data[key] && ' Previously loaded values remain visible.'}</p>)}

    {attention.length > 0 && <section aria-label="Needs your attention" className="rounded-2xl border border-blue-200 bg-blue-50 p-4 text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-100">
      <h2 className="flex items-center gap-2 text-sm font-bold"><Bell size={16} aria-hidden="true" />Needs your attention</h2>
      <ul className="mt-2 divide-y divide-blue-200 dark:divide-blue-800">{attention.map(item => <li key={item.key} className="text-sm"><AttentionLink item={item} /></li>)}</ul></section>}

    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <Figure label="Clinics" icon={Building2} path="/admin/clinics" value={clinics?.length} note={clinics && `${managed} with an active administrator`} />
      <Figure label="Active doctors" icon={Stethoscope} path="/admin/users" value={doctors?.active} note={doctors && accountNote(doctors)} />
      <Figure label="Active secretaries" icon={ClipboardList} path="/admin/users" value={secretaries?.active} note={secretaries && accountNote(secretaries)} />
      <Figure label="Patient accounts" icon={Users} path="/admin/users" value={patients?.active} note={patients && accountNote(patients)} />
    </div>

    <nav aria-label="Administration shortcuts" className="grid grid-cols-2 gap-3 lg:grid-cols-4">{shortcuts.map(([path, title, description, Icon]) => <Link key={path} to={path} className={adminPanel + ' group flex items-center gap-3 p-3 transition hover:border-blue-300 dark:hover:border-blue-600'}>
      <span className="shrink-0 rounded-xl bg-blue-50 p-2.5 text-blue-600 max-sm:hidden dark:bg-blue-950 dark:text-blue-300"><Icon size={18} aria-hidden="true" /></span><span className="min-w-0 flex-1"><span className="block text-sm font-semibold">{title}</span><span className={'block text-xs ' + muted}>{description}</span></span><ArrowUpRight size={16} className="shrink-0 text-slate-400 group-hover:text-blue-500" aria-hidden="true" /></Link>)}</nav>

    <div className="grid gap-5 lg:grid-cols-5">
      <section className={adminPanel + ' flex flex-col p-5 lg:col-span-3'} aria-label="Clinic plans"><PanelTitle title="Clinic plans" path="/admin/subscriptions" link="View subscriptions" />
        {subscriptions ? <PlanBars rows={planBreakdown(subscriptions)} total={subscriptions.clinics.length} /> : <Missing loading={loading} />}</section>
      <section className={adminPanel + ' flex flex-col overflow-hidden lg:col-span-2'} aria-label="Registrations to verify"><div className="px-5 pt-5"><PanelTitle title="Registrations to verify" path="/admin/clinics" link="Review" /></div>
        {!waiting ? <div className="px-5 pb-5"><Missing loading={loading} /></div> : !waiting.length ? <div className={'flex flex-1 flex-col items-center justify-center gap-2 p-6 text-center text-sm ' + muted}><ClipboardCheck size={26} className="icon-ready" aria-hidden="true" /><p>No clinic is waiting.</p></div>
          : <><ul className="mt-3 divide-y divide-slate-100 border-t border-slate-100 dark:divide-slate-700 dark:border-slate-700">{waiting.slice(0, 3).map(row => <li key={row.id} className="px-5 py-3 text-sm"><p className="break-words font-semibold">{row.clinic.name}</p><p className={'text-xs ' + muted}>{row.reference} · {adminDate(row.submittedAt)}</p></li>)}</ul>
            {waiting.length > 3 && <p className={'border-t border-slate-100 px-5 py-3 text-xs dark:border-slate-700 ' + muted}>And {waiting.length - 3} more</p>}</>}</section>
    </div>

    <Readiness operations={operations} failed={Boolean(errors.operations)} loading={loading} problems={problems} />
    <OperationalAlerts key={uid} />
  </div>;
}

function AttentionLink({ item }) {
  const content = <>{item.text}<ArrowUpRight size={16} className="shrink-0" aria-hidden="true" /></>, style = 'flex min-h-11 items-center justify-between gap-3 font-semibold hover:underline';
  return item.path.startsWith('#') ? <a href={item.path} className={style} onClick={event => { event.preventDefault(); document.getElementById(item.path.slice(1))?.scrollIntoView({ block: 'start' }); }}>{content}</a> : <Link to={item.path} className={style}>{content}</Link>;
}

function Figure({ label, value, icon: Icon, path, note }) {
  return <Link to={path} className={adminPanel + ' p-4 transition hover:border-blue-300 dark:hover:border-blue-600'}><p className={'flex items-center justify-between gap-3 text-xs ' + muted}>{label}<Icon size={17} className="shrink-0 text-blue-500" aria-hidden="true" /></p>
    <p className="mt-3 text-3xl font-bold">{value === undefined || value === null ? '-' : Number(value).toLocaleString('en-PH')}</p><p className={'mt-1 text-xs ' + muted}>{note || 'Not loaded'}</p></Link>;
}

function PanelTitle({ title, path, link }) {
  return <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-base font-semibold">{title}</h2><Link to={path} className={linkText}>{link}<ArrowUpRight size={15} aria-hidden="true" /></Link></div>;
}

function Missing({ loading }) {
  return <p role="status" className={'mt-3 text-sm ' + muted}>{loading ? 'Loading…' : 'Could not be loaded. Refresh to try again.'}</p>;
}

function PlanBars({ rows, total }) {
  if (!total) return <p className={'mt-3 text-sm ' + muted}>No clinics yet.</p>;
  const most = Math.max(...rows.map(([, , count]) => count));
  return <ul className="mt-4 space-y-3">{rows.map(([status, label, count]) => <li key={status} className="grid grid-cols-[7.5rem_minmax(0,1fr)_2.5rem] items-center gap-3 text-sm" title={`${label}: ${count} of ${total}`}>
    <span className={muted}>{label}</span><span aria-hidden="true" className="h-3"><span className="block h-full rounded-r bg-blue-500" style={{ width: count ? `${Math.max(2, count / most * 100)}%` : 0 }} /></span><span className="text-right font-semibold">{count}</span></li>)}</ul>;
}

function Readiness({ operations, failed, loading, problems }) {
  const checks = operations?.readiness || {}, partial = Object.keys(operations?.queueErrors || {}).length > 0;
  const [tone, text] = failed ? ['neutral', 'Unavailable'] : !operations ? ['neutral', loading ? 'Checking...' : 'Not checked'] : problems ? ['problem', problems === 1 ? '1 check needs attention' : `${problems} checks need attention`] : partial ? ['waiting', 'Partial results'] : ['done', 'Reported checks passed'];
  const rows = [...services, ...(typeof checks.reports === 'boolean' ? [['reports', 'Dashboard reports']] : []), ...(typeof checks.payments === 'boolean' ? [['payments', 'Payment maintenance']] : [])];
  return <section id="service-readiness" className={adminPanel + ' scroll-mt-4 overflow-hidden'} aria-label="Operational readiness">
    <header className="flex flex-wrap items-center justify-between gap-3 px-5 pb-4 pt-5"><div><h2 className="flex items-center gap-2 text-base font-semibold"><Server size={17} className="text-blue-500" aria-hidden="true" />Service readiness</h2><p className={'mt-1 text-xs ' + muted}>{operations ? `Last checked ${adminDate(operations.checkedAt)} (Asia/Manila)` : 'No operational check confirmed yet.'}</p></div><StatusPill tone={tone}>{text}</StatusPill></header>
    <ul className="grid gap-px border-y border-slate-100 bg-slate-100 lg:auto-cols-fr lg:grid-flow-col dark:border-slate-700 dark:bg-slate-700">{rows.map(([key, label]) => { const available = !failed && typeof checks[key] === 'boolean', okay = available && checks[key], Icon = okay ? CheckCircle2 : available ? AlertCircle : Clock3;
      return <li key={key} className="flex items-center gap-2.5 bg-white px-5 py-3 dark:bg-slate-800"><Icon size={18} className={'shrink-0 ' + (okay ? 'icon-ready' : available ? 'icon-problem' : 'text-slate-400')} aria-hidden="true" /><div className="min-w-0"><p className="text-xs font-semibold">{label}</p><p className={'mt-0.5 text-[11px] ' + muted}>{okay ? 'Ready' : available ? 'Needs attention' : 'Not confirmed'}</p></div></li>; })}</ul>
    {partial && <p role="status" className="border-b border-slate-100 bg-slate-50 px-5 py-3 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-950/30 dark:text-slate-200">Some queue counts are unavailable. Service checks remain visible; unavailable counts are not zero.{Object.values(operations.queueErrors).includes('missing_index') && ' Required Firestore indexes are missing or still building.'}</p>}
    <dl className="grid grid-cols-2 gap-3 px-5 py-4 sm:grid-cols-4">{[['pending', 'Queued jobs'], ['olderThan60Seconds', 'Waiting over 60s'], ['expiredLeases', 'Expired job leases'], ['failedLast15Minutes', 'Failed in 15 min']].map(([key, label]) => <div key={key}><dt className={'text-[11px] ' + muted}>{label}</dt><dd className="mt-1 font-semibold">{Number.isSafeInteger(operations?.queue?.[key]) ? operations.queue[key] : '-'}</dd></div>)}</dl>
    <p className={'border-t border-slate-100 px-5 py-3 text-[11px] leading-relaxed dark:border-slate-700 ' + muted}>Readiness reflects the backend's latest checks. It does not certify AI accuracy or report continuous system uptime.</p></section>;
}
