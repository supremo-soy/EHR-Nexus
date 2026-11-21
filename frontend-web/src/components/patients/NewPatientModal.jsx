import { useEffect, useId, useRef, useState } from 'react';
import { AlertCircle, Check, ChevronDown, HeartHandshake, LoaderCircle, MapPin, Phone, ShieldCheck, UserPlus, UserRound } from 'lucide-react';
import Modal from '../ui/Modal';
import PatientPortalInvitation from './PatientPortalInvitation';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../ui/ToastProvider';
import { FrontendAPI } from '../../services/api';
import { clinicToday } from '../../utils/appointmentPresentation';
import { CIVIL_STATUSES, SEX_CHOICES, cleanRegistrationText, confirmedRegistration, emptyRegistration, registrationAge, registrationErrors, registrationName, registrationPayload } from '../../utils/patientRegistration';

const muted = 'text-slate-500 dark:text-slate-400';
const input = 'mt-2 block min-h-11 w-full min-w-0 rounded-xl border bg-white px-3 py-2.5 text-sm text-slate-900 outline-hidden transition-colors focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:opacity-60 dark:bg-slate-900 dark:text-slate-100';
const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';
function Section({ icon: Icon, title, description, children }) {
  return <section className="space-y-4"><div className="flex items-start gap-2.5"><Icon size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-blue-300" aria-hidden="true" /><div><h3 className="text-sm font-semibold">{title}</h3>{description && <p className={`mt-1 text-xs leading-relaxed ${muted}`}>{description}</p>}</div></div>{children}</section>;
}
function OptionalSection({ icon: Icon, title, filled, open, children }) {
  return <details open={open || undefined} className="group rounded-xl border border-slate-200 dark:border-slate-600"><summary className="flex min-h-14 cursor-pointer list-none items-center gap-2.5 px-4 py-3 text-sm font-semibold [&::-webkit-details-marker]:hidden"><Icon size={17} className="shrink-0 text-blue-600 dark:text-blue-300" aria-hidden="true" /><span className="flex-1">{title}<span className={`ml-2 text-[11px] font-normal ${muted}`}>Optional</span></span>{filled && <Check size={14} className="text-emerald-600" aria-label="Details entered" />}<ChevronDown size={16} className="shrink-0 text-slate-400 transition-transform group-open:rotate-180" aria-hidden="true" /></summary><div className="space-y-4 border-t border-slate-100 p-4 dark:border-slate-700">{children}</div></details>;
}
export default function NewPatientModal({ isOpen, ...props }) {
  const { currentUser, userRole } = useAuth();
  return isOpen ? <RegistrationForm key={`${currentUser?.uid}:${userRole}`} {...props} /> : null;
}
function RegistrationForm({ onClose, onPatientCreated }) {
  const { addToast } = useToast();
  const { userRole, userProfile } = useAuth();
  const [form, setForm] = useState(emptyRegistration), [errors, setErrors] = useState({}), [error, setError] = useState('');
  const [busy, setBusy] = useState(''), [uncertain, setUncertain] = useState(false), [expanded, setExpanded] = useState({});
  const [registered, setRegistered] = useState(null);
  const prefix = useId(), formRef = useRef(null), active = useRef(false), locked = useRef(false), requestId = useRef(null), attempt = useRef(null);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  const finish = (patient, invitationStatus) => {
    if (!active.current) return;
    addToast('Patient registered successfully.', 'success');
    onPatientCreated?.(patient);
    if (invitationStatus === 'sent') addToast('Patient portal invitation sent.', 'success');
    if (invitationStatus === 'clinic-link-sent') addToast('Clinic link sent. Verify the patient’s identity so they can accept.', 'success');
    if (patient.email && invitationStatus !== 'sent') setRegistered(patient);
    else onClose();
  };
  const close = () => { if (!locked.current) onClose(); };
  const check = async () => {
    if (locked.current || !attempt.current) return;
    locked.current = true; setBusy('checking'); setError('');
    try { const patient = await FrontendAPI.getPatient(attempt.current.id); finish(confirmedRegistration(patient, attempt.current)); }
    catch (cause) { if (active.current) setError(cause.status === 404 ? 'Registration is not confirmed yet. You can safely retry the same registration below.' : cause.message || 'Unable to check registration status. Try checking again.'); }
    finally { locked.current = false; if (active.current) setBusy(''); }
  };
  const send = async payload => {
    if (locked.current) return;
    locked.current = true; setBusy('saving'); setError('');
    try {
      let patient, invitationStatus;
      try {
        const result = await FrontendAPI.createPatient(payload);
        if (result?.status !== 'success') throw new Error('Registration could not be confirmed.');
        patient = confirmedRegistration(result.patient, payload);
        invitationStatus = result.invitationStatus;
      } catch (cause) {
        if (cause.status !== 409 || cause.code === 'DUPLICATE_PATIENT') throw cause;
        // A retry uses the same record ID. A prior successful create returns 409.
        try { patient = confirmedRegistration(await FrontendAPI.getPatient(payload.id), payload); }
        catch (lookupError) { throw Object.assign(new Error(lookupError.message || 'Check registration status before trying again.'), { status: 0 }); }
      }
      finish(patient, invitationStatus);
    } catch (cause) {
      if (active.current) {
        const unknown = !cause.status || cause.status === 408 || cause.status >= 500;
        setUncertain(unknown);
        setError(unknown ? 'The registration result is not confirmed. Check its status or safely retry the same registration.' : cause.message || 'Patient registration failed. Check the details and try again.');
      }
    } finally { locked.current = false; if (active.current) setBusy(''); }
  };
  const submit = event => {
    event.preventDefault(); if (locked.current || uncertain) return;
    const issues = registrationErrors(form); setErrors(issues); setError('');
    if (Object.keys(issues).length) {
      const emergency = ['emergencyName', 'emergencyPhone', 'relationship'].some(key => issues[key]);
      setExpanded(old => ({ ...old, guardian: Boolean(issues.guardian || issues.guardianPhone), emergency, insurance: Boolean(issues.provider || issues.policy) }));
      setError('Check the highlighted fields before registering.');
      // Wait for optional sections to open before moving focus to an invalid field.
      requestAnimationFrame(() => { if (active.current) formRef.current?.querySelector(`[name="${Object.keys(issues)[0]}"]`)?.focus(); });
      return;
    }
    requestId.current ||= `registration-${crypto.randomUUID()}`;
    attempt.current = registrationPayload(form, requestId.current);
    send(attempt.current);
  };
  const change = (key, value) => { setForm(old => ({ ...old, [key]: value })); setErrors(old => ({ ...old, [key]: undefined })); setError(''); };
  const field = (key, label, options = {}) => {
    const id = `${prefix}-${key}`, issue = errors[key], hintId = options.hint ? `${id}-hint` : undefined;
    const props = { id, name: key, 'aria-label': label, value: form[key], onChange: event => change(key, event.target.value), 'aria-invalid': Boolean(issue), 'aria-describedby': [hintId, issue ? `${id}-error` : null].filter(Boolean).join(' ') || undefined, className: `${input} ${issue ? 'border-rose-400 dark:border-rose-500' : 'border-slate-200 dark:border-slate-600'}` };
    return <label className={`block min-w-0 text-xs font-semibold ${options.wide ? 'sm:col-span-2' : ''}`} htmlFor={id}>{label}{options.required ? <span className="ml-1 text-blue-600 dark:text-blue-300" aria-hidden="true">*</span> : <span className={options.hideOptional ? 'sr-only' : `ml-1.5 text-[10px] font-normal ${muted}`}>Optional</span>}
      {options.select ? <select {...props}>{options.select.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select> : options.multiline ? <textarea {...props} maxLength={options.maxLength || 500} rows={2} autoComplete="off" placeholder={options.placeholder} /> : <input {...props} required={options.required} type={options.type || 'text'} max={options.type === 'date' ? clinicToday() : undefined} maxLength={options.maxLength || 100} inputMode={options.inputMode || (options.type === 'tel' ? 'tel' : undefined)} autoComplete="off" autoCapitalize={['firstName', 'middleName', 'lastName'].includes(key) ? 'words' : 'none'} spellCheck={false} placeholder={options.placeholder} />}
      {options.hint && <span id={hintId} className={`mt-1.5 block text-[11px] font-normal leading-relaxed ${muted}`}>{options.hint}</span>}{issue && <span id={`${id}-error`} className="mt-1.5 block text-xs font-medium text-rose-700 dark:text-rose-300">{issue}</span>}
    </label>;
  };
  const fullName = registrationName(registrationPayload(form, 'preview'));
  const hasEmergencyContact = form.noPhone || [form.emergencyName, form.emergencyPhone, form.relationship].some(value => cleanRegistrationText(value));
  const age = registrationAge(form), minor = age !== null && age < 18;
  const toggle = (key, label, hint) => <label className="mt-1 flex min-h-12 cursor-pointer items-start gap-3 py-1 text-sm"><input type="checkbox" name={key} aria-label={label} checked={form[key] === true} onChange={event => change(key, event.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-blue-600" /><span>{label}{hint && <span className={`block text-xs ${muted}`}>{hint}</span>}</span></label>;
  if(registered)return <Modal isOpen onClose={close} title="Patient registered" width="max-w-2xl"><div className="space-y-4 p-6"><p className="font-semibold">The patient record is saved. Check the invitation status below.</p><PatientPortalInvitation key={registered.id} patient={registered}/><button type="button" className={quiet} onClick={close}>Done</button></div></Modal>;
  return <Modal isOpen onClose={close} title="Register new patient" width="max-w-2xl" bodyClassName="flex min-h-0 flex-col overflow-hidden">
    <form ref={formRef} onSubmit={submit} noValidate className="flex min-h-0 flex-col">
      <div className="space-y-5 overflow-y-auto px-5 py-5 sm:px-6">
        <div className="flex items-start gap-3"><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><UserPlus size={21} /></span><div><p className="text-sm font-semibold">Start with the patient’s details</p><p className={`mt-1 text-xs leading-relaxed ${muted}`}>Create a record for appointments and consultations. Fields marked * are required. Use the “unknown” and “no phone” options when the patient can’t provide a detail.</p>{userRole === 'Secretary' && <p className="mt-2 text-xs text-blue-700 dark:text-blue-300">Clinic: {userProfile?.clinic || 'Your assigned clinic'} · Assigned automatically</p>}</div></div>
        {error && <div role="alert" className={`rounded-xl border p-3 text-sm ${uncertain ? 'border-slate-300 bg-slate-50 text-slate-800 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200' : 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-700 dark:bg-rose-900/30 dark:text-rose-200'}`}><p className="flex items-start gap-2"><AlertCircle size={17} className="mt-0.5 shrink-0" /><span>{error}</span></p></div>}
        {uncertain && <section aria-label="Registration recovery" className="rounded-xl border border-slate-300 p-4 dark:border-slate-600"><p className={`text-xs leading-relaxed ${muted}`}>Your entries are kept. Check whether this patient was saved, or safely retry this submission. If you close this form, check the patient directory before starting another registration.</p><div className="mt-3 flex flex-wrap gap-2"><button type="button" className={quiet} disabled={Boolean(busy)} onClick={check}>{busy === 'checking' && <LoaderCircle size={15} className="motion-safe:animate-spin" />}Check registration status</button><button type="button" className="min-h-11 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50" disabled={Boolean(busy)} onClick={() => send(attempt.current)}>Retry registration</button></div></section>}
        <fieldset disabled={Boolean(busy) || uncertain} className="space-y-5">
          <Section icon={UserRound} title="Patient information"><div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_76px]">
            {field('firstName', 'First name', { required: true, placeholder: 'First name' })}{field('middleName', 'Middle name', { hideOptional: true, placeholder: 'Middle name' })}{field('lastName', 'Last name', { required: true, placeholder: 'Last name' })}{field('suffix', 'Suffix', { hideOptional: true, maxLength: 25, placeholder: 'Jr., III' })}
          </div><div className="grid gap-4 sm:grid-cols-2">
            <div className="min-w-0">{form.dobUnknown ? field('estimatedAge', 'Estimated age (years)', { required: true, maxLength: 3, inputMode: 'numeric', placeholder: 'e.g. 45', hint: 'Recorded as an estimate. Update it when the birth date is known.' }) : field('dob', 'Date of birth', { required: true, type: 'date', hint: 'Age is calculated from this date.' })}
              {toggle('dobUnknown', 'Birth date unknown', 'Use an estimated age instead.')}</div>
            {field('gender', 'Sex', { required: true, select: SEX_CHOICES, hint: 'Used for lab ranges, pregnancy checks and risk calculators. Choose Not disclosed if the patient prefers not to say.' })}
            {field('civilStatus', 'Civil status', { select: CIVIL_STATUSES })}{field('occupation', 'Occupation', { maxLength: 100, placeholder: 'e.g. Teacher, driver, student' })}
          </div></Section>
          <div className="border-t border-slate-100 pt-5 dark:border-slate-700"><Section icon={Phone} title="Contact details" description="Use a reachable contact number, including a parent or guardian’s number when appropriate."><div className="grid gap-4 sm:grid-cols-2"><div className="min-w-0">{form.noPhone ? <p className={`rounded-xl border border-slate-200 p-3 text-xs leading-relaxed dark:border-slate-600 ${muted}`}>No patient phone. Add an emergency contact below so the clinic can reach someone.</p> : field('phone', 'Phone number', { required: true, type: 'tel', maxLength: 40, placeholder: 'e.g. 0917 123 4567', hint: 'Local or international format.' })}
              {toggle('noPhone', 'No phone', 'The patient has no phone. An emergency contact becomes required.')}</div>{field('email', 'Patient email address', { type: 'email', maxLength: 254, placeholder: 'e.g. patient@example.com', hint: 'Optional. Needed only for patient portal access: use the patient’s own email, and saving sends their portal invitation automatically.' })}</div>
            <div className="grid gap-4 sm:grid-cols-2">{field('city', 'City / municipality', { required: true, maxLength: 100, placeholder: 'e.g. Quezon City', hint: 'Add the province if needed.' })}{field('address', 'Street and barangay', { maxLength: 400, placeholder: 'House no., street, barangay' })}</div></Section></div>
          <div className="space-y-3">
            {minor ? <section className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-600"><p className="flex items-center gap-2 text-sm font-semibold"><MapPin size={17} className="shrink-0 text-blue-600 dark:text-blue-300" aria-hidden="true" />Parent / guardian</p><p className={`text-xs ${muted}`}>Required because the patient is under 18.</p><div className="grid gap-4 sm:grid-cols-2">{field('guardian', 'Parent / guardian name', { required: true, maxLength: 150, placeholder: 'Full name' })}{field('guardianPhone', 'Parent / guardian phone', { type: 'tel', maxLength: 40, placeholder: 'e.g. 0917 123 4567', hint: 'If different from the patient’s phone.' })}</div></section>
              : <OptionalSection icon={MapPin} title="Parent / guardian" filled={Boolean(cleanRegistrationText(form.guardian) || cleanRegistrationText(form.guardianPhone))} open={expanded.guardian}><div className="grid gap-4 sm:grid-cols-2">{field('guardian', 'Parent / guardian name', { maxLength: 150, placeholder: 'Full name, if applicable' })}{field('guardianPhone', 'Parent / guardian phone', { type: 'tel', maxLength: 40, placeholder: 'e.g. 0917 123 4567', hint: 'If different from the patient’s phone.' })}</div></OptionalSection>}
            <OptionalSection icon={HeartHandshake} title={form.noPhone ? 'Emergency contact (required)' : 'Emergency contact'} filled={Boolean(form.emergencyName || form.emergencyPhone)} open={expanded.emergency || form.noPhone}><p className={`text-xs ${muted}`}>If adding a contact, include both their name and phone number.</p>{field('emergencyName', 'Emergency contact name', { required: hasEmergencyContact, maxLength: 150, placeholder: 'Full name' })}<div className="grid gap-4 sm:grid-cols-2">{field('emergencyPhone', 'Emergency contact phone', { required: hasEmergencyContact, type: 'tel', maxLength: 40, placeholder: 'Contact number' })}{field('relationship', 'Relationship', { maxLength: 60, placeholder: 'e.g. Parent, spouse, sibling' })}</div></OptionalSection>
            <OptionalSection icon={ShieldCheck} title="Insurance details" filled={Boolean(form.provider || form.policy)} open={expanded.insurance}><div className="grid gap-4 sm:grid-cols-2">{field('provider', 'Insurance provider', { placeholder: 'Provider / HMO name' })}{field('policy', 'Policy / member number', { placeholder: 'Enter recorded number' })}</div></OptionalSection>
          </div>
          <label htmlFor={`${prefix}-privacyConsent`} className={`flex min-h-12 cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm ${errors.privacyConsent ? 'border-rose-400 dark:border-rose-500' : 'border-slate-200 dark:border-slate-600'}`}>
            <input id={`${prefix}-privacyConsent`} name="privacyConsent" type="checkbox" aria-label="Privacy consent" checked={form.privacyConsent === true} onChange={event => change('privacyConsent', event.target.checked)} aria-invalid={Boolean(errors.privacyConsent)} aria-describedby={`${prefix}-privacyConsent-hint`} className="mt-0.5 h-5 w-5 shrink-0 accent-blue-600" />
            <span className="min-w-0"><span className="font-semibold">Privacy consent<span className="ml-1 text-blue-600 dark:text-blue-300" aria-hidden="true">*</span></span>
              <span id={`${prefix}-privacyConsent-hint`} className={`mt-1 block text-xs leading-relaxed ${muted}`}>The patient (or their parent or guardian) was told how the clinic uses their information and agrees to have their personal and health details recorded for their care, as required by the Data Privacy Act (RA 10173).</span>
              {errors.privacyConsent && <span className="mt-1.5 block text-xs font-medium text-rose-700 dark:text-rose-300">{errors.privacyConsent}</span>}</span>
          </label>
        </fieldset>
      </div>
      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-white px-5 py-4 sm:px-6 dark:border-slate-600 dark:bg-slate-800"><div className="min-w-0 flex-1 basis-40"><p className={`text-[11px] ${muted}`}>Name on record</p><p className="mt-1 line-clamp-2 break-words text-sm font-semibold" title={fullName}>{fullName || 'New patient'}</p></div><div className="flex flex-wrap gap-2"><button type="button" disabled={Boolean(busy)} onClick={close} className={quiet}>{uncertain ? 'Close form' : 'Cancel'}</button><button type="submit" disabled={Boolean(busy) || uncertain} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50">{busy === 'saving' ? <LoaderCircle size={16} className="motion-safe:animate-spin" /> : <UserPlus size={16} />}{busy === 'saving' ? 'Registering…' : 'Register patient'}</button></div></footer>
    </form>
  </Modal>;
}
