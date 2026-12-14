import FinalDiagnosis from '../../components/workspace/FinalDiagnosis';
import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate, useOutletContext } from 'react-router-dom';
import { Activity, ArrowLeft, ArrowRight, Check, CheckCircle2, ClipboardList, FileText, FlaskConical, Pencil, Pill, Save } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import ClinicalInputs from '../../components/consultations/ClinicalInputs';
import RichTextEditor from '../../components/ui/RichTextEditor';
import { measurementConstraints } from '../../utils/diagnosticInputs';
import { clinicalNoteText } from '../../utils/patientDiagnoses';
import { consultationReviewIssues, reviewMeasurement } from '../../utils/consultationReview';

const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:hover:bg-slate-700';
const control = 'mt-2 block min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-normal text-slate-800 focus:border-blue-500 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
const muted = 'text-sm text-slate-500 dark:text-slate-400';
const vitals = [['bp', 'Blood pressure', 'mmHg'], ['hr', 'Heart rate', 'beats/min'], ['temp', 'Temperature', ''], ['weight', 'Weight', 'kg'], ['height', 'Height', 'cm']];
const notes = [['subjective', 'Subjective / symptoms'], ['objective', 'Objective / examination'], ['assessment', 'Assessment'], ['plan', 'Care plan']];
const additional = [
  ['rr', 'Respiratory rate', 'breaths/min'], ['spo2', 'Oxygen saturation', '%'],
  ['supplementalOxygen', 'Supplemental oxygen'], ['consciousness', 'Consciousness'],
  ['spo2Scale', 'SpO2 scale'], ['scale2Authorized', 'Scale 2 authorized'],
  ['hypercapnicRespiratoryFailure', 'Hypercapnic respiratory failure'], ['isPregnant', 'Pregnancy status'],
  ['sexAtBirth', 'Recorded sex for calculator'], ['bloodType', 'Blood type'], ['allergyStatus', 'Allergy history status'],
];
const riskFactors = [['isSmoker', 'Current smoker'], ['hasDiabetes', 'Documented diabetes'], ['onBpMeds', 'Treated hypertension'], ['hasASCVD', 'Established cardiovascular disease'], ['pceCohort', 'PCE reference cohort']];
const entered = value => value !== undefined && value !== null && value !== '';
const display = value => value === true ? 'Yes' : value === false ? 'No' : String(value);

