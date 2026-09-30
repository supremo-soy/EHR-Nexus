import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { 
  Activity, 
  ArrowRight, 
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
import { cn } from '../../lib/utils';

export default function WorkspaceConsultation() {
  const { patient, formData, setFormData } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const autoSaveTimerRef = useRef(null);
  const [lastSaved, setLastSaved] = useState(null);
  const [recoverableDraft, setRecoverableDraft] = useState(null);
  const [patientLabs, setPatientLabs] = useState([]);
  const [loadingLabs, setLoadingLabs] = useState(false);
  const [isLabsExpanded, setIsLabsExpanded] = useState(true);

  // Fetch patient laboratory findings and OCR biomarkers
  useEffect(() => {
    let isMounted = true;
    if (patient?.id) {
      setLoadingLabs(true);
      FrontendAPI.getLaboratoryResults(patient.id)
        .then(res => {
          if (isMounted) {
            setPatientLabs(Array.isArray(res) ? res : []);
            setLoadingLabs(false);
          }
        })
        .catch(err => {
          console.error('Failed to load patient labs', err);
          if (isMounted) setLoadingLabs(false);
        });
    } else {
      setPatientLabs([]);
    }
    return () => { isMounted = false; };
  }, [patient?.id]);

  const formatLabReportHTML = (lab) => {
    const dateStr = lab.date ? ` (${lab.date})` : '';
    let html = `<p><strong>${lab.test || 'Laboratory Findings'}${dateStr}:</strong></p>`;
    if (lab.biomarkers && lab.biomarkers.length > 0) {
      html += `<ul>`;
      lab.biomarkers.forEach(bm => {
        const isAbnormal = bm.status === 'High' || bm.status === 'Low';
        const statusBadge = isAbnormal ? ` [<strong>${bm.status.toUpperCase()}</strong>]` : '';
        const ref = (bm.referenceRange || bm.ref) && (bm.referenceRange !== 'N/A' && bm.ref !== 'N/A') ? ` (Ref: ${bm.referenceRange || bm.ref})` : '';
        const unit = bm.unit ? ` ${bm.unit}` : '';
        html += `<li>${bm.name}: <strong>${bm.value}${unit}</strong>${statusBadge}${ref}</li>`;
      });
      html += `</ul>`;
    } else if (lab.notes || lab.findings) {
      html += `<p>${lab.notes || lab.findings}</p>`;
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
    if (!patientLabs.length) {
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

  const draftKey = patient?.id ? `ehr_nexus_draft_${patient.id}` : null;

  // Check for recoverable draft on initial mount
  useEffect(() => {
    if (!draftKey) return;
    try {
      const saved = localStorage.getItem(draftKey);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed?.formData && (parsed.formData.subjective || parsed.formData.objective)) {
          // Check if it has content different from empty
          setRecoverableDraft(parsed);
        }
      }
    } catch (e) {
      console.error('Failed to read draft from localStorage', e);
    }
  }, [draftKey]);

  const handleRestoreDraft = () => {
    if (recoverableDraft?.formData) {
      setFormData(prev => ({ ...prev, ...recoverableDraft.formData }));
      addToast(`Restored draft from ${new Date(recoverableDraft.savedAt).toLocaleTimeString()}`, 'success');
      setRecoverableDraft(null);
    }
  };

  const handleDiscardDraft = () => {
    if (draftKey) {
      localStorage.removeItem(draftKey);
    }
    setRecoverableDraft(null);
    addToast('Unsaved draft discarded.', 'info');
  };

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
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

  // Debounced Auto-Save to localStorage
  useEffect(() => {
    if (!draftKey) return;
    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
    }
    autoSaveTimerRef.current = setTimeout(() => {
      if (formData?.subjective || formData?.objective || formData?.assessment || formData?.plan) {
        const now = new Date();
        localStorage.setItem(draftKey, JSON.stringify({
          formData,
          savedAt: now.toISOString()
        }));
        setLastSaved(now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
      }
    }, 2000);

    return () => clearTimeout(autoSaveTimerRef.current);
  }, [formData, draftKey]);

  const handleSave = () => {
    if (draftKey && formData) {
      localStorage.setItem(draftKey, JSON.stringify({
        formData,
        savedAt: new Date().toISOString()
      }));
      setLastSaved(new Date().toLocaleTimeString());
    }
    addToast('SOAP note saved to draft.', 'success');
  };

  const handleSignAndComplete = async () => {
    if (!formData?.subjective && !formData?.objective && !formData?.assessment && !formData?.plan) {
      addToast('Cannot sign an empty note.', 'error');
      return;
    }

    addToast('Signing consultation...', 'info');
    try {
      // Update patient profile with new vitals and problems if any exist
      if (formData.bp || formData.hr || formData.temp || formData.weight || formData.height || formData.allergies || formData.problems) {
        const patientUpdate = {};
        if (formData.bp || formData.hr || formData.temp || formData.weight || formData.height) {
          patientUpdate.vitals = {
            ...patient.vitals,
            bp: formData.bp || patient.vitals?.bp,
            hr: formData.hr || patient.vitals?.hr,
            temp: formData.temp || patient.vitals?.temp,
            weight: formData.weight || patient.vitals?.weight,
            height: formData.height || patient.vitals?.height
          };
        }
        if (formData.allergies) {
          patientUpdate.allergies = formData.allergies.split(',').map(s => s.trim()).filter(Boolean);
        }
        if (formData.problems) {
          patientUpdate.activeProblems = formData.problems.split(',').map(s => s.trim()).filter(Boolean);
        }
        await FrontendAPI.updatePatient(patient.id, patientUpdate);
      }

      const submissionData = {
        patientId: patient.id,
        soap: formData
      };
      
      await FrontendAPI.createConsultation(submissionData);
      if (draftKey) {
        localStorage.removeItem(draftKey);
      }
      addToast('Consultation completed successfully!', 'success');
      navigate('/dashboard/consultations');
    } catch (e) {
      console.error(e);
      addToast('Failed to sign consultation.', 'error');
    }
  };

  const isFieldFilled = (val) => {
    if (!val) return false;
    // Strip HTML tags and whitespace/entities to check for real text
    const text = String(val)
      .replace(/<[^>]*>/g, '')
      .replace(/&nbsp;/g, ' ')
      .trim();
    return text.length > 0;
  };

  const isFormEmpty = 
    !isFieldFilled(formData?.subjective) &&
    !isFieldFilled(formData?.objective) &&
    !isFieldFilled(formData?.bp) &&
    !isFieldFilled(formData?.hr) &&
    !isFieldFilled(formData?.temp) &&
    !isFieldFilled(formData?.weight) &&
    !isFieldFilled(formData?.height);

  const handleProceedToDiagnostics = () => {
    if (isFormEmpty) {
      addToast('Please enter patient symptoms, notes, or vitals before proceeding to AI diagnostics.', 'warning');
      return;
    }
    addToast('Analyzing symptoms & vitals...', 'info');
    navigate(`/workspace/${patient.id}/diagnostic-engine`);
  };

  const handleAISuggest = async (field) => {
    addToast(`Generating AI suggestion for ${field}...`, 'info');
    try {
      const suggestion = await FrontendAPI.generateAISuggestion(field, patient, formData);
      if (suggestion) {
        handleRichTextChange(field, (formData?.[field] || '') + '<br/><br/>' + suggestion);
        addToast(`AI Suggestion added to ${field}.`, 'success');
      } else {
        addToast('No suggestions available.', 'info');
      }
    } catch (e) {
      addToast('Failed to generate AI suggestion.', 'error');
    }
  };
  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      {recoverableDraft && (
        <div className="bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 rounded-2xl p-4 mb-6 flex items-center justify-between gap-4 animate-in fade-in slide-in-from-top-2">
          <div className="flex items-center gap-3">
            <span className="p-2 rounded-xl bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-300 text-lg">
              ⚠️
            </span>
            <div>
              <p className="text-sm font-bold text-amber-900 dark:text-amber-200">
                Unsaved consultation draft detected
              </p>
              <p className="text-xs text-amber-700 dark:text-amber-400">
                Last auto-saved {new Date(recoverableDraft.savedAt).toLocaleTimeString()} on this device.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleRestoreDraft}
              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-xl text-xs font-bold transition-all shadow-sm"
            >
              Restore Draft
            </button>
            <button
              onClick={handleDiscardDraft}
              className="px-3 py-1.5 bg-white dark:bg-slate-800 hover:bg-amber-100/50 text-slate-600 dark:text-slate-300 border border-amber-200 dark:border-amber-800 rounded-xl text-xs font-medium transition-all"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Clinical Notes (S&O)</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Record patient subjective complaints and objective findings.</p>
        </div>
        <div className="flex items-center gap-3">
          {lastSaved && (
            <span className="text-xs text-slate-400 dark:text-slate-500 font-medium flex items-center gap-1">
              <Save size={14} className="text-emerald-500" /> Auto-saved {lastSaved}
            </span>
          )}
          <button 
            onClick={handleSave}
            className="flex items-center gap-1.5 px-3 py-2 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl text-xs font-semibold transition-all border border-slate-200 dark:border-slate-700"
          >
            <Save size={16} />
            Save Draft
          </button>
          <button 
            type="button"
            onClick={handleProceedToDiagnostics}
            disabled={isFormEmpty}
            title={isFormEmpty ? "Enter clinical notes, symptoms, or vitals before proceeding to AI diagnostics" : "Proceed to AI Diagnostics"}
            className={cn(
              "flex items-center gap-2 px-6 py-2 rounded-xl transition-all font-bold",
              isFormEmpty
                ? "bg-slate-200 dark:bg-slate-700 text-slate-400 dark:text-slate-500 cursor-not-allowed shadow-none border border-slate-300/60 dark:border-slate-600"
                : "bg-primary text-white hover:bg-primary/90 transition-all shadow-md cursor-pointer"
            )}
          >
            Proceed to Diagnostics
            <ArrowRight size={18} />
          </button>
        </div>
      </div>

      {/* Vitals & Context Section */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 mb-6 transition-colors duration-300">
        <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
          <Activity className="text-primary" size={20} />
          Vitals & Context Updates
        </h2>
        
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-4">
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-md">
                <Activity size={14} />
              </span>
              Blood Pressure
            </label>
            <input type="text" name="bp" value={formData?.bp || ''} onChange={handleChange} placeholder="120/80" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-rose-100 dark:bg-rose-900/30 text-rose-600 dark:text-rose-400 rounded-md">
                <Heart size={14} />
              </span>
              Heart Rate
            </label>
            <input type="text" name="hr" value={formData?.hr || ''} onChange={handleChange} placeholder="72 bpm" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 rounded-md">
                <Thermometer size={14} />
              </span>
              Temperature
            </label>
            <input type="text" name="temp" value={formData?.temp || ''} onChange={handleChange} placeholder="98.6 °F" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-md">
                <Scale size={14} />
              </span>
              Weight
            </label>
            <input type="text" name="weight" value={formData?.weight || ''} onChange={handleChange} placeholder="150 lbs" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-indigo-100 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400 rounded-md">
                <Ruler size={14} />
              </span>
              Height
            </label>
            <input type="text" name="height" value={formData?.height || ''} onChange={handleChange} placeholder="5'10&quot;" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
        </div>

        <div className="mt-4 p-4 bg-slate-50 dark:bg-slate-700/30 rounded-xl border border-slate-100 dark:border-slate-700/60">
          <h3 className="text-sm font-bold text-slate-700 dark:text-slate-200 mb-3 flex items-center gap-2">
            <FileText size={16} className="text-primary" />
            Patient Medical Background
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Blood Type</span>
              <span className="text-sm font-medium text-slate-800 dark:text-slate-200">{patient?.bloodType || 'Unknown'}</span>
            </div>
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Allergies</span>
              <div className="flex flex-wrap gap-1">
                {patient?.allergies && patient.allergies.length > 0 && patient.allergies[0] !== 'None Known' && patient.allergies[0] !== '' ? 
                  patient.allergies.map((a, i) => <span key={i} className="px-2 py-0.5 bg-danger/10 text-danger rounded text-xs font-bold">{a}</span>) : 
                  <span className="text-sm text-slate-500">None Known</span>
                }
              </div>
            </div>
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Chronic Diseases</span>
              <div className="flex flex-wrap gap-1">
                {patient?.chronicDiseases && patient.chronicDiseases.length > 0 ? 
                  patient.chronicDiseases.map((d, i) => <span key={i} className="px-2 py-0.5 bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-400 rounded text-xs font-bold">{d}</span>) : 
                  <span className="text-sm text-slate-500">None Known</span>
                }
              </div>
            </div>
          </div>
          {/* Removed Consultation Diagnoses field per user request */}
        </div>
      </div>

      {/* Patient Laboratory Findings & OCR Biomarkers */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 mb-6 transition-colors duration-300">
        <div className="flex justify-between items-center mb-2">
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-xl bg-indigo-50 dark:bg-indigo-950/40 text-indigo-600 dark:text-indigo-400">
              <FlaskConical size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">
                  Patient Laboratory Findings & OCR Biomarkers
                </h2>
                {patientLabs.length > 0 && (
                  <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-indigo-100 dark:bg-indigo-900/40 text-indigo-700 dark:text-indigo-300">
                    {patientLabs.length} {patientLabs.length === 1 ? 'Report' : 'Reports'}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Biomarkers parsed from clinical lab tests and OCR scanned documents.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {patientLabs.length > 0 && (
              <button
                type="button"
                onClick={handleInsertAllLabsToObjective}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-all shadow-sm"
                title="Insert all lab findings into Objective note"
              >
                <Plus size={14} />
                Insert All to Objective
              </button>
            )}
            <button
              type="button"
              onClick={() => setIsLabsExpanded(!isLabsExpanded)}
              className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-700/50 transition-colors"
            >
              {isLabsExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
            </button>
          </div>
        </div>

        {isLabsExpanded && (
          <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700/60">
            {loadingLabs ? (
              <div className="flex items-center justify-center py-6 text-sm text-slate-400 gap-2">
                <div className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                Loading patient laboratory reports...
              </div>
            ) : patientLabs.length === 0 ? (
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
                            <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-purple-100 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800">
                              OCR Parsed
                            </span>
                          )}
                          {abnormalCount > 0 ? (
                            <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-rose-100 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 flex items-center gap-1 border border-rose-200 dark:border-rose-800">
                              <AlertTriangle size={10} /> {abnormalCount} Abnormal
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 flex items-center gap-1">
                              <CheckCircle2 size={10} /> Normal
                            </span>
                          )}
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

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Subjective */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-colors duration-300">
          <div className="flex justify-between items-center mb-2">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Subjective</h2>
            <span className="text-xs font-bold text-primary bg-primary/10 dark:bg-primary/20 px-2 py-1 rounded">S</span>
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
                className="px-2 py-0.5 text-xs font-medium rounded bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:text-primary hover:border-primary border border-slate-200 dark:border-slate-600 transition-all shadow-2xs"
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
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-colors duration-300">
          <div className="flex justify-between items-center mb-2">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Objective</h2>
            <span className="text-xs font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-100 dark:bg-emerald-900/30 px-2 py-1 rounded">O</span>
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
                className="px-2 py-0.5 text-xs font-medium rounded bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:text-emerald-600 hover:border-emerald-500 border border-slate-200 dark:border-slate-600 transition-all shadow-2xs"
                title={`Insert ${key} template`}
              >
                {key}
              </button>
            ))}
            {patientLabs.length > 0 && (
              <button
                type="button"
                onClick={handleInsertAllLabsToObjective}
                className="flex items-center gap-1 px-2.5 py-0.5 text-xs font-bold rounded bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 border border-emerald-200 dark:border-emerald-800 transition-all shadow-2xs ml-auto"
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
  );
}
