import {useCallback, useEffect, useRef, useState} from 'react';
import {Upload, FileText, Loader2} from 'lucide-react';
import Modal from '../ui/Modal';
import PdfPreview from '../ui/PdfPreview';
import {FrontendAPI} from '../../services/api';
import {clinicToday, appointmentDate} from '../../utils/appointmentPresentation';
import {documentCategories, validatePatientDocument} from '../../utils/patientDocuments';
import {checkPhotoQuality} from '../../utils/photoQuality';
import PhotoQualityWarning from './PhotoQualityWarning';
import AiNotice from '../ui/AiNotice';
import DocumentBatchUpload from './DocumentBatchUpload';
import {inAndroidApp} from '../../utils/appShell';

const input='mt-1.5 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
export default function PatientDocumentUpload({onClose,onSuccess,order=null,replacement=null,patient=null,resumeUpload=null}) {
  const [file,setFile]=useState(resumeUpload?{name:resumeUpload.originalFilename}:null),[category,setCategory]=useState(replacement?.documentCategory||(/^(imaging|radiology|imaging request)$/i.test(String(order?.type||'').trim())?'imaging':'laboratory'));
  const [reportDate,setReportDate]=useState(() => appointmentDate(resumeUpload?.reportedAt || replacement?.reportedAt) || clinicToday()),[notes,setNotes]=useState(''),[orderId,setOrderId]=useState(order?.id||replacement?.orderId||'');
  const [orders,setOrders]=useState([]),[orderError,setOrderError]=useState(''),[orderLoading,setOrderLoading]=useState(false);
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[preview,setPreview]=useState(null);
  const [batch,setBatch]=useState(null);
  const [quality,setQuality]=useState(null),[qualityAccepted,setQualityAccepted]=useState(false),[checking,setChecking]=useState(false);
  const checkedFile=useRef(null);
  const active=useRef(false),locked=useRef(false),attachment=useRef(resumeUpload),picker=useRef(null),url=useRef(null);
  useEffect(()=>{active.current=true;return()=>{active.current=false;if(url.current)URL.revokeObjectURL(url.current);};},[]);
  const loadOrders=useCallback(async()=>{
    setOrderLoading(true);setOrderError('');
    try {const data=await FrontendAPI.getOrders();if(!Array.isArray(data))throw new Error('Order choices could not load.');if(active.current)setOrders(data.filter(row=>(!patient||row.patientId===patient.id)&&row.type==='Laboratory Request'&&!row.resultId&&!row.resultUrl&&!['completed','cancelled'].includes(String(row.status).toLowerCase())));}
    catch(cause){if(active.current)setOrderError(cause.message||'Order choices could not load.');}
    finally{if(active.current)setOrderLoading(false);}
  },[patient]);
  useEffect(()=>{if(!order&&!replacement)loadOrders();},[order,replacement,loadOrders]);
  const choose=chosen=>{
    try {validatePatientDocument(chosen);}catch(cause){setError(cause.message);return;}
    if(url.current)URL.revokeObjectURL(url.current);
    url.current=null;
    setPreview(null);setFile(chosen);attachment.current=null;setError('');
    setQuality(null);setQualityAccepted(false);checkedFile.current=chosen;setChecking(true);
    checkPhotoQuality(chosen).then(result=>{if(active.current&&checkedFile.current===chosen)setQuality(result);})
      .finally(()=>{if(active.current&&checkedFile.current===chosen)setChecking(false);});
  };
  // Several files at once, or another file added to the first, continue in the batch form.
  const chooseFiles=chosen=>{
    const files=Array.from(chosen||[]);
    if(files.length>1){setError('');setBatch(files);}
    else if(files.length)choose(files[0]);
  };
  const qualityBlocked=Boolean(quality?.problems?.length)&&!qualityAccepted;
  const scanPreview=async()=>{
    if(locked.current||!file)return;
    locked.current=true;setBusy(true);setError('');
    try{
      if(!attachment.current)attachment.current=await FrontendAPI.uploadFile(file);
      if(!active.current)return;
      if(!attachment.current?.filename)throw new Error('Upload could not be confirmed.');
      if(attachment.current.scanState!=='clean'){
        const status=await FrontendAPI.getUploadScan(attachment.current.filename);
        Object.assign(attachment.current,status);
      }
      if(attachment.current.scanState!=='clean')throw new Error('Security scanning must complete before preview. Retry after checking upload security.');
      const blob=await FrontendAPI.getUploadPreview(attachment.current.filename);
      if(!active.current)return;
      if(url.current)URL.revokeObjectURL(url.current);
      url.current=URL.createObjectURL(blob);setPreview({src:url.current,type:blob.type});
    }catch(cause){if(cause.upload)attachment.current=cause.upload;if(active.current)setError(cause.message||'Preview unavailable. Your details are retained.');}
    finally{locked.current=false;if(active.current)setBusy(false);}
  };
  const submit=async event=>{
    event.preventDefault();if(locked.current||!file||checking||qualityBlocked)return;
    locked.current=true;setBusy(true);setError('');
    try {
      if(!attachment.current){const uploaded=await FrontendAPI.uploadFile(file);if(!uploaded?.url||!uploaded.filename)throw new Error('Upload could not be confirmed. Please retry.');attachment.current=uploaded;}
      if(!active.current)return;
      if(attachment.current.scanState&&attachment.current.scanState!=='clean'){
        const status=await FrontendAPI.getUploadScan(attachment.current.filename);Object.assign(attachment.current,status);
        if(status.scanState!=='clean')throw new Error(status.message||'Security scanning must complete before submission.');
      }
      const response=await FrontendAPI.submitPatientDocument({fileUrl:attachment.current.url,filename:attachment.current.filename,documentCategory:category,notes,
        ...(patient?{patientId:patient.id}:{}),
        ...(reportDate?{reportedAt:reportDate}:{}),...(orderId?{orderId}:{}),
        ...(replacement?{replacesId:replacement.id,expectedReplacementRevision:replacement.revision??0}:{})});
      if(!response?.lab?.id)throw new Error('Submission could not be confirmed. Check your documents before retrying.');
      if(active.current)onSuccess(response);
    }catch(cause){if(cause.upload)attachment.current=cause.upload;if(active.current)setError(cause.message||'Submission failed. Your file and details are retained.');}
    finally{locked.current=false;if(active.current)setBusy(false);}
  };
  const title=replacement?'Upload replacement':order?'Upload lab result':'Upload a document';
  if(batch)return <Modal isOpen onClose={onClose} title={title} width="max-w-2xl">
    <DocumentBatchUpload initialFiles={batch} order={order} replacement={replacement} patient={patient} initialCategory={category} initialDate={reportDate} initialNotes={notes} initialOrderId={order||replacement?'':orderId} onClose={onClose}
      onFinished={responses=>responses.forEach((response,index)=>onSuccess(response,{index,total:responses.length}))}/>
  </Modal>;
  return <Modal isOpen onClose={busy?()=>{}:onClose} title={title} width="max-w-xl">
    <form onSubmit={submit} className="space-y-5 p-5 sm:p-6">
      {patient&&<p className="rounded-xl border border-slate-200 p-3 text-sm font-semibold dark:border-slate-700">Report recipient: {patient.name}</p>}
      <p className="text-sm leading-6 text-slate-500">{patient?'Upload the original for this patient. Laboratory reports are read automatically; the doctor verifies clinical results.':'This document will be linked to your patient record for doctor review. You do not need to enter lab results.'}</p>
      {!patient&&<AiNotice kind="patientUpload"/>}
      {replacement&&<div className="rounded-xl border border-slate-300 p-3 text-sm dark:border-slate-600"><p className="font-semibold">Replacement requested</p><p className="mt-1 whitespace-pre-wrap text-slate-500">{replacement.replacementReason||'Please provide a clearer or correct document.'}</p><p className="mt-2 text-xs text-slate-500">Your previous upload will remain in the document history.</p></div>}
      <div onDragOver={event=>event.preventDefault()} onDrop={event=>{event.preventDefault();if(!busy)chooseFiles(event.dataTransfer.files);}} className="rounded-xl border border-dashed border-slate-300 p-4 text-center dark:border-slate-600">
        {preview?(preview.type==='application/pdf'?<div className="mb-3"><PdfPreview title="Selected PDF preview" src={preview.src} className="h-48 w-full rounded-lg"/></div>:<img src={preview.src} alt="Selected document preview" className="mx-auto mb-3 max-h-48 max-w-full rounded-lg object-contain"/>):<FileText size={30} className="mx-auto mb-3 text-blue-500"/>}
        <p className="break-words text-sm font-semibold">{file?.name||'Choose or drop your reports'}</p><p className="mt-1 text-xs text-slate-500">PDF or image, up to 15 MB. Choose several files for several reports or pages. Security scanning must finish before preview, reading or submission.</p>
        <input ref={picker} aria-label="Choose patient document" type="file" multiple={!inAndroidApp()} accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.bmp" className="sr-only" disabled={busy} onChange={event=>{const chosen=Array.from(event.target.files||[]);event.target.value='';chooseFiles(chosen);}}/>
        <button type="button" disabled={busy} onClick={()=>picker.current?.click()} className="mt-3 min-h-10 rounded-lg border border-slate-200 px-4 text-sm font-semibold dark:border-slate-600">{file?'Change file':'Choose file'}</button>
        {file&&<button type="button" disabled={busy||checking||qualityBlocked} onClick={scanPreview} className="ml-2 mt-3 min-h-10 rounded-lg border border-slate-200 px-4 text-sm font-semibold dark:border-slate-600">Scan &amp; preview</button>}
        {file&&!resumeUpload&&!preview&&<label className={`ml-2 mt-3 inline-flex min-h-10 cursor-pointer items-center rounded-lg border border-slate-200 px-4 text-sm font-semibold dark:border-slate-600 ${busy?'pointer-events-none opacity-50':''}`}>Add another file<input aria-label="Add another file" type="file" multiple={!inAndroidApp()} accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.bmp" className="sr-only" disabled={busy} onChange={event=>{const chosen=Array.from(event.target.files||[]);event.target.value='';if(chosen.length)chooseFiles([file,...chosen]);}}/></label>}
      </div>
      <div className="grid gap-4 sm:grid-cols-2"><label className="text-xs font-semibold">Document category<select aria-label="Document category" value={category} disabled={busy||Boolean(order)||Boolean(replacement)} className={input} onChange={event=>{setCategory(event.target.value);setOrderId('');}}>{Object.entries(documentCategories).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label><label className="text-xs font-semibold">Report date <span className="font-normal text-slate-500">(optional)</span><input aria-label="Report date" type="date" max={clinicToday()} value={reportDate} disabled={busy} className={input} onChange={event=>setReportDate(event.target.value)}/></label></div>
      {order?<p className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-900">Linked order: {order.details||order.name||(category==='imaging'?'Imaging request':'Laboratory request')}</p>:!replacement&&category==='laboratory'&&<label className="block text-xs font-semibold">Link to a lab order <span className="font-normal text-slate-500">(optional)</span><select aria-label="Link to lab order" className={input} value={orderId} disabled={busy||orderLoading} onChange={event=>setOrderId(event.target.value)}><option value="">No order / external report</option>{orders.map(row=><option key={row.id} value={row.id}>{row.details||row.name||'Laboratory request'}{row.date?` / ${String(row.date).slice(0,10)}`:''}</option>)}</select>{orderLoading&&<span role="status" className="mt-1 block font-normal text-slate-500">Loading your order choices...</span>}{orderError&&<span role="alert" className="mt-2 block font-normal text-slate-700">{orderError} You can still submit without an order. <button type="button" disabled={busy} onClick={loadOrders} className="underline">Retry order choices</button></span>}</label>}
      <label className="block text-xs font-semibold">Note to the clinic <span className="font-normal text-slate-500">(optional)</span><textarea aria-label="Document note" maxLength={2000} value={notes} disabled={busy} onChange={event=>setNotes(event.target.value)} className={`${input} min-h-20`} placeholder="Anything the clinic should know about this document."/></label>
      {quality?.problems?.length>0&&<PhotoQualityWarning problems={quality.problems} accepted={qualityAccepted} disabled={busy} onChooseAnother={()=>picker.current?.click()} onAccept={()=>setQualityAccepted(true)}/>}
      {error&&<p role="alert" className="rounded-lg border border-red-200 p-3 text-sm text-red-700 dark:border-red-900 dark:text-red-300">{error}</p>}
      <div className="flex items-center justify-between gap-3 border-t border-slate-200 pt-4 dark:border-slate-700"><button type="button" disabled={busy} onClick={onClose} className="min-h-11 px-3 text-sm text-slate-500">Cancel</button><button type="submit" disabled={busy||!file||checking||qualityBlocked} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white disabled:opacity-50">{busy?<Loader2 size={16} className="animate-spin"/>:<Upload size={16}/>}Submit for doctor review</button></div>
    </form>
  </Modal>;
}
