import {useCallback, useEffect, useRef, useState} from 'react';
import {Building2, Mail, RefreshCw, ShieldCheck} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import {adminButton, adminInput} from '../../utils/adminPresentation';

const blankClinic = {name: '', address: '', contact: ''};
const blankDoctor = {f_name: '', m_name: '', l_name: '', email: ''};
const stateLabel = {
  preparing: 'Preparing invitation', pending: 'Waiting for doctor setup',
  'awaiting-approval': 'Ready for administrator review', active: 'Approved',
  expired: 'Invitation expired', revoked: 'Invitation cancelled', blocked: 'Existing account',
};
const actions = {
  invite: {title: 'Invite a doctor', description: 'Choose an existing clinic. The doctor sets their own password.', submit: 'Send doctor invitation'},
  clinic: {title: 'Register a clinic', description: 'Save the practice details so administrators can invite doctors to this clinic.', submit: 'Register clinic'},
  solo: {title: 'Invite a solo practitioner', description: 'The doctor enters their practice details during setup. You review the clinic and doctor together.', submit: 'Send solo practice invitation'},
  assign: {title: 'Add a clinic affiliation', description: 'Connect a registered clinic to a doctor’s existing account.', submit: 'Add clinic affiliation'},
};
const card = 'rounded-xl border border-slate-200 bg-white p-4 sm:p-5 dark:border-slate-700 dark:bg-slate-800';
const submitClass = 'inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const deliveryLabel = {'not-sent': 'Email not sent', sending: 'Email sending', sent: 'Email sent',
  unconfirmed: 'Email delivery unconfirmed', 'existing-account': 'Existing account'};

function Fields({fields, value, onChange}) {
  return fields.map(([name, label, maxLength, type = 'text', required = true]) => <label key={name} className="block text-sm font-medium">
    {label}
    <input required={required} name={name} type={type} maxLength={maxLength} className={adminInput+' mt-1 w-full'} value={value[name]}
      onChange={event => onChange({...value, [name]: event.target.value})}/>
  </label>);
}

const clinicFields = [['name', 'Clinic name', 150], ['address', 'Address', 250], ['contact', 'Contact details', 100]];
const doctorFields = [['f_name', 'First name', 150], ['m_name', 'Middle name (optional)', 150, 'text', false], ['l_name', 'Last name', 150], ['email', 'Doctor email', 254, 'email']];

