import LoadingRows from '../../components/ui/LoadingRows';
import { Link } from 'react-router-dom';
import { ArrowUpRight, Bell, CalendarDays, Check, Circle, ClipboardList, RefreshCw, Stethoscope, UserPlus, Users } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import PlanUsage from '../../components/ui/PlanUsage';
import StatusPill from '../../components/ui/StatusPill';
import { adminButton, adminDate, adminPanel } from '../../utils/adminPresentation';
import { attentionItems, dayLabel, daysLeft, setupSteps } from '../../utils/clinicOverview';
import { intervalText, subscriptionSentence, subscriptionStates } from '../../utils/subscriptions';
import { Notices } from './ClinicStaff';

const muted = 'text-slate-500 dark:text-slate-400';
const linkText = 'inline-flex items-center gap-1 text-sm font-semibold text-blue-700 hover:underline dark:text-blue-300';
const primary = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700';
const whole = value => Number(value).toLocaleString('en-PH');

export default function ClinicHome() {
  const { currentUser } = useAuth();
  return <Home key={currentUser?.uid} />;
}

function Home() {
  const { data, loading, error, load } = useClinicLoad(async () => {
    const [clinic, team, doctorInvitations, secretaryInvitations, subscription, activity] = await Promise.all([FrontendAPI.getClinicOverview(), FrontendAPI.getClinicTeam(),
      FrontendAPI.getClinicDoctorInvitations(), FrontendAPI.getClinicSecretaryInvitations(), FrontendAPI.getClinicSubscription(),
      FrontendAPI.getClinicActivity().catch(() => null)]);
    return { clinic, subscription, activity, doctorInvitations, secretaryInvitations, team: team.data, emailConfigured: team.emailConfigured };
  });
  const members = role => data ? data.team.filter(row => row.role === role && row.isActive && !row.invitationPending) : [];
  const doctors = members('Doctor'), secretaries = members('Secretary');
  const { activity, subscription } = data || {};
  const attention = data ? attentionItems(data) : [];
  const steps = data ? setupSteps({ clinic: data.clinic, doctors: doctors.length, secretaries: secretaries.length, patients: activity?.patients }) : [];
  const starting = steps.some(step => !step.done);

  return <div className="mx-auto max-w-5xl space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div className="min-w-0"><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Clinic administration</p>
      <h1 className="mt-1 break-words text-2xl font-bold tracking-tight sm:text-3xl">{data?.clinic.name || 'Your clinic'}</h1><p className={'mt-1 text-sm ' + muted}>{data?.clinic.address || 'Manage the people and details of your clinic.'}</p></div>
      <div className="flex flex-wrap gap-2"><Link to="/clinic/doctors" className={primary}><UserPlus size={15} aria-hidden="true" />Invite doctor</Link><Link to="/clinic/secretaries" className={adminButton}><UserPlus size={15} aria-hidden="true" />Invite secretary</Link>
        <button type="button" className={adminButton} disabled={loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></div></header>
    <Notices error={error} />
    {loading && !data && <><p role="status" className="text-sm">Loading the overview…</p><LoadingRows /></>}

    {attention.length > 0 && <section aria-label="Needs your attention" className="rounded-2xl border border-blue-200 bg-blue-50 p-4 text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-100">
      <h2 className="flex items-center gap-2 text-sm font-bold"><Bell size={16} aria-hidden="true" />Needs your attention</h2>
      <ul className="mt-2 divide-y divide-blue-200 dark:divide-blue-800">{attention.map(item => <li key={item.key} className="text-sm">{item.path
        ? <Link to={item.path} className="flex min-h-11 items-center justify-between gap-3 font-semibold hover:underline">{item.text}<ArrowUpRight size={16} className="shrink-0" aria-hidden="true" /></Link>
        : <p className="flex min-h-11 items-center">{item.text}</p>}</li>)}</ul></section>}

    {data && <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <Figure label="Doctors" value={doctors.length} icon={Stethoscope} path="/clinic/doctors" note="Active accounts" />
      <Figure label="Secretaries" value={secretaries.length} icon={ClipboardList} path="/clinic/secretaries" note="Active accounts" />
      <Figure label="Patients" value={activity?.patients?.total} icon={Users} note={activity?.patients ? `${whole(activity.patients.newThisMonth)} new this month` : 'Could not be counted'} />
      <Figure label="Appointments today" value={activity?.appointments.today.total} icon={CalendarDays} note={activity ? `${whole(activity.appointments.today.completed)} completed` : 'Could not be counted'} />
    </div>}

    {data && <div className="grid gap-5 lg:grid-cols-5">
      <section className={adminPanel + ' p-5 lg:col-span-3'} aria-label="Appointments"><h2 className="text-base font-semibold">Appointments</h2>
        {activity ? <Appointments data={activity.appointments} today={activity.date} hasDoctor={doctors.length > 0} />
          : <p role="status" className="mt-3 text-sm">The appointment and patient counts could not be loaded. Refresh to try again.</p>}</section>
      <section className={adminPanel + ' flex flex-col p-5 lg:col-span-2'} aria-label="Plan and usage"><Plan data={subscription} /></section>
    </div>}

    {data && <div className="grid items-start gap-5 lg:grid-cols-5">
      <section className={adminPanel + ' overflow-hidden ' + (starting ? 'lg:col-span-3' : 'lg:col-span-5')} aria-label="Doctors">
        <div className="flex items-center justify-between gap-3 px-5 pb-3 pt-5"><h2 className="text-base font-semibold">Doctors</h2><Link to="/clinic/doctors" className={linkText}>Manage<ArrowUpRight size={15} aria-hidden="true" /></Link></div>
        {doctors.length ? <ul className="divide-y divide-slate-100 border-t border-slate-100 dark:divide-slate-700 dark:border-slate-700">{doctors.map(row => <Doctor key={row.id} row={row} counts={activity?.doctors.find(item => item.id === row.id)} />)}</ul>
          : <p className={'px-5 pb-5 text-sm ' + muted}>No doctors yet. Invite the first doctor to open bookings for your clinic.</p>}</section>
      {starting && <section className={adminPanel + ' p-5 lg:col-span-2'} aria-label="Getting started"><Steps steps={steps} /></section>}
    </div>}
  </div>;
}

function Figure({ label, value, icon: Icon, path, note }) {
  const body = <><p className={'flex items-center justify-between gap-3 text-xs ' + muted}>{label}<Icon size={17} className="shrink-0 text-blue-500" aria-hidden="true" /></p>
    <p className="mt-3 text-3xl font-bold">{value === undefined || value === null ? '-' : whole(value)}</p><p className={'mt-1 text-xs ' + muted}>{note}</p></>;
  return path ? <Link to={path} className={adminPanel + ' p-4 transition hover:border-blue-300 dark:hover:border-blue-600'}>{body}</Link> : <div className={adminPanel + ' p-4'}>{body}</div>;
}

function Appointments({ data, today, hasDoctor }) {
  const most = Math.max(...data.days.map(day => day.count));
  return <>
    <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">{[['Confirmed', data.today.confirmed], ['Waiting', data.today.waiting], ['Completed', data.today.completed], ['Cancelled', data.today.cancelled]].map(([label, value]) =>
      <div key={label}><dt className={'text-xs ' + muted}>{label} today</dt><dd className="mt-0.5 text-lg font-bold">{whole(value)}</dd></div>)}</dl>
    <h3 className="mt-5 border-t border-slate-100 pt-4 text-sm font-semibold dark:border-slate-700">Last 7 days</h3>
    {most === 0 ? <p className={'mt-2 text-sm ' + muted}>{hasDoctor ? 'No appointments in the last 7 days.' : 'Appointments appear here after your first doctor joins.'}</p>
      : <><ul className="mt-3 flex items-end">{data.days.map(day => <li key={day.date} className="flex min-w-0 flex-1 flex-col items-center" title={`${day.date}: ${day.count}`}>
        <span className="flex h-32 w-full flex-col items-center justify-end border-b border-slate-200 px-1 dark:border-slate-600"><span className="mb-1 text-xs font-semibold">{whole(day.count)}<span className="sr-only"> {day.count === 1 ? 'appointment' : 'appointments'}, </span></span>
          <span aria-hidden="true" className="w-full max-w-6 rounded-t bg-blue-500" style={{ height: day.count ? Math.max(4, Math.round(day.count / most * 104)) : 0 }} /></span>
        <span className={'mt-1.5 text-xs ' + (day.date === today ? 'font-bold' : muted)}>{dayLabel(day.date, today)}</span></li>)}</ul>
        <p className={'mt-3 text-xs ' + muted}>Cancelled appointments are not counted in the bars.</p></>}
  </>;
}

