import LoadingRows from '../ui/LoadingRows';
import {useCallback, useEffect, useRef, useState} from 'react';
import {Upload, FileText, RefreshCw, Search} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import {useAuth} from '../../context/AuthContext';
import {recordDay} from '../../utils/patientDiagnoses';
import {labReportName} from '../../utils/labPresentation';
import {documentCategories, documentReviewLabel, documentProcessingLabel} from '../../utils/patientDocuments';
import PatientDocumentUpload from './PatientDocumentUpload';
import DocumentNotification from './DocumentNotification';
import UploadSecurityQueue from './UploadSecurityQueue';
import StatusPill from '../ui/StatusPill';
const documentName=row=>row.attachment?.originalFilename||labReportName(row);

export default function PatientDocuments(){
  const {currentUser}=useAuth();
  return currentUser?.uid?<DocumentsSession key={currentUser.uid}/>:null;
}
function DocumentsSession(){
  const [rows,setRows]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [modal,setModal]=useState(null),[search,setSearch]=useState(''),[filter,setFilter]=useState('all'),[page,setPage]=useState(0),[opening,setOpening]=useState(false),[openError,setOpenError]=useState('');
  const [noticeId,setNoticeId]=useState(''),[noticeSession,setNoticeSession]=useState(0);
  const selectedCard=useRef(null);
  useEffect(()=>{if(noticeId){selectedCard.current?.scrollIntoView?.({block:'center'});selectedCard.current?.focus();}},[noticeId,noticeSession]);
  const active=useRef(false),pending=useRef(false),generation=useRef(0);
  const load=useCallback(async()=>{
    if(pending.current)return;pending.current=true;setBusy(true);setError('');const id=++generation.current;
    try{const data=await FrontendAPI.getLaboratoryResults();if(!Array.isArray(data))throw new Error('Your document list could not be read.');if(active.current&&id===generation.current)setRows(data.filter(row=>row.fileUrl).sort((a,b)=>String(recordDay(b.created_at)||recordDay(b.date)).localeCompare(String(recordDay(a.created_at)||recordDay(a.date)))));}
    catch(cause){if(active.current&&id===generation.current)setError(cause.message||'Your documents could not load.');}
    finally{if(id===generation.current){pending.current=false;if(active.current)setBusy(false);}}
  },[]);
  useEffect(()=>{active.current=true;load();return()=>{active.current=false;};},[load]);
  useEffect(()=>{
    if(modal||!rows?.some(row=>['queued','reading'].includes(row.processingState)))return;
    const timer=setInterval(()=>{if(document.visibilityState==='visible')load();},15000);
    return()=>clearInterval(timer);
  },[rows,modal,load]);
  const saved=response=>{
    generation.current++;pending.current=false;setBusy(false);setError('');
    setRows(previous=>{const current=previous||[];return [response.lab,...current.filter(row=>row.id!==response.lab.id).map(row=>row.id===response.lab.replacesId?{...row,replacedBy:response.lab.id}:row)];});
    setModal(null);setSearch('');setFilter('all');setPage(0);
  };
  const open=async row=>{
    if(opening)return;setOpening(true);setOpenError('');
    try{await FrontendAPI.viewDocument(row.fileUrl);}catch(cause){if(active.current)setOpenError(cause.message||'Document could not open.');}
    finally{if(active.current)setOpening(false);}
  };
  const matches=(rows||[]).filter(row=>(filter==='all'||(filter==='replacement'&&documentReviewLabel(row)==='Replacement requested')||(filter==='reviewed'&&documentReviewLabel(row)==='Reviewed by doctor')||(filter==='awaiting'&&documentReviewLabel(row)==='Awaiting doctor review'))&&`${documentName(row)} ${documentCategories[row.documentCategory]||row.test||''}`.toLowerCase().includes(search.toLowerCase()));
  const pages=Math.max(1,Math.ceil(matches.length/5)),safePage=Math.min(page,pages-1);
  return <section aria-label="My uploaded documents" className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
    <DocumentNotification onOpen={row=>{generation.current++;pending.current=false;setBusy(false);setError('');setRows(previous=>[row,...(previous||[]).filter(item=>item.id!==row.id)]);setSearch('');setFilter('all');setPage(0);setModal(null);setNoticeId(row.id);setNoticeSession(value=>value+1);}}/>
    <header className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 p-5 dark:border-slate-700"><div><h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">My uploaded documents</h2><p className="mt-1 max-w-xl text-xs text-slate-500 dark:text-slate-400">Share reports with your doctor and track their review. Original files stay available while results are checked.</p></div><button type="button" onClick={()=>setModal({})} className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700"><Upload size={16}/>Upload document</button></header>
    <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4 dark:border-slate-700"><label className="relative min-w-0 flex-1"><Search size={15} className="absolute left-3 top-3 text-slate-400"/><input aria-label="Search my documents" value={search} onChange={event=>{setSearch(event.target.value);setPage(0);}} placeholder="Search filename or category" className="min-h-10 w-full rounded-lg border border-slate-200 bg-transparent pl-9 pr-3 text-xs dark:border-slate-600"/></label><select aria-label="Document review status" value={filter} onChange={event=>{setFilter(event.target.value);setPage(0);}} className="min-h-10 rounded-lg border border-slate-200 bg-transparent px-3 text-xs dark:border-slate-600 dark:bg-slate-800"><option value="all">All documents</option><option value="awaiting">Awaiting review</option><option value="reviewed">Reviewed by doctor</option><option value="replacement">Replacement requested</option></select><button type="button" disabled={busy} onClick={load} aria-label="Refresh my documents" className="min-h-10 rounded-lg border border-slate-200 p-2 dark:border-slate-600"><RefreshCw size={16} className={busy?'animate-spin':''}/></button></div>
    {error&&<div role="alert" className="p-4 text-sm text-slate-700"><p>{error}{rows?' Previously loaded documents are shown.':''}</p><button type="button" disabled={busy} onClick={load} className="mt-2 underline">Retry documents</button></div>}
    {openError&&<p role="alert" className="p-4 text-sm text-red-700">{openError}</p>}
    {busy&&rows===null&&<><p role="status" className="p-8 text-center text-sm text-slate-500">Loading your documents...</p><LoadingRows /></>}
    {rows!==null&&!matches.length&&<div className="p-8 text-center"><FileText size={28} className="mx-auto mb-3 text-slate-400"/><p className="text-sm font-semibold">{rows.length?'No documents match your filters':'No documents uploaded yet'}</p><p className="mt-2 text-xs text-slate-500">{rows.length?'Try another filename or review status.':'Upload a lab report, imaging report or other medical document. A doctor\'s order is optional.'}</p></div>}
    <div className="divide-y divide-slate-100 dark:divide-slate-700">{matches.slice(safePage*5,safePage*5+5).map(row=><article key={row.id} ref={row.id===noticeId?selectedCard:null} tabIndex={row.id===noticeId?-1:undefined} aria-label={row.id===noticeId?'Selected document update':undefined} className={'flex gap-4 px-5 py-4 transition-colors hover:bg-slate-50/60 dark:hover:bg-slate-700/20 '+(row.id===noticeId?'ring-2 ring-inset ring-blue-500':'')}><span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><FileText size={18}/></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-start justify-between gap-2"><div className="min-w-0"><p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{documentCategories[row.documentCategory]||row.test||'Medical document'}{row.orderId?' / Linked to a lab order':''}</p><p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400" title={documentName(row)}>{documentName(row)}</p></div><StatusPill tone={{'Reviewed by doctor':'done','Verified automatically':'done','Replacement requested':'problem','Replaced':'neutral','Results waiting for your doctor':'waiting'}[documentReviewLabel(row)]||'waiting'}>{documentReviewLabel(row)}</StatusPill></div><p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">Uploaded {recordDay(row.created_at||row.date)||'date not recorded'}{row.reportedAt?` / Report dated ${recordDay(row.reportedAt)}`:''} &middot; {documentProcessingLabel(row)}</p>{documentReviewLabel(row)==='Replacement requested'&&<p className="mt-3 whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700 dark:border-slate-600 dark:bg-slate-900/30 dark:text-slate-200">{row.replacementReason||'Please provide a clearer or correct report.'}</p>}{row.replacesId&&<p className="mt-2 text-xs text-slate-500">Replacement submission. Your original remains in this history.</p>}<div className="mt-3 flex flex-wrap gap-2"><button type="button" disabled={opening} onClick={()=>open(row)} className="inline-flex min-h-9 items-center rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700">View original</button>{documentReviewLabel(row)==='Replacement requested'&&<button type="button" onClick={()=>setModal({replacement:row})} className="inline-flex min-h-9 items-center rounded-lg bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700">Upload replacement</button>}</div></div></article>)}</div>
    {matches.length>0&&<footer className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-5 py-3 text-xs text-slate-500 dark:border-slate-700"><p>{matches.length} matching loaded documents / Page {safePage+1} of {pages}</p><div className="flex gap-3"><button type="button" disabled={!safePage} onClick={()=>setPage(safePage-1)}>Previous documents</button><button type="button" disabled={safePage>=pages-1} onClick={()=>setPage(safePage+1)}>Next documents</button></div></footer>}
    <div className="border-t border-slate-100 p-3 dark:border-slate-700 [&>details]:border-0"><UploadSecurityQueue onResume={row=>setModal({resumeUpload:row})}/></div>
    {modal&&<PatientDocumentUpload {...modal} onClose={()=>setModal(null)} onSuccess={saved}/>}
  </section>;
}
