import { useRef, useState } from 'react';
import { Mail, RefreshCw, UserPlus } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import Modal from '../../components/ui/Modal';
import StatusPill from '../../components/ui/StatusPill';
import { adminButton, adminInput, adminPanel } from '../../utils/adminPresentation';
import { deliveryStates, invitationStates } from '../../utils/clinicRegistration';

const primary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const danger = adminButton + ' text-rose-600 dark:text-rose-300';
const blank = { f_name: '', m_name: '', l_name: '', email: '', prcNumber: '', prcChecked: false };
const initials = name => String(name || '?').split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase();
const sentText = row => row?.state === 'revoked' ? 'That invitation was cancelled. Submit again to send a new one.'
  : row?.deliveryState === 'sent' ? 'Invitation sent. The person chooses their own password.' : 'Invitation saved, but the email is unconfirmed. Check its status before resending.';

export function Notices({ error, notice }) {
  return <>{error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200">{error}</p>}
    {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">{notice}</p>}</>;
}

export default function ClinicStaff({ role }) {
  const { currentUser } = useAuth();
  return <Staff key={currentUser?.uid + role} role={role} />;
}

function Staff({ role }) {
  const doctors = role === 'Doctor';
  const noun = doctors ? 'doctor' : 'secretary';
  const { data, loading, busy, error, notice, load, perform } = useClinicLoad(async () => {
    const [team, invitations, requests] = await Promise.all([FrontendAPI.getClinicTeam(),
      doctors ? FrontendAPI.getClinicDoctorInvitations() : FrontendAPI.getClinicSecretaryInvitations(), doctors ? FrontendAPI.getClinicDoctorRequests() : []]);
    if (!Array.isArray(team?.data) || !Array.isArray(invitations)) throw new Error('The team could not be confirmed. Refresh to try again.');
    return { team: team.data.filter(row => row.role === role), emailConfigured: team.emailConfigured === true, invitations, requests };
  });
  const [form, setForm] = useState(blank);
  const [joinEmail, setJoinEmail] = useState('');
  const [confirm, setConfirm] = useState(null);
  const command = useRef(null);

  const invite = event => {
    event.preventDefault();
    const payload = { f_name: form.f_name, m_name: form.m_name, l_name: form.l_name, email: form.email, ...(doctors && form.prcNumber.trim() ? { prcNumber: form.prcNumber.trim(), prcChecked: form.prcChecked } : {}) };
    const fingerprint = JSON.stringify(payload);
    if (command.current?.fingerprint !== fingerprint) command.current = { fingerprint, key: crypto.randomUUID() };
    const body = { ...payload, idempotencyKey: command.current.key };
    perform(() => doctors ? FrontendAPI.inviteClinicDoctor(body) : FrontendAPI.inviteClinicSecretary(body), row => {
      if (row?.state === 'revoked') command.current = null; else setForm(blank);
      return sentText(row);
    });
  };
  const manage = (row, action) => perform(() => (doctors ? FrontendAPI.manageClinicDoctorInvitation : FrontendAPI.manageClinicSecretaryInvitation)(row.id, { action, expectedRevision: row.revision }),
    saved => action === 'approve' ? 'Doctor approved. They can sign in now.' : action === 'revoke' ? 'Invitation cancelled.' : sentText(saved));
  const apply = async () => {
    const { row, action } = confirm;
    setConfirm(null);
    if (action === 'remove') await perform(() => FrontendAPI.removeClinicDoctor(row.id, { expectedRevision: row.accessRevision }), `${row.name} was removed from the clinic.`);
    else await perform(() => FrontendAPI.updateClinicStaffAccess(row.id, { isActive: action === 'activate', expectedRevision: row.accessRevision }),
      action === 'activate' ? `${row.name} can sign in again.` : `${row.name} can no longer sign in.`);
  };

  const members = data?.team || [];
  // Accounts still being set up appear once, under invitations.
  const people = members.filter(row => !row.invitationPending);
  const open = (data?.invitations || []).filter(row => row.state !== 'active' && row.state !== 'revoked');
  const closed = (data?.invitations || []).filter(row => row.state === 'revoked');
  const requests = (data?.requests || []).filter(row => row.state === 'pending');

  return <div className="mx-auto max-w-5xl space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Clinic team</p>
      <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">{doctors ? 'Doctors' : 'Secretaries'}</h1>
      <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{doctors ? 'Invite doctors after checking their PRC number, or approve them when they finish setup.' : 'Secretaries register the patients and handle the front desk.'}</p></div>
      <button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} notice={notice} />
    {data && !data.emailConfigured && <p role="status" className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm dark:border-slate-700 dark:bg-slate-900">Invitation email is not set up on the server yet. Ask the EHR Nexus administrator.</p>}

    <form onSubmit={invite} className={adminPanel + ' p-5'} aria-label={`Invite a ${noun}`}>
      <div className="mb-4 flex items-center gap-3"><span aria-hidden="true" className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><Mail size={18} /></span>
        <div><h2 className="text-base font-semibold">Invite a {noun}</h2><p className="text-xs text-slate-500 dark:text-slate-400">They get a private email link that expires in 48 hours and choose their own password.</p></div></div>
      <fieldset disabled={busy || !data?.emailConfigured} className="grid items-end gap-3 sm:grid-cols-6">
        {[['f_name', 'First name', true, 'text'], ['m_name', 'Middle name (optional)', false, 'text'], ['l_name', 'Last name', true, 'text']].map(([key, label, required, type]) =>
          <label key={key} className="text-xs font-semibold text-slate-600 sm:col-span-2 dark:text-slate-300">{label}<input name={key} type={type} required={required} maxLength={150} autoComplete="off" className={adminInput + ' mt-1 w-full'} value={form[key]} onChange={event => setForm({ ...form, [key]: event.target.value })} /></label>)}
        <label className={'text-xs font-semibold text-slate-600 sm:col-span-4 dark:text-slate-300'}>Email<input name="email" type="email" required maxLength={254} autoComplete="off" className={adminInput + ' mt-1 w-full'} value={form.email} onChange={event => setForm({ ...form, email: event.target.value })} /></label>
        {doctors && <><label className="text-xs font-semibold text-slate-600 sm:col-span-2 dark:text-slate-300">PRC number (optional)<input name="prcNumber" inputMode="numeric" maxLength={20} autoComplete="off" className={adminInput + ' mt-1 w-full'} value={form.prcNumber} onChange={event => setForm({ ...form, prcNumber: event.target.value, prcChecked: false })} /></label>
          {form.prcNumber.trim() ? <label className="flex items-start gap-2 text-sm sm:col-span-4"><input name="prcChecked" type="checkbox" required className="mt-0.5 h-4 w-4 shrink-0" checked={form.prcChecked} onChange={event => setForm({ ...form, prcChecked: event.target.checked })} /><span>I checked this number on the PRC website and it belongs to this doctor. The account opens by itself when the doctor enters the same number.</span></label>
            : <p className="self-center text-xs text-slate-500 sm:col-span-4 dark:text-slate-400">Leave it empty to check and approve the doctor after setup.</p>}</>}
        <button className={primary + ' sm:col-span-2'}><Mail size={15} aria-hidden="true" />{busy ? 'Working…' : 'Send invitation'}</button>
      </fieldset>
    </form>

    {open.length > 0 && <section className={adminPanel + ' overflow-hidden'} aria-label="Open invitations"><h2 className="border-b border-slate-100 px-5 py-4 text-base font-semibold dark:border-slate-700">Invitations</h2>
      <ul className="divide-y divide-slate-100 dark:divide-slate-700">{open.map(row => { const [label, tone] = invitationStates[row.state] || invitationStates['needs-review']; return <li key={row.id} className="space-y-2 px-5 py-4 text-sm">
        <div className="flex flex-wrap items-start justify-between gap-2"><div className="min-w-0"><p className="font-semibold">{row.name}</p><p className="break-words text-xs text-slate-500 dark:text-slate-400">{row.email} · {deliveryStates[row.deliveryState] || 'Email status unavailable'}</p></div><StatusPill tone={tone}>{label}</StatusPill></div>
        {doctors && row.checkedPrcNumber && ['preparing', 'pending', 'expired'].includes(row.state) && <p className="text-xs text-slate-500 dark:text-slate-400">PRC {row.checkedPrcNumber} checked. The account opens when the doctor enters the same number.</p>}
        {row.state === 'awaiting-approval' && row.checkedPrcNumber && <p className="text-sm font-semibold text-rose-700 dark:text-rose-300">Review needed: you checked PRC {row.checkedPrcNumber}, but the doctor entered {row.prcNumber}.</p>}
        {row.state === 'awaiting-approval' && <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-900"><p>Specialty {row.specialty} · PRC {row.prcNumber} · PTR {row.ptrNumber}{row.phone ? ` · Mobile ${row.phone}` : ''} · Signature {row.signatureProvided ? 'provided' : 'missing'}</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Check the PRC number on the PRC website before approving.</p></div>}
        {row.state === 'blocked' && doctors && <p className="text-xs text-slate-500 dark:text-slate-400">If this is a doctor at another clinic, ask them to join below.</p>}
        <div className="flex flex-wrap gap-2">{row.state === 'awaiting-approval' && <button type="button" disabled={busy} className={primary + ' min-h-10 text-xs'} onClick={() => manage(row, 'approve')}>Approve verified doctor</button>}
          {row.canResend && <button type="button" disabled={busy} className={adminButton} onClick={() => manage(row, 'resend')}>Resend invitation</button>}
          {row.canRevoke && <button type="button" disabled={busy} className={danger} onClick={() => manage(row, 'revoke')}>Cancel invitation</button>}</div>
      </li>; })}</ul></section>}

    {doctors && <section className={adminPanel + ' space-y-3 p-5'} aria-label="Doctors with an existing account"><h2 className="flex items-center gap-2 text-base font-semibold"><UserPlus size={17} className="text-blue-600 dark:text-blue-300" aria-hidden="true" />Doctor already uses EHR Nexus?</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400">Ask them to join. They accept or decline from their own account.</p>
      <form className="flex flex-wrap gap-2" aria-label="Ask a doctor to join" onSubmit={event => { event.preventDefault(); perform(() => FrontendAPI.askDoctorToJoin({ email: joinEmail }), () => { setJoinEmail(''); return 'Request sent. The doctor must accept it.'; }); }}>
        <input aria-label="Email of the doctor" name="joinEmail" type="email" required maxLength={254} disabled={busy} className={adminInput + ' min-w-0 flex-1 basis-56'} placeholder="doctor@example.com" value={joinEmail} onChange={event => setJoinEmail(event.target.value)} /><button disabled={busy} className={adminButton}>Ask to join</button></form>
      {requests.map(row => <p key={row.id} className="flex flex-wrap items-center justify-between gap-2 text-sm"><span>{row.doctorName || row.email} <span className="text-slate-500 dark:text-slate-400">· waiting for an answer</span></span><button type="button" disabled={busy} className={danger} onClick={() => perform(() => FrontendAPI.cancelDoctorRequest(row.id), 'Request cancelled.')}>Cancel request</button></p>)}
    </section>}

    <section className={adminPanel + ' overflow-hidden'} aria-label="Team"><h2 className="flex items-center gap-2 border-b border-slate-100 px-5 py-4 text-base font-semibold dark:border-slate-700">Team<span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-700">{people.length}</span></h2>
      {loading && !data && <p role="status" className="p-5 text-sm">Loading the team…</p>}
      {data && !people.length && <p className="p-5 text-sm text-slate-500 dark:text-slate-400">No {doctors ? 'doctors' : 'secretaries'} yet. Send the first invitation above.</p>}
      <ul className="divide-y divide-slate-100 dark:divide-slate-700">{people.map(row => <li key={row.id} className="flex flex-wrap items-center gap-4 px-5 py-3.5">
        <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-blue-50 text-xs font-bold text-blue-700 dark:bg-blue-900/40 dark:text-blue-200">{initials(row.name)}</span>
        <div className="min-w-0 flex-1 basis-48"><p className="truncate text-sm font-semibold">{row.name || 'Name not recorded'} {doctors && <span className="font-normal text-slate-500 dark:text-slate-400">· {row.specialty || 'Doctor'}</span>}</p>
          <p className="break-words text-xs text-slate-500 dark:text-slate-400">{[row.email, row.phone, doctors && row.prcNumber ? `PRC ${row.prcNumber}` : '', row.otherClinics ? 'Also at another clinic' : ''].filter(Boolean).join(' · ')}</p></div>
        <StatusPill tone={row.isActive ? 'done' : 'neutral'}>{row.isActive ? 'Active' : 'Inactive'}</StatusPill>
        {row.otherClinics ? <button type="button" disabled={busy} className={danger} onClick={() => setConfirm({ row, action: 'remove' })}>Remove from clinic</button>
          : row.isActive ? <button type="button" disabled={busy} className={danger} onClick={() => setConfirm({ row, action: 'deactivate' })}>Deactivate</button>
            : row.canReactivate ? <button type="button" disabled={busy} className={adminButton} onClick={() => setConfirm({ row, action: 'activate' })}>Activate</button>
              : <span className="text-xs text-slate-500 dark:text-slate-400">Disabled by EHR Nexus</span>}
      </li>)}</ul>
      {closed.length > 0 && <p className="border-t border-slate-100 px-5 py-3 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400">{closed.length} cancelled {closed.length === 1 ? 'invitation' : 'invitations'} not shown.</p>}
    </section>

    <Modal isOpen={Boolean(confirm)} onClose={() => setConfirm(null)} title={confirm?.action === 'remove' ? 'Remove from clinic' : confirm?.action === 'activate' ? 'Activate account' : 'Deactivate account'} width="max-w-lg"><div className="space-y-4 p-5">
      <p className="text-sm">{confirm?.action === 'remove' ? <>Remove <strong>{confirm?.row.name}</strong> from this clinic? They lose access to this clinic’s patients. Their other clinics are not affected.</>
        : confirm?.action === 'activate' ? <>Let <strong>{confirm?.row.name}</strong> sign in again?</> : <>Stop <strong>{confirm?.row.name}</strong> from signing in? They are signed out on every device. Records they made are kept.</>}</p>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} onClick={() => setConfirm(null)}>Keep as is</button><button type="button" className={primary} onClick={apply}>Confirm</button></div>
    </div></Modal>
  </div>;
}