function Plan({ data }) {
  const [label, tone] = subscriptionStates[data.status] || subscriptionStates['not-started'];
  const left = daysLeft(data);
  return <>
    <div className="flex items-start justify-between gap-3"><div><h2 className="text-base font-semibold">{data.planLabel || 'No plan'}{intervalText(data.interval) && <span className={'font-normal ' + muted}> · {intervalText(data.interval)}</span>}</h2>
      <p className={'mt-1 text-sm ' + muted}>{left === null ? '' : left === 1 ? '1 day left. ' : `${whole(left)} days left. `}{subscriptionSentence(data)}</p></div><StatusPill tone={tone}>{label}</StatusPill></div>
    {data.limits && <PlanUsage data={data} className="mt-4 grid grid-cols-2 gap-4" />}
    <Link to="/clinic/subscription" className={linkText + ' mt-auto self-start pt-4'}>View subscription<ArrowUpRight size={15} aria-hidden="true" /></Link>
  </>;
}

function Doctor({ row, counts }) {
  return <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3 text-sm">
    <div className="min-w-0"><p className="break-words font-semibold">{row.name || row.email}</p><p className={'text-xs ' + muted}>{row.specialty || 'Specialty not recorded'}</p></div>
    {counts && <div className="text-right"><p className="font-semibold">{counts.appointmentsToday === 1 ? '1 appointment today' : `${whole(counts.appointmentsToday)} appointments today`}</p>
      {'lastSignInAt' in counts && <p className={'text-xs ' + muted}>Last sign-in: {adminDate(counts.lastSignInAt)}</p>}</div>}
  </li>;
}

