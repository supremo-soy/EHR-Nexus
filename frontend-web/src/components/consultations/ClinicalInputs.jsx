import { useId, useState } from 'react';
import { Activity, ChevronDown, HeartPulse, Plus, ShieldCheck, Trash2 } from 'lucide-react';

const controlClass = 'mt-1.5 block min-h-10 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 transition-colors focus:border-primary dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
const gridClass = 'grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3';

function Field({ label, children }) {
  return <label className="block min-w-0 text-xs font-semibold leading-5 text-slate-600 dark:text-slate-300">{label}{children}</label>;
}

function OptionalSection({ title, description, icon: Icon, children, optional = true, disabled }) {
  return (
    <details className="group border-t border-slate-100 first:border-t-0 dark:border-slate-700">
      <summary className="flex cursor-pointer list-none items-center gap-3 rounded-lg px-5 py-4 transition-colors hover:bg-slate-50 [&::-webkit-details-marker]:hidden dark:hover:bg-slate-700/30">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-primary dark:bg-blue-950 dark:text-blue-300"><Icon size={18} aria-hidden="true" /></span>
        <span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">{title}{optional && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500 dark:bg-slate-700 dark:text-slate-300">Optional</span>}</span><span className="mt-0.5 block text-xs leading-5 text-slate-500 dark:text-slate-400">{description}</span></span>
        <ChevronDown size={16} className="shrink-0 text-slate-400 transition-transform group-open:rotate-180" aria-hidden="true" />
      </summary>
      <fieldset disabled={disabled} className="min-w-0 border-t border-slate-100 px-5 py-5 dark:border-slate-700">{children}</fieldset>
    </details>
  );
}

