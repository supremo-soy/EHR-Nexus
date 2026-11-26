import LoadingRows from '../ui/LoadingRows';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, HeartPulse, LoaderCircle, Phone, RefreshCw, Save, ShieldCheck, UserRound } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import { clinicToday } from '../../utils/appointmentPresentation';
import { patientName } from '../../utils/patientDirectory';
import { CIVIL_STATUSES, civilStatusOf } from '../../utils/patientRegistration';
import { settingInput, settingButton } from './CommonSettingsPanes';

const box = 'rounded-2xl border border-slate-200 p-4 sm:p-5 dark:border-slate-700';
const note = 'mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400';
function initialDraft(details) {
  const contact = details.emergencyContact;
  return { dob: details.dob || '', sexAtBirth: details.sexAtBirth || 'unknown', civilStatus: civilStatusOf(details.civilStatus), occupation: details.occupation || '', address: details.address || '',
    emergencyContact: { name: typeof contact?.name === 'string' ? contact.name : '', phone: typeof contact?.phone === 'string' ? contact.phone : '', relationship: typeof contact?.relationship === 'string' ? contact.relationship : '' } };
}
function checkDetails(value) {
  if (!value || typeof value.version !== 'string' || !value.health) throw new Error('Patient details could not be read. Please reload.');
  return value;
}
function recordedList(value) {
  const rows = Array.isArray(value) ? value : typeof value === 'string' ? value.split(',') : [];
  return rows.filter(item => typeof item === 'string' && item.trim()).join(', ');
}

