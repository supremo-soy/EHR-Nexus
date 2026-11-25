import { useRef, useState } from 'react';
import { Plus, RefreshCw } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import Modal from '../../components/ui/Modal';
import PagedList from '../../components/ui/PagedList';
import StatusPill from '../../components/ui/StatusPill';
import { adminButton, adminDate, adminInput } from '../../utils/adminPresentation';
import { clinicAdminStates, deliveryStates, invitationStates, registrationStates } from '../../utils/clinicRegistration';
import { Notices } from '../clinic/ClinicStaff';

const primary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const danger = adminButton + ' text-rose-600 dark:text-rose-300';
const blankClinic = { name: '', address: '', phone: '', email: '' };
const blankPerson = { f_name: '', m_name: '', l_name: '', email: '' };
const personName = row => [row.f_name, row.m_name, row.l_name].filter(Boolean).join(' ');
const invited = row => row?.deliveryState === 'sent' ? 'Invitation sent to the clinic administrator.' : 'Invitation saved, but the email is unconfirmed. Check it in the clinic list before resending.';

function Fields({ fields, value, onChange }) {
  return <div className="grid gap-3 sm:grid-cols-2">{fields.map(([name, label, maxLength, type, required, wide]) => <label key={name} className={'block text-sm font-medium' + (wide ? ' sm:col-span-2' : '')}>{label}
    <input name={name} type={type} required={required} maxLength={maxLength} autoComplete="off" className={adminInput + ' mt-1 w-full'} value={value[name]} onChange={event => onChange({ ...value, [name]: event.target.value })} /></label>)}</div>;
}
const clinicFields = [['name', 'Clinic name', 150, 'text', true, true], ['address', 'Address', 250, 'text', true, true], ['phone', 'Phone (optional if email given)', 60, 'tel', false], ['email', 'Email (optional if phone given)', 120, 'email', false]];
const personFields = [['f_name', 'First name', 150, 'text', true], ['l_name', 'Last name', 150, 'text', true], ['m_name', 'Middle name (optional)', 150, 'text', false], ['email', 'Email', 254, 'email', true]];

const muted = 'text-xs text-slate-500 dark:text-slate-400';
const clinicFilters = [['active', 'Active'], ['invited', 'Setup pending'], ['inactive', 'Deactivated'], ['none', 'No administrator']].map(([value, label]) => ({ value, label, matches: row => (row.clinicAdmin?.state || 'none') === value }));
const reviewFilters = [['approved', 'Approved'], ['rejected', 'Refused']].map(([value, label]) => ({ value, label, matches: row => row.state === value }));

/** One record on one line: who, details, status, actions. Stacks on a phone. */
function Row({ title, detail, middle, label, tone, children }) {
  return <li className="grid items-center gap-x-4 gap-y-2 px-5 py-3 text-sm lg:grid-cols-[minmax(0,2fr)_minmax(0,2fr)_9rem_minmax(0,auto)]">
    <div className="min-w-0 break-words"><p className="font-semibold">{title}</p><p className={muted}>{detail}</p></div><div className="min-w-0 break-words text-xs max-lg:empty:hidden">{middle}</div>
    <div><StatusPill tone={tone}>{label}</StatusPill></div><div className="flex flex-wrap gap-2 max-lg:empty:hidden lg:w-80 lg:justify-end">{children}</div></li>;
}

export default function Clinics() {
  const { currentUser } = useAuth();
  return <ClinicList key={currentUser?.uid} />;
}