function Section({ title, icon: Icon, canEdit, children }) {
  const [editing, setEditing] = useState(false);
  const active = editing && canEdit;
  const id = title.toLowerCase().replace(/&/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  return <section id={id} aria-label={title} className="min-w-0 scroll-mt-48 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-700 dark:bg-slate-800">
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700">
      <h2 className="flex items-center gap-2.5 font-semibold"><Icon size={19} className="shrink-0 text-blue-600 dark:text-blue-300"/>{title}</h2>
      <button type="button" aria-label={`${active ? 'Done editing' : 'Edit'} ${title}`} aria-expanded={active} disabled={!canEdit} onClick={() => setEditing(value => !value)} className="inline-flex min-h-10 shrink-0 items-center gap-1.5 rounded-lg bg-blue-50 px-3 text-xs font-semibold text-blue-700 hover:bg-blue-100 disabled:opacity-40 dark:bg-blue-950 dark:text-blue-200">{active ? <Check size={14}/> : <Pencil size={14}/>}{active ? 'Done' : 'Edit'}</button>
    </div>
    <div className="p-5">{children(active)}</div>
  </section>;
}

function Value({ label, value, unit }) {
  const measurement = reviewMeasurement(value, unit);
  return <div className="min-w-0"><dt className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</dt><dd className="mt-1.5 whitespace-pre-wrap break-words text-sm font-medium">{entered(measurement.value) ? <>{display(measurement.value)}{measurement.unit && <span className="ml-1 font-normal text-slate-500 dark:text-slate-400">{measurement.unit}</span>}</> : <span className="font-normal text-slate-400">Not entered</span>}</dd></div>;
}

export default function WorkspaceSummary() {
  const { patient, formData, setFormData, ordersMeds = [], ordersLabs = [], setOrdersMeds, setOrdersLabs, draft } = useOutletContext();
  const { userRole } = useAuth();
  const navigate = useNavigate(), location = useLocation();
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [saved, setSaved] = useState(false);
  const saving = useRef(false), active = useRef(false);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  const frozen = Boolean(formData.completionCommand);
  const ready = draft.ready && !draft.recoverableDraft && !draft.conflict;
  const canEdit = userRole === 'Doctor' && !frozen && !busy && ready;
  const set = (key, value) => { if (canEdit) { setSaved(false); setFormData(previous => ({ ...previous, [key]: value })); } };
  const setClinical = value => { if (canEdit) { setSaved(false); setFormData(value); } };
  const updateOrder = (setter, index, key, value) => {
    if (!canEdit) return;
    setSaved(false);
    setter(previous => previous.map((item, position) => {
      if (position !== index) return item;
      const next = { ...item, [key]: value };
      if (key === 'name' && value !== item.name) { delete next.genericName; delete next.ingredients; }
      return next;
    }));
  };
  const go = path => navigate(`/workspace/${patient.id}/${path}${location.search}`);
  const issues = consultationReviewIssues(formData, ordersMeds, ordersLabs);
  const save = async proceed => {
    if (saving.current || userRole !== 'Doctor' || !ready) return;
    if (frozen) { if (proceed) go('follow-up'); return; }
    if (proceed && issues.length) { setError('Complete the highlighted inputs before continuing. You can save an incomplete draft.'); return; }
    saving.current = true; setBusy(true); setError(''); setSaved(false);
    try {
      const result = await draft.saveDraft(formData);
      if (!active.current) return;
      if (result?.isCurrent === false) throw new Error('The consultation changed while saving. Review and save again.');
      setSaved(true);
      if (proceed) go('follow-up');
    } catch (failure) {
      if (active.current) setError(failure.message || 'The draft could not be saved. Your inputs are still here; retry saving.');
    } finally {
      saving.current = false;
      if (active.current) setBusy(false);
    }
  };
  const editText = (key, label, type = 'text') => <label className="block min-w-0 text-xs font-semibold">{label}<input type={type} {...(type === 'number' ? measurementConstraints(key, formData.temperatureUnit) : {})} className={control} value={formData[key] ?? (key === 'allergies' ? patient.allergies?.join(', ') || '' : key === 'problems' ? (patient.activeProblems || patient.chronicConditions || []).join(', ') : '')} onChange={event => set(key, event.target.value)}/></label>;
  const recordedAdditional = additional.filter(([key]) => entered(formData[key]));
  const recordedFactors = riskFactors.filter(([key]) => entered(formData.cardiovascularInputs?.[key]));

  return <div className="mx-auto max-w-5xl space-y-5 text-slate-800 dark:text-slate-100">
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Review before follow-up</p><h1 className="text-3xl font-bold tracking-tight">Consultation summary</h1><p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-500 dark:text-slate-400">Everything entered for {patient.name}'s consultation. Edit a section to update the original inputs.</p></div>
      <button type="button" disabled={!canEdit} onClick={() => save(false)} className={quiet}><Save size={16}/>{busy ? 'Saving...' : 'Save draft'}</button>
    </header>
    <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2 text-sm font-semibold"><CheckCircle2 size={18} className={issues.length ? 'text-slate-500' : 'text-emerald-600'}/>{frozen ? 'Signing status needs confirmation' : issues.length ? `${issues.length} ${issues.length === 1 ? 'item needs' : 'items need'} attention` : 'Inputs complete for follow-up'}</div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600 dark:bg-slate-700 dark:text-slate-300">Unsigned draft</span></div>
      <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-slate-500 dark:text-slate-400"><span><strong className="text-slate-800 dark:text-slate-100">{notes.filter(([key]) => clinicalNoteText(formData[key])).length} / 4</strong> notes entered</span><span><strong className="text-slate-800 dark:text-slate-100">{ordersMeds.length}</strong> prescriptions</span><span><strong className="text-slate-800 dark:text-slate-100">{ordersLabs.length}</strong> lab requests</span></div>
      <nav aria-label="Review sections" className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4 dark:border-slate-700">{['Vitals & measurements', 'Clinical notes', 'Diagnosis, assessment & plan', 'Additional clinical information', 'Prescriptions', 'Laboratory requests'].map(title => <a key={title} href={`#${title.toLowerCase().replace(/&/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 hover:border-blue-400 hover:text-blue-600 dark:border-slate-600 dark:text-slate-300">{title}</a>)}</nav>
    </div>
    {userRole !== 'Doctor' && <p role="status" className={muted}>A doctor can edit this review and continue to follow-up.</p>}
    {frozen && <p role="status" className="rounded-xl bg-slate-50 p-4 text-sm text-slate-900 dark:bg-slate-950 dark:text-slate-200">A signing request is pending. Inputs are locked; continue to Follow-up to retry the saved request unchanged.</p>}
    {!ready && <p role="status" className={muted}>Resolve the draft loading, recovery, or conflict above before editing and continuing.</p>}
    {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-800 dark:bg-red-950 dark:text-red-200">{error}</p>}
    {saved && <p role="status" className="text-sm text-emerald-700 dark:text-emerald-300">Consultation inputs saved to your private draft.</p>}
    {issues.length > 0 && <div role="alert" className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-950/30 dark:text-slate-200"><p className="font-semibold">Complete these inputs</p><ul className="mt-2 list-disc space-y-2 pl-5">{issues.map((issue, index) => <li key={index}><a className="underline decoration-slate-400 underline-offset-4" href={`#${issue.section}`}>{issue.message}</a></li>)}</ul></div>}

    <Section title="Vitals & measurements" icon={Activity} canEdit={canEdit}>{editing => editing ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{vitals.map(([key, label, unit]) => <div key={key}>{editText(key, `${label}${unit ? ` (${unit})` : ''}`, key === 'bp' ? 'text' : 'number')}{key === 'temp' && <label className="mt-3 block text-xs font-semibold">Temperature unit<select value={formData.temperatureUnit || 'C'} onChange={e => set('temperatureUnit', e.target.value)} className={control}><option value="C">Celsius (C)</option><option value="F">Fahrenheit (F)</option></select></label>}</div>)}</div> : <dl className="grid grid-cols-2 gap-5 sm:grid-cols-3 lg:grid-cols-5">{vitals.map(([key, label, unit]) => <Value key={key} label={label} value={formData[key]} unit={key === 'temp' ? (formData.temperatureUnit || 'C') : unit}/>)}</dl>}</Section>

    <Section title="Clinical notes" icon={FileText} canEdit={canEdit}>{editing => <div className="space-y-6">{notes.slice(0, 2).map(([key, label]) => <div key={key}><h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</h3>{editing ? <RichTextEditor content={formData[key]} onChange={value => set(key, value)} label={label}/> : <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{clinicalNoteText(formData[key]) || <span className="text-slate-400">Not entered</span>}</p>}</div>)}</div>}</Section>

    <Section title="Diagnosis, assessment & plan" icon={ClipboardList} canEdit={canEdit}>{editing => <div className="space-y-6">{editing ? <FinalDiagnosis label="Diagnosis" patientId={patient.id} formData={formData} setFormData={setFormData}/> : <dl><Value label="Diagnosis" value={formData.finalDiagnosis}/></dl>}{notes.slice(2).map(([key, label]) => <div key={key}><h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</h3>{editing ? <RichTextEditor content={formData[key]} onChange={value => set(key, value)} label={label}/> : <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{clinicalNoteText(formData[key]) || <span className="text-slate-400">Not entered</span>}</p>}</div>)}</div>}</Section>

    <Section title="Additional clinical information" icon={Activity} canEdit={canEdit}>{editing => editing ? <div className="space-y-4"><div className="grid gap-4 sm:grid-cols-2">{editText('allergies', 'Allergies (comma-separated)')}{editText('problems', 'Active problems (comma-separated)')}</div><ClinicalInputs patient={patient} formData={formData} setFormData={setClinical}/></div> : <div className="space-y-5"><dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3"><Value label="Allergy list entered this visit" value={formData.allergies}/><Value label="Active problems entered this visit" value={formData.problems}/>{recordedAdditional.map(([key, label, unit]) => <Value key={key} label={label} value={formData[key]} unit={unit}/>)}{recordedFactors.map(([key, label]) => <Value key={key} label={label} value={formData.cardiovascularInputs[key]}/>)}</dl>{formData.allergyDetails?.length > 0 && <div><h3 className="mb-2 text-xs font-semibold text-slate-500 dark:text-slate-400">Recorded reactions</h3><ul className="space-y-2">{formData.allergyDetails.map((allergy, index) => <li key={index} className="rounded-xl border border-slate-100 p-3 text-sm dark:border-slate-700"><strong>{allergy.substance}</strong><p className="mt-1 text-slate-500 dark:text-slate-400">{allergy.reaction || 'Reaction not entered'} / Severity: {allergy.severity || 'unknown'}</p></li>)}</ul></div>}<p className="text-xs text-slate-500 dark:text-slate-400">Only information entered or updated in this consultation is listed here. Existing patient history remains in Overview.</p></div>}</Section>

    <div className="grid gap-5 lg:grid-cols-2">
      <Section title="Prescriptions" icon={Pill} canEdit={canEdit}>{editing => <div className="space-y-4">{ordersMeds.length === 0 && <p className={muted}>No medications ordered.</p>}{ordersMeds.map((med, index) => <div key={med.id ?? index} className="rounded-xl border border-slate-100 p-4 dark:border-slate-700">{editing ? <div className="grid gap-3 sm:grid-cols-2">{[['name', 'Medication'], ['dosage', 'Dosage / strength'], ['frequency', 'Frequency'], ['duration', 'Duration']].map(([key, label]) => <label key={key} className="text-xs font-semibold">{label}<input aria-label={`${label} ${index + 1}`} className={control} value={med[key] ?? ''} onChange={e => updateOrder(setOrdersMeds, index, key, e.target.value)}/></label>)}</div> : <><p className="break-words text-sm font-semibold">{med.name || 'Medication not entered'}</p><dl className="mt-3 grid grid-cols-2 gap-4"><Value label="Dosage / strength" value={med.dosage}/><Value label="Frequency" value={med.frequency}/><Value label="Duration" value={med.duration}/>{med.genericName && <Value label="Generic name" value={med.genericName}/>}</dl></>}</div>)}{editing && <button type="button" className={quiet+' w-full'} onClick={() => go('orders')}>Add or remove orders</button>}</div>}</Section>
      <Section title="Laboratory requests" icon={FlaskConical} canEdit={canEdit}>{editing => <div className="space-y-4">{ordersLabs.length === 0 && <p className={muted}>No lab tests requested.</p>}{ordersLabs.map((lab, index) => <div key={lab.id ?? index} className="rounded-xl border border-slate-100 p-4 dark:border-slate-700">{editing ? <div className="space-y-3"><label className="block text-xs font-semibold">Test name<input aria-label={`Lab test ${index + 1}`} className={control} value={lab.name ?? ''} onChange={e => updateOrder(setOrdersLabs, index, 'name', e.target.value)}/></label><label className="block text-xs font-semibold">Priority<select aria-label={`Lab priority ${index + 1}`} className={control} value={lab.priority || 'Routine'} onChange={e => updateOrder(setOrdersLabs, index, 'priority', e.target.value)}><option value="Routine">Routine</option><option value="Stat">Stat (urgent)</option></select></label></div> : <><p className="break-words text-sm font-semibold">{lab.name || 'Test not entered'}</p><p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Priority: {lab.priority || 'Routine'}</p></>}</div>)}{editing && <button type="button" className={quiet+' w-full'} onClick={() => go('orders')}>Add or remove orders</button>}</div>}</Section>
    </div>
    <footer className="lg:sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-lg dark:border-slate-700 dark:bg-slate-800"><button type="button" disabled={busy} onClick={() => go('orders')} aria-label="Back to orders" className={quiet}><ArrowLeft size={16}/><span className="sm:hidden">Orders</span><span className="hidden sm:inline">Back to orders</span></button><div className="flex flex-wrap items-center gap-3"><p className="hidden text-xs text-slate-500 dark:text-slate-400 lg:block">Changes save to the original consultation.</p><button type="button" disabled={busy || userRole !== 'Doctor' || !ready} onClick={() => save(true)} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{busy ? 'Saving...' : frozen ? 'Resolve signing status' : 'Continue to follow-up'}<ArrowRight size={16}/></button></div></footer>
  </div>;
}
