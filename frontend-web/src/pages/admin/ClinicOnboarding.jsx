import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {Building2, ChevronLeft, ChevronRight, Link2, Mail, RefreshCw, Search, UserPlus} from 'lucide-react';
import StatusPill from '../../components/ui/StatusPill';
import {FrontendAPI} from '../../services/api';
import {adminButton, adminInput} from '../../utils/adminPresentation';
import {filterDoctorInvitations, pageDoctorInvitations} from '../../utils/doctorInvitations';

const blankClinic = {name: '', address: '', phone: '', email: ''};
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
// Same status meanings as the rest of the system: green done, blue waiting, indigo review, rose problem.
const statusTone = state => state === 'active' ? 'done' : state === 'awaiting-approval' ? 'review'
  : ['expired', 'blocked', 'needs-review'].includes(state) ? 'problem' : state === 'revoked' ? 'neutral' : 'waiting';
const choices = [['invite', 'Invite a doctor', 'To a registered clinic', Mail], ['clinic', 'Register a clinic', 'Add practice details', Building2],
  ['solo', 'Solo practitioner', 'Doctor adds their own practice', UserPlus], ['assign', 'Add an affiliation', 'Existing doctor, another clinic', Link2]];

function Fields({fields, value, onChange}) {
  return fields.map(([name, label, maxLength, type = 'text', required = true]) => <label key={name} className="block text-sm font-medium">
    {label}
    <input required={required} name={name} type={type} maxLength={maxLength} className={adminInput+' mt-1 w-full'} value={value[name]}
      onChange={event => onChange({...value, [name]: event.target.value})}/>
  </label>);
}

const clinicFields = [['name', 'Clinic name', 150], ['address', 'Address', 250], ['phone', 'Phone (optional if email given)', 60, 'tel', false], ['email', 'Email (optional if phone given)', 120, 'email', false]];
const doctorFields = [['f_name', 'First name', 150], ['m_name', 'Middle name (optional)', 150, 'text', false], ['l_name', 'Last name', 150], ['email', 'Doctor email', 254, 'email']];