export default function PatientDetailsPane({ busy, run, onReload }) {
  const { currentUser, setUserProfile } = useAuth();
  const [details, setDetails] = useState(null);
  const [draft, setDraft] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const active = useRef(false);
  const sequence = useRef(0);
  const load = useCallback(async () => {
    const generation = ++sequence.current;
    setLoading(true); setError('');
    try {
      const value = checkDetails(await FrontendAPI.getPatientSettings());
      if (active.current && sequence.current === generation) { setDetails(value); setDraft(initialDraft(value)); }
    } catch (cause) { if (active.current && sequence.current === generation) setError(cause.message || 'Patient details unavailable. Please reload.'); }
    finally { if (active.current && sequence.current === generation) setLoading(false); }
  }, []);
  useEffect(() => { const pending = sequence; active.current = true; load(); return () => { active.current = false; pending.current++; }; }, [load, currentUser?.uid]);
  if (loading) return <><p role="status" className="flex items-center gap-2 py-8 text-sm text-slate-500 dark:text-slate-400"><LoaderCircle size={17} className="motion-safe:animate-spin" aria-hidden="true" />Loading patient details...</p><LoadingRows /></>;
  if (error) return <div role="alert" className="rounded-xl bg-slate-100 p-4 text-sm text-slate-800 dark:bg-slate-800 dark:text-slate-200"><p className="flex items-start gap-2"><AlertCircle size={17} className="shrink-0" aria-hidden="true" />{error}</p><button type="button" onClick={() => { onReload?.(); load(); }} className="mt-3 font-semibold underline">Reload patient details</button></div>;
  if (!details || !draft) return null;
  const baseline = initialDraft(details);
  const changes = Object.fromEntries(Object.keys(draft).filter(key => JSON.stringify(draft[key]) !== JSON.stringify(baseline[key])).map(key => [key, key === 'dob' ? draft[key] || null : draft[key]]));
  const dirty = Boolean(Object.keys(changes).length);
  const health = details.health;
  const allergies = recordedList(health.allergies) || recordedList(Array.isArray(health.allergyDetails) ? health.allergyDetails.map(item => item?.substance) : []);
  const allergyLabel = allergies || (health.allergyStatus === 'none-known' ? 'No known allergies recorded' : 'Allergy status not recorded');
  const registeredName = patientName({ name: details.registeredName });
  const save = event => {
    event.preventDefault();
    if (busy || !dirty) return;
    run(async () => {
      const response = await FrontendAPI.savePatientSettings({ ...changes, expectedVersion: details.version });
      const value = checkDetails(response.details);
      if (!active.current) return;
      setDetails(value); setDraft(initialDraft(value));
      setUserProfile?.(previous => ({ ...previous, dob: value.dob, birthdate: value.dob, sexAtBirth: value.sexAtBirth, address: value.address, emergencyContact: value.emergencyContact }));
    });
  };
  return <div className="space-y-5">
    <div><div className="flex flex-wrap items-center justify-between gap-3"><h3 className="text-base font-semibold">Patient details</h3><button type="button" disabled={busy} aria-label="Reload patient details" onClick={() => { onReload?.(); load(); }} className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 disabled:opacity-50 dark:text-blue-300"><RefreshCw size={13} aria-hidden="true" />Reload record</button></div><p className={note}>Your personal information and emergency contact for the clinic record.</p></div>
    <div className="flex items-start gap-3 rounded-xl border border-blue-100 bg-blue-50/60 p-4 dark:border-blue-800 dark:bg-blue-900/15"><UserRound size={20} className="mt-0.5 shrink-0 text-blue-600 dark:text-blue-300" aria-hidden="true" /><div className="min-w-0"><p className="text-[11px] font-medium text-blue-700 dark:text-blue-300">Registered patient name</p><p className="mt-1 break-words text-sm font-semibold">{registeredName}</p><p className={note}>Contact the clinic to correct your registered name. Changing your display name above does not rename your clinical record.</p></div></div>
    <form onSubmit={save} className="space-y-4">
      <fieldset disabled={busy} className="space-y-4">
        <section className={box}><h4 className="mb-4 text-sm font-semibold">Personal information</h4><div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-xs font-semibold">Date of birth<input aria-label="Date of birth" type="date" autoComplete="bday" max={clinicToday()} value={draft.dob} onChange={event => setDraft({ ...draft, dob: event.target.value })} className={settingInput + ' min-w-0'} /><span className={note}>Optional if not yet recorded.</span></label>
          <label className="block text-xs font-semibold">Sex assigned at birth<select aria-label="Sex assigned at birth" value={draft.sexAtBirth} onChange={event => setDraft({ ...draft, sexAtBirth: event.target.value })} className={settingInput}><option value="unknown">Not recorded</option><option value="male">Male</option><option value="female">Female</option><option value="other">Other</option></select><span className={note}>Used where relevant in clinical records.</span></label>
          <label className="block text-xs font-semibold">Civil status <span className="font-normal text-slate-500">(optional)</span><select aria-label="Civil status" value={draft.civilStatus} onChange={event => setDraft({ ...draft, civilStatus: event.target.value })} className={settingInput}>{CIVIL_STATUSES.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select></label>
          <label className="block text-xs font-semibold">Occupation <span className="font-normal text-slate-500">(optional)</span><input aria-label="Occupation" type="text" autoComplete="organization-title" maxLength={100} value={draft.occupation} onChange={event => setDraft({ ...draft, occupation: event.target.value })} className={settingInput} /></label>
          <label className="block text-xs font-semibold sm:col-span-2">Address <span className="font-normal text-slate-500">(optional)</span><textarea aria-label="Address" autoComplete="street-address" maxLength={500} rows={2} value={draft.address} onChange={event => setDraft({ ...draft, address: event.target.value })} className={settingInput} /></label>
        </div></section>
        <section className={box}><h4 className="flex items-center gap-2 text-sm font-semibold"><Phone size={16} className="text-teal-600 dark:text-teal-300" aria-hidden="true" />Emergency contact <span className="ml-auto text-[10px] font-normal text-slate-500 dark:text-slate-400">Optional</span></h4><p className={note}>Someone the clinic can contact if help is needed. Add both their name and phone number.</p>
          {details.emergencyContact && typeof details.emergencyContact !== 'object' && <p className="mt-3 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-900/30">Previously recorded contact: {String(details.emergencyContact)}. Entering a new contact replaces this entry.</p>}
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {[['name','Contact name',150,'text'],['phone','Contact phone',40,'tel'],['relationship','Relationship',60,'text']].map(([key,label,maxLength,type]) => <label key={key} className={'block text-xs font-semibold ' + (key === 'name' ? 'sm:col-span-2' : '')}>{label}<input aria-label={label} type={type} autoComplete="off" maxLength={maxLength} required={key !== 'relationship' && Object.values(draft.emergencyContact).some(Boolean)} value={draft.emergencyContact[key]} onChange={event => setDraft({ ...draft, emergencyContact: { ...draft.emergencyContact, [key]: event.target.value } })} className={settingInput} /></label>)}
          </div>
          {details.guardianName && <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">Recorded parent / guardian: {details.guardianName}</p>}
        </section>
        <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-[11px] text-slate-500 dark:text-slate-400">{dirty ? 'You have unsaved patient details.' : 'Your saved patient details.'}</p><button type="submit" disabled={!dirty} className={settingButton}>{busy ? <LoaderCircle size={15} className="motion-safe:animate-spin" aria-hidden="true" /> : <Save size={15} aria-hidden="true" />}{busy ? 'Saving...' : 'Save patient details'}</button></div>
      </fieldset>
    </form>
    <details className={box}><summary className="cursor-pointer text-sm font-semibold"><HeartPulse size={17} className="mr-2 inline text-rose-500 dark:text-rose-300" aria-hidden="true" />Recorded health information</summary><p className="mt-3 flex items-start gap-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400"><ShieldCheck size={16} className="shrink-0" aria-hidden="true" />Review the information in your clinic record. Tell your care team about corrections or changes.</p><dl className="mt-4 space-y-4 text-sm">{[['Allergies',allergyLabel],['Chronic conditions',recordedList(health.chronicConditions ?? health.chronicDiseases) || 'Not recorded'],['Blood type',health.bloodType || 'Not recorded'],['Pregnancy status',health.isPregnant === true ? 'Recorded as pregnant' : health.isPregnant === false ? 'Recorded as not pregnant' : 'Not recorded']].map(([label,value]) => <div key={label}><dt className="text-xs text-slate-500 dark:text-slate-400">{label}</dt><dd className="mt-1 break-words font-medium">{value}</dd></div>)}</dl></details>
  </div>;
}
