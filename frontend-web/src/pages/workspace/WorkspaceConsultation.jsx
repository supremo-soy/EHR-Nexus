import {reportClientFailure} from '../../services/clientDiagnostics';
import ContinueButton from '../../components/workspace/ContinueButton';
import RequestState from '../../components/ui/RequestState';
import VisitIntake from '../../components/appointments/VisitIntake';
import ClinicalInputs from '../../components/consultations/ClinicalInputs';
import { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate, useOutletContext } from 'react-router-dom';
import {
  Activity,
  Save,
  Heart,
  Thermometer,
  Scale,
  Ruler,
  FileText,
  FlaskConical,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  AlertTriangle,
  Plus
} from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import RichTextEditor from '../../components/ui/RichTextEditor';
import { FrontendAPI } from '../../services/api';
import { diagnosticInputIssues, measurementConstraints } from '../../utils/diagnosticInputs';
import { labStateLabel } from '../../utils/labPresentation';
import { clinicalNoteText } from '../../utils/patientDiagnoses';
import { BLOOD_TYPES } from '../../utils/clinicalCommands';
import { displayMeasuredAt } from '../../utils/measuredAt';

const escapeText = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));

/** Under each vital: who recorded it at the front desk and when, or that the doctor changed it. */
function VitalSource({ field, formData, intake }) {
  const recorded = intake?.[field], current = formData[field];
  const sameUnit = field !== 'temp' || (formData.temperatureUnit || 'C') === (intake?.temperatureUnit || 'C');
  const style = 'mt-1.5 text-xs text-slate-500 dark:text-slate-400';
  if (recorded && String(current ?? '') === String(recorded) && sameUnit)
    return <p className={style}>Recorded by {intake.measuredBy || 'the front desk'}{intake.measuredAt ? `, ${displayMeasuredAt(intake.measuredAt)}` : ''}</p>;
  if (recorded && current) return <p className={style}>Updated by you</p>;
  return null;
}