export default function ClinicOnboarding({users, onChanged}) {
  const [mode, setMode] = useState('invite');
  const [clinics, setClinics] = useState(null);
  const [invitations, setInvitations] = useState([]);
  const [reading, setReading] = useState(true);
  const [readErrors, setReadErrors] = useState([]);
  const [clinicId, setClinicId] = useState('');
  const [doctorId, setDoctorId] = useState('');
  const [clinic, setClinic] = useState(blankClinic);
  const [doctor, setDoctor] = useState(blankDoctor);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const request = useRef(null);
  const lock = useRef(false);
  const live = useRef(false);
  const sequence = useRef(0);

  const load = useCallback(async () => {
    const run = ++sequence.current;
    const [registered, pending] = await Promise.allSettled([FrontendAPI.getRegisteredClinics(), FrontendAPI.getDoctorInvitations()]);
    if (!live.current || run !== sequence.current) return;
    const errors = [];
    if (registered.status === 'fulfilled' && Array.isArray(registered.value)) setClinics(registered.value);
    else errors.push('Clinic list');
    if (pending.status === 'fulfilled' && Array.isArray(pending.value)) setInvitations(pending.value);
    else errors.push('Invitation status');
    setReadErrors(errors);
    setReading(false);
  }, []);

  useEffect(() => {
    const reads = sequence;
    let mounted = true;
    live.current = true;
    queueMicrotask(() => { if (mounted) load(); });
    return () => { mounted = false; live.current = false; reads.current++; };
  }, [load]);

  async function perform(action) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setNotice(null);
    try {
      const text = await action();
      if (live.current && text) setNotice({text});
    } catch (error) {
      if (live.current) setNotice({error: true, text: error.message || 'The request could not be confirmed. Refresh before retrying.'});
    } finally {
      try {
        if (live.current) {
          setReading(true);
          await load();
          if (live.current) await onChanged();
        }
      } finally {
        lock.current = false;
        if (live.current) setBusy(false);
      }
    }
  }

  const submit = event => {
    event.preventDefault();
    perform(async () => {
      if (mode === 'clinic') {
        const saved = await FrontendAPI.registerClinic(clinic);
        if (live.current) {
          setClinics(previous => [...(previous || []).filter(row => row.id !== saved.id), saved]);
          setClinic(blankClinic); setClinicId(saved.id); setMode('invite');
        }
        return 'Clinic registered. You can now invite a doctor.';
      }
      if (mode === 'assign') {
        await FrontendAPI.assignDoctorClinic(doctorId, {clinicId});
        return 'Clinic added to the existing doctor account.';
      }
      const payload = {...doctor, ...(mode === 'solo' ? {soloPractice: true} : {clinicId})};
      const fingerprint = JSON.stringify(payload);
      if (request.current?.fingerprint !== fingerprint) request.current = {fingerprint, key: crypto.randomUUID()};
      const invitation = await FrontendAPI.inviteDoctor({...payload, idempotencyKey: request.current.key});
      if (live.current && invitation.id) setInvitations(previous => [invitation, ...previous.filter(row => row.id !== invitation.id)]);
      if (invitation.state === 'revoked') {
        request.current = null;
        return 'That invitation was cancelled. Submit again to send a new invitation.';
      }
      if (invitation.state === 'blocked') {
        return 'An account already uses this email. Choose the existing doctor to add a clinic.';
      }
      if (live.current) { setDoctor(blankDoctor); setClinic(blankClinic); }
      if (invitation.state === 'active') return 'This doctor already has approved access.';
      if (invitation.state === 'awaiting-approval') return 'The doctor has submitted their details for review.';
      return invitation.deliveryState === 'sent' ? 'Doctor invitation sent.' : 'Invitation reserved. Check the delivery status before resending.';
    });
  };

  const selectClinic = <label className="block text-sm font-medium">Registered clinic
    <select name="clinicId" required className={adminInput+' mt-1 w-full'} value={clinicId} onChange={event => setClinicId(event.target.value)}>
      <option value="">Choose a clinic</option>
      {(clinics || []).map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
    </select>
  </label>;

  return <section className="space-y-5" aria-label="Clinic and doctor registration">
    <ol className="grid gap-2 rounded-xl border border-blue-100 bg-blue-50/60 p-3 sm:grid-cols-3 dark:border-blue-900 dark:bg-blue-950/40">
      {[[Building2, 'Register or select a clinic'], [Mail, 'Send the doctor an invitation'], [ShieldCheck, 'Review and approve access']].map(([Icon, label], index) =>
        <li key={label} className="flex items-center gap-2 rounded-lg bg-white px-3 py-2.5 text-sm font-medium text-slate-800 dark:bg-slate-900 dark:text-slate-100">
          <Icon size={16} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-blue-300"/>
          <span>{index+1}. {label}</span>
        </li>)}
    </ol>
    {notice && <p role={notice.error ? 'alert' : 'status'} className={'rounded-xl border p-3 text-sm ' + (notice.error
      ? 'border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200'
      : 'border-blue-200 bg-blue-50 text-blue-900 dark:border-blue-800 dark:bg-blue-950 dark:text-blue-200')}>{notice.text}</p>}
    {readErrors.length > 0 && <p role="alert" className="text-sm text-amber-800 dark:text-amber-300">{readErrors.join(' and ')} could not be refreshed. Use Refresh status to try again.</p>}
    <div className="grid items-start gap-4 xl:grid-cols-2">
    <form onSubmit={submit} className={card}>
      <h3 className="text-base font-semibold">{actions[mode].title}</h3>
      <p className="mb-4 mt-1 text-sm text-slate-600 dark:text-slate-300">{actions[mode].description}</p>
      <fieldset disabled={busy} className="space-y-4">
        <label className="block text-sm font-medium">Registration action
          <select name="registrationAction" className={adminInput+' mt-1 w-full'} value={mode} onChange={event => {setMode(event.target.value); setNotice(null);}}>
            <option value="invite">Invite a doctor to a registered clinic</option>
            <option value="clinic">Register a clinic</option>
            <option value="solo">Invite a doctor to register a solo practice</option>
            <option value="assign">Add a clinic to an existing doctor</option>
          </select>
        </label>
        {(mode === 'invite' || mode === 'assign') && selectClinic}
        {(mode === 'invite' || mode === 'assign') && clinics?.length === 0 && <div className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-900">
          <p>Register a clinic before assigning a doctor to it.</p>
          <button type="button" className="mt-1 min-h-9 font-semibold text-blue-700 underline dark:text-blue-300" onClick={() => setMode('clinic')}>Go to clinic registration</button>
        </div>}
        {mode === 'clinic' && <Fields fields={clinicFields} value={clinic} onChange={setClinic}/>}
        {(mode === 'invite' || mode === 'solo') && <div className="grid gap-3 sm:grid-cols-3 [&>label:last-child]:sm:col-span-3"><Fields fields={doctorFields} value={doctor} onChange={setDoctor}/></div>}
        {mode === 'assign' && <label className="block text-sm font-medium">Existing doctor
          <select required className={adminInput+' mt-1 w-full'} value={doctorId} onChange={event => setDoctorId(event.target.value)}>
            <option value="">Choose a doctor</option>
            {(users || []).filter(row => row.role === 'Doctor' && row.isActive && !row.invitationPending).map(row =>
              <option key={row.id} value={row.id}>{row.name} ({row.email})</option>)}
          </select>
        </label>}
        <button className={submitClass} disabled={busy || ((mode === 'invite' || mode === 'assign') && !clinicId)}>{busy ? 'Working…' : actions[mode].submit}</button>
      </fieldset>
    </form>
    <div className={card+' space-y-3'}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold">Doctor invitations</h3>
        <button type="button" className={adminButton} disabled={busy || reading} onClick={() => {setReading(true); load();}}><RefreshCw size={14} aria-hidden="true"/>Refresh status</button>
      </div>
      {reading && <p role="status" className="text-sm text-slate-600 dark:text-slate-300">Checking invitation status…</p>}
      {!reading && !invitations.length && !readErrors.includes('Invitation status') && <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-300">No doctor invitations yet.</p>}
      {invitations.map(row => <article key={row.id} className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/50 p-4 text-sm dark:border-slate-700 dark:bg-slate-900/50">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <p className="font-semibold">{row.name}</p>
          <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-800 dark:bg-blue-950 dark:text-blue-200">{stateLabel[row.state] || 'Review needed'}</span>
        </div>
        <p className="break-words text-slate-700 dark:text-slate-200">{row.email} · {row.clinic}</p>
        <p className="text-xs text-slate-600 dark:text-slate-300">{deliveryLabel[row.deliveryState] || 'Email status unavailable'}</p>
        {row.state === 'awaiting-approval' && <p>Specialty {row.specialty} · PRC number {row.prcNumber}</p>}
        {row.state === 'awaiting-approval' && row.practiceAddress && <p>Practice address {row.practiceAddress} · Contact {row.practiceContact}</p>}
        <div className="flex flex-wrap gap-2">
          {[[row.state === 'awaiting-approval', 'approve', 'Approve verified doctor'], [row.canResend, 'resend', 'Resend invitation'],
            [row.canRevoke, 'revoke', 'Cancel invitation']].map(([enabled, action, label]) => enabled &&
              <button key={action} type="button" disabled={busy} className={adminButton} onClick={() => perform(async () => {
                const saved = await FrontendAPI.manageDoctorInvitation(row.id, {action, expectedRevision: row.revision});
                if (live.current && saved?.id === row.id) setInvitations(previous => previous.map(item => item.id === row.id ? saved : item));
                if (action === 'revoke') request.current = null;
                return action === 'approve' ? 'Doctor access approved.' : action === 'revoke' ? 'Invitation cancelled.' : 'Delivery updated. Check the invitation status.';
              })}>{label}</button>)}
        </div>
      </article>)}
    </div>
    </div>
  </section>;
}
