import LoadingRows from '../ui/LoadingRows';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, Building2, CheckCircle2, FileBadge, LoaderCircle, PenLine, Plus, RefreshCw, Save, Stethoscope, Trash2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import { resolveApiBaseUrl } from '../../services/apiBaseUrl';
import SignaturePad from '../SignaturePad';
import { signingReadiness } from '../../utils/prescriberReadiness';
import { quietButton, settingButton, settingInput } from './CommonSettingsPanes';

const box = 'rounded-2xl border border-slate-200 p-4 sm:p-5 dark:border-slate-700';
const note = 'mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400';
const string = value => typeof value === 'string' ? value : '';
function initial(value) {
  return { ...Object.fromEntries(['specialty','credentials','license','extension','prcNumber','ptrNumber','signatureUrl'].map(key => [key, string(value[key])])),
    affiliations: value.affiliations.map(item => ({ ...(item.id ? {id:item.id} : {}), name:string(item.name), type:string(item.type) || 'Clinic', startTime:string(item.startTime), endTime:string(item.endTime) })) };
}
// Specialty and PRC number are required: activation asks for both, and they identify the prescriber
// on prescriptions and certificates. PTR is needed to sign prescriptions; it is renewed yearly, so a blank
// PTR does not block saving other details.
const PROFESSIONAL_FIELDS = [
  ['specialty', 'Specialty', 150, 'required', 'Printed on prescriptions and certificates.'],
  ['credentials', 'Credentials after your name', 60, 'optional', 'For example "MD, FPCP". Printed after your name; if blank, "MD" is printed.'],
  ['prcNumber', 'PRC number', 60, 'required', 'Needed to sign prescriptions and certificates.'],
  ['ptrNumber', 'PTR number', 60, 'needed to sign prescriptions', 'Printed on prescriptions. Update it every year when you renew.'],
  ['license', 'License / registration', 60, 'optional', 'Other registration, if any.'],
  ['extension', 'Clinic extension', 60, 'optional', ''],
];
function check(value) { if (!value || typeof value.version !== 'string' || !Array.isArray(value.affiliations)) throw new Error('Professional details could not be read. Please reload.'); return value; }
function signatureSource(value) {
  if (/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(value)) return value;
  const base = resolveApiBaseUrl(import.meta.env.VITE_API_URL, import.meta.env.DEV).replace(/\/api\/v1\/?$/, '');
  try { const api = new URL(base || '/', window.location.origin); const url = new URL(value, api); return value && url.origin === api.origin && /^\/uploads\//.test(url.pathname) ? url.href : ''; } catch { return ''; }
}
export default function DoctorDetailsPane({ busy, run, section = 'all', refreshKey = 0, onSaved }) {
  const { currentUser, setUserProfile } = useAuth();
  const [details, setDetails] = useState(null), [draft, setDraft] = useState(null), [loading, setLoading] = useState(true), [error, setError] = useState('');
  const [editingSignature, setEditingSignature] = useState(false), [validation, setValidation] = useState('');
  const active = useRef(false), sequence = useRef(0);
  const load = useCallback(async () => {
    const request = ++sequence.current; setLoading(true); setError(''); setValidation('');
    try { const value = check(await FrontendAPI.getDoctorSettings()); if (active.current && request === sequence.current) { setDetails(value); setDraft(initial(value)); setEditingSignature(false); } }
    catch (cause) { if (active.current && request === sequence.current) setError(cause.message || 'Professional profile unavailable.'); }
    finally { if (active.current && request === sequence.current) setLoading(false); }
  }, []);
  useEffect(() => { const pending = sequence; active.current = true; load(); return () => { active.current = false; pending.current++; }; }, [load, currentUser?.uid, refreshKey]);
  if (loading) return <><p role="status" className="flex items-center gap-2 py-6 text-xs text-slate-500"><LoaderCircle size={17} className="motion-safe:animate-spin" aria-hidden="true" />Loading professional profile...</p><LoadingRows /></>;
  if (error) return <div role="alert" className="rounded-xl bg-slate-50 p-4 text-sm text-slate-800 dark:bg-slate-900/20 dark:text-slate-200"><p>{error}</p><button type="button" className="mt-3 font-semibold underline" onClick={load}>Reload professional details</button></div>;
  if (!draft || !details) return null;
  const baseline = initial(details);
  const owned = key => section === 'all' || (section === 'clinic') === (key === 'affiliations');
  const changes = Object.fromEntries(Object.keys(draft).filter(key => owned(key) && JSON.stringify(draft[key]) !== JSON.stringify(baseline[key])).map(key => [key, draft[key]]));
  const dirty = Object.keys(changes).length > 0;
  const source = signatureSource(draft.signatureUrl);
  const set = (key, value) => setDraft(previous => ({ ...previous, [key]:value }));
  const affiliation = (index, key, value) => set('affiliations', draft.affiliations.map((item, i) => i === index ? {...item, [key]:value} : item));
  const save = event => {
    event.preventDefault(); setValidation('');
    if (section !== 'clinic') {
      const blank = PROFESSIONAL_FIELDS.filter(([key, , , rule]) => rule === 'required' && !draft[key].trim()).map(([, label]) => label);
      if (blank.length) { setValidation(`Enter your ${blank.join(' and ')}. ${blank.length > 1 ? 'They appear' : 'It appears'} on your prescriptions and certificates.`); return; }
    }
    for (const item of draft.affiliations) {
      if (!item.name.trim()) { setValidation('Enter a clinic or hospital name for each affiliation.'); return; }
      if ((item.startTime || item.endTime) && (!item.startTime || !item.endTime || item.startTime >= item.endTime)) { setValidation('Add a start time before the end time, or leave both hours empty.'); return; }
    }
    run(async () => {
      const result = await FrontendAPI.saveDoctorSettings({ ...changes, expectedVersion:details.version });
      const value = check(result.details);
      if (!active.current) return;
      setDetails(value); setDraft(initial(value));
      setUserProfile?.(previous => ({...previous, ...Object.fromEntries(Object.keys(baseline).map(key => [key,value[key]]))}));
      onSaved?.();
    });
  };
  return <form onSubmit={save} className="space-y-5">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="flex items-center gap-2 text-base font-semibold">{section === 'clinic' ? <Building2 size={18} className="text-blue-600 dark:text-blue-300" aria-hidden="true" /> : <Stethoscope size={18} className="text-blue-600 dark:text-blue-300" aria-hidden="true" />}{section === 'clinic' ? 'Practice locations' : 'Professional profile'}</h3><p className={note}>{section === 'clinic' ? 'Where you see patients and your hours at each location.' : 'Details used for future prescriptions and clinic documents.'}</p></div><button type="button" className={quietButton} disabled={busy} onClick={load}><RefreshCw size={14} aria-hidden="true" />Reload details</button></div>
    {validation && <p role="alert" className="flex items-start gap-2 rounded-xl bg-slate-50 p-3 text-xs text-slate-800 dark:bg-slate-900/20 dark:text-slate-200"><AlertCircle size={15} className="shrink-0" aria-hidden="true" />{validation}</p>}
    <fieldset disabled={busy} className="space-y-5">
      {section !== 'clinic' && <>
      <section className={box}><h4 className="mb-4 flex items-center gap-2 text-sm font-semibold"><FileBadge size={17} className="text-blue-500" aria-hidden="true" />Practice &amp; registration</h4>{(() => { const missing = signingReadiness(details); return <p role="status" className={'mb-4 flex items-start gap-2 rounded-xl p-3 text-xs ' + (missing.length ? 'bg-rose-50 text-rose-800 dark:bg-rose-900/20 dark:text-rose-200' : 'bg-emerald-50 text-emerald-800 dark:bg-emerald-900/20 dark:text-emerald-200')}>{missing.length ? <AlertCircle size={15} className="mt-0.5 shrink-0" aria-hidden="true" /> : <CheckCircle2 size={15} className="mt-0.5 shrink-0" aria-hidden="true" />}<span>{missing.length ? `Not ready to sign: add your ${missing.join(' and ')} to sign prescriptions and certificates.` : 'Ready to sign prescriptions and certificates.'}</span></p>; })()}<div className="grid gap-4 sm:grid-cols-2">{PROFESSIONAL_FIELDS.map(([key,label,maximum,rule,hint]) => <label key={key} className="text-xs font-semibold">{label}{rule === 'required' ? <span className="ml-1 text-blue-600 dark:text-blue-300" aria-hidden="true">*</span> : <span className="ml-1 font-normal text-slate-400">({rule})</span>}<input aria-label={label} required={rule === 'required'} aria-required={rule === 'required'} readOnly={key === 'prcNumber' && details.prcReviewed} value={draft[key]} onChange={event => set(key,event.target.value)} className={settingInput} maxLength={maximum} placeholder="Not recorded" />{hint && <span className={note + ' font-normal'}>{hint}</span>}</label>)}</div></section>
      <section className={box}><div className="flex flex-wrap items-start justify-between gap-3"><div><h4 className="flex items-center gap-2 text-sm font-semibold"><PenLine size={17} className="text-teal-600 dark:text-teal-300" aria-hidden="true" />Document signature</h4><p className={note}>Draw or upload your signature. Save professional details to apply it.</p></div><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-medium text-slate-500 dark:bg-slate-700 dark:text-slate-300">{draft.signatureUrl !== baseline.signatureUrl ? 'Unsaved change' : draft.signatureUrl ? 'Signature on file' : 'Not added'}</span></div>
        {!editingSignature && <div className="mt-4 flex min-h-28 items-center justify-center overflow-hidden rounded-xl border border-dashed border-slate-300 bg-white p-4" style={{backgroundColor: '#fff'}}>{source ? <img key={source} alt="Your document signature" src={source} className="max-h-24 max-w-full object-contain" /> : <p className="text-xs text-slate-500">{draft.signatureUrl ? 'Signature preview unavailable. Your saved signature is retained.' : 'No signature added yet.'}</p>}</div>}
        {editingSignature ? <div className="mt-4 [&_canvas]:bg-white"><SignaturePad saveLabel="Use signature" existingUrl={source || null} onCancel={() => setEditingSignature(false)} onSave={data => { if (typeof data !== 'string' || !/^data:image\/(png|jpeg|webp);base64,/.test(data) || data.length > 2800000) { setValidation('Draw or choose a signature image of 2 MB or smaller.'); return; } set('signatureUrl',data); setEditingSignature(false); setValidation(''); }} /></div> : <button type="button" className={quietButton + ' mt-3'} onClick={() => setEditingSignature(true)}><PenLine size={14} aria-hidden="true" />{draft.signatureUrl ? 'Update signature' : 'Add signature'}</button>}
      </section>
      </>}
      {section !== 'profile' && <>
      <section className={box}><div className="flex flex-wrap items-start justify-between gap-3"><div><h4 className="flex items-center gap-2 text-sm font-semibold"><Building2 size={17} className="text-violet-500" aria-hidden="true" />Clinic &amp; hospital affiliations</h4><p className={note}>{details.clinicsManagedByAdmin ? 'Your administrator manages clinic affiliations. You can update the hours for each location.' : 'Optional practice locations. Enter hours only when applicable.'}</p></div><button type="button" className={quietButton} disabled={details.clinicsManagedByAdmin || draft.affiliations.length >= 20} onClick={() => set('affiliations',[...draft.affiliations,{id:crypto.randomUUID(),name:'',type:'Clinic',startTime:'',endTime:''}])}><Plus size={14} aria-hidden="true" />Add affiliation</button></div>
        {draft.affiliations.length === 0 ? <p className="mt-4 rounded-xl bg-slate-50 p-4 text-xs text-slate-500 dark:bg-slate-900/40">No affiliations added. Add a practice location when needed.</p> : <div className="mt-4 space-y-3">{draft.affiliations.map((item,index) => <div key={item.id || index} className="rounded-xl border border-slate-200 p-3 dark:border-slate-600"><div className="mb-3 flex items-center justify-between"><h5 className="text-xs font-semibold">Practice location {index+1}</h5><button type="button" className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-900/20" aria-label={'Remove affiliation '+(index+1)} disabled={details.clinicsManagedByAdmin} onClick={() => set('affiliations',draft.affiliations.filter((_,i)=>i!==index))}><Trash2 size={15} aria-hidden="true" /></button></div><div className="grid gap-3 sm:grid-cols-2"><label className="text-xs">Clinic / hospital name<input aria-label={'Affiliation name '+(index+1)} readOnly={details.clinicsManagedByAdmin} className={settingInput} value={item.name} maxLength={150} required onChange={event=>affiliation(index,'name',event.target.value)} /></label><label className="text-xs">Type<select aria-label={'Affiliation type '+(index+1)} disabled={details.clinicsManagedByAdmin} className={settingInput} value={item.type} onChange={event=>affiliation(index,'type',event.target.value)}><option>Clinic</option><option>Hospital</option></select></label><label className="text-xs">Start time (optional)<input aria-label={'Affiliation start '+(index+1)} type="time" className={settingInput} value={item.startTime} onChange={event=>affiliation(index,'startTime',event.target.value)} /></label><label className="text-xs">End time (optional)<input aria-label={'Affiliation end '+(index+1)} type="time" className={settingInput} value={item.endTime} onChange={event=>affiliation(index,'endTime',event.target.value)} /></label></div></div>)}</div>}
      </section>
      </>}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4 dark:border-slate-700"><p className="text-[11px] text-slate-500 dark:text-slate-400">{dirty ? 'You have unsaved changes.' : section === 'clinic' ? 'Your saved practice locations.' : 'Your saved professional details.'}</p><button type="submit" className={settingButton} disabled={!dirty || editingSignature}>{busy ? <LoaderCircle size={15} className="motion-safe:animate-spin" aria-hidden="true" /> : <Save size={15} aria-hidden="true" />}{busy ? 'Saving...' : section === 'clinic' ? 'Save practice locations' : 'Save professional details'}</button></div>
    </fieldset>
  </form>;
}