function Steps({ steps }) {
  const done = steps.filter(step => step.done).length;
  return <>
    <div className="flex items-baseline justify-between gap-3"><h2 className="text-base font-semibold">Getting started</h2><p className={'text-xs ' + muted}>{done} of {steps.length} done</p></div>
    <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-700" aria-hidden="true"><div className="h-full rounded-full bg-blue-500" style={{ width: `${done / steps.length * 100}%` }} /></div>
    <ul className="mt-3 space-y-1">{steps.map(step => <li key={step.key}>{step.done || !step.path ? <p className="flex min-h-11 items-center gap-3 text-sm"><StepText step={step} /></p>
      : <Link to={step.path} className="flex min-h-11 items-center gap-3 text-sm hover:underline"><StepText step={step} /><ArrowUpRight size={15} className="ml-auto shrink-0" aria-hidden="true" /></Link>}</li>)}</ul>
  </>;
}

function StepText({ step }) {
  const Icon = step.done ? Check : Circle;
  return <><Icon size={16} className={'shrink-0 ' + (step.done ? 'text-emerald-600' : 'text-slate-400')} aria-hidden="true" /><span className={step.done ? muted : 'font-semibold'}>{step.label}<span className="sr-only">{step.done ? ' (done)' : ' (not done)'}</span></span></>;
}
