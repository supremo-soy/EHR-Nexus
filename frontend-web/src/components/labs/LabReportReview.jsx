import { medicalRecordNumber } from '../../utils/recordPresentation';
import {useRef,useState} from 'react';
import {Plus,Trash2,FileText,RefreshCw,CheckCircle2,AlertCircle,Loader2} from 'lucide-react';
import Modal from '../ui/Modal';
import {FrontendAPI} from '../../services/api';
import {labStateLabel as stateLabel} from '../../utils/labPresentation';
import {documentProcessingLabel} from '../../utils/patientDocuments';
import {doctorReportWork} from '../../utils/labQueuePresentation';
import {labReportName} from '../../utils/labPresentation';
import {recordDay} from '../../utils/patientDiagnoses';
import {displayAppointmentDate} from '../../utils/appointmentPresentation';
import AiNotice from '../ui/AiNotice';

const input='mt-1 w-full min-h-10 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-hidden focus:ring-2 focus:ring-blue-500/30 disabled:bg-slate-50 dark:border-slate-600 dark:bg-slate-900 dark:disabled:bg-slate-800';
const button='inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';
const rangeText=value=>value==null?'':typeof value==='object'?Object.entries(value).map(([key,value])=>`${key}: ${value}`).join(' · '):String(value);
const flags=['uninterpreted','high','low','normal','abnormal'];
const flagValue=value=>flags.includes(String(value||'uninterpreted').toLowerCase())?String(value||'uninterpreted').toLowerCase():String(value);
const editRows=biomarkers=>(biomarkers||[]).map(bm=>({...bm,name:bm.name||'',value:bm.value==null?'':String(bm.value),unit:bm.unit||bm.units||'',status:flagValue(bm.status),referenceRange:rangeText(bm.referenceRange??bm.ref),originalRange:bm.referenceRange??bm.ref}));
const serialize=rows=>rows.map(row=>({name:row.name.trim(),value:row.value.trim(),unit:row.unit.trim()||null,
  referenceRange:row.referenceRange===rangeText(row.originalRange)?row.originalRange??null:row.referenceRange.trim()||null,
  status:row.status||'uninterpreted',...(row.sourceText?{sourceText:row.sourceText}:{}),...(row.source?{source:row.source}:{}),...(row.method?{method:row.method}:{})}));