export default function ClinicalInputs({ patient = {}, formData = {}, setFormData, readOnlyReason = '' }) {
  const headingId = useId();
  const [substance, setSubstance] = useState('');
  const [reaction, setReaction] = useState('');
  const [severity, setSeverity] = useState('unknown');
  const set = (key, value) => setFormData(previous => ({ ...previous, [key]: value }));
  const factors = formData.cardiovascularInputs ?? patient.cardiovascularInputs ?? {};
  const details = formData.allergyDetails ?? patient.allergyDetails ?? [];
  const allergyStatus = formData.allergyStatus || patient.allergyStatus || 'unknown';
  const allergySummary = allergyStatus === 'none-known' ? 'No known allergies (reviewed)' : allergyStatus === 'known' ? 'Allergies recorded' : 'Allergy history not reviewed';
  const removeAllergy = index => setFormData(previous => {
    const records = previous.allergyDetails ?? patient.allergyDetails ?? [];
    const removed = records[index]?.substance?.trim().toLowerCase();
    const remaining = records.filter((_, position) => position !== index);
    const legacy = typeof previous.allergies === 'string' ? previous.allergies.split(',') : patient.allergies || [];
    const allergies = legacy.map(value => value.trim()).filter(value => value && value.toLowerCase() !== removed);
    return {...previous, allergyDetails:remaining, allergies:allergies.join(', '), allergyStatus:remaining.length || allergies.length ? 'known' : 'unknown'};
  });
  const factor = (key, value) => set('cardiovascularInputs', { ...factors, [key]: value, source: 'clinician-entry', recordedAt: new Date().toISOString() });
  const triState = (label, value, change) => (
    <Field label={label}><select className={controlClass} value={value === true ? 'yes' : value === false ? 'no' : ''} onChange={e => change(e.target.value === '' ? null : e.target.value === 'yes')}>
      <option value="">Not recorded</option><option value="yes">Yes</option><option value="no">No</option>
    </select></Field>
  );
  return (
    <section aria-labelledby={headingId} className="mb-6 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-700 dark:bg-slate-800">
      <div className="border-b border-slate-100 px-5 py-4 dark:border-slate-700">
        <h2 id={headingId} className="text-base font-semibold text-slate-900 dark:text-white">Additional clinical information</h2>
        <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">Expand a section when relevant. Calculator inputs are optional; missing information leaves the score unavailable.</p>
      </div>
      {readOnlyReason && <p role="status" className="border-b border-amber-200 bg-amber-50 px-5 py-3 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">{readOnlyReason}</p>}
      <OptionalSection disabled={Boolean(readOnlyReason)} title="Additional assessment" description="Respiratory measurements and NEWS2 / qSOFA inputs" icon={Activity}>
        <div className={gridClass}>
          <Field label="Respiratory rate (breaths/min)"><input type="number" min="1" max="100" step="1" inputMode="numeric" value={formData.rr ?? ''} onChange={e => set('rr', e.target.value)} className={controlClass} /></Field>
          <Field label="Oxygen saturation / SpO2 (%)"><input type="number" min="1" max="100" step="1" inputMode="numeric" value={formData.spo2 ?? ''} onChange={e => set('spo2', e.target.value)} className={controlClass} /></Field>
          {triState('Receiving supplemental oxygen', formData.supplementalOxygen, value => set('supplementalOxygen', value))}
          <Field label="Consciousness (ACVPU)"><select value={formData.consciousness || ''} onChange={e => { set('consciousness', e.target.value); set('mentalStatus', e.target.value === 'alert' ? false : e.target.value ? true : null); }} className={controlClass}>
            <option value="">Not recorded</option>{[['alert', 'Alert'], ['new confusion', 'New confusion'], ['voice', 'Responds to voice'], ['pain', 'Responds to pain'], ['unresponsive', 'Unresponsive']].map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></Field>
          <Field label="NEWS2 oxygen saturation scale"><select value={formData.spo2Scale ?? ''} onChange={e => set('spo2Scale', e.target.value ? Number(e.target.value) : null)} className={controlClass}>
            <option value="">Not recorded</option><option value="1">Scale 1</option><option value="2">Scale 2 (requires authorization)</option>
          </select></Field>
          {triState('Pregnancy status (NEWS2 applicability)', formData.isPregnant !== undefined ? formData.isPregnant : patient.isPregnant, value => set('isPregnant', value))}
        </div>
        {formData.spo2Scale === 2 && <div className="mt-4 grid gap-4 rounded-xl border border-amber-200 bg-amber-50/60 p-4 sm:grid-cols-2 dark:border-amber-800 dark:bg-amber-950/30">
          {triState('Confirmed hypercapnic respiratory failure', formData.hypercapnicRespiratoryFailure, value => set('hypercapnicRespiratoryFailure', value))}
          {triState('Clinician authorized Scale 2 in the note', formData.scale2Authorized, value => set('scale2Authorized', value))}
        </div>}
        <p className="mt-4 text-xs leading-5 text-slate-500 dark:text-slate-400">NEWS2 is not applicable to children under 16 or pregnancy. Record measured findings; leave unverified information as not recorded.</p>
      </OptionalSection>
      <OptionalSection disabled={Boolean(readOnlyReason)} title="Cardiovascular risk inputs" description="History for the optional 2013 PCE reference estimate" icon={HeartPulse}>
        <div className={gridClass}>
          {triState('Current smoker', factors.isSmoker, value => factor('isSmoker', value))}
          {triState('Documented diabetes', factors.hasDiabetes, value => factor('hasDiabetes', value))}
          {triState('Treated hypertension', factors.onBpMeds, value => factor('onBpMeds', value))}
          {triState('Established cardiovascular disease (ASCVD)', factors.hasASCVD, value => factor('hasASCVD', value))}
          <Field label="Recorded sex for calculator coefficients"><select value={formData.sexAtBirth ?? patient.sexAtBirth ?? 'unknown'} onChange={e => set('sexAtBirth', e.target.value)} className={controlClass}>
            {['unknown', 'male', 'female', 'other'].map(value => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}
          </select></Field>
          <Field label="2013 PCE reference cohort"><select value={factors.pceCohort || ''} onChange={e => factor('pceCohort', e.target.value || null)} className={controlClass}>
            <option value="">Not recorded</option><option value="not-applicable">Not applicable / other population</option><option value="white">White reference cohort</option><option value="black">Black reference cohort</option>
          </select></Field>
        </div>
        <p className="mt-4 text-xs leading-5 text-slate-500 dark:text-slate-400">Historical PCE reference only. Current 2026 ACC/AHA lipid guidance recommends PREVENT-ASCVD, which is not implemented here. Do not infer the cohort or use this estimate as a treatment recommendation; local population calibration is not established.</p>
      </OptionalSection>
      <OptionalSection disabled={Boolean(readOnlyReason)} title="Allergy review" description={`${allergySummary}${details.length ? ` / ${details.length} recorded reaction${details.length === 1 ? '' : 's'}` : ''}`} icon={ShieldCheck} optional={false}>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="w-full sm:max-w-xs"><Field label="Allergy history status"><select value={allergyStatus} onChange={e => set('allergyStatus', e.target.value)} className={controlClass}>
            <option value="unknown">Unknown / not reviewed</option><option value="known">Allergies recorded</option><option value="none-known">No known allergies (explicitly reviewed)</option>
          </select></Field></div>
          <button type="button" className="inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-xs font-medium text-red-700 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-950" onClick={() => setFormData(previous => ({ ...previous, allergies: '', allergyDetails: [], allergyStatus: 'unknown' }))}><Trash2 size={14} />Clear recorded allergy list</button>
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">Clear only after reconciliation. Clearing the list sets the history to unknown until reviewed.</p>
        {details.length > 0 && <ul className="mt-4 divide-y divide-slate-100 rounded-xl border border-slate-200 dark:divide-slate-700 dark:border-slate-600">{details.map((entry, index) => <li key={index} className="flex items-center justify-between gap-3 p-3">
          <div className="min-w-0"><p className="break-words text-sm font-semibold text-slate-800 dark:text-slate-100">{entry.substance}</p><p className="mt-1 break-words text-xs text-slate-500 dark:text-slate-400">{entry.reaction || 'Reaction not recorded'} / Severity: {entry.severity || 'unknown'}</p></div>
          <button type="button" aria-label={`Remove allergy to ${entry.substance}`} className="shrink-0 rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950" onClick={() => removeAllergy(index)}><Trash2 size={16} /></button>
        </li>)}</ul>}
        <div className="mt-5 rounded-xl bg-slate-50 p-4 dark:bg-slate-900/40">
          <h3 className="mb-3 text-xs font-semibold text-slate-700 dark:text-slate-200">Add a recorded reaction</h3>
          <div className={gridClass}>
            <Field label="Substance"><input minLength="2" maxLength="120" value={substance} onChange={e => setSubstance(e.target.value)} className={controlClass} /></Field>
            <Field label="Observed reaction"><input maxLength="500" value={reaction} onChange={e => setReaction(e.target.value)} className={controlClass} /></Field>
            <Field label="Recorded severity"><select value={severity} onChange={e => setSeverity(e.target.value)} className={controlClass}>{['unknown', 'mild', 'moderate', 'severe'].map(value => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}</select></Field>
          </div>
          <button type="button" disabled={substance.trim().length < 2} className="mt-4 inline-flex min-h-10 items-center gap-2 rounded-lg bg-primary px-3 text-xs font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40" onClick={() => { set('allergyDetails', [...details, { substance: substance.trim(), reaction: reaction.trim(), severity }]); set('allergyStatus', 'known'); setSubstance(''); setReaction(''); }}><Plus size={14} />Add recorded allergy</button>
        </div>
      </OptionalSection>
    </section>
  );
}
