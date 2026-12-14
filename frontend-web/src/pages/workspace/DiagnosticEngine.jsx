import { addReferenceCode } from '../../utils/diagnosisEntries';
import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { useLocation, useNavigate, useOutletContext, useParams } from 'react-router-dom';
import { BrainCircuit, ArrowRight, ArrowLeft, RefreshCw, BookOpen, Search, Plus, Check, X, ShieldAlert } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../../components/ui/ToastProvider';
import { searchICD10, ICD10_CATEGORIES, ICD10_DATABASE } from '../../utils/icd10Data';
import { analyzeDiagnostics, hasDiagnosticFindings } from '../../utils/diagnosticAnalysis';
import { diagnosticInputIssues } from '../../utils/diagnosticInputs';
import FindingReviewPanel from '../../components/consultations/FindingReviewPanel';
import DiagnosticEvidence from '../../components/consultations/DiagnosticEvidence';
import AiAnalyzingAnimation from '../../components/consultations/AiAnalyzingAnimation';
import { diagnosticSourceKey } from '../../utils/workspaceFlow';
import AiNotice from '../../components/ui/AiNotice';
import { isExtraSuggestion, suggestionNote, NOT_LISTED_REMINDER } from '../../utils/diagnosticSuggestions';

const buttonClass = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-40 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700';
const escapeHtml = value => String(value || '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));

export default function DiagnosticEngine() {
  const { id, patientId } = useParams();
  const { patient, formData, setFormData, setAiData } = useOutletContext();
  const currentPatientId = patientId || id || patient.id;
  const navigate = useNavigate();
  const location = useLocation();
  const { addToast } = useToast();
  const [analysis, setAnalysis] = useState({status:'loading',correlations:[]});
  const [cds, setCds] = useState({cards:[],error:null});
  const [retry, setRetry] = useState(0);
  const taskRef = useRef(null);
  const [reviewSelection,setReviewSelection] = useState({key:null,ids:[]});
  const activeRequestRef = useRef(null);
  const submissionRef = useRef(null);
  const [feedbackMap, setFeedbackMap] = useState({});
  const [feedbackSaving, setFeedbackSaving] = useState(null);
  const [reviewSaving, setReviewSaving] = useState(false);
  const [icdQuery, setIcdQuery] = useState('');
  const [category, setCategory] = useState('All');
  const [browseCodes, setBrowseCodes] = useState(false);
  const clinicalKey = diagnosticSourceKey(formData);
  const inputVersion = formData.diagnosticInputVersion;
  const support = inputVersion && formData.diagnosticSupport?.inputVersion === inputVersion && formData.diagnosticSupport.patientId === currentPatientId ? formData.diagnosticSupport : null;
  const notesKey = `${currentPatientId}:${inputVersion || clinicalKey}`;
  const reviewIds = reviewSelection.key === notesKey ? reviewSelection.ids : support?.reviewIds || null;
  const reviewSignature = JSON.stringify(reviewIds || []);
  const stableReviewIds = useMemo(() => JSON.parse(reviewSignature), [reviewSignature]);
  const current = useMemo(()=>({...JSON.parse(clinicalKey),...(stableReviewIds.length ? {findingReviewIds:stableReviewIds} : {})}),[clinicalKey,stableReviewIds]);
  const requestKey = `${notesKey}:${reviewSignature}`;
  const persistedTask = support?.reviewSignature === reviewSignature ? support : null;
  const persistSupport = useCallback(fields => {
    if (!inputVersion) return;
    setFormData(previous => previous.diagnosticInputVersion !== inputVersion || previous.completionCommand ? previous : ({ ...previous, diagnosticSupport: { ...previous.diagnosticSupport, inputVersion, patientId: currentPatientId, ...fields } }));
  }, [inputVersion, currentPatientId, setFormData]);
  useEffect(()=>{activeRequestRef.current = requestKey;},[requestKey]);
  const findingsPresent = hasDiagnosticFindings(current);
  const calculatorInputsPresent = ['rr','spo2','spo2Scale','consciousness','cardiovascularInputs'].some(key=>current[key] !== undefined && current[key] !== null && current[key] !== '');
  const visibleAnalysis = analysis.key === requestKey ? analysis : {status:'loading',correlations:[]};
  const results = visibleAnalysis.correlations.filter(item=>item.rankingScore != null);
  const provenance = visibleAnalysis.correlations.find(item=>item.provenance)?.provenance;
  const calculatorResult = visibleAnalysis.correlations[0];
  const chosenCodes = new Set([...String(formData.finalDiagnosis || '').matchAll(/\[ICD-10: ([^\]]+)\]/g)].map(match=>match[1]));
  const icdResults = useMemo(()=>searchICD10(icdQuery,category),[icdQuery,category]);

  useEffect(()=>{
    let active = true;
    FrontendAPI.getCDSHookCards(currentPatientId).then(response=>{ if(active) setCds({cards:response.cards || [],error:null}); }).catch(()=>{ if(active) setCds({cards:[],error:'Medication screening could not be loaded. Use the prescribing review before signing.'}); });
    return ()=>{active=false;};
  },[currentPatientId,retry]);

  useEffect(()=>{
    let active = true;
    const run = async () => {
      setAnalysis({key:requestKey,status:'loading',correlations:[]});
      setFeedbackMap({});
      setAiData?.({correlations:[]});
      const issues = diagnosticInputIssues(current);
      if (issues.length) {
        setAnalysis({key:requestKey,status:'invalid-input',issues,correlations:[]});
        return;
      }
      if (!findingsPresent && !calculatorInputsPresent) {
        setAnalysis({key:requestKey,status:'missing-findings',correlations:[]});
        return;
      }
      try {
        if (submissionRef.current?.key !== requestKey) submissionRef.current={key:requestKey,id:persistedTask?.requestId || crypto.randomUUID()};
        const existingTaskId = taskRef.current?.key === requestKey ? taskRef.current.id : persistedTask?.taskId;
        persistSupport({ reviewSignature, reviewIds: reviewIds || [], requestId: submissionRef.current.id, taskId: existingTaskId || null });
        const result = await analyzeDiagnostics(FrontendAPI, {
          patientId:currentPatientId,current,requestId:submissionRef.current.id,
          taskId:existingTaskId,
          onTaskId:taskId=>{taskRef.current={key:requestKey,id:taskId};persistSupport({taskId});}, isCurrent:()=>active,
        });
        if (!active || result.status === 'cancelled') return;
        setAnalysis({...result,key:requestKey});
        if (result.status === 'success') setAiData?.({correlations:result.correlations,inputVersion,patientId:currentPatientId,reviewSignature});
      } catch(error) {
        if(active) setAnalysis({key:requestKey,status:'error',correlations:[],restartTask:error.restartTask || error.status === 409,error:error.message || 'Diagnostic support is unavailable. Please retry.'});
      }
    };
    // This delay avoids submitting a separate durable job for every keystroke.
    const timer=setTimeout(run,350);
    return ()=>{active=false;clearTimeout(timer);};
  // Task metadata is persisted without becoming a new clinical input or restarting this run.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  },[currentPatientId,current,findingsPresent,calculatorInputsPresent,requestKey,retry,setAiData,persistSupport]);

  const refreshAnalysis = () => {
    if (visibleAnalysis.status === 'success' || visibleAnalysis.restartTask) { taskRef.current=null; submissionRef.current=null; persistSupport({taskId:null,requestId:null}); }
    setRetry(value=>value+1);
  };
  const correctFinding = async (taskId,payload) => {
    const key = requestKey;
    setReviewSaving(true);
    let response;
    try { response = await FrontendAPI.correctDiagnosticFinding(taskId,payload); }
    finally { setReviewSaving(false); }
    if (!Array.isArray(response.reviewIds) || !response.reviewIds.length) throw new Error('The saved correction could not be confirmed. Retry the same correction.');
    if (activeRequestRef.current !== key) return;
    taskRef.current=null;submissionRef.current=null;
    setAiData?.({correlations:[]});
    setFeedbackMap({});
    setReviewSelection({key:notesKey,ids:response.reviewIds});
    persistSupport({reviewIds:response.reviewIds,reviewSignature:JSON.stringify(response.reviewIds),taskId:null,requestId:null});
    addToast('Correction saved. Reanalyzing the reviewed findings.','success');
  };
  const goTo = step => navigate(`/workspace/${currentPatientId}/${step}${location.search}`);
  const addDiagnosis = item => {
    if(chosenCodes.has(item.code)) return;
    setFormData(previous=>({...addReferenceCode(previous, item),
      assessment:[previous.assessment,`<p><strong>Clinician-selected diagnosis:</strong> ${escapeHtml(item.description)} (ICD-10: ${item.code})</p>`].filter(Boolean).join(''),
    }));
    addToast(`Added ${item.code} to your assessment.`, 'success');
  };
  const recordFeedback = async (item,action) => {
    setFeedbackSaving(item.predictionId || item.condition);
    try {
      await FrontendAPI.submitAIFeedback({patientId:currentPatientId,condition:item.condition,action,
        metadata:{taskId:item.taskId,predictionId:item.predictionId,confidence:item.confidence,snomedCode:item.snomedCode,icd10Code:item.icd10Code}});
      if (action === 'rejected') {
        setAiData?.(previous => previous?.correlations === analysis.correlations
          ? { ...previous, dismissed: [...(previous.dismissed || []), item.predictionId || item.condition] }
          : previous);
      }
      setFeedbackMap(previous=>({...previous,[item.predictionId || item.condition]:action}));
      addToast('Review feedback recorded. No model update was performed.','success');
    } catch(error) { addToast(error.message || 'Feedback could not be saved.','error'); }
    finally { setFeedbackSaving(null); }
  };
  const accepted = results.filter(item=>feedbackMap[item.predictionId || item.condition] === 'accepted');
  const copyReviewed = () => {
    if(!accepted.length || reviewSaving) return;
    const text=accepted.map(item=>`<p><strong>Reviewed differential:</strong> ${escapeHtml(item.condition)}<br/>${escapeHtml(item.summary)}</p>`).join('');
    setFormData(previous=>({...previous,assessment:(previous.assessment || '')+text}));
    goTo('assessment');
  };

  return <div className="mx-auto max-w-6xl space-y-6 pb-8">
    <header className="flex flex-wrap items-center justify-between gap-4">
      <div><h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900 dark:text-white"><BrainCircuit size={24} className="text-primary"/>Diagnostic support</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">AI support is optional. You can continue to your clinical assessment at any time.</p></div>
      <button type="button" onClick={()=>goTo('assessment')} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-blue-700">Assessment and Plan<ArrowRight size={16}/></button>
    </header>
    <AiNotice kind="diagnosis" />

    <section aria-label="Diagnostic analysis" className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700">
        <div><h2 className="text-base font-semibold text-slate-900 dark:text-white">Finding-based suggestions</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Uses Subjective and Objective notes. Your Assessment is preserved separately.</p></div>
        <button type="button" disabled={visibleAnalysis.status === 'loading' || reviewSaving} onClick={refreshAnalysis} className={buttonClass}><RefreshCw size={14}/>{visibleAnalysis.status === 'pending' ? 'Check existing job' : 'Run again'}</button>
      </div>
      <div className="p-5">
        {visibleAnalysis.status === 'invalid-input' && <div role="alert" className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-900"><h3 className="font-semibold">Review measured inputs</h3><ul className="mt-2 list-disc space-y-1 pl-5">{visibleAnalysis.issues.map(issue=><li key={issue.field}>{issue.message}</li>)}</ul><button type="button" onClick={()=>goTo('consultation')} className={`${buttonClass} mt-3`}>Edit clinical notes<ArrowLeft size={14}/></button></div>}
        <FindingReviewPanel key={requestKey} result={calculatorResult} onCorrect={correctFinding} disabled={visibleAnalysis.status !== 'success'}/>
        {calculatorResult?.coverage && <div className="mb-4 rounded-xl border border-slate-200 p-4 text-xs leading-5 text-slate-600 dark:border-slate-700 dark:text-slate-300">
          <div className="flex flex-wrap justify-between gap-2"><strong>{results.length ? `${results.length} suggestions for review` : 'Ranking withheld: insufficient supported evidence'}</strong><span>{calculatorResult.coverage.conditionCount} conditions in the local library</span></div>
          <p className="mt-1">{calculatorResult.coverage.scope}</p>
          {calculatorResult.coverage.unmappedFindings?.length > 0 && <p className="mt-2">Outside the condition mappings: {calculatorResult.coverage.unmappedFindings.join(', ')}.</p>}
          {calculatorResult.coverage.resultsNotUsed?.length > 0 && <p className="mt-2">Older results not counted: {calculatorResult.coverage.resultsNotUsed.map(row=>`${row.result}${row.date ? ` (${row.date})` : ''}`).join('; ')}.</p>}
          <details className="mt-2"><summary className="cursor-pointer">Library coverage and withheld matches</summary><p className="mt-2">{calculatorResult.coverage.supportedConditions.join(', ')}</p><ul className="mt-2 space-y-2">{calculatorResult.coverage.withheldCandidates.map(item=><li key={item.condition}><strong>{item.condition}:</strong> {item.reasons.join('; ')}.{item.missingFindings.length > 0 && ` Not documented or unresolved: ${item.missingFindings.join(', ')}.`}</li>)}</ul></details>
        </div>}
        {visibleAnalysis.status === 'loading' && <AiAnalyzingAnimation/>}
        {visibleAnalysis.status === 'error' && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:border-red-800 dark:bg-red-950/30 dark:text-red-200"><h3 className="font-semibold">Analysis could not complete</h3><p className="mt-1">{visibleAnalysis.error}</p></div>}
        {visibleAnalysis.status === 'pending' && <div role="status" className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-800 dark:border-blue-800 dark:bg-blue-950/30 dark:text-blue-200"><h3 className="font-semibold">Calculation is still queued or running</h3><p className="mt-1">The worker has not returned a result yet. Check the existing job to continue waiting.</p></div>}
        {visibleAnalysis.status === 'missing-findings' && <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-900/40"><h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Add findings to use diagnostic support</h3><p className="mt-1 text-sm leading-6 text-slate-500 dark:text-slate-400">An Assessment alone does not generate a ranking. Record symptoms and examination findings in Clinical Notes (S&amp;O), or continue with your own assessment.</p><button type="button" onClick={()=>goTo('consultation')} className={`${buttonClass} mt-3`}><ArrowLeft size={14}/>Edit clinical notes</button></div>}
        {visibleAnalysis.status === 'success' && results.length === 0 && <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-900/40"><h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Analysis complete: no supported finding matches</h3><p className="mt-1 text-sm leading-6 text-slate-500 dark:text-slate-400">{calculatorResult?.coverage ? calculatorResult.summary : 'The current rules did not produce a ranking from the documented findings.'} This does not rule out a condition. Continue with clinician assessment or revise the notes.</p><button type="button" onClick={()=>goTo('consultation')} className={`${buttonClass} mt-3`}>Review clinical notes<ArrowRight size={14}/></button></div>}
        {results.length > 0 && <p role="note" className="mb-4 flex items-start gap-2 rounded-xl border border-slate-300 bg-slate-100 p-4 text-sm font-semibold leading-6 text-slate-900 dark:border-slate-600 dark:bg-slate-900/60 dark:text-slate-100"><ShieldAlert size={18} className="mt-0.5 shrink-0"/>{NOT_LISTED_REMINDER}</p>}
        {results.length > 0 && <div className="space-y-3">{results.map((item, index)=><div key={item.predictionId || item.condition} className="space-y-3">
          {isExtraSuggestion(item) && !isExtraSuggestion(results[index - 1]) && <h3 className="pt-2 text-sm font-semibold text-slate-700 dark:text-slate-200">Also review</h3>}
          <article className="rounded-xl border border-slate-200 p-4 dark:border-slate-600">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="text-base font-semibold text-slate-900 dark:text-white">{isExtraSuggestion(item) ? item.condition : `${index + 1}. ${item.condition}`}</h3>{suggestionNote(item) && <p className={`mt-1 text-xs font-semibold ${item.cantMiss ? 'text-red-700 dark:text-red-300' : 'text-blue-700 dark:text-blue-300'}`}>{suggestionNote(item)}</p>}{item.icd10Code && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">ICD-10 {item.icd10Code}</p>}</div>
            <div className="flex gap-2">{feedbackMap[item.predictionId || item.condition] ? <span className={'status-pill rounded-full px-3 py-2 text-xs font-semibold '+(feedbackMap[item.predictionId || item.condition] === 'accepted' ? 'status-pill-done' : 'status-pill-problem')}>{feedbackMap[item.predictionId || item.condition] === 'accepted' ? 'Acceptance recorded' : 'Dismissed'}</span> : <><button type="button" disabled={feedbackSaving !== null || reviewSaving} onClick={()=>recordFeedback(item,'accepted')} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-[#059669] bg-[#059669] px-3 text-xs font-semibold text-white transition-colors hover:bg-[#047857] disabled:opacity-40"><Check size={14}/>Accept</button><button type="button" disabled={feedbackSaving !== null || reviewSaving} onClick={()=>recordFeedback(item,'rejected')} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-[#fecdd3] bg-white px-3 text-xs font-semibold text-[#be123c] transition-colors hover:bg-[#fff1f2] disabled:opacity-40 dark:border-[#9f1239] dark:bg-transparent dark:text-[#fda4af] dark:hover:bg-[#4c0519]/40"><X size={14}/>Dismiss</button></>}</div>
          </div>
          <p className="mt-3 text-sm leading-6 text-slate-600 dark:text-slate-300">{item.summary}</p>
          <DiagnosticEvidence evidence={item.evidence}/>
          <details className="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400"><summary className="cursor-pointer rounded-sm font-medium">Evidence and optional calculator results</summary>
            <div className="mt-3 space-y-2 leading-5"><p>Matched findings: {(item.matches || []).join(', ') || 'None'}</p><p>Historical matches: {(item.historicalMatches || []).join(', ') || 'None'}</p><p>Reviewed lab findings: {(item.reviewedLabContext || item.xaiBreakdown?.labEvidence || []).join('; ') || 'None supplied'} (recent verified results that match a condition count in its ranking; normal or negative results can count against it)</p>
            {item.news2Risk && <p>NEWS2: {item.news2Risk.score ?? 'Unavailable'} / {item.news2Risk.category}. {item.news2Risk.protocol} {item.news2Risk.missingInputs?.length ? `Missing: ${item.news2Risk.missingInputs.join(', ')}` : ''}</p>}
            {item.qsofaRisk && <p>qSOFA: {item.qsofaRisk.score ?? 'Unavailable'} / {item.qsofaRisk.score == null ? 'Required inputs missing' : item.qsofaRisk.isSepsisRisk ? 'Assessment prompt' : 'Sepsis is not excluded'}</p>}
            {item.ascvdRisk && <p>2013 PCE estimate: {item.ascvdRisk.score == null ? 'Unavailable' : `${item.ascvdRisk.score}%`} / {item.ascvdRisk.category}. {item.ascvdRisk.limitation}</p>}
            </div>
          </details>
        </article></div>)}{accepted.length > 0 && <button type="button" onClick={copyReviewed} disabled={reviewSaving} className={buttonClass}>Copy accepted differentials to Assessment<ArrowRight size={14}/></button>}</div>}
        {calculatorResult && [calculatorResult.news2Risk,calculatorResult.qsofaRisk,calculatorResult.ascvdRisk].some(result=>result?.score != null) && <div className="mt-4 space-y-2 border-t border-slate-100 pt-4 dark:border-slate-700">
          <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Available calculator results</h3>
          {calculatorResult.news2Risk?.score != null && <div role={['red','orange'].includes(calculatorResult.news2Risk.color) ? 'alert' : undefined} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-5 text-slate-900 dark:border-slate-800 dark:bg-slate-950/30 dark:text-slate-200"><strong>NEWS2: {calculatorResult.news2Risk.score} / {calculatorResult.news2Risk.category}</strong><p>{calculatorResult.news2Risk.protocol}</p></div>}
          {calculatorResult.qsofaRisk?.score != null && <p className="text-xs text-slate-600 dark:text-slate-300">qSOFA: {calculatorResult.qsofaRisk.score}/3 / {calculatorResult.qsofaRisk.isSepsisRisk ? 'Assessment prompt' : 'Sepsis is not excluded'}</p>}
          {calculatorResult.ascvdRisk?.score != null && <p className="text-xs leading-5 text-slate-600 dark:text-slate-300">2013 PCE reference estimate: {calculatorResult.ascvdRisk.score}%. {calculatorResult.ascvdRisk.limitation}</p>}
        </div>}
        {provenance && <details className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400"><summary className="cursor-pointer rounded-sm">Engine status and limitations</summary><p className="mt-2 leading-5">Engine {provenance.engineVersion}. Ranking policy {provenance.rankingPolicyVersion || 'legacy'}. ML: {provenance.mlStatus}. {provenance.mlReason} Execution: {provenance.executionPath}. Context: {provenance.contextStatus}; verified reports: {provenance.verifiedLabCount}. Clinical validation pending.</p></details>}
      </div>
      <p className="flex items-start gap-2 border-t border-slate-100 bg-slate-50/60 px-5 py-3 text-xs leading-5 text-slate-500 dark:border-slate-700 dark:bg-slate-900/20 dark:text-slate-400"><ShieldAlert size={15} className="mt-0.5 shrink-0"/>Suggestions are unvalidated finding matches and require clinician review. Diagnosis, prescribing, and testing remain clinician decisions.</p>
    </section>

    {cds.error && <p role="alert" className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800 dark:border-slate-800 dark:bg-slate-950/30 dark:text-slate-200">{cds.error}</p>}
    {cds.cards.filter(card=>card.indicator === 'critical').map((card,index)=><div key={index} role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-red-800 dark:border-red-800 dark:bg-red-950/30 dark:text-red-200"><h3 className="text-sm font-semibold">{card.summary}</h3><p className="mt-1 text-sm leading-6">{card.detail}</p></div>)}
    {cds.cards.some(card=>card.indicator !== 'critical') && <details className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800"><summary className="cursor-pointer rounded-sm text-sm font-semibold text-slate-700 dark:text-slate-200">Medication screening notes</summary><div className="mt-3 space-y-3">{cds.cards.filter(card=>card.indicator !== 'critical').map((card,index)=><div key={index}><h3 className="text-xs font-semibold text-slate-700 dark:text-slate-200">{card.summary}</h3><p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">{card.detail}</p></div>)}</div></details>}

    <section aria-labelledby="diagnostic-library-heading" className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-700 dark:bg-slate-800">
      <h2 id="diagnostic-library-heading" className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white"><BookOpen size={18} className="text-teal-600"/>Diagnosis coding</h2><p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">Search the local ICD-10 reference list and add your selected diagnosis to Assessment. Coding search does not generate an AI diagnosis.</p>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row"><div className="relative min-w-0 flex-1"><Search size={16} className="absolute left-3 top-3 text-slate-400"/><input aria-label="Search ICD-10 codes" value={icdQuery} onChange={event=>setIcdQuery(event.target.value)} placeholder="Search diagnosis or code..." className="min-h-10 w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-sm text-slate-800 dark:border-slate-600 dark:bg-slate-900 dark:text-white"/></div><select aria-label="Diagnosis category" value={category} onChange={event=>setCategory(event.target.value)} className="min-h-10 max-w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-600 sm:max-w-60 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-200">{ICD10_CATEGORIES.map(value=><option key={value}>{value}</option>)}</select></div>
      {icdQuery.trim() || category !== 'All' || browseCodes ? <><p className="my-3 text-xs text-slate-500 dark:text-slate-400">{icdResults.length} matching code{icdResults.length === 1 ? '' : 's'}{chosenCodes.size ? ` / ${chosenCodes.size} selected in this encounter` : ''}</p><div className="max-h-80 space-y-2 overflow-y-auto pr-1">{icdResults.map(item=><div key={item.code} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-900/30"><div className="min-w-0 flex-1"><p className="break-words text-sm font-semibold text-slate-800 dark:text-slate-100"><span className="mr-2 rounded-sm bg-teal-50 px-2 py-1 font-mono text-xs text-teal-700 dark:bg-teal-950 dark:text-teal-300">{item.code}</span>{item.description}</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{item.category}</p></div><button type="button" disabled={chosenCodes.has(item.code)} aria-label={`Add ${item.code} to diagnosis`} onClick={()=>addDiagnosis(item)} className="inline-flex min-h-10 shrink-0 items-center gap-1.5 rounded-lg bg-teal-600 px-3 text-xs font-semibold text-white hover:bg-teal-700 disabled:bg-slate-100 disabled:text-slate-500 dark:disabled:bg-slate-700 dark:disabled:text-slate-300">{chosenCodes.has(item.code) ? <><Check size={14}/>Added</> : <><Plus size={14}/>Add diagnosis</>}</button></div>)}{icdResults.length === 0 && <p className="py-4 text-sm text-slate-500">No matching codes in the local reference list. Try another diagnosis name or code.</p>}</div></> : <button type="button" onClick={()=>setBrowseCodes(true)} className={`${buttonClass} mt-4`}>Browse {ICD10_DATABASE.length} reference codes</button>}
    </section>
  </div>;
}