export default function LabReportReview({onClose,lab,onReviewed,patients=[],onImport,userRole,addToast=()=>{},documentFirst=false,initialIntent='document'}){
  const [snapshot,setSnapshot]=useState(lab);
  const [rows,setRows]=useState(()=>editRows(lab.biomarkers));
  const [patientId,setPatientId]=useState(lab.patientId||'');
  const [notes,setNotes]=useState(lab.notes||'');
  const [confirmed,setConfirmed]=useState(false);
  const [replacementReason,setReplacementReason]=useState('');
  const [documentConfirmed,setDocumentConfirmed]=useState(false);
  const [showResults,setShowResults]=useState(initialIntent==='verification');
  const [draftRetained,setDraftRetained]=useState(false);
  const [busy,setBusy]=useState(''),[error,setError]=useState(''),[conflict,setConflict]=useState(false),[reloaded,setReloaded]=useState(false);
  const lock=useRef(false);
  const draftDirty=useRef(false);
  const legacy=snapshot.sourceCollection==='laboratories'||snapshot.id.startsWith('legacy:');
  const verified=snapshot.state==='verified';
  const automatic=snapshot.automaticVerification;
  const automaticallyVerified=verified&&snapshot.verificationMethod==='automatic';
  const clinical=userRole==='Doctor';
  const multiPatient=Boolean(snapshot.sourceIdentityReview?.multiplePatients);
  const reading=['queued','reading'].includes(snapshot.processingState);
  const laboratory=!snapshot.documentCategory||snapshot.documentCategory==='laboratory';
  const canReview=clinical&&laboratory&&!legacy&&!verified&&!snapshot.replacedBy&&snapshot.documentReviewState!=='replacement-requested';
  const documentMode=documentFirst&&Boolean(snapshot.fileUrl)&&!legacy;
  const resultsVisible=!documentMode||showResults;
  const work=doctorReportWork(snapshot);
  const valid=Boolean(!multiPatient&&patientId&&(rows.length||snapshot.fileUrl)&&rows.length<=300&&rows.every(row=>row.name.trim()&&row.value.trim()));
  const editable=canReview&&!busy;
  const change=(index,field,value)=>{draftDirty.current=true;setRows(previous=>previous.map((row,i)=>i===index?{...row,[field]:value}:row));setConfirmed(false);};
  const reviewDocument=async action=>{
    if(lock.current||(action==='reviewed'&&!documentConfirmed))return;
    lock.current=true;setBusy('saving');setError('');
    try{
      const response=await FrontendAPI.reviewLabDocument(snapshot.id,{expectedRevision:snapshot.revision??0,action,reason:replacementReason});
      if(!response?.lab)throw new Error('Document review could not be confirmed.');
      setSnapshot(response.lab);setConfirmed(false);onReviewed?.(response.lab);
      addToast(action==='reviewed'?'Document marked reviewed; extracted values remain unverified.':'Replacement requested.','success');
    }catch(failure){if(failure.status===409)setConflict(true);setError(failure.message||'Document action failed. Reload before retrying.');}
    finally{lock.current=false;setBusy('');}
  };
  const verify=async()=>{
    if(lock.current||!canReview||!valid||!confirmed||conflict||reading)return;
    lock.current=true;setBusy('saving');setError('');
    try{
      const biomarkers=serialize(rows);
      const response=await FrontendAPI.reviewLabResult(snapshot.id,{expectedRevision:snapshot.revision??0,state:'verified',biomarkers,notes,sourceCompared:true,
        ...(!snapshot.patientId?{patientId}: {})});
      if(response.status!=='success')throw new Error('Verification could not be confirmed. Reload the report before retrying.');
      const updated=response.lab||{...snapshot,patientId,biomarkers,notes,revision:response.revision,state:'verified',status:'verified'};
      setSnapshot(updated);setConflict(false);setConfirmed(false);setReloaded(false);onReviewed?.(updated);addToast('Lab report verified.','success');
    }catch(failure){
      if(failure.status===409){setConflict(true);setConfirmed(false);setError('This report changed since you opened it. Your edits are retained. Load the latest report before verifying.');}
      else setError(failure.message||'Verification failed. Your edits are retained.');
    }finally{lock.current=false;setBusy('');}
  };
  const reload=async()=>{
    if(lock.current)return;
    lock.current=true;setBusy('loading');setError('');
    try{
      const response=await FrontendAPI.getLabResult(snapshot.id);
      if(!response.lab)throw new Error('The latest report could not be loaded.');
      setSnapshot(response.lab);setConflict(false);setConfirmed(false);setDocumentConfirmed(false);setReloaded(true);
      setDraftRetained(draftDirty.current);
      if(!draftDirty.current){setRows(editRows(response.lab.biomarkers));setNotes(response.lab.notes||'');}
      if(response.lab.patientId)setPatientId(response.lab.patientId);
      onReviewed?.(response.lab);
    }catch(failure){setError(failure.message||'Reload failed. Your edits are retained.');}
    finally{lock.current=false;setBusy('');}
  };
  const openSource=()=>FrontendAPI.viewDocument(snapshot.fileUrl).catch(failure=>setError(failure.message));
  return <Modal isOpen onClose={busy==='saving'?()=>{}:onClose} title={documentMode?'Review document':`Lab report · ${snapshot.test||'Result'}`} width="max-w-5xl">
    <div className="space-y-5 p-4 sm:p-6">
      {documentMode?<section className="rounded-xl border border-slate-200 p-4 dark:border-slate-700"><div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><p className="text-xs text-slate-500">Patient</p><h3 className="mt-1 text-lg font-semibold">{snapshot.patientId?snapshot.patient||'Assigned patient':'Patient assignment required'}</h3><p className="mt-2 break-words text-sm font-medium">{labReportName(snapshot)}</p></div><span className="rounded-full border border-slate-200 px-3 py-1 text-xs font-semibold dark:border-slate-600">{work.reviewLabel}</span></div><p className="mt-3 text-xs leading-5 text-slate-500">{work.category} &middot; {work.source} &middot; {work.intakeLabel}{snapshot.reportedAt||snapshot.date?<> &middot; {displayAppointmentDate(recordDay(snapshot.reportedAt||snapshot.date))}</>:null}</p>{snapshot.submissionNotes&&<details className="mt-3 text-xs"><summary className="cursor-pointer font-semibold">Submitted note</summary><p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-500">{snapshot.submissionNotes}</p></details>}{snapshot.replacedBy&&<p className="mt-3 text-xs text-slate-500">This original was replaced. Open the newer document from the queue to review it.</p>}</section>:<div className="flex flex-wrap items-start justify-between gap-3 rounded-xl bg-slate-50 p-4 dark:bg-slate-900/40"><div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Patient</p><p className="mt-1 text-base font-semibold">{snapshot.patientId?snapshot.patient||'Assigned patient':'Patient assignment required'}</p>{snapshot.reportedAt||snapshot.date?<p className="mt-1 text-xs text-slate-500">Reported {displayAppointmentDate(recordDay(snapshot.reportedAt||snapshot.date))}</p>:null}</div><span className={`rounded-full px-3 py-1 text-xs font-semibold ${verified?'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200':'bg-slate-100 text-slate-900 dark:bg-slate-950 dark:text-slate-100'}`}>{documentMode?work.reviewLabel:stateLabel(snapshot.state,snapshot)}</span></div>}
      <div className="flex flex-wrap gap-2">{snapshot.fileUrl&&<button type="button" className={documentMode?"inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700":button} onClick={openSource}><FileText size={16}/>Open original report</button>}<button type="button" className={button} disabled={Boolean(busy)} onClick={reload}><RefreshCw size={16} className={busy==='loading'?'animate-spin':''}/>{busy==='loading'?'Loading latest...':'Reload latest report'}</button></div>
      {error&&<div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:bg-red-950 dark:text-red-200">{error}</div>}
      {snapshot.processingState&&snapshot.fileUrl&&<div className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-700"><p className="font-semibold">{documentProcessingLabel(snapshot)}</p><p className="mt-1 text-slate-500">{automaticallyVerified?'The original remains available. Results were entered automatically after independent readings agreed.':'The original remains available. Extracted values require clinical verification.'}</p>{snapshot.processingMessage&&<p className="mt-1 text-slate-500">{snapshot.processingMessage}</p>}{snapshot.ocrProvenance?.reviewIssues?.length>0&&<details className="mt-2"><summary className="cursor-pointer font-semibold text-slate-700 dark:text-slate-300">Source fields requiring review</summary>{snapshot.ocrProvenance.reviewIssues.map((item,index)=><p key={index} className="mt-2 leading-5">{snapshot.biomarkers?.[item.index]?.name||'Extracted observation'}: {(item.issues||[]).join(' ')}</p>)}</details>}{snapshot.ocrProvenance?.unresolvedLines?.length>0&&<details className="mt-2"><summary className="cursor-pointer font-semibold text-slate-700 dark:text-slate-300">Unresolved source labels</summary>{snapshot.ocrProvenance.unresolvedLines.map((item,index)=><p key={index} className="mt-2 whitespace-pre-wrap leading-5">Page {item.page}, line {item.line}: {item.sourceText}</p>)}</details>}</div>}
      {userRole==='Doctor'&&snapshot.fileUrl&&<AiNotice kind="ocr"/>}
      {!legacy&&snapshot.fileUrl&&snapshot.patientId&&!verified&&!snapshot.replacedBy&&userRole==='Doctor'&&<section className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-700"><h3 className="text-sm font-semibold">Document review</h3><p className="text-xs text-slate-500">Reviewing the original does not verify extracted values or add them to clinical calculations.</p><p className="text-xs font-medium">{snapshot.documentReviewState==='reviewed'?'Document reviewed':snapshot.documentReviewState==='replacement-requested'?'Replacement requested':'Awaiting document review'}</p>{snapshot.documentReviewState!=='replacement-requested'&&<><label className="flex items-start gap-2 text-xs"><input type="checkbox" aria-label="Confirm original document review" checked={documentConfirmed} disabled={Boolean(busy)||conflict} onChange={event=>setDocumentConfirmed(event.target.checked)}/>I have reviewed the original document and confirmed the patient's identity.</label><button type="button" className={button} disabled={!documentConfirmed||Boolean(busy)||conflict||snapshot.documentReviewState==='reviewed'} onClick={()=>reviewDocument('reviewed')}>Mark document reviewed</button><details><summary className="cursor-pointer text-xs font-semibold">Request a replacement</summary><label className="mt-3 block text-xs">Reason shown to the patient<textarea aria-label="Replacement request reason" maxLength={2000} value={replacementReason} disabled={Boolean(busy)} className={`${input} min-h-20`} onChange={event=>setReplacementReason(event.target.value)}/></label><button type="button" className={`${button} mt-2`} disabled={!replacementReason.trim()||Boolean(busy)||conflict} onClick={()=>reviewDocument('replacement-requested')}>Request replacement</button></details></>}{snapshot.documentReviewState==='replacement-requested'&&<p className="whitespace-pre-wrap text-sm text-slate-500">{snapshot.replacementReason}</p>}</section>}
      {automatic&&<AutomaticVerificationSummary automatic={automatic} verified={automaticallyVerified}/>}
      {automaticallyVerified&&clinical&&<AutomaticResultActions snapshot={snapshot} addToast={addToast} onUpdated={updated=>{setSnapshot(updated);setRows(editRows(updated.biomarkers));onReviewed?.(updated);}}/>}
      {legacy&&<div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-900 dark:bg-slate-950 dark:text-slate-100"><p className="font-semibold">This report is in an older format</p><p>Its observations cannot be verified here. Import the original document through Smart OCR to create a patient-assigned report for review.</p>{clinical&&onImport&&<button type="button" className={`${button} mt-3`} onClick={()=>onImport(snapshot)}>Open Smart OCR</button>}</div>}
      {canReview&&!snapshot.patientId&&<label className="block text-sm font-semibold">Assign report to patient<select aria-label="Assign report to patient" className={input} value={patientId} disabled={Boolean(busy)} onChange={event=>{draftDirty.current=true;setPatientId(event.target.value);setConfirmed(false);}}><option value="">Choose a patient</option>{patients.map(patient=><option key={patient.id} value={patient.id}>{patient.name||`${patient.firstName||''} ${patient.lastName||''}`.trim()}{medicalRecordNumber(patient)?` · MRN: ${medicalRecordNumber(patient)}`:''}</option>)}</select><span className="mt-2 block text-xs font-normal text-slate-500">Confirm the patient's identity against the original report before assigning it.</span></label>}
      {reloaded&&<div role="status" className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm leading-6 text-blue-900 dark:bg-blue-950 dark:text-blue-100">{draftRetained?(verified?'The latest report is already verified. Your unsaved draft is retained below for comparison.':'Latest report loaded. Your draft edits are retained. Compare them with the latest saved observations, then confirm the review again.'):'Latest report and saved observations loaded. Confirm the source again before verification.'}
        <details className="mt-2"><summary className="cursor-pointer font-semibold">Latest saved observations</summary><div className="mt-2 space-y-1">{(snapshot.biomarkers||[]).length?(snapshot.biomarkers||[]).map((row,index)=><p key={index}>{row.name}: {String(row.value)} {row.unit||''} · Reference: {rangeText(row.referenceRange??row.ref)||'Not recorded'}</p>):<p>No structured observations saved.</p>}</div></details>
      </div>}
      {documentMode&&laboratory&&<section className="rounded-xl border border-slate-200 p-4 dark:border-slate-700"><div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="text-sm font-semibold">Structured lab results <span className="ml-1 text-slate-500">({snapshot.biomarkers?.length||0})</span></h3><p className="mt-1 max-w-xl text-xs leading-5 text-slate-500">Optional verification is separate from reading the document. Only verified results contribute to clinical calculations and trends.</p></div><button type="button" aria-expanded={showResults} aria-controls="structured-lab-review" className={button} onClick={()=>setShowResults(value=>!value)}>{showResults?'Hide structured results':verified?'View verified results':'Review structured results'}</button></div>{reading&&<p role="status" className="mt-3 text-xs text-slate-500">Automatic reading is in progress. You can review the original now; reload this report when reading finishes.</p>}</section>}
      {resultsVisible&&<div id="structured-lab-review" className="space-y-5">
      {canReview?<section className="rounded-xl border border-slate-200 dark:border-slate-700"><div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 p-4 dark:border-slate-700"><div><h3 className="text-sm font-semibold">Review observations ({rows.length})</h3><p className="mt-1 text-xs text-slate-500">Enter exactly what the original report states, including units and reference intervals.</p></div><button type="button" className={button} disabled={!editable||rows.length>=300} onClick={()=>{draftDirty.current=true;setRows(previous=>[...previous,{name:'',value:'',unit:'',referenceRange:'',status:'uninterpreted'}]);setConfirmed(false);}}><Plus size={16}/>Add observation</button></div>
        <div className="space-y-3 p-4">{!rows.length&&<div className="rounded-lg bg-slate-50 px-4 py-8 text-center dark:bg-slate-900/40"><AlertCircle size={26} className="mx-auto mb-2 text-slate-400"/><p className="text-sm font-semibold">No structured observations yet</p><p className="mt-2 text-sm leading-6 text-slate-500">Add measured results from the original, or review the attached report as a document.</p></div>}
        {rows.map((row,index)=><article key={index} className="rounded-lg border border-slate-200 p-3 dark:border-slate-600"><div className="flex items-center justify-between"><h4 className="text-xs font-semibold text-slate-500">Observation {index+1}</h4><button type="button" className="rounded-sm p-2 text-slate-400 hover:text-red-600 disabled:opacity-50" disabled={!editable} aria-label={`Remove observation ${index+1}`} onClick={()=>{draftDirty.current=true;setRows(previous=>previous.filter((_,i)=>i!==index));setConfirmed(false);}}><Trash2 size={16}/></button></div><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-xs font-semibold">Test name<input aria-label={`Observation name ${index+1}`} className={input} disabled={!editable} value={row.name} onChange={event=>change(index,'name',event.target.value)}/></label>
          <label className="text-xs font-semibold">Result<input aria-label={`Observation result ${index+1}`} className={input} disabled={!editable} value={row.value} onChange={event=>change(index,'value',event.target.value)}/></label>
          <label className="text-xs font-semibold">Unit<input aria-label={`Observation unit ${index+1}`} className={input} disabled={!editable} value={row.unit} placeholder="Not stated" onChange={event=>change(index,'unit',event.target.value)}/></label>
          <label className="text-xs font-semibold">Source reference interval<input aria-label={`Observation range ${index+1}`} className={input} disabled={!editable} value={row.referenceRange} placeholder="Not stated" onChange={event=>change(index,'referenceRange',event.target.value)}/></label>
        </div><label className="mt-3 block max-w-xs text-xs font-semibold">Source flag<select aria-label={`Observation flag ${index+1}`} className={input} disabled={!editable} value={row.status||'uninterpreted'} onChange={event=>change(index,'status',event.target.value)}>{!flags.includes(row.status)&&<option value={row.status}>Source label: {row.status}</option>}{flags.map(flag=><option key={flag} value={flag}>{flag==='uninterpreted'?'Not stated':flag}</option>)}</select></label>{row.sourceText&&<details className="mt-3 text-xs text-slate-500"><summary className="cursor-pointer">Original extracted text</summary><blockquote className="mt-2 whitespace-pre-wrap border-l-2 border-slate-200 pl-3 leading-6">{row.sourceText}</blockquote></details>}</article>)}
        </div>
      </section>:<section><h3 className="mb-3 text-sm font-semibold">Saved observations</h3>{snapshot.biomarkers?.length?<div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700"><table className="w-full text-left text-sm"><thead className="bg-slate-50 dark:bg-slate-900"><tr>{['Test','Result','Unit','Source interval'].map(label=><th key={label} className="p-3 font-semibold">{label}</th>)}</tr></thead><tbody>{snapshot.biomarkers.map((row,index)=><tr key={index} className="border-t border-slate-100 dark:border-slate-700"><td className="p-3">{row.name}</td><td className="p-3">{String(row.value)}</td><td className="p-3">{row.unit||'Not stated'}</td><td className="p-3">{rangeText(row.referenceRange??row.ref)||'Not stated'}</td></tr>)}</tbody></table></div>:<p className="rounded-xl bg-slate-50 p-5 text-sm text-slate-500 dark:bg-slate-900/40">No structured observations saved. Review the original report when available.</p>}</section>}
      {canReview?<label className="block text-sm font-semibold">Review notes<textarea aria-label="Lab review notes" className={`${input} min-h-24`} disabled={Boolean(busy)} value={notes} onChange={event=>{draftDirty.current=true;setNotes(event.target.value);setConfirmed(false);}} placeholder="Record source discrepancies or relevant review notes."/></label>:snapshot.notes?<p className="whitespace-pre-wrap text-sm leading-6 text-slate-500">{snapshot.notes}</p>:null}
      {verified&&reloaded&&draftRetained&&<details className="rounded-xl border border-slate-200 p-4 text-sm dark:border-slate-700"><summary className="cursor-pointer font-semibold">Your unsaved draft</summary>{rows.map((row,index)=><p key={index} className="mt-2">{row.name}: {row.value} {row.unit} · Reference: {row.referenceRange||'Not stated'}</p>)}{notes&&<p className="mt-2 whitespace-pre-wrap">{notes}</p>}</details>}
      {multiPatient&&<p role="alert" className="rounded-xl bg-slate-50 p-3 text-sm text-slate-950 dark:bg-slate-950 dark:text-slate-100">Multiple patient labels were detected. Request separate patient documents before verification. The original remains available.</p>}
      {canReview&&<div className="space-y-4 border-t border-slate-200 pt-4 dark:border-slate-700"><label className="flex items-start gap-3 text-sm"><input type="checkbox" aria-label="Confirm lab source and patient review" className="mt-1" checked={confirmed} disabled={!valid||Boolean(busy)||conflict||reading} onChange={event=>setConfirmed(event.target.checked)}/><span>I have confirmed the patient and the report date, and compared the values, units and reference intervals with the original report.<span className="mt-1 block text-xs text-slate-500">Verification makes this report available to clinical calculations and trends.</span></span></label><div className="flex flex-wrap items-center justify-between gap-3"><p className="text-xs text-slate-500">{!patientId?'Assign a patient before verification.':!valid?'Add valid observations or attach the original report.':'Unverified results remain excluded from clinical calculations.'}</p><button type="button" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50" disabled={!valid||!confirmed||Boolean(busy)||conflict||reading} onClick={verify}>{busy==='saving'?<Loader2 size={16} className="animate-spin"/>:<CheckCircle2 size={16}/>}Verify report</button></div></div>}
      {verified&&<p role="status" className="flex items-center gap-2 text-sm text-emerald-700 dark:text-emerald-300"><CheckCircle2 size={16}/>Verified observations are read-only. Submit a corrected report separately if needed.</p>}
      </div>}
    </div>
  </Modal>;
}

function AutomaticVerificationSummary({automatic,verified}){
  const held=Array.isArray(automatic.heldBack)?automatic.heldBack:[];
  return <section aria-label="Automatic verification" className={`rounded-xl border p-4 text-sm leading-6 ${verified?'border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-100':'border-slate-200 bg-slate-50 text-slate-900 dark:border-slate-900 dark:bg-slate-950 dark:text-slate-100'}`}>
    {verified
      ?<p className="flex items-start gap-2 font-semibold"><CheckCircle2 size={16} className="mt-1 shrink-0"/>Verified automatically: {automatic.acceptedCount} result{automatic.acceptedCount===1?'':'s'} entered without manual approval.</p>
      :automatic.status==='ready'
      ?<p className="flex items-start gap-2 font-semibold"><CheckCircle2 size={16} className="mt-1 shrink-0"/>Ready to verify: {automatic.acceptedCount} result{automatic.acceptedCount===1?'':'s'} where both readings agreed and the patient name matched. A doctor checks and verifies them before they enter the chart.</p>
      :<p className="flex items-start gap-2 font-semibold"><AlertCircle size={16} className="mt-1 shrink-0"/>Needs a closer look. {automatic.reason}</p>}
    {verified&&<p className="mt-1 text-xs">Each value was confirmed by at least two independent readings of the original, with no reading disagreeing, and its unit and reference range were checked before it was saved.</p>}
    {held.length>0&&<details className="mt-3"><summary className="cursor-pointer font-semibold">{held.length} row{held.length===1?' was':'s were'} not confirmed by both readings. Check against the original.</summary>
      <ul className="mt-2 space-y-2">{held.map((item,index)=><li key={index} className="text-xs"><span className="font-semibold">{item.name||'Unlabelled row'}</span>{item.page?<> · page {item.page}</>:null}: {item.reason}{item.sourceText&&<span className="mt-1 block whitespace-pre-wrap font-mono opacity-80">{item.sourceText}</span>}</li>)}</ul>
    </details>}
  </section>;
}

function AutomaticResultActions({snapshot,addToast,onUpdated}){
  const results=snapshot.biomarkers||[];
  const blank={index:'',name:'',value:'',unit:'',referenceRange:'',reason:''};
  const [form,setForm]=useState(blank);
  const [busy,setBusy]=useState('');
  const [error,setError]=useState('');
  const adding=form.index==='add';
  const set=(key,value)=>setForm(current=>({...current,[key]:value}));
  const choose=value=>{
    if(value===''||value==='add'){setForm({...blank,index:value});return;}
    const row=results[Number(value)]||{};
    setForm({...blank,index:value,value:row.value==null?'':String(row.value),unit:row.unit||'',referenceRange:typeof row.referenceRange==='string'?row.referenceRange:''});
  };
  const run=async(kind,action)=>{
    setBusy(kind);setError('');
    try{const response=await action();onUpdated(response.lab);return true;}
    catch(failure){setError(failure.status===409?'This report changed. Close and reopen it, then try again.':failure.message||'The change could not be saved.');return false;}
    finally{setBusy('');}
  };
  const share=async()=>{if(await run('share',()=>FrontendAPI.shareLabWithPatient(snapshot.id,{expectedRevision:snapshot.revision??0})))addToast('Results shared with the patient.','success');};
  const save=async()=>{
    const numeric=form.value.trim()!==''&&Number.isFinite(Number(form.value))?Number(form.value):form.value.trim();
    const body={expectedRevision:snapshot.revision??0,value:numeric,unit:form.unit.trim()||null,referenceRange:form.referenceRange.trim()||null,reason:form.reason.trim()};
    if(adding)body.name=form.name.trim();else body.index=Number(form.index);
    if(await run('correct',()=>FrontendAPI.correctLabResult(snapshot.id,body))){setForm(blank);addToast(adding?'Result added.':'Result corrected.','success');}
  };
  const ready=form.index!==''&&form.value.trim()&&form.reason.trim()&&(!adding||form.name.trim());
  const history=Array.isArray(snapshot.corrections)?snapshot.corrections:[];
  return <section aria-label="Automatic result actions" className="space-y-4 rounded-xl border border-slate-200 p-4 text-sm dark:border-slate-700">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><h3 className="font-semibold">Patient access</h3><p className="text-xs text-slate-500">{snapshot.doctorSeenAt?'These results are visible to the patient.':'The patient cannot see these results until you share them.'}</p></div>
      {!snapshot.doctorSeenAt&&<button type="button" className={button} disabled={Boolean(busy)} onClick={share}>{busy==='share'?<Loader2 size={16} className="animate-spin"/>:<CheckCircle2 size={16}/>}Mark seen and share with patient</button>}
    </div>
    <details>
      <summary className="cursor-pointer font-semibold">Correct a result or add a missing row</summary>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="text-xs sm:col-span-2">Result<select aria-label="Result to correct" className={input} value={form.index} disabled={Boolean(busy)} onChange={event=>choose(event.target.value)}><option value="">Choose a result</option>{results.map((row,index)=><option key={index} value={String(index)}>{row.name}: {String(row.value)} {row.unit||''}</option>)}<option value="add">Add a row from the original</option></select></label>
        {adding&&<label className="text-xs sm:col-span-2">Test name<input aria-label="Correction test name" className={input} maxLength={200} value={form.name} onChange={event=>set('name',event.target.value)}/></label>}
        <label className="text-xs">Value<input aria-label="Correction value" className={input} maxLength={100} value={form.value} onChange={event=>set('value',event.target.value)}/></label>
        <label className="text-xs">Unit<input aria-label="Correction unit" className={input} maxLength={50} value={form.unit} onChange={event=>set('unit',event.target.value)}/></label>
        <label className="text-xs sm:col-span-2">Reference range<input aria-label="Correction reference range" className={input} maxLength={100} value={form.referenceRange} onChange={event=>set('referenceRange',event.target.value)}/></label>
        <label className="text-xs sm:col-span-2">Reason (kept in the history)<textarea aria-label="Correction reason" className={`${input} min-h-16`} maxLength={2000} value={form.reason} onChange={event=>set('reason',event.target.value)}/></label>
      </div>
      <button type="button" className={`${button} mt-3`} disabled={!ready||Boolean(busy)} onClick={save}>{busy==='correct'&&<Loader2 size={16} className="animate-spin"/>}{adding?'Add result':'Save correction'}</button>
    </details>
    {error&&<p role="alert" className="text-xs text-red-700 dark:text-red-300">{error}</p>}
    {history.length>0&&<details><summary className="cursor-pointer font-semibold">Correction history ({history.length})</summary><ul className="mt-2 space-y-2 text-xs">{history.map((item,index)=><li key={index}><span className="font-semibold">{item.corrected?.name}</span>: {item.action==='add'?'added':`${String(item.previous?.value)} ${item.previous?.unit||''} changed to`} {String(item.corrected?.value)} {item.corrected?.unit||''}. Reason: {item.reason}{item.correctedAt&&<span className="text-slate-500"> · {new Date(item.correctedAt).toLocaleString()}</span>}</li>)}</ul></details>}
  </section>;
}
