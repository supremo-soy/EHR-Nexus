import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate, useOutletContext, useParams } from 'react-router-dom';
import { 
  BrainCircuit, 
  CheckCircle2, 
  Microscope, 
  Pill,
  ArrowRight,
  ChevronRight,
  ShieldAlert,
  AlertCircle,
  Activity,
  Check,
  X,
  Search,
  BookOpen,
  Plus,
  Tag,
  Filter
} from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../../components/ui/ToastProvider';
import { formatClinicalAge } from '../../utils/clinicalFormatters';
import { searchICD10, ICD10_CATEGORIES } from '../../utils/icd10Data';

export default function DiagnosticEngine() {
  const { id, patientId: routePatientId } = useParams();
  const { patient, formData, setFormData, aiData, setAiData, setOrdersMeds, setOrdersLabs } = useOutletContext();
  const currentPatientId = routePatientId || id || patient?.id;
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [correlations, setCorrelations] = useState([]);
  const [cdsCards, setCdsCards] = useState([]);
  const [isAnalyzing, setIsAnalyzing] = useState(true);
  const [feedbackMap, setFeedbackMap] = useState({});

  // ICD-10 Search & Diagnostic Coding State
  const [icdQuery, setIcdQuery] = useState('');
  const [selectedIcdCategory, setSelectedIcdCategory] = useState('All');
  const [addedIcdCodes, setAddedIcdCodes] = useState(new Set());
  const [showAllIcdResults, setShowAllIcdResults] = useState(false);

  const icdResults = useMemo(() => {
    return searchICD10(icdQuery, selectedIcdCategory);
  }, [icdQuery, selectedIcdCategory]);

  const handleAddICD10Diagnosis = (icdItem) => {
    setAddedIcdCodes(prev => new Set(prev).add(icdItem.code));

    const formattedDiag = `${icdItem.description} [ICD-10: ${icdItem.code}]`;
    const currentFinal = formData?.finalDiagnosis || '';
    const updatedFinal = currentFinal 
      ? (currentFinal.includes(icdItem.code) ? currentFinal : `${currentFinal}; ${formattedDiag}`)
      : formattedDiag;

    const currentAssessment = formData?.assessment || '';
    const assessmentSnippet = `<p><strong>Confirmed Clinical Diagnosis:</strong> ${icdItem.description} (ICD-10: ${icdItem.code})</p>`;
    const updatedAssessment = currentAssessment 
      ? `${currentAssessment}<br/>${assessmentSnippet}`
      : assessmentSnippet;

    setFormData(prev => ({
      ...prev,
      finalDiagnosis: updatedFinal,
      assessment: updatedAssessment
    }));

    // Add to active correlations if not already present
    setCorrelations(prev => {
      if (prev.some(c => c.icd10Code === icdItem.code || c.condition.toLowerCase() === icdItem.description.toLowerCase())) {
        return prev;
      }
      return [
        {
          condition: icdItem.description,
          probability: 100,
          confidence: 'High',
          icd10Code: icdItem.code,
          hasHistoricalCorrelation: false,
          matches: ['Clinician ICD-10 Selection'],
          summary: `Directly confirmed and coded by clinician via ICD-10 classification (${icdItem.category}).`,
          recommendedMeds: icdItem.commonMeds || [],
          recommendedLabs: icdItem.commonLabs || []
        },
        ...prev
      ];
    });

    setFeedbackMap(prev => ({ ...prev, [icdItem.description]: 'accepted' }));
    addToast(`Added ${icdItem.code} - ${icdItem.description} to Consultation Assessment!`, 'success');
  };

  const handleFeedback = async (item, action) => {
    setFeedbackMap(prev => ({ ...prev, [item.condition]: action }));
    try {
      await FrontendAPI.submitAIFeedback({
        patientId: patient?.id,
        condition: item.condition,
        action: action,
        metadata: {
          probability: item.probability,
          confidence: item.confidence,
          snomedCode: item.snomedCode,
          icd10Code: item.icd10Code
        }
      });
      if (action === 'accepted') {
        addToast(`Diagnosis '${item.condition}' confirmed & recorded to active learning model.`, 'success');
      } else {
        addToast(`Diagnosis '${item.condition}' dismissed. Feedback recorded.`, 'info');
      }
    } catch (err) {
      console.error("Failed to submit feedback:", err);
      addToast("Feedback could not be synced.", "error");
    }
  };

  const handleAddMed = (medName) => {
    if (setOrdersMeds) {
      setOrdersMeds(prev => [...prev, { name: medName }]);
      addToast(`${medName} added to pending orders.`, 'success');
    }
  };

  const handleAddLab = (labName) => {
    if (setOrdersLabs) {
      setOrdersLabs(prev => [...prev, { name: labName }]);
      addToast(`${labName} added to pending lab requests.`, 'success');
    }
  };

  const handleUseAIResults = () => {
    if (!correlations || correlations.length === 0) return;
    
    let aiAssessmentText = '';
    let aiPlanText = '';
    
    correlations.forEach(item => {
       aiAssessmentText += `Possible Diagnosis: ${item.condition}<br/>`;
       if (item.summary) aiAssessmentText += `Clinical Reasoning: ${item.summary}<br/>`;
       aiAssessmentText += `<br/>`;
       
       if (item.recommendedMeds && item.recommendedMeds.length > 0) {
           aiPlanText += `Suggested Medications: ${item.recommendedMeds.join(', ')}<br/>`;
       }
       if (item.recommendedLabs && item.recommendedLabs.length > 0) {
           aiPlanText += `Suggested Labs: ${item.recommendedLabs.join(', ')}<br/>`;
       }
    });
    
    const existingAssessment = formData?.assessment || '';
    const existingPlan = formData?.plan || '';
    
    setFormData(prev => ({
      ...prev,
      assessment: existingAssessment + (existingAssessment ? '<br/><br/>' : '') + aiAssessmentText,
      plan: existingPlan + (existingPlan ? '<br/><br/>' : '') + aiPlanText
    }));
    
    addToast('AI results copied to Assessment and Plan.', 'success');
    navigate(`/workspace/${patient.id}/assessment`);
  };

  useEffect(() => {
    let isMounted = true;
    const analyze = async () => {
      try {
        // 1. Fetch CDS Hooks cards
        try {
          const cdsRes = await FrontendAPI.getCDSHookCards(patient.id);
          if (isMounted) {
            setCdsCards(cdsRes.cards || []);
          }
        } catch (e) {
          console.error("CDS Hooks failed:", e);
        }

        // 2. Fetch history and run async correlation task
        const history = await FrontendAPI.getConsultations(patient.id);
        const currentData = formData || {};
        const response = await FrontendAPI.correlateDiagnostics(patient, history, currentData);
        
        let finalCorrelations = [];
        if (response.status === 'accepted' && response.taskId) {
          const taskId = response.taskId;
          // Poll for task execution status
          for (let i = 0; i < 40; i++) {
            await new Promise(r => setTimeout(r, 500));
            if (!isMounted) return;
            
            const task = await FrontendAPI.getTaskStatus(taskId);
            if (task.status === 'SUCCESS') {
              finalCorrelations = task.result || [];
              break;
            } else if (task.status === 'FAILED') {
              console.error("Task execution failed:", task.error);
              break;
            }
          }
        } else {
          finalCorrelations = response.correlations || [];
        }
        
        if (isMounted) {
          setCorrelations(finalCorrelations);
          if (setAiData) setAiData({ correlations: finalCorrelations });
          setIsAnalyzing(false);
        }
      } catch (err) {
        console.error(err);
        if (isMounted) setIsAnalyzing(false);
      }
    };
    
    // Add small delay for realistic loading effect
    const timer = setTimeout(() => {
      analyze();
    }, 1500);
    
    return () => { 
      isMounted = false;
      clearTimeout(timer);
    };
  }, [patient.id]);

  if (isAnalyzing) {
    return (
      <div className="h-full flex flex-col items-center justify-center min-h-[60vh] max-w-2xl mx-auto text-center space-y-6">
        <div className="relative w-24 h-24">
          <div className="absolute inset-0 rounded-full border-4 border-slate-100 dark:border-slate-800"></div>
          <div className="absolute inset-0 rounded-full border-4 border-primary border-t-transparent animate-spin"></div>
          <BrainCircuit className="absolute inset-0 m-auto text-primary animate-pulse" size={40} />
        </div>
        <div>
          <h2 className="text-2xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Correlation Engine Running</h2>
          <p className="text-slate-500 dark:text-slate-400 mt-2">Analyzing Patient Symptoms (SOAP), Vital Signs, and Past Clinical History...</p>
        </div>
        
        <div className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-1.5 overflow-hidden">
          <div className="bg-primary h-1.5 rounded-full animate-[progress_2.5s_ease-in-out_forwards]" style={{width: '0%'}}></div>
        </div>
        <style dangerouslySetInnerHTML={{__html: `
          @keyframes progress {
            0% { width: 0%; }
            50% { width: 60%; }
            100% { width: 100%; }
          }
        `}} />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <BrainCircuit className="text-primary" size={24} />
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Diagnostic Insights</h1>
          </div>
          <p className="text-slate-500 dark:text-slate-400 mt-1">
            AI-correlated differentials for <strong className="text-slate-700 dark:text-slate-200">{patient?.name || 'Patient'}</strong> ({patient?.gender ? `${patient.gender}, ` : ''}{formatClinicalAge(patient)}) based on clinical notes, vitals, and medical history.
          </p>
        </div>
        <button 
          onClick={() => navigate(`/workspace/${patient.id}/assessment`)}
          className="flex items-center gap-2 px-6 py-3 bg-slate-800 hover:bg-slate-900 dark:bg-slate-700 dark:hover:bg-slate-600 text-white rounded-xl transition-all shadow-md font-bold"
        >
          Proceed to Assessment & Plan
          <ArrowRight size={20} />
        </button>
      </div>

      <div className="bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/30 rounded-xl p-4 mb-8 flex items-start gap-4">
        <ShieldAlert className="text-amber-500 shrink-0 mt-0.5" size={24} />
        <div>
          <h4 className="font-bold text-amber-800 dark:text-amber-300">Clinical Decision Support</h4>
          <p className="text-sm text-amber-700 dark:text-amber-400 mt-1 leading-relaxed">
            These suggestions are generated by the EHR Nexus Correlation Engine. They are intended to support, not replace, clinical judgment. Please review all correlations before finalizing orders.
          </p>
        </div>
      </div>

      {/* CDS Alerts (CDS Hooks Cards) */}
      {cdsCards.length > 0 && (
        <div className="space-y-4 mb-8">
          {cdsCards.map((card, cIdx) => (
            <div 
              key={cIdx} 
              className={`p-5 rounded-2xl border flex items-start gap-4 transition-all duration-300 ${
                card.indicator === 'critical' 
                  ? 'bg-rose-50 dark:bg-rose-950/20 border-rose-200 dark:border-rose-900/30 text-rose-800 dark:text-rose-200 shadow-sm shadow-rose-100 dark:shadow-none' 
                  : 'bg-blue-50 dark:bg-blue-950/20 border-blue-200 dark:border-blue-900/30 text-blue-800 dark:text-blue-200 shadow-sm shadow-blue-100 dark:shadow-none'
              }`}
            >
              <AlertCircle className={card.indicator === 'critical' ? 'text-rose-500 shrink-0 mt-0.5' : 'text-blue-500 shrink-0 mt-0.5'} size={24} />
              <div className="flex-1">
                <h4 className="font-bold flex items-center gap-2 text-base">
                  {card.summary}
                  <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${
                    card.indicator === 'critical' 
                      ? 'bg-rose-100 dark:bg-rose-900/30 border-rose-200 dark:border-rose-800/40 text-rose-700 dark:text-rose-300' 
                      : 'bg-blue-100 dark:bg-blue-900/30 border-blue-200 dark:border-blue-800/40 text-blue-700 dark:text-blue-300'
                  }`}>
                    {card.indicator}
                  </span>
                </h4>
                <p className="text-sm mt-1.5 opacity-90 leading-relaxed">{card.detail}</p>
                {card.source && (
                  <p className="text-xs mt-3 flex items-center gap-1.5 font-medium opacity-75">
                    Source: 
                    <a 
                      href={card.source.url} 
                      target="_blank" 
                      rel="noopener noreferrer" 
                      className="underline hover:text-primary transition-colors inline-flex items-center"
                    >
                      {card.source.label}
                    </a>
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ICD-10 Diagnostic Library & Quick Search */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 p-6 mb-8">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-5">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-teal-50 dark:bg-teal-950/40 text-teal-600 dark:text-teal-400 flex items-center justify-center shrink-0">
              <BookOpen size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100">
                  ICD-10 Diagnostic Library & Search
                </h3>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-teal-100 dark:bg-teal-900/30 text-teal-700 dark:text-teal-300 border border-teal-200 dark:border-teal-800 uppercase tracking-wider">
                  Clinical Coding
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Search standard ICD-10 clinical diagnoses to attach to consultation notes, evidence-based medication orders, and lab panels.
              </p>
            </div>
          </div>

          {/* Added counter badge */}
          {addedIcdCodes.size > 0 && (
            <span className="text-xs font-bold px-3 py-1.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/40 flex items-center gap-1.5 self-start md:self-auto">
              <CheckCircle2 size={14} /> {addedIcdCodes.size} Diagnosis{addedIcdCodes.size > 1 ? 'es' : ''} Added to Assessment
            </span>
          )}
        </div>

        {/* Search input & category filter */}
        <div className="space-y-3 mb-5">
          <div className="relative">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
            <input 
              type="text"
              value={icdQuery}
              onChange={(e) => setIcdQuery(e.target.value)}
              placeholder="Search by diagnosis name, symptom, or code (e.g., E11, Hypertension, Asthma, Cough, Dengue, Fever)..."
              className="w-full pl-10 pr-10 py-2.5 text-sm bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 rounded-xl outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 text-slate-800 dark:text-slate-100 placeholder:text-slate-400 transition-all"
            />
            {icdQuery && (
              <button 
                type="button" 
                onClick={() => setIcdQuery('')}
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X size={16} />
              </button>
            )}
          </div>

          {/* Category filter pills */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 scrollbar-none text-xs">
            <span className="text-slate-400 shrink-0 font-medium flex items-center gap-1 mr-1">
              <Filter size={12} /> Filter:
            </span>
            {ICD10_CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setSelectedIcdCategory(cat)}
                className={`px-3 py-1 rounded-lg font-medium whitespace-nowrap transition-all ${
                  selectedIcdCategory === cat
                    ? 'bg-teal-600 text-white shadow-sm'
                    : 'bg-slate-100 dark:bg-slate-700/60 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {/* Results grid */}
        <div className="space-y-2.5">
          {(showAllIcdResults ? icdResults : icdResults.slice(0, 6)).map((item) => {
            const isAdded = addedIcdCodes.has(item.code);
            return (
              <div 
                key={item.code}
                className={`p-3.5 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-3 ${
                  isAdded 
                    ? 'bg-emerald-50/50 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-900/40' 
                    : 'bg-slate-50/70 dark:bg-slate-900/40 border-slate-200/80 dark:border-slate-700/80 hover:border-teal-300 dark:hover:border-teal-700'
                }`}
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2 py-0.5 rounded font-mono font-bold text-xs bg-teal-100 dark:bg-teal-900/40 text-teal-800 dark:text-teal-200 border border-teal-200 dark:border-teal-800">
                      {item.code}
                    </span>
                    <h4 className="font-bold text-sm text-slate-800 dark:text-slate-100 truncate">
                      {item.description}
                    </h4>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-200/70 dark:bg-slate-700/60 text-slate-600 dark:text-slate-400 font-medium">
                      {item.category}
                    </span>
                  </div>

                  {/* Common standard meds & labs tags */}
                  <div className="flex items-center gap-3 text-[11px] text-slate-500 dark:text-slate-400 flex-wrap pt-0.5">
                    {item.commonMeds && item.commonMeds.length > 0 && (
                      <span className="flex items-center gap-1">
                        <Pill size={12} className="text-indigo-500" />
                        <span className="font-medium text-slate-600 dark:text-slate-300">Suggested Rx:</span> {item.commonMeds.slice(0, 2).join(', ')}
                      </span>
                    )}
                    {item.commonLabs && item.commonLabs.length > 0 && (
                      <span className="flex items-center gap-1">
                        <Microscope size={12} className="text-teal-500" />
                        <span className="font-medium text-slate-600 dark:text-slate-300">Workup:</span> {item.commonLabs.slice(0, 2).join(', ')}
                      </span>
                    )}
                  </div>
                </div>

                {/* Action button */}
                <div className="flex items-center gap-2 shrink-0 self-end md:self-auto">
                  {isAdded ? (
                    <span className="px-3 py-1.5 text-xs font-bold text-emerald-700 dark:text-emerald-300 bg-emerald-100 dark:bg-emerald-950/40 rounded-lg flex items-center gap-1.5 border border-emerald-200 dark:border-emerald-800">
                      <CheckCircle2 size={14} /> Added to Assessment
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleAddICD10Diagnosis(item)}
                      className="px-3 py-1.5 text-xs font-bold text-white bg-teal-600 hover:bg-teal-700 rounded-lg transition-colors flex items-center gap-1.5 shadow-sm active:scale-[0.98]"
                    >
                      <Plus size={14} /> Add to Diagnosis
                    </button>
                  )}
                </div>
              </div>
            );
          })}

          {icdResults.length === 0 && (
            <div className="p-6 text-center text-xs text-slate-500 dark:text-slate-400 bg-slate-50 dark:bg-slate-900/30 rounded-xl border border-slate-200/60 dark:border-slate-700/60">
              No ICD-10 diagnostic codes found matching "{icdQuery}". Try searching by organ system or general symptom.
            </div>
          )}

          {icdResults.length > 6 && (
            <div className="pt-2 flex justify-center">
              <button
                type="button"
                onClick={() => setShowAllIcdResults(prev => !prev)}
                className="text-xs font-bold text-teal-600 dark:text-teal-400 hover:underline outline-none"
              >
                {showAllIcdResults ? `Show Fewer Codes` : `View All ${icdResults.length} Matching Codes`}
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="space-y-6">
        {correlations.length > 0 ? correlations.map((item, idx) => (
          <div key={idx} className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden transition-all hover:shadow-md duration-300">
            <div className="p-6 border-b border-slate-100 dark:border-slate-700 flex items-start justify-between bg-slate-50/50 dark:bg-slate-800/50">
              <div className="w-full">
                <div className="flex items-center justify-between mb-5 border-b border-slate-100 dark:border-slate-700 pb-3 flex-wrap gap-3">
                  <div className="flex items-center gap-3 flex-wrap">
                    <h3 className="text-xl font-bold text-slate-800 dark:text-slate-100">{item.condition}</h3>
                    {item.hasHistoricalCorrelation && (
                      <span className="px-2 py-1 rounded-md text-[10px] font-bold bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400 border border-blue-100 dark:border-blue-800/30 flex items-center gap-1 uppercase tracking-wider">
                        <Activity size={12} />
                        Historical Correlation
                      </span>
                    )}
                    {item.snomedCode && (
                      <span className="px-2 py-1 rounded-md text-[10px] font-bold bg-purple-50 dark:bg-purple-900/20 text-purple-600 dark:text-purple-400 border border-purple-100 dark:border-purple-800/30 flex items-center gap-1 uppercase tracking-wider">
                        SNOMED: {item.snomedCode}
                      </span>
                    )}
                    {item.icd10Code && (
                      <span className="px-2 py-1 rounded-md text-[10px] font-bold bg-teal-50 dark:bg-teal-900/20 text-teal-600 dark:text-teal-400 border border-teal-100 dark:border-teal-800/30 flex items-center gap-1 uppercase tracking-wider">
                        ICD-10: {item.icd10Code}
                      </span>
                    )}
                  </div>

                  {/* Clinician-in-the-Loop Feedback Controls */}
                  <div className="flex items-center gap-2">
                    {feedbackMap[item.condition] === 'accepted' ? (
                      <span className="px-3 py-1.5 bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-xs font-bold rounded-xl flex items-center gap-1.5 border border-emerald-200 dark:border-emerald-800 animate-in fade-in duration-300">
                        <CheckCircle2 size={14} /> Confirmed by Clinician
                      </span>
                    ) : feedbackMap[item.condition] === 'rejected' ? (
                      <span className="px-3 py-1.5 bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 text-xs font-bold rounded-xl flex items-center gap-1.5 border border-slate-200 dark:border-slate-700 animate-in fade-in duration-300">
                        <X size={14} /> Dismissed
                      </span>
                    ) : (
                      <div className="flex items-center gap-2">
                        <button 
                          onClick={() => handleFeedback(item, 'accepted')}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-100 dark:hover:bg-emerald-900/50 border border-emerald-200 dark:border-emerald-800 rounded-xl text-xs font-bold transition-all hover-lift"
                          title="Confirm diagnosis and train AI"
                        >
                          <Check size={14} /> Accept
                        </button>
                        <button 
                          onClick={() => handleFeedback(item, 'rejected')}
                          className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 dark:bg-slate-800 hover:bg-red-50 dark:hover:bg-red-950/30 text-slate-600 dark:text-slate-400 hover:text-red-600 dark:hover:text-red-400 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-bold transition-all hover-lift"
                          title="Dismiss suggestion"
                        >
                          <X size={14} /> Dismiss
                        </button>
                      </div>
                    )}
                  </div>
                </div>
                
                <div className="space-y-4">
                  {/* Summary of Findings */}
                  <div>
                    <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1.5">Summary of Findings</h4>
                    <p className="text-slate-600 dark:text-slate-300 text-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 p-3.5 rounded-xl shadow-sm leading-relaxed">
                      {item.summary || `Findings indicate possible ${item.condition.replace('Predicted: ', '')}.`}
                    </p>
                  </div>
                  
                  {/* Overall Confidence & Citations */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
                    <div>
                      <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1.5">Overall Confidence</h4>
                      <span className={`px-3 py-1 rounded-lg text-sm font-bold inline-flex items-center gap-2 shadow-sm ${
                        item.confidence === 'High' ? 'bg-success/10 text-success border border-success/20' : 'bg-warning/10 text-warning border border-warning/20'
                      }`}>
                        {item.confidence} ({item.probability}% Probability)
                      </span>
                    </div>
                    {item.evidenceCitation && (
                      <div className="text-xs text-slate-500 dark:text-slate-400 max-w-md flex items-start gap-1.5 bg-slate-50 dark:bg-slate-900/60 p-2.5 rounded-xl border border-slate-100 dark:border-slate-700/50">
                        <AlertCircle size={14} className="text-primary shrink-0 mt-0.5" />
                        <span>
                          <strong>Guideline Citation:</strong> {item.evidenceCitation}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* NEWS2 & qSOFA Sepsis / Clinical Deterioration Scorecard */}
                  {item.news2Risk && (
                    <div className="mt-4 bg-slate-50 dark:bg-slate-900/40 p-4 rounded-xl border border-slate-100 dark:border-slate-700">
                      <div className="flex justify-between items-center mb-2 flex-wrap gap-2">
                        <div className="flex items-center gap-2">
                          <ShieldAlert size={16} className={item.news2Risk.color === 'red' ? 'text-red-500' : item.news2Risk.color === 'orange' ? 'text-orange-500' : item.news2Risk.color === 'yellow' ? 'text-yellow-500' : 'text-emerald-500'} />
                          <div>
                            <h4 className="text-xs font-bold text-slate-700 dark:text-slate-200 uppercase tracking-wider">
                              NEWS2 Score: {item.news2Risk.score} • {item.news2Risk.category}
                            </h4>
                            <p className="text-[10px] text-slate-400">National Early Warning Score (Royal College of Physicians)</p>
                          </div>
                        </div>
                        {item.qsofaRisk && (
                          <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                            item.qsofaRisk.isSepsisRisk 
                              ? 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300 animate-pulse border border-red-300 dark:border-red-700' 
                              : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                          }`}>
                            qSOFA: {item.qsofaRisk.score}/3 {item.qsofaRisk.isSepsisRisk ? '🚨 High Sepsis Risk' : '✓ Stable'}
                          </span>
                        )}
                      </div>
                      
                      <div className="text-xs text-slate-600 dark:text-slate-300 mt-2 bg-white dark:bg-slate-900 p-2.5 rounded-lg border border-slate-100 dark:border-slate-800 leading-relaxed">
                        <strong>Clinical Protocol:</strong> {item.news2Risk.protocol}
                      </div>
                    </div>
                  )}

                  {/* ASCVD Cardiovascular Risk Calculator */}
                  {item.ascvdRisk && item.ascvdRisk.score > 0 && (
                    <div className="mt-4 bg-slate-50 dark:bg-slate-900/40 p-4 rounded-xl border border-slate-100 dark:border-slate-700">
                      <div className="flex justify-between items-center mb-2">
                        <div>
                          <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">10-Year ASCVD Risk Score</h4>
                          <p className="text-[10px] text-slate-400">ACC/AHA Cardiovascular Risk Prediction</p>
                        </div>
                        <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                          item.ascvdRisk.category === 'High Risk' ? 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300' :
                          item.ascvdRisk.category === 'Intermediate Risk' ? 'bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-300' :
                          item.ascvdRisk.category === 'Borderline Risk' ? 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-300' :
                          'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-300'
                        }`}>
                          {item.ascvdRisk.category}
                        </span>
                      </div>
                      
                      <div className="flex items-center gap-4">
                        <div className="flex-1 bg-slate-200 dark:bg-slate-700 h-3 rounded-full overflow-hidden shadow-inner border border-slate-100 dark:border-slate-800">
                          <div 
                            className={`h-3 rounded-full transition-all duration-500 ${
                              item.ascvdRisk.category === 'High Risk' ? 'bg-red-500' :
                              item.ascvdRisk.category === 'Intermediate Risk' ? 'bg-orange-500' :
                              item.ascvdRisk.category === 'Borderline Risk' ? 'bg-yellow-500' :
                              'bg-green-500'
                            }`}
                            style={{ width: `${Math.min(100, item.ascvdRisk.score * 3)}%` }}
                          ></div>
                        </div>
                        <span className="text-sm font-bold text-slate-800 dark:text-slate-100 whitespace-nowrap">
                          {item.ascvdRisk.score}%
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Explainable AI (XAI) Attribution Breakdown */}
                  {item.xaiBreakdown && (
                    <div className="mt-4 bg-slate-50 dark:bg-slate-900/50 p-4 rounded-xl border border-slate-200/80 dark:border-slate-700">
                      <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
                        <div className="flex items-center gap-2">
                          <BrainCircuit size={16} className="text-primary" />
                          <h4 className="text-xs font-bold text-slate-700 dark:text-slate-200 uppercase tracking-wider">
                            Explainable AI: Clinical Reasoning Attribution
                          </h4>
                        </div>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-primary/10 text-primary border border-primary/20">
                          Multi-Modal Fusion
                        </span>
                      </div>

                      {/* Weight Contribution Progress Bar */}
                      {item.xaiBreakdown.percentages && (
                        <div className="mb-4">
                          <div className="flex justify-between text-[11px] font-semibold text-slate-500 dark:text-slate-400 mb-1.5 flex-wrap gap-2">
                            <span>Symptom NLP ({item.xaiBreakdown.percentages.symptoms}%)</span>
                            <span>Lab Biomarkers ({item.xaiBreakdown.percentages.labs}%)</span>
                            <span>History ({item.xaiBreakdown.percentages.history}%)</span>
                            <span>Random Forest ML ({item.xaiBreakdown.percentages.mlModel}%)</span>
                          </div>
                          <div className="h-2.5 w-full bg-slate-200 dark:bg-slate-700 rounded-full flex overflow-hidden">
                            <div style={{ width: `${item.xaiBreakdown.percentages.symptoms}%` }} className="bg-primary" title="Symptoms"></div>
                            <div style={{ width: `${item.xaiBreakdown.percentages.labs}%` }} className="bg-emerald-500" title="Labs"></div>
                            <div style={{ width: `${item.xaiBreakdown.percentages.history}%` }} className="bg-purple-500" title="History"></div>
                            <div style={{ width: `${item.xaiBreakdown.percentages.mlModel}%` }} className="bg-amber-500" title="ML Model"></div>
                          </div>
                        </div>
                      )}

                      {/* Evidence Pill Tags */}
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
                        <div className="bg-white dark:bg-slate-800 p-2.5 rounded-lg border border-slate-200/60 dark:border-slate-700">
                          <span className="block text-[10px] font-bold text-primary uppercase mb-1">Key Symptoms</span>
                          <span className="text-slate-700 dark:text-slate-300 font-medium">
                            {item.xaiBreakdown.symptomsEvidence?.length > 0 ? item.xaiBreakdown.symptomsEvidence.join(', ') : 'None documented'}
                          </span>
                        </div>
                        <div className="bg-white dark:bg-slate-800 p-2.5 rounded-lg border border-slate-200/60 dark:border-slate-700">
                          <span className="block text-[10px] font-bold text-emerald-600 dark:text-emerald-400 uppercase mb-1">Lab Biomarkers</span>
                          <span className="text-slate-700 dark:text-slate-300 font-medium">
                            {item.xaiBreakdown.labEvidence?.length > 0 ? item.xaiBreakdown.labEvidence.join(', ') : 'No abnormal labs'}
                          </span>
                        </div>
                        <div className="bg-white dark:bg-slate-800 p-2.5 rounded-lg border border-slate-200/60 dark:border-slate-700">
                          <span className="block text-[10px] font-bold text-purple-600 dark:text-purple-400 uppercase mb-1">History Link</span>
                          <span className="text-slate-700 dark:text-slate-300 font-medium">
                            {item.xaiBreakdown.historyEvidence?.length > 0 ? item.xaiBreakdown.historyEvidence.join(', ') : 'First presentation'}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* AI Feature Attribution Chart */}
                  {item.featureWeights && item.featureWeights.length > 0 && (
                    <div className="mt-4 bg-slate-50 dark:bg-slate-900/40 p-4 rounded-xl border border-slate-100 dark:border-slate-700">
                      <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-3">AI Feature Attribution (Symptom Weights)</h4>
                      <div className="space-y-2 max-w-lg">
                        {item.featureWeights.map((fw, fwIdx) => {
                          const name = fw.split(' (')[0];
                          const weightStr = fw.includes('+') ? fw.split('+')[1].split('%')[0] : '15';
                          const pct = parseInt(weightStr, 10);
                          return (
                            <div key={fwIdx} className="flex items-center gap-4 text-xs font-medium text-slate-700 dark:text-slate-300">
                              <span className="w-40 truncate">{name}</span>
                              <div className="flex-1 bg-slate-200 dark:bg-slate-700 rounded-full h-2 overflow-hidden">
                                <div className="bg-primary h-2 rounded-full" style={{ width: `${pct * 2.5}%` }}></div>
                              </div>
                              <span className="w-16 text-right font-bold text-primary">+{pct}% weight</span>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Diagnostic Connections */}
                  <div className="pt-2">
                    <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Active Diagnostic Connections</h4>
                    {item.matches.length > 0 ? (
                      <div className="flex gap-2 flex-wrap">
                        {item.matches.map((match, mIdx) => (
                          <span key={mIdx} className="inline-flex items-center gap-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 px-3 py-1.5 rounded-lg text-xs font-bold shadow-sm hover:border-primary/30 transition-colors">
                            <CheckCircle2 size={14} className="text-primary" />
                            {match}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400 italic">No specific clinical markers identified in current session.</p>
                    )}
                  </div>

                  {/* Historical Connections */}
                  {item.hasHistoricalCorrelation && item.historicalMatches && item.historicalMatches.length > 0 && (
                    <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700">
                      <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-2">
                        Past Medical History Matches
                      </h4>
                      <div className="flex gap-2 flex-wrap">
                        {item.historicalMatches.map((match, mIdx) => (
                          <span key={mIdx} className="inline-flex items-center gap-1.5 bg-blue-50/50 dark:bg-blue-950/10 border border-blue-100 dark:border-blue-900/20 text-blue-700 dark:text-blue-400 px-3 py-1.5 rounded-lg text-xs font-bold shadow-sm">
                            <Activity size={14} className="text-blue-500" />
                            {match}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-100 dark:divide-slate-700 bg-slate-50/20 dark:bg-slate-800/20">
              <div className="p-6">
                <h4 className="font-bold text-slate-800 dark:text-slate-200 flex items-center gap-2 mb-4 text-xs uppercase tracking-wider">
                  <Pill size={16} className="text-secondary" />
                  Suggested Medications
                </h4>
                {item.recommendedMeds.length > 0 ? (
                  <ul className="space-y-2">
                    {item.recommendedMeds.map((med, mIdx) => (
                      <li key={mIdx} className="flex justify-between items-center group">
                        <span className="text-sm font-medium text-slate-700 dark:text-slate-300">{med}</span>
                        <button 
                          onClick={() => handleAddMed(med)}
                          className="text-xs px-2.5 py-1.5 bg-primary/10 hover:bg-primary/20 text-primary font-bold rounded-md transition-colors flex items-center"
                        >
                          Add to Orders <ChevronRight size={14} />
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-400 italic">No specific medications recommended.</p>
                )}
              </div>
              
              <div className="p-6">
                <h4 className="font-bold text-slate-800 dark:text-slate-200 flex items-center gap-2 mb-4 text-xs uppercase tracking-wider">
                  <Microscope size={16} className="text-secondary" />
                  Suggested Labs
                </h4>
                {item.recommendedLabs.length > 0 ? (
                  <ul className="space-y-2">
                    {item.recommendedLabs.map((lab, lIdx) => (
                      <li key={lIdx} className="flex justify-between items-center group">
                        <span className="text-sm font-medium text-slate-700 dark:text-slate-300">{lab}</span>
                        <button 
                          onClick={() => handleAddLab(lab)}
                          className="text-xs px-2.5 py-1.5 bg-secondary/10 hover:bg-secondary/20 text-secondary font-bold rounded-md transition-colors flex items-center"
                        >
                          Order Test <ChevronRight size={14} />
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-400 italic">No further testing required.</p>
                )}
              </div>
            </div>
          </div>
        )) : (
          <div className="p-12 text-center flex flex-col items-center justify-center text-slate-500 dark:text-slate-400 bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700">
            <AlertCircle size={48} className="text-slate-300 dark:text-slate-600 dark:text-slate-300 mb-4" />
            <p className="text-xl font-bold text-slate-700 dark:text-slate-200">No strong correlations found.</p>
            <p className="mt-2 text-slate-500 dark:text-slate-400">The AI engine did not detect any significant patterns or clinical alerts based on the provided history and findings.</p>
          </div>
        )}
      </div>
      
      {/* Proceed to Assessment & Plan */}
      <div className="mt-8 flex justify-end gap-3">
        {correlations.length > 0 && (
          <button 
            onClick={handleUseAIResults}
            className="px-6 py-3 bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 rounded-xl hover:bg-indigo-100 dark:hover:bg-indigo-900/50 transition-colors font-bold text-sm flex items-center gap-2"
          >
            Copy AI Results to Assessment
          </button>
        )}
        <button 
          onClick={() => navigate(`/workspace/${currentPatientId}/assessment`)}
          className="px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all font-bold flex items-center gap-2 shadow-lg shadow-primary/20"
        >
          Proceed to Assessment & Plan <ChevronRight size={18} />
        </button>
      </div>
    </div>
  );
}
