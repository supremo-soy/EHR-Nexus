import {useEffect, useRef, useState} from 'react';
import {ArrowDown, ArrowUp, CheckCircle, FileText, Loader2, Plus, Trash2, Upload} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import {clinicToday} from '../../utils/appointmentPresentation';
import {documentCategories} from '../../utils/patientDocuments';
import {MAX_BATCH_FILES, batchItems, moveItem} from '../../utils/documentBatch';
import {checkPhotoQuality} from '../../utils/photoQuality';
import {inAndroidApp} from '../../utils/appShell';

const input='mt-1.5 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
const small='inline-flex min-h-9 items-center justify-center gap-1 rounded-lg border border-slate-200 px-2.5 text-xs font-semibold disabled:opacity-40 dark:border-slate-600';

/*
 * Several files chosen at once: each file is its own report, or all files are pages of one report (joined in the
 * order shown). An order or a replacement takes exactly one report, so there the files are always its pages.
 */
export default function DocumentBatchUpload({initialFiles,order=null,replacement=null,patient=null,initialCategory='laboratory',initialDate,initialNotes='',initialOrderId='',onClose,onFinished}) {
  const onePerOrder=Boolean(order||replacement||initialOrderId);
  const [items,setItems]=useState(()=>batchItems(initialFiles).items),[problem,setProblem]=useState(()=>batchItems(initialFiles).problem);
  const [mode,setMode]=useState(onePerOrder?'pages':'separate'),[category,setCategory]=useState(replacement?.documentCategory||initialCategory);
  const [reportDate,setReportDate]=useState(initialDate||clinicToday()),[notes,setNotes]=useState(initialNotes);
  const [busy,setBusy]=useState(false),[status,setStatus]=useState(''),[error,setError]=useState(''),[saved,setSaved]=useState(0);
  const active=useRef(false),locked=useRef(false),picker=useRef(null),finished=useRef([]),joined=useRef(null);
  useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
  const change=(id,values)=>{if(active.current)setItems(rows=>rows.map(row=>row.id===id?{...row,...values}:row));};
  // Advisory photo check, once per file.
  const checked=useRef(new Set());
  useEffect(()=>{items.forEach(row=>{
    if(checked.current.has(row.id))return;
    checked.current.add(row.id);
    checkPhotoQuality(row.file).then(result=>change(row.id,{problems:result?.problems||[],checking:false})).catch(()=>change(row.id,{checking:false}));
  });},[items]);
  // Joining uses up the single pages on the server, so a changed list is uploaded again.
  const changeList=update=>{const again=Boolean(joined.current);joined.current=null;setItems(rows=>update(again?rows.map(row=>({...row,attachment:null})):rows));};
  const add=files=>{
    const next=batchItems(files,items);
    setProblem(next.problem);changeList(rows=>[...rows,...next.items.filter(row=>!rows.some(item=>item.id===row.id))]);
  };
  const waiting=items.filter(row=>row.state!=='done');
  const unaccepted=waiting.some(row=>row.problems.length&&!row.accepted),checking=waiting.some(row=>row.checking);
  const ready=!busy&&waiting.length>0&&!unaccepted&&!checking;
  const details=row=>({documentCategory:category,notes,...(patient?{patientId:patient.id}:{}),
    ...((mode==='separate'?row?.reportDate||reportDate:reportDate)?{reportedAt:mode==='separate'?row?.reportDate||reportDate:reportDate}:{})});
  const uploadOne=async row=>{
    let attachment=row.attachment;
    if(!attachment){
      change(row.id,{state:'uploading',error:''});
      try{attachment=await FrontendAPI.uploadFile(row.file);}
      catch(cause){if(cause.upload)change(row.id,{attachment:cause.upload});throw cause;}
      if(!attachment?.url||!attachment.filename)throw new Error('Upload could not be confirmed. Please retry.');
      change(row.id,{attachment});
    }else if(attachment.scanState&&attachment.scanState!=='clean'){
      Object.assign(attachment,await FrontendAPI.getUploadScan(attachment.filename));
      if(attachment.scanState!=='clean')throw new Error(attachment.message||'Security scanning must complete before submission.');
    }
    row.attachment=attachment;
    return attachment;
  };
  const submitReport=async(attachment,row)=>{
    const response=await FrontendAPI.submitPatientDocument({fileUrl:attachment.url,filename:attachment.filename,...details(row),
      ...(order?.id||replacement?.orderId||initialOrderId?{orderId:order?.id||replacement?.orderId||initialOrderId}:{}),
      ...(replacement?{replacesId:replacement.id,expectedReplacementRevision:replacement.revision??0}:{})});
    if(!response?.lab?.id)throw new Error('Submission could not be confirmed. Check your documents before retrying.');
    finished.current.push(response);if(active.current)setSaved(finished.current.length);
  };
  const submit=async event=>{
    event.preventDefault();if(locked.current||!ready)return;
    locked.current=true;setBusy(true);setError('');let failed=0;
    const rows=waiting.map(row=>({...row}));
    try{
      if(mode==='pages'){
        for(const [index,row] of rows.entries()){
          if(joined.current)break;
          setStatus(`Uploading page ${index+1} of ${rows.length}...`);
          try{await uploadOne(row);change(row.id,{state:'uploaded'});}
          catch(cause){change(row.id,{state:'failed',error:cause.message||'Upload failed.'});throw cause;}
          if(!active.current)return;
        }
        setStatus('Joining the pages into one report...');
        if(!joined.current)joined.current=rows.length===1?rows[0].attachment:await FrontendAPI.joinUploadedPages(rows.map(row=>row.attachment.filename));
        if(!active.current)return;
        await submitReport(joined.current);
        rows.forEach(row=>change(row.id,{state:'done'}));
      }else for(const [index,row] of rows.entries()){
        setStatus(`Submitting report ${index+1} of ${rows.length}...`);
        try{const attachment=await uploadOne(row);if(!active.current)return;await submitReport(attachment,row);change(row.id,{state:'done',error:''});}
        catch(cause){failed++;change(row.id,{state:'failed',error:cause.message||'This file could not be submitted.'});}
        if(!active.current)return;
      }
      if(!failed)onFinished(finished.current);
      else setError(`${failed} of ${rows.length} files could not be submitted. The others are saved. Retry the ones marked below, or remove them.`);
    }catch(cause){if(active.current)setError(cause.message||'Submission failed. Your files and details are retained.');}
    finally{locked.current=false;if(active.current){setBusy(false);setStatus('');}}
  };
  const close=()=>{if(busy)return;if(saved)onFinished(finished.current);else onClose();};
  return <form onSubmit={submit} className="space-y-5 p-5 sm:p-6" aria-label="Upload several files">
    {patient&&<p className="rounded-xl border border-slate-200 p-3 text-sm font-semibold dark:border-slate-700">Report recipient: {patient.name}</p>}
    {onePerOrder
      ?<p className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-900">These files will be joined, in this order, as the pages of one report{order?`: ${order.details||order.name||'Laboratory request'}`:''}.</p>
      :<fieldset disabled={busy||saved>0}><legend className="text-xs font-semibold">These files are</legend><div className="mt-2 grid gap-2 sm:grid-cols-2">
        {[['separate','Separate reports','Each file becomes its own report.'],['pages','Pages of one report','Joined into one report in the order below.']].map(([value,label,help])=>
          <label key={value} className={`cursor-pointer rounded-xl border p-3 text-sm ${mode===value?'border-blue-500 bg-blue-50 dark:bg-blue-950/30':'border-slate-200 dark:border-slate-600'}`}><input type="radio" name="batch-mode" value={value} checked={mode===value} onChange={()=>{setMode(value);changeList(rows=>rows);}} className="mr-2"/><span className="font-semibold">{label}</span><span className="mt-1 block text-xs text-slate-500">{help}</span></label>)}
      </div></fieldset>}
    <div onDragOver={event=>event.preventDefault()} onDrop={event=>{event.preventDefault();if(!busy&&!saved)add(event.dataTransfer.files);}}>
      <div className="flex items-center justify-between gap-2"><h3 className="text-sm font-semibold">{items.length} of {MAX_BATCH_FILES} files</h3>
        <input ref={picker} aria-label="Add more files" type="file" multiple={!inAndroidApp()} accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.bmp" className="sr-only" disabled={busy} onChange={event=>{const chosen=Array.from(event.target.files||[]);event.target.value='';if(chosen.length)add(chosen);}}/>
        <button type="button" disabled={busy||items.length>=MAX_BATCH_FILES||saved>0} onClick={()=>picker.current?.click()} className={small}><Plus size={14}/>Add {mode==='pages'?'page':'file'}</button></div>
      <ol className="mt-2 divide-y divide-slate-100 rounded-xl border border-slate-200 dark:divide-slate-700 dark:border-slate-700">{items.map((row,index)=><li key={row.id} className="p-3">
        <div className="flex items-center gap-2">
          {row.state==='done'?<CheckCircle size={17} className="shrink-0 text-teal-600" aria-label="Submitted"/>:row.state==='uploading'?<Loader2 size={17} className="shrink-0 animate-spin text-blue-600" aria-label="Uploading"/>:<FileText size={17} className="shrink-0 text-blue-500" aria-hidden="true"/>}
          <span className="min-w-0 flex-1 truncate text-sm font-medium" title={row.file.name}>{mode==='pages'?`Page ${index+1}: `:''}{row.file.name}</span>
          {row.state!=='done'&&<span className="flex shrink-0 gap-1">
            {mode==='pages'&&<><button type="button" aria-label={`Move ${row.file.name} up`} disabled={busy||index===0} className={small} onClick={()=>changeList(rows=>moveItem(rows,index,-1))}><ArrowUp size={14}/></button><button type="button" aria-label={`Move ${row.file.name} down`} disabled={busy||index===items.length-1} className={small} onClick={()=>changeList(rows=>moveItem(rows,index,1))}><ArrowDown size={14}/></button></>}
            <button type="button" aria-label={`Remove ${row.file.name}`} disabled={busy} className={small} onClick={()=>changeList(rows=>rows.filter(item=>item.id!==row.id))}><Trash2 size={14}/></button></span>}
        </div>
        {mode==='separate'&&row.state!=='done'&&<label className="mt-2 flex items-center gap-2 text-xs text-slate-500">Report date<input aria-label={`Report date for ${row.file.name}`} type="date" max={clinicToday()} value={row.reportDate??reportDate} disabled={busy} onChange={event=>change(row.id,{reportDate:event.target.value})} className="min-h-9 rounded-lg border border-slate-200 bg-white px-2 text-xs dark:border-slate-600 dark:bg-slate-900"/></label>}
        {row.checking&&<p className="mt-1 text-xs text-slate-500">Checking the photo...</p>}
        {row.problems.length>0&&row.state!=='done'&&<div role="alert" className="mt-2 rounded-lg bg-slate-100 p-2 text-xs text-slate-800 dark:bg-slate-900 dark:text-slate-200">{row.problems.map(item=><p key={item.code}>{item.message}</p>)}<label className="mt-1 flex items-center gap-2 font-semibold"><input type="checkbox" checked={Boolean(row.accepted)} disabled={busy} onChange={event=>change(row.id,{accepted:event.target.checked})}/>Use this photo anyway</label></div>}
        {row.error&&<p role="alert" className="mt-1 text-xs text-red-700 dark:text-red-300">{row.error}</p>}
      </li>)}</ol>
      {problem&&<p role="alert" className="mt-2 text-xs text-red-700 dark:text-red-300">{problem}</p>}
      <p className="mt-2 text-xs text-slate-500">PDF or image, up to 15 MB each. Every file is security scanned before it is read.</p>
    </div>
    <div className="grid gap-4 sm:grid-cols-2"><label className="text-xs font-semibold">Document category<select aria-label="Document category" value={category} disabled={busy||onePerOrder||saved>0} className={input} onChange={event=>setCategory(event.target.value)}>{Object.entries(documentCategories).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
      {mode==='pages'&&<label className="text-xs font-semibold">Report date <span className="font-normal text-slate-500">(optional)</span><input aria-label="Report date" type="date" max={clinicToday()} value={reportDate} disabled={busy} className={input} onChange={event=>setReportDate(event.target.value)}/></label>}</div>
    {mode==='separate'&&!onePerOrder&&<p className="text-xs text-slate-500">To link a lab order, upload that report by itself.</p>}
    <label className="block text-xs font-semibold">Note to the clinic <span className="font-normal text-slate-500">(optional)</span><textarea aria-label="Document note" maxLength={2000} value={notes} disabled={busy} onChange={event=>setNotes(event.target.value)} className={`${input} min-h-20`}/></label>
    {status&&<p role="status" className="text-sm text-slate-600 dark:text-slate-300">{status}</p>}
    {error&&<p role="alert" className="rounded-lg border border-red-200 p-3 text-sm text-red-700 dark:border-red-900 dark:text-red-300">{error}</p>}
    <div className="flex items-center justify-between gap-3 border-t border-slate-200 pt-4 dark:border-slate-700"><button type="button" disabled={busy} onClick={close} className="min-h-11 px-3 text-sm text-slate-500">{saved?'Done':'Cancel'}</button>
      <button type="submit" disabled={!ready} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white disabled:opacity-50">{busy?<Loader2 size={16} className="animate-spin"/>:<Upload size={16}/>}{mode==='pages'?'Submit as one report':waiting.length===1?'Submit 1 report':`Submit ${waiting.length} reports`}</button></div>
  </form>;
}
