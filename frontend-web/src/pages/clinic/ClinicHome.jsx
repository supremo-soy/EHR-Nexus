import { Link } from 'react-router-dom';
import { ArrowUpRight, Building2, ClipboardList, RefreshCw, Stethoscope } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import { adminButton, adminPanel } from '../../utils/adminPresentation';
import { subscriptionSentence } from '../../utils/subscriptions';
import { Notices } from './ClinicStaff';

export default function ClinicHome() {
  const { currentUser } = useAuth();
  return <Home key={currentUser?.uid} />;
}

function Home() {
  const { data, loading, error, load } = useClinicLoad(async () => {
    const [clinic, team, invitations, subscription] = await Promise.all([FrontendAPI.getClinicOverview(), FrontendAPI.getClinicTeam(), FrontendAPI.getClinicDoctorInvitations(), FrontendAPI.getClinicSubscription()]);
    return { clinic, subscription, team: team.data, approvals: invitations.filter(row => row.state === 'awaiting-approval').length };
  });
  const active = role => data ? data.team.filter(row => row.role === role && row.isActive && !row.invitationPending).length : null;
  const steps = data ? [[active('Doctor') > 0, 'Invite and approve your first doctor', '/clinic/doctors'], [active('Secretary') > 0, 'Invite a secretary, who registers the patients', '/clinic/secretaries']] : [];
  const todo = steps.filter(([done]) => !done);
  return <div className="mx-auto max-w-5xl space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div className="min-w-0"><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Clinic administration</p>
      <h1 className="mt-1 break-words text-2xl font-bold tracking-tight sm:text-3xl">{data?.clinic.name || 'Your clinic'}</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{data?.clinic.address || 'Manage the people and details of your clinic.'}</p></div>
      <button type="button" className={adminButton} disabled={loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} />
    {['trial', 'grace', 'read-only'].includes(data?.subscription?.status) && <Link to="/clinic/subscription" className={adminPanel + ' flex items-center justify-between gap-3 p-4 text-sm font-semibold hover:border-blue-300'}>{subscriptionSentence(data.subscription)}<ArrowUpRight size={17} className="shrink-0" aria-hidden="true" /></Link>}
    {data?.approvals > 0 && <Link to="/clinic/doctors" className="flex items-center justify-between gap-3 rounded-2xl border border-blue-200 bg-blue-50 p-4 text-sm font-semibold text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-100">{data.approvals} {data.approvals === 1 ? 'doctor is' : 'doctors are'} waiting for your approval<ArrowUpRight size={17} aria-hidden="true" /></Link>}
    <div className="grid gap-3 sm:grid-cols-3">{[['Active doctors', active('Doctor'), Stethoscope, '/clinic/doctors'], ['Active secretaries', active('Secretary'), ClipboardList, '/clinic/secretaries'], ['Clinic details', null, Building2, '/clinic/details']].map(([label, value, Icon, path]) =>
      <Link key={path} to={path} className={adminPanel + ' p-4 transition hover:border-blue-300 dark:hover:border-blue-600'}><p className="flex items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">{label}<Icon size={17} className="text-blue-500" aria-hidden="true" /></p><p className="mt-3 text-3xl font-bold">{path === '/clinic/details' ? <span className="text-base font-semibold">View and edit</span> : value ?? '-'}</p></Link>)}</div>
    {todo.length > 0 && <section className={adminPanel + ' p-5'} aria-label="Getting started"><h2 className="text-base font-semibold">Getting started</h2><ul className="mt-3 space-y-2">{todo.map(([, label, path]) => <li key={path}><Link to={path} className="flex min-h-11 items-center justify-between gap-3 rounded-xl border border-slate-200 px-4 text-sm font-semibold hover:border-blue-300 dark:border-slate-700">{label}<ArrowUpRight size={16} aria-hidden="true" /></Link></li>)}</ul></section>}
  </div>;
}