export default function ClinicOnboarding({users, onChanged}) {
  const [mode, setMode] = useState('invite');
  const [clinics, setClinics] = useState(null);
  const [invitations, setInvitations] = useState([]);
  const [invitationSearch, setInvitationSearch] = useState('');
  const [invitationStatus, setInvitationStatus] = useState('all');
  const [invitationPage, setInvitationPage] = useState(1);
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
  const filteredInvitations = useMemo(() => filterDoctorInvitations(invitations, invitationSearch, invitationStatus), [invitations, invitationSearch, invitationStatus]);
  const {currentPage, pageCount, rows: visibleInvitations} = pageDoctorInvitations(filteredInvitations, invitationPage);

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
    {notice && <p role={notice.error ? 'alert' : 'status'} className={'rounded-xl border p-3 text-sm ' + (notice.error
      ? 'border-rose-200 bg-rose-50 text-rose-900 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200'
      : 'border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200')}>{notice.text}</p>}
    {readErrors.length > 0 && <p role="alert" className="text-sm text-slate-700 dark:text-slate-300">{readErrors.join(' and ')} could not be refreshed. Use Refresh status to try again.</p>}
    <div className="grid items-start gap-4 xl:grid-cols-2">
    <form onSubmit={submit} className={card}>
      <fieldset disabled={busy} className="space-y-4">
        <div role="radiogroup" aria-label="Registration action" className="grid grid-cols-2 gap-2">
          {choices.map(([key, label, hint, Icon]) => <button key={key} type="button" role="radio" aria-checked={mode === key} onClick={() => {setMode(key); setNotice(null);}}
            className={'flex min-h-16 items-start gap-2.5 rounded-xl border p-3 text-left transition '+(mode === key ? 'border-blue-500 bg-blue-50 ring-2 ring-blue-500/20 dark:border-blue-500 dark:bg-blue-950/40' : 'border-slate-200 hover:border-slate-300 dark:border-slate-700 dark:hover:border-slate-500')}>
            <Icon size={17} aria-hidden="true" className={'mt-0.5 shrink-0 '+(mode === key ? 'text-blue-600 dark:text-blue-300' : 'text-slate-400')}/>
            <span className="min-w-0"><span className="block text-sm font-semibold">{label}</span><span className="block text-xs text-slate-500 dark:text-slate-400">{hint}</span></span>
          </button>)}
        </div>
        <div className="border-t border-slate-100 pt-4 dark:border-slate-700"><h3 className="text-base font-semibold">{actions[mode].title}</h3>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{actions[mode].description}</p></div>
        {(mode === 'invite' || mode === 'assign') && selectClinic}
        {(mode === 'invite' || mode === 'assign') && clinics?.length === 0 && <div className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-900">
          <p>Register a clinic before assigning a doctor to it.</p>
          <button type="button" className="mt-1 min-h-9 font-semibold text-blue-700 underline dark:text-blue-300" onClick={() => setMode('clinic')}>Go to clinic registration</button>
        </div>}
        {mode === 'clinic' && <div className="grid gap-3 sm:grid-cols-2 [&>label:nth-child(-n+2)]:sm:col-span-2"><Fields fields={clinicFields} value={clinic} onChange={setClinic}/></div>}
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
    <div className={card+' space-y-4'}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h3 className="text-base font-semibold">Doctor invitations</h3>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-300">Find an invitation and follow its progress.</p></div>
        <button type="button" className={adminButton} disabled={busy || reading} onClick={() => {setReading(true); load();}}><RefreshCw size={14} aria-hidden="true"/>Refresh status</button>
      </div>
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto]">
        <label className="relative block">
          <span className="sr-only">Search doctor invitations</span>
          <Search size={17} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"/>
          <input type="search" value={invitationSearch} onChange={event => {setInvitationSearch(event.target.value); setInvitationPage(1);}}
            placeholder="Search name, email or clinic" className={adminInput+' w-full pl-10'}/>
        </label>
        <label><span className="sr-only">Filter invitations by status</span>
          <select value={invitationStatus} onChange={event => {setInvitationStatus(event.target.value); setInvitationPage(1);}} className={adminInput+' w-full sm:w-auto'}>
            <option value="all">All statuses</option><option value="attention">Needs attention</option>
            <option value="pending">Waiting for setup</option><option value="awaiting-approval">Awaiting review</option>
            <option value="active">Approved</option><option value="revoked">Cancelled</option><option value="expired">Expired</option>
          </select>
        </label>
      </div>
      {reading && <p role="status" className="text-sm text-slate-600 dark:text-slate-300">Checking invitation status…</p>}
      {!reading && !invitations.length && !readErrors.includes('Invitation status') && <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-300">No doctor invitations yet.</p>}
      {!reading && invitations.length > 0 && filteredInvitations.length === 0 && <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-300">No invitations match your search or status. Try another filter.</p>}
      {visibleInvitations.map(row => <article key={row.id} className="space-y-2 rounded-xl border border-slate-200 p-4 text-sm dark:border-slate-700">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <p className="font-semibold">{row.name}</p>
          <StatusPill tone={statusTone(row.state)}>{stateLabel[row.state] || 'Review needed'}</StatusPill>
        </div>
        <p className="break-words text-slate-700 dark:text-slate-200">{row.email} · {row.clinic}</p>
        <p className="text-xs text-slate-600 dark:text-slate-300">{deliveryLabel[row.deliveryState] || 'Email status unavailable'}</p>
        {row.state === 'awaiting-approval' && <p>Specialty {row.specialty} · PRC number {row.prcNumber}{row.ptrNumber ? ` · PTR number ${row.ptrNumber}` : ''}{row.phone ? ` · Mobile ${row.phone}` : ''} · Signature {row.signatureProvided ? 'provided' : 'to be added later'}</p>}
        {row.state === 'awaiting-approval' && row.practiceAddress && <p>Practice address {row.practiceAddress} · Contact {row.practiceContact}</p>}
        <div className="flex flex-wrap gap-2">
          {[[row.state === 'awaiting-approval', 'approve', 'Approve verified doctor'], [row.canResend, 'resend', 'Resend invitation'],
            [row.canRevoke, 'revoke', 'Cancel invitation']].map(([enabled, action, label]) => enabled &&
              <button key={action} type="button" disabled={busy} className={action === 'approve' ? submitClass+' min-h-10 text-xs' : action === 'revoke' ? adminButton+' text-rose-600 dark:text-rose-300' : adminButton} onClick={() => perform(async () => {
                const saved = await FrontendAPI.manageDoctorInvitation(row.id, {action, expectedRevision: row.revision});
                if (live.current && saved?.id === row.id) setInvitations(previous => previous.map(item => item.id === row.id ? saved : item));
                if (action === 'revoke') request.current = null;
                return action === 'approve' ? 'Doctor access approved.' : action === 'revoke' ? 'Invitation cancelled.' : 'Delivery updated. Check the invitation status.';
              })}>{label}</button>)}
        </div>
      </article>)}
      {filteredInvitations.length > 0 && <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300">
        <span aria-live="polite">Showing {(currentPage-1)*5+1}–{Math.min(currentPage*5, filteredInvitations.length)} of {filteredInvitations.length} invitations</span>
        <div className="flex items-center gap-2"><button type="button" className={adminButton} disabled={currentPage === 1} onClick={() => setInvitationPage(currentPage-1)} aria-label="Previous invitation page"><ChevronLeft size={15} aria-hidden="true"/>Previous</button>
          <span>Page {currentPage} of {pageCount}</span><button type="button" className={adminButton} disabled={currentPage === pageCount} onClick={() => setInvitationPage(currentPage+1)} aria-label="Next invitation page">Next<ChevronRight size={15} aria-hidden="true"/></button></div>
      </div>}
    </div>
    </div>
  </section>;
}