function ClinicList() {
  const { data, loading, busy, error, notice, load, perform } = useClinicLoad(async () => {
    const [clinics, registrations, earlier] = await Promise.all([FrontendAPI.getRegisteredClinics(), FrontendAPI.getClinicRegistrations(), FrontendAPI.getDoctorInvitations()]);
    if (!Array.isArray(clinics) || !Array.isArray(registrations) || !Array.isArray(earlier)) throw new Error('The clinic list could not be read. Refresh to try again.');
    return { clinics, registrations, earlier: earlier.filter(row => !['active', 'revoked', 'blocked'].includes(row.state)) };
  });
  const [adding, setAdding] = useState(false);
  const [clinic, setClinic] = useState(blankClinic);
  const [person, setPerson] = useState(blankPerson);
  const [inviting, setInviting] = useState(null);
  const [refusing, setRefusing] = useState(null);
  const [reason, setReason] = useState('');
  const [tab, setTab] = useState('');
  const command = useRef(null);

  const body = () => {
    const fingerprint = JSON.stringify(person);
    if (command.current?.fingerprint !== fingerprint) command.current = { fingerprint, key: crypto.randomUUID() };
    return { ...person, idempotencyKey: command.current.key };
  };
  const close = () => { setAdding(false); setInviting(null); setPerson(blankPerson); setClinic(blankClinic); command.current = null; };
  const add = async event => {
    event.preventDefault();
    let saved = null;
    const ok = await perform(async () => {
      saved = await FrontendAPI.registerClinic(clinic);
      try { return await FrontendAPI.inviteClinicAdministrator(saved.id, body()); }
      catch (cause) { throw new Error(`The clinic was added, but its administrator was not invited: ${cause.message} Use "Invite administrator" in the list.`, { cause }); }
    }, row => 'Clinic added. ' + invited(row));
    if (ok || saved) close();
  };
  const invite = async event => {
    event.preventDefault();
    if (await perform(() => FrontendAPI.inviteClinicAdministrator(inviting.id, body()), row => row?.state === 'revoked' ? 'That invitation was cancelled. Send a new one.' : invited(row))) close();
  };
  const review = async (row, action) => {
    const ok = await perform(() => FrontendAPI.reviewClinicRegistration(row.id, { action, expectedRevision: row.revision, ...(action === 'reject' ? { reason } : {}) }), saved => action === 'reject'
      ? (saved.emailSent ? 'Registration refused. The reason was emailed.' : 'Registration refused, but the email could not be sent.')
      : saved.invitation ? 'Clinic approved. ' + invited(saved.invitation) : `Clinic approved, but its administrator was not invited: ${saved.invitationProblem}`);
    if (ok) { setRefusing(null); setReason(''); }
  };
  const manage = (row, action) => perform(() => FrontendAPI.manageClinicAdministratorInvitation(row.id, { action, expectedRevision: row.revision }), saved => action === 'revoke' ? 'Invitation cancelled.' : invited(saved));
  const manageEarlier = (row, action) => perform(() => FrontendAPI.manageDoctorInvitation(row.id, { action, expectedRevision: row.revision }), action === 'approve' ? 'Doctor approved.' : action === 'revoke' ? 'Invitation cancelled.' : 'Delivery updated.');

  const waiting = (data?.registrations || []).filter(row => row.state === 'pending-review');
  const reviewed = (data?.registrations || []).filter(row => row.state !== 'pending-review');
  const tabs = data ? [['verify', 'To verify', waiting.length], ['clinics', 'Clinics', data.clinics.length], ['reviewed', 'Reviewed', reviewed.length], ...(data.earlier.length ? [['earlier', 'Earlier invitations', data.earlier.length]] : [])] : [];
  // Opens on the work to do, or on the clinics when nothing is waiting.
  const open = tabs.some(([key]) => key === tab) ? tab : waiting.length ? 'verify' : 'clinics';

  return <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Clinics</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Verify registrations and add clinics. Each clinic registers its own doctors and secretaries.</p></div>
      <div className="flex gap-2"><button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button><button type="button" className={primary} disabled={busy} onClick={() => setAdding(true)}><Plus size={16} aria-hidden="true" />Add clinic</button></div></header>
    <Notices error={error} notice={notice} />
    {loading && !data && <p role="status" className="text-sm">Loading clinics…</p>}

    {data && <div role="group" aria-label="Clinic records" className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-800">{tabs.map(([key, label, count]) => <button key={key} type="button" aria-pressed={open === key} onClick={() => setTab(key)}
      className={'inline-flex min-h-10 items-center gap-2 rounded-lg px-3 sm:px-4 text-sm font-semibold ' + (open === key ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700')}>{label}<span className={'rounded-full px-2 py-0.5 text-xs ' + (open === key ? 'bg-white/20' : 'bg-slate-100 dark:bg-slate-700')}>{count}</span></button>)}</div>}

    {open === 'verify' && data && <PagedList key="verify" label="Registrations to verify" rows={waiting} size={5} empty="No clinic is waiting." placeholder="Search clinic, reference or email"
      searchText={row => [row.clinic.name, row.reference, personName(row), row.adminEmail, row.businessPermitNumber, row.dohLicenseNumber]}>{row => <li key={row.id} className="space-y-3 px-5 py-4 text-sm">
        <div className="flex flex-wrap items-start justify-between gap-2"><div className="min-w-0"><p className="font-semibold">{row.clinic.name}</p><p className="break-words text-slate-600 dark:text-slate-300">{row.clinic.address}</p></div><span className="text-xs text-slate-500 dark:text-slate-400">{row.reference} · {adminDate(row.submittedAt)}</span></div>
        <dl className="grid gap-x-6 gap-y-1 sm:grid-cols-2">{[['Business permit', row.businessPermitNumber], ['DOH license', row.dohLicenseNumber], ['Clinic contact', [row.clinic.phone, row.clinic.email].filter(Boolean).join(' / ')], ['Clinic administrator', personName(row)], ['Administrator email', row.adminEmail], ['Administrator mobile', row.adminPhone]].filter(([, value]) => value).map(([label, value]) => <div key={label} className="flex flex-wrap gap-x-2"><dt className="text-slate-500 dark:text-slate-400">{label}</dt><dd className="min-w-0 break-words font-medium">{value}</dd></div>)}</dl>
        {(row.sameClinicName || row.repeatedEmail) && <p className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-900">{[row.sameClinicName && 'A clinic with this name is already registered.', row.repeatedEmail && 'This email is on more than one waiting registration.'].filter(Boolean).join(' ')}</p>}
        <div className="flex flex-wrap items-center gap-2"><button type="button" disabled={busy || row.sameClinicName} className={primary + ' min-h-10 text-xs'} onClick={() => review(row, 'approve')}>Approve verified clinic</button><button type="button" disabled={busy} className={danger} onClick={() => setRefusing(row)}>Refuse</button><span className="text-xs text-slate-500 dark:text-slate-400">Confirm the permit with the issuing office first.</span></div>
      </li>}</PagedList>}

    {open === 'clinics' && data && <PagedList key="clinics" label="Registered clinics" rows={data.clinics} empty="No clinics yet. Add the first one or approve a registration." placeholder="Search clinic or administrator" filters={clinicFilters}
      searchText={row => [row.name, row.address, row.clinicAdmin?.name, row.clinicAdmin?.email]}>{row => { const admin = row.clinicAdmin || { state: 'none' }; const [label, tone] = clinicAdminStates[admin.state] || clinicAdminStates.none; const pending = admin.state !== 'active' && admin.invitation && !['revoked', 'blocked', 'active'].includes(admin.invitation.state) ? admin.invitation : null;
        return <Row key={row.id} title={row.name} detail={[row.address, row.contact].filter(Boolean).join(' · ')} label={label} tone={tone}
          middle={(admin.name || admin.email) && <><p className="font-medium">{admin.name || admin.email}</p><p className={muted}>{[admin.name && admin.email, pending && (invitationStates[pending.state] || invitationStates['needs-review'])[0], pending && (deliveryStates[pending.deliveryState] || 'Email status unavailable')].filter(Boolean).join(' · ')}</p></>}>
          {!pending && admin.state !== 'active' && <button type="button" disabled={busy} className={adminButton} onClick={() => setInviting(row)}>{admin.state === 'inactive' ? 'Replace administrator' : 'Invite administrator'}</button>}
          {pending?.canResend && <button type="button" disabled={busy} className={adminButton} onClick={() => manage(pending, 'resend')}>Resend invitation</button>}
          {pending?.canRevoke && <button type="button" disabled={busy} className={danger} onClick={() => manage(pending, 'revoke')}>Cancel invitation</button>}
        </Row>; }}</PagedList>}

    {open === 'reviewed' && data && <PagedList key="reviewed" label="Reviewed registrations" rows={reviewed} empty="No registration has been reviewed yet." placeholder="Search clinic or reference" filters={reviewFilters}
      searchText={row => [row.clinic.name, row.reference, row.adminEmail]}>{row => { const [label, tone] = registrationStates[row.state] || [row.state, 'neutral'];
        return <Row key={row.id} title={row.clinic.name} detail={`${row.reference} · ${adminDate(row.submittedAt)}`} label={label} tone={tone} middle={row.reason && <p className={muted}>{row.reason}</p>} />; }}</PagedList>}

    {open === 'earlier' && <PagedList key="earlier" label="Earlier doctor invitations" note="Sent before clinics managed their own doctors. Finish or cancel them here." rows={data.earlier} placeholder="Search doctor or clinic"
      searchText={row => [row.name, row.email, row.clinic, row.prcNumber]}>{row => { const [label, tone] = invitationStates[row.state] || invitationStates['needs-review'];
        return <Row key={row.id} title={row.name} detail={row.email} label={label} tone={tone}
          middle={<><p className="font-medium">{row.clinic}</p>{row.state === 'awaiting-approval' && <p className={muted}>{[row.specialty, row.prcNumber && `PRC ${row.prcNumber}`, row.practiceAddress, row.practiceContact].filter(Boolean).join(' · ')}</p>}</>}>
          {row.state === 'awaiting-approval' && <button type="button" disabled={busy} className={adminButton} onClick={() => manageEarlier(row, 'approve')}>Approve verified doctor</button>}
          {row.canResend && <button type="button" disabled={busy} className={adminButton} onClick={() => manageEarlier(row, 'resend')}>Resend invitation</button>}
          {row.canRevoke && <button type="button" disabled={busy} className={danger} onClick={() => manageEarlier(row, 'revoke')}>Cancel invitation</button>}
        </Row>; }}</PagedList>}

    <Modal isOpen={adding || Boolean(inviting)} onClose={() => { if (!busy) close(); }} title={adding ? 'Add a clinic' : inviting?.clinicAdmin?.state === 'inactive' ? 'Replace clinic administrator' : 'Invite clinic administrator'} width="max-w-xl"><form onSubmit={adding ? add : invite} className="space-y-4 p-5" aria-label={adding ? 'Add a clinic' : 'Invite clinic administrator'}><fieldset disabled={busy} className="space-y-4">
      {adding ? <><p className="text-sm text-slate-600 dark:text-slate-300">Add only a clinic you have already verified.</p><Fields fields={clinicFields} value={clinic} onChange={setClinic} /></> : <p className="text-sm">Clinic: <strong>{inviting?.name}</strong></p>}
      <div className="border-t border-slate-100 pt-4 dark:border-slate-700"><h3 className="text-sm font-semibold">Clinic administrator</h3><p className="mb-3 text-xs text-slate-500 dark:text-slate-400">They get a private link to choose a password. Use an email with no EHR Nexus account yet.</p><Fields fields={personFields} value={person} onChange={setPerson} /></div>
      {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} onClick={close}>Close</button><button className={primary}>{busy ? 'Working…' : adding ? 'Add clinic and invite' : 'Send invitation'}</button></div>
    </fieldset></form></Modal>
    <Modal isOpen={Boolean(refusing)} onClose={() => { if (!busy) setRefusing(null); }} title="Refuse registration" width="max-w-lg"><form className="space-y-4 p-5" aria-label="Refuse registration" onSubmit={event => { event.preventDefault(); review(refusing, 'reject'); }}>
      <label className="block text-sm font-medium">Reason, emailed to the clinic<textarea name="reason" required maxLength={500} rows={3} disabled={busy} className={adminInput + ' mt-1 w-full'} value={reason} onChange={event => setReason(event.target.value)} /></label>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={() => setRefusing(null)}>Close</button><button className={primary} disabled={busy}>{busy ? 'Working…' : 'Refuse registration'}</button></div></form></Modal>
  </div>;
}