export default function WorkspaceConsultation() {
  const { patient, formData, setFormData, draft } = useOutletContext();
  const navigate = useNavigate();
  const location = useLocation();
  const { addToast } = useToast();
  const { lastSaved } = draft;
  const [labError, setLabError] = useState(null);
  const [labRetry, setLabRetry] = useState(0);
  const [patientLabs, setPatientLabs] = useState([]);
  const [loadingLabs, setLoadingLabs] = useState(false);
  const [isLabsExpanded, setIsLabsExpanded] = useState(true);
  const [showInputErrors, setShowInputErrors] = useState(false);
  const previousIntake = useRef({});
  // The front-desk intake this page filled the vitals from, to show who recorded each value and when.
  const [intake, setIntake] = useState(null);
  const hasIntake = Boolean(intake && ['bp', 'hr', 'temp', 'weight', 'height'].some(key => intake[key]));
  const intakeKnown = !formData.appointmentId || intake !== null; // walk-ins have no intake to wait for
  const inputIssues = diagnosticInputIssues(formData);
  const [saving, setSaving] = useState(false), [continuing, setContinuing] = useState(false); // which button started the save
  const savingRef = useRef(false), mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const ready = draft.ready && !draft.recoverableDraft && !draft.conflict && !formData.completionCommand;

  // Fetch patient laboratory findings and OCR biomarkers
  useEffect(() => {
    let isMounted = true;
    if (patient?.id) {
      setLoadingLabs(true); setLabError(null);
      FrontendAPI.getLaboratoryResults(patient.id)
        .then(res => {
          if (isMounted) {
            setPatientLabs(Array.isArray(res) ? res : []);
            setLoadingLabs(false);
          }
        })
        .catch(err => {
          reportClientFailure('WorkspaceConsultation',err);
          if (isMounted) { setLabError(err); setLoadingLabs(false); }
        });
    } else {
      setPatientLabs([]);
    }
    return () => { isMounted = false; };
  }, [patient?.id, labRetry]);

  const formatLabReportHTML = (lab) => {
    const dateStr = lab.date ? ` (${escapeText(lab.date)})` : '';
    let html = `<p><strong>${escapeText(lab.test || 'Laboratory Findings')}${dateStr}:</strong> Source status: ${escapeText(labStateLabel(lab.state, lab))}.</p>`;
    if (lab.biomarkers && lab.biomarkers.length > 0) {
      html += `<ul>`;
      lab.biomarkers.forEach(bm => {
        const isAbnormal = bm.status === 'High' || bm.status === 'Low';
        const statusBadge = isAbnormal ? ` [<strong>${escapeText(bm.status.toUpperCase())}</strong>]` : '';
        const ref = (bm.referenceRange || bm.ref) && (bm.referenceRange !== 'N/A' && bm.ref !== 'N/A') ? ` (Ref: ${escapeText(bm.referenceRange || bm.ref)})` : '';
        const unit = bm.unit ? ` ${escapeText(bm.unit)}` : '';
        html += `<li>${escapeText(bm.name)}: <strong>${escapeText(bm.value)}${unit}</strong>${statusBadge}${ref}</li>`;
      });
      html += `</ul>`;
    } else if (lab.notes || lab.findings) {
      html += `<p>${escapeText(clinicalNoteText(lab.notes || lab.findings))}</p>`;
    }
    return html;
  };

  const handleInsertLabToObjective = (lab) => {
    const formatted = formatLabReportHTML(lab);
    const current = formData?.objective || '';
    const updated = current ? `${current}<br/>${formatted}` : formatted;
    handleRichTextChange('objective', updated);
    addToast(`Inserted ${lab.test || 'Lab report'} into Objective findings.`, 'success');
  };

  const handleInsertAllLabsToObjective = () => {
    if (!patientLabs.length || labError) {
      addToast('No lab results available to insert.', 'info');
      return;
    }
    let combinedHTML = '';
    patientLabs.forEach((lab, idx) => {
      combinedHTML += (idx > 0 ? '<br/>' : '') + formatLabReportHTML(lab);
    });
    const current = formData?.objective || '';
    const updated = current ? `${current}<br/>${combinedHTML}` : combinedHTML;
    handleRichTextChange('objective', updated);
    addToast(`Inserted ${patientLabs.length} lab report(s) into Objective note.`, 'success');
  };

  const DOT_PHRASES = {
    '.normal': '<p>Patient is alert and oriented x3, in no acute distress. Heart: regular rate and rhythm, normal S1/S2. Lungs: clear to auscultation bilaterally. Abdomen: soft, non-tender, non-distended. Extremities: no cyanosis, clubbing, or edema.</p>',
    '.exam': '<p><strong>General:</strong> Well-developed, well-nourished. <strong>HEENT:</strong> Normocephalic, atraumatic, PERRLA. <strong>Neck:</strong> Supple, no lymphadenopathy or JVD. <strong>Cardiovascular:</strong> RRR, no murmurs, rubs, or gallops. <strong>Respiratory:</strong> Clear bilaterally, no wheezing, rales, or rhonchi. <strong>GI:</strong> Normal bowel sounds, soft, non-tender.</p>',
    '.ros': '<p><strong>Constitutional:</strong> Denies fever, chills, or fatigue. <strong>Cardiovascular:</strong> Denies chest pain or palpitations. <strong>Respiratory:</strong> Denies shortness of breath or cough. <strong>GI:</strong> Denies nausea, vomiting, or diarrhea. <strong>Neuro:</strong> Denies dizziness or numbness.</p>',
    '.htn': '<p>Hypertension follow-up: Patient compliant with prescribed antihypertensive medications. Home blood pressure log reviewed and demonstrates good control. Denies headaches, visual disturbances, chest discomfort, or orthostasis.</p>',
    '.dm': '<p>Type 2 Diabetes Mellitus follow-up: Blood glucose logs reviewed, fasting levels mostly in target range. Compliant with dietary management and medications. Denies symptoms of hypoglycemia, polyuria, polydipsia, or neuropathic pain.</p>',
    '.resp': '<p>Respiratory Evaluation: Bilateral breath sounds present and equal. No wheezing, crackles, or stridor. SpO2 within normal limits on ambient room air. Non-labored work of breathing.</p>',
    '.cardio': '<p>Cardiovascular Exam: Normal apical impulse. Heart sounds regular rate and rhythm with normal physiologic splitting. Peripheral pulses 2+ bilaterally in radial and dorsalis pedis. Capillary refill < 2 seconds.</p>'
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(previous => ({ ...previous, [name]: value }));
  };

  const handleRichTextChange = (field, htmlContent) => {
    setFormData(prev => ({ ...prev, [field]: htmlContent }));
  };

  const insertDotPhrase = (field, macroKey) => {
    const macroContent = DOT_PHRASES[macroKey];
    if (!macroContent) return;
    const current = formData?.[field] || '';
    const updated = current ? `${current}<br/>${macroContent}` : macroContent;
    handleRichTextChange(field, updated);
    addToast(`Inserted ${macroKey} macro`, 'info');
  };

  const handleSave = async (step) => {
    if (savingRef.current || !ready) return;
    if (step && inputIssues.length) { setShowInputErrors(true); addToast('Review the measured input errors before continuing.', 'error'); return; }
    savingRef.current = true; setSaving(true); setContinuing(Boolean(step));
    try {
      const result = await draft.saveDraft();
      if (!mounted.current) return;
      if (result?.isCurrent === false) throw new Error('New edits arrived while saving. Save again before continuing.');
      addToast('SOAP note saved to your private server draft.', 'success');
      if (step) navigate(`/workspace/${patient.id}/${step}${location.search}`);
    } catch (error) {
      if (mounted.current) addToast(error.message, 'error');
    } finally { savingRef.current = false; if (mounted.current) { setSaving(false); setContinuing(false); } }
  };

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex flex-wrap gap-3 justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Clinical Notes (S&O)</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Record patient subjective complaints and objective findings.</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {lastSaved && (
            <span className="text-xs text-slate-400 dark:text-slate-500 font-medium flex items-center gap-1">
              <Save size={14} className="text-emerald-500" /> Saved to server {new Date(lastSaved).toLocaleTimeString()}
            </span>
          )}
          <button
            onClick={() => handleSave()}
            disabled={saving || !ready}
            className="flex items-center gap-1.5 px-3 py-2 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl text-xs font-semibold transition-all border border-slate-200 dark:border-slate-700"
          >
            <Save size={16} />
            {saving && !continuing ? 'Saving...' : 'Save Draft'}
          </button>
          <ContinueButton label="Continue to AI Support" busyLabel="Saving, then opening AI…" busy={continuing}
            disabled={saving || !ready} onClick={() => handleSave('diagnostic-engine')} />
        </div>
      </div>
      <div inert={saving || !ready || undefined}>

      {ready && formData.appointmentId && <VisitIntake key={formData.appointmentId} id={formData.appointmentId} patientId={patient.id} onUse={values=>{
        const prior = previousIntake.current;
        previousIntake.current = values; setIntake(values);
        setFormData(prev=>{
        const next={...prev};
        for(const key of ['bp','hr','temp','weight','height']){
          if ((!prev[key] || (prior[key] && prev[key] === prior[key] && (key !== "temp" || prev.temperatureUnit === (prior.temperatureUnit || "C")))) && (values[key] || prior[key])) {
            next[key]=values[key] || '';
            if(key==='temp') next.temperatureUnit=values.temperatureUnit || 'C';
          }
        }
        return next;
      });}}/>}
      {/* Vitals & Context Section */}
      {showInputErrors && inputIssues.length > 0 && <div role="alert" className="mb-6 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-950/30 dark:text-slate-200"><h2 className="font-semibold">Review measured inputs</h2><ul className="mt-2 list-disc space-y-1 pl-5">{inputIssues.map(issue=><li key={issue.field}>{issue.message}</li>)}</ul><p className="mt-2">Optional measurements can remain blank when not recorded. Your notes are preserved.</p></div>}
      {labError && <RequestState error={labError} onRetry={() => setLabRetry(value => value + 1)} />}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-6 mb-6 transition-colors duration-300">
        <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
          <Activity className="text-primary" size={20} />
          {hasIntake ? 'Vitals (from front-desk intake)' : 'Vitals & Context Updates'}
        </h2>
        {intakeKnown && !hasIntake && <p className="-mt-2 mb-4 text-sm text-slate-600 dark:text-slate-300">No front-desk intake for this visit. Enter the vitals you measured.</p>}

        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-4">
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label htmlFor="clinical-bp" className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-md">
                <Activity size={14} />
              </span>
              Blood Pressure (mmHg)
            </label>
            <input type="text" id="clinical-bp" pattern="^\s*\d{2,3}\s*/\s*\d{2,3}\s*$" maxLength="7" inputMode="numeric" aria-invalid={showInputErrors && inputIssues.some(issue=>issue.field === 'bp')} name="bp" value={formData?.bp || ''} onChange={handleChange} placeholder="120/80" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-hidden transition-colors" /><VitalSource field="bp" formData={formData} intake={intake} />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label htmlFor="clinical-hr" className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-rose-100 dark:bg-rose-900/30 text-rose-600 dark:text-rose-400 rounded-md">
                <Heart size={14} />
              </span>
              Heart Rate (beats/min)
            </label>
            <input type="number" min="1" max="300" step="1" inputMode="numeric" id="clinical-hr" aria-invalid={showInputErrors && inputIssues.some(issue=>issue.field === 'hr')} name="hr" value={formData?.hr || ''} onChange={handleChange} placeholder="72" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-hidden transition-colors" /><VitalSource field="hr" formData={formData} intake={intake} />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label htmlFor="clinical-temp" className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 rounded-md">
                <Thermometer size={14} />
              </span>
              Temperature
            </label>
            <input type="number" {...measurementConstraints('temp', formData.temperatureUnit)} inputMode="decimal" id="clinical-temp" aria-invalid={showInputErrors && inputIssues.some(issue=>issue.field === 'temp')} name="temp" value={formData?.temp || ''} onChange={handleChange} placeholder="Measured temperature" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-hidden transition-colors" />
            <label className="block mt-2 text-sm">Temperature unit<select name="temperatureUnit" value={formData.temperatureUnit || 'C'} onChange={handleChange} className="block w-full border rounded-sm p-2 bg-white dark:bg-slate-800"><option value="C">Celsius (C)</option><option value="F">Fahrenheit (F)</option></select></label><VitalSource field="temp" formData={formData} intake={intake} />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label htmlFor="clinical-weight" className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-md">
                <Scale size={14} />
              </span>
              Weight (kg)
            </label>
            <input type="number" min="0.1" max="500" step="0.1" inputMode="decimal" id="clinical-weight" name="weight" value={formData?.weight || ''} onChange={handleChange} placeholder="Weight in kg" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-hidden transition-colors" /><VitalSource field="weight" formData={formData} intake={intake} />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label htmlFor="clinical-height" className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-indigo-100 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400 rounded-md">
                <Ruler size={14} />
              </span>
              Height (cm)
            </label>
            <input type="number" min="20" max="250" step="0.1" inputMode="decimal" id="clinical-height" name="height" value={formData?.height || ''} onChange={handleChange} placeholder="Height in cm" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-hidden transition-colors" /><VitalSource field="height" formData={formData} intake={intake} />
          </div>
        </div>

        <div className="mt-4 p-4 bg-slate-50 dark:bg-slate-700/30 rounded-xl border border-slate-100 dark:border-slate-700/60">
          <h3 className="text-sm font-bold text-slate-700 dark:text-slate-200 mb-3 flex items-center gap-2">
            <FileText size={16} className="text-primary" />
            Patient Medical Background
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            <div>
              <label htmlFor="clinical-blood-type" className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Blood Type</label>
              <select id="clinical-blood-type" aria-label="Blood type" value={formData.bloodType ?? patient?.bloodType ?? 'unknown'} onChange={event => setFormData(previous => ({ ...previous, bloodType: event.target.value }))} className="min-h-12 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-800 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200">
                {[...BLOOD_TYPES, ...(patient?.bloodType && !BLOOD_TYPES.includes(patient.bloodType) ? [patient.bloodType] : [])].map(value => <option key={value} value={value}>{value === 'unknown' ? 'Not recorded' : value}</option>)}
              </select>
              <span className="mt-1 block text-[11px] text-slate-500 dark:text-slate-400">Saved to the patient record when you sign this visit.</span>
            </div>
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Allergies</span>
              <div className="flex flex-wrap gap-1">
                {patient?.allergies && patient.allergies.length > 0 && patient.allergies[0] !== 'None Known' && patient.allergies[0] !== '' ?
                  patient.allergies.map((a, i) => <span key={i} className="px-2 py-0.5 bg-danger/10 text-danger rounded-sm text-xs font-bold">{a}</span>) :
                  <span className="text-sm text-slate-500">{patient?.allergyStatus === "none-known" ? "No known allergies (recorded)" : "Not recorded"}</span>
                }
              </div>
              <span className="mt-1 block text-[11px] text-slate-500 dark:text-slate-400">Recorded in <strong>Allergy review</strong> below.</span>
            </div>
            <div>
              {/* Long-term conditions, confirmed by the doctor; saved to the patient record when the visit is signed. */}
              <label htmlFor="clinical-chronic" className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Chronic Diseases</label>
              <input id="clinical-chronic" type="text" maxLength={500} placeholder="e.g. Hypertension, Type 2 diabetes"
                value={formData.chronicConditions ?? (Array.isArray(patient?.chronicConditions) ? patient.chronicConditions.join(', ') : '')}
                onChange={event => setFormData(previous => ({ ...previous, chronicConditions: event.target.value }))}
                className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900" />
              <span className="mt-1 block text-[11px] text-slate-500 dark:text-slate-400">Separate with commas. Saved to the patient record when you sign this visit.</span>
            </div>
          </div>
          {/* Removed Consultation Diagnoses field per user request */}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        {/* Subjective */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-colors duration-300">
          <div className="flex justify-between items-center mb-2">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Subjective</h2>
            <span className="text-xs font-bold text-primary bg-primary/10 dark:bg-primary/20 px-2 py-1 rounded-sm">S</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-2">Patient's chief complaints and history of present illness.</p>

          {/* Quick Macros Bar */}
          <div className="flex items-center gap-1.5 flex-wrap mb-3 p-1.5 bg-slate-50 dark:bg-slate-700/30 rounded-lg border border-slate-100 dark:border-slate-700">
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider ml-1">Macros:</span>
            {['.ros', '.htn', '.dm'].map(key => (
              <button
                key={key}
                type="button"
                onClick={() => insertDotPhrase('subjective', key)}
                className="px-2 py-0.5 text-xs font-medium rounded-sm bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:text-primary hover:border-primary border border-slate-200 dark:border-slate-600 transition-all shadow-2xs"
                title={`Insert ${key} template`}
              >
                {key}
              </button>
            ))}
          </div>

          <RichTextEditor
            content={formData?.subjective}
            onChange={(val) => handleRichTextChange('subjective', val)}
            placeholder="Enter patient symptoms..."
          />
        </div>

        {/* Objective */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-colors duration-300">
          <div className="flex justify-between items-center mb-2">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Objective</h2>
            <span className="text-xs font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-100 dark:bg-emerald-900/30 px-2 py-1 rounded-sm">O</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-2">Measurable data, vital signs, physical exam findings.</p>

          {/* Quick Macros Bar */}
          <div className="flex items-center gap-1.5 flex-wrap mb-3 p-1.5 bg-slate-50 dark:bg-slate-700/30 rounded-lg border border-slate-100 dark:border-slate-700">
            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider ml-1">Macros:</span>
            {['.normal', '.exam', '.resp', '.cardio'].map(key => (
              <button
                key={key}
                type="button"
                onClick={() => insertDotPhrase('objective', key)}
                className="px-2 py-0.5 text-xs font-medium rounded-sm bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:text-emerald-600 hover:border-emerald-500 border border-slate-200 dark:border-slate-600 transition-all shadow-2xs"
                title={`Insert ${key} template`}
              >
                {key}
              </button>
            ))}
            {patientLabs.length > 0 && !labError && (
              <button
                type="button"
                onClick={handleInsertAllLabsToObjective}
                className="flex items-center gap-1 px-2.5 py-0.5 text-xs font-bold rounded-sm bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 border border-emerald-200 dark:border-emerald-800 transition-all shadow-2xs ml-auto"
                title="Insert all lab findings & biomarkers into Objective note"
              >
                <FlaskConical size={12} />
                <span>+ Insert Latest Labs ({patientLabs.length})</span>
              </button>
            )}
          </div>

          <RichTextEditor
            content={formData?.objective}
            onChange={(val) => handleRichTextChange('objective', val)}
            placeholder="Enter objective findings..."
          />
        </div>
      </div>

      </div>

      <ClinicalInputs patient={patient} formData={formData} setFormData={setFormData} readOnlyReason={
        draft.recoverableDraft ? 'Restore or discard the saved draft above before editing.' :
        !ready ? 'Resolve the draft status above before editing.' :
        saving ? 'Saving your draft. Editing will resume when the save finishes.' : ''
      } />

      <div inert={saving || !ready || undefined}>

      {/* Patient Laboratory Findings & OCR Biomarkers */}
      {/* Phone: title row with the expand arrow, then a full-width insert button. Wider screens: one row. */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-4 sm:p-6 mb-6 transition-colors duration-300">
        <div className="mb-2 flex flex-wrap items-start gap-x-3 gap-y-3 sm:items-center">
          <div className="flex min-w-0 flex-1 items-start gap-3">
            <div className="shrink-0 p-2 rounded-xl bg-indigo-50 dark:bg-indigo-950/40 text-indigo-600 dark:text-indigo-400">
              <FlaskConical size={20} />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <h2 className="text-base font-bold leading-snug text-slate-800 dark:text-slate-100 sm:text-lg">
                  Patient Laboratory Findings & OCR Biomarkers
                </h2>
                {patientLabs.length > 0 && !labError && (
                  <span className="whitespace-nowrap px-2 py-0.5 rounded-full text-xs font-bold bg-indigo-100 dark:bg-indigo-900/40 text-indigo-700 dark:text-indigo-300">
                    {patientLabs.length} {patientLabs.length === 1 ? 'Report' : 'Reports'}
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Biomarkers parsed from clinical lab tests and OCR scanned documents.
              </p>
            </div>
          </div>
          <button
            type="button"
            aria-label={isLabsExpanded ? 'Collapse lab reports' : 'Expand lab reports'} aria-expanded={isLabsExpanded} onClick={() => setIsLabsExpanded(!isLabsExpanded)}
            className="order-2 shrink-0 inline-flex min-h-10 min-w-10 items-center justify-center text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-700/50 transition-colors sm:order-3"
          >
            {isLabsExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
          </button>
          {patientLabs.length > 0 && !labError && (
            <button
              type="button"
              onClick={handleInsertAllLabsToObjective}
              className="order-3 inline-flex min-h-10 w-full items-center justify-center gap-1.5 whitespace-nowrap px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold transition-all shadow-xs sm:order-2 sm:w-auto"
              title="Insert all lab findings into Objective note"
            >
              <Plus size={14} />
              Insert All to Objective
            </button>
          )}
        </div>

        {isLabsExpanded && (
          <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700/60">
            {loadingLabs ? (
              <div className="flex items-center justify-center py-6 text-sm text-slate-400 gap-2">
                <div className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                Loading patient laboratory reports...
              </div>
            ) : labError ? <p>Laboratory reports could not be loaded. Use Retry above.</p> : patientLabs.length === 0 ? (
              <div className="text-center py-6 px-4 bg-slate-50 dark:bg-slate-700/20 rounded-xl border border-dashed border-slate-200 dark:border-slate-700">
                <FlaskConical className="mx-auto text-slate-300 dark:text-slate-600 mb-2" size={28} />
                <p className="text-sm font-semibold text-slate-700 dark:text-slate-300">No laboratory records on file for this patient.</p>
                <p className="text-xs text-slate-400 dark:text-slate-500 mt-0.5">
                  Lab results or scanned photo/PDF reports uploaded in Laboratory Management will appear here.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {patientLabs.map((lab, index) => {
                  const abnormalCount = (lab.biomarkers || []).filter(b => b.status === 'High' || b.status === 'Low').length;
                  return (
                    <div
                      key={lab.id || index}
                      className="p-4 rounded-xl bg-slate-50 dark:bg-slate-700/30 border border-slate-200/80 dark:border-slate-700 hover:border-indigo-300 dark:hover:border-indigo-600/50 transition-all flex flex-col md:flex-row md:items-center justify-between gap-4"
                    >
                      <div className="space-y-2 flex-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-sm text-slate-800 dark:text-slate-100">
                            {lab.test || 'Laboratory Panel'}
                          </span>
                          {lab.type === 'ocr_extracted' && (
                            <span className="px-2 py-0.5 text-[10px] font-bold rounded-sm bg-purple-100 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800">
                              OCR Parsed
                            </span>
                          )}
                          {abnormalCount > 0 ? (
                            <span className="px-2 py-0.5 text-[10px] font-bold rounded-sm bg-rose-100 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 flex items-center gap-1 border border-rose-200 dark:border-rose-800">
                              <AlertTriangle size={10} /> {abnormalCount} source flags
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 text-[10px] font-medium rounded-sm bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 flex items-center gap-1">
                              <CheckCircle2 size={10} /> No source flags recorded
                            </span>
                          )}
                          <span className="rounded-sm border border-slate-200 px-2 py-0.5 text-[10px] text-slate-500 dark:border-slate-600 dark:text-slate-400">{labStateLabel(lab.state, lab)}</span>
                          {lab.date && (
                            <span className="text-xs text-slate-400">
                              • {lab.date}
                            </span>
                          )}
                        </div>

                        {/* Biomarkers chip grid */}
                        {lab.biomarkers && lab.biomarkers.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5 pt-1">
                            {lab.biomarkers.map((bm, bIdx) => {
                              const isHigh = bm.status === 'High';
                              const isLow = bm.status === 'Low';
                              return (
                                <span
                                  key={bIdx}
                                  className={`inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-lg border font-medium ${
                                    isHigh
                                      ? 'bg-rose-50 dark:bg-rose-950/30 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-800/60 font-semibold'
                                      : isLow
                                      ? 'bg-blue-50 dark:bg-blue-950/30 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800/60 font-semibold'
                                      : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700'
                                  }`}
                                >
                                  <span>{bm.name}:</span>
                                  <span className="font-bold">{bm.value}{bm.unit ? ` ${bm.unit}` : ''}</span>
                                  {(isHigh || isLow) && (
                                    <span className="text-[10px] uppercase font-bold tracking-tight">({bm.status})</span>
                                  )}
                                </span>
                              );
                            })}
                          </div>
                        ) : (
                          <p className="text-xs text-slate-500 italic">No structured biomarker parameters detected.</p>
                        )}
                      </div>

                      <div className="flex items-center gap-2 shrink-0">
                        <button
                          type="button"
                          onClick={() => handleInsertLabToObjective(lab)}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-white dark:bg-slate-800 hover:bg-emerald-50 dark:hover:bg-emerald-950/30 text-slate-700 dark:text-slate-200 hover:text-emerald-700 dark:hover:text-emerald-300 rounded-xl text-xs font-semibold border border-slate-200 dark:border-slate-700 hover:border-emerald-300 transition-all shadow-2xs"
                          title="Insert this report into Objective Note"
                        >
                          <Plus size={14} className="text-emerald-600" />
                          Insert to Objective
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      </div>
    </div>
  );
}
