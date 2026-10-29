import { medicalRecordNumber } from '../../utils/recordPresentation';
import {useEffect, useRef, useState} from 'react';
import {FileText, ScanText, RotateCw, RefreshCw, Plus, Trash2, Loader2, Check, ChevronDown, CircleCheck, CircleAlert, Upload, Search} from 'lucide-react';
import Modal from '../ui/Modal';
import {FrontendAPI} from '../../services/api';
import {readDocument} from '../../utils/documentOcr';
import {documentType,labReadingQuality} from '../../utils/ocrTextLayout';

const input='w-full min-h-10 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 outline-hidden focus:ring-2 focus:ring-blue-500/30 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
const button='inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';
const SAMPLE='SYNTHETIC LAB REPORT — for software testing only\nWBC 8.2 K/uL ref 4.0–11.0\nHemoglobin 13.5 g/dL ref 12.0–17.5\nPlatelets 280 K/uL ref 150–450\nMCV 88 fL ref 80–100\nGlucose 95 mg/dL ref 70–100';
const editableRow=row=>({...row,name:row.name||'',value:String(row.value??''),unit:row.unit||'',referenceRange:row.referenceRange||'',status:row.status||'uninterpreted',reviewed:false});

export default function SmartLabParserModal(props) {
  return props.isOpen ? <ParserSession {...props}/> : null;
}

function ParserSession({onClose,patients,patientId,onPatientChange,onSaved}) {
  const [file,setFile]=useState(null), [preview,setPreview]=useState(null), [zoom,setZoom]=useState(0);
  const [text,setText]=useState(''), [parsedText,setParsedText]=useState(null), [result,setResult]=useState(null);
  const [rows,setRows]=useState([]), [reading,setReading]=useState(null), [rotation,setRotation]=useState(0);
  const [view,setView]=useState('all'), [search,setSearch]=useState('');
  const [busy,setBusy]=useState(''), [progress,setProgress]=useState({progress:0,status:''});
  const [error,setError]=useState(''), [sourceTab,setSourceTab]=useState('text'), [confirmed,setConfirmed]=useState(false);
  const operation=useRef(0),abort=useRef(null),picker=useRef(null),saving=useRef(false),previewUrl=useRef(null),upload=useRef(null);
  useEffect(()=>()=>{operation.current++;abort.current?.abort();if(previewUrl.current)URL.revokeObjectURL(previewUrl.current);},[]);
  const stale=parsedText!==null && parsedText!==text;
  const quality=labReadingQuality(reading,result);
  const selected=patients.find(p=>p.id===patientId);
  const canSave=Boolean(selected && rows.length && rows.every(row=>row.reviewed&&row.name.trim()&&row.value.trim()) && confirmed && !stale && !busy);

  const parse=async(source,id)=>{
    setBusy('extracting');
    const response=await FrontendAPI.extractLabDocument(source);
    if (operation.current!==id) return;
    if (response.status!=='success' || !Array.isArray(response.extracted?.biomarkers)) throw new Error('Extraction could not complete. Your source text is retained; try again.');
    setResult(response.extracted);setRows(response.extracted.biomarkers.map(editableRow));setParsedText(source);setConfirmed(false);
  };
  const scan=async(chosen,angle=0)=>{
    if (busy==='saving') return;
    try {documentType(chosen);if(chosen.size>15*1024*1024)throw new Error('Document exceeds the 15 MB limit.');}
    catch(failure){setError(failure.message);return;}
    abort.current?.abort();const id=++operation.current;abort.current=new AbortController();
    if(chosen!==file){if(previewUrl.current)URL.revokeObjectURL(previewUrl.current);previewUrl.current=null;setPreview(null);upload.current=null;}
    setFile(chosen);setZoom(0);setView('all');setSearch('');setRotation(angle);setText('');setParsedText(null);setResult(null);setRows([]);setReading(null);setError('');setConfirmed(false);setBusy('reading');setProgress({progress:0,status:'Opening document...'});
    setSourceTab(['pdf','image'].includes(documentType(chosen))?'original':'text');
    try {
      if(documentType(chosen)!=='text'&&upload.current?.file!==chosen){
        setProgress({progress:0,status:'Waiting for security clearance...'});
        const attachment=await FrontendAPI.uploadFile(chosen);
        if(operation.current!==id)return;
        if(!attachment?.url||!attachment.filename)throw new Error('Security-cleared upload could not be confirmed.');
        upload.current={file:chosen,attachment};
      }
      if(upload.current?.file===chosen&&upload.current.attachment.scanState&&upload.current.attachment.scanState!=='clean'){
        const status=await FrontendAPI.getUploadScan(upload.current.attachment.filename);Object.assign(upload.current.attachment,status);
        if(status.scanState!=='clean')throw new Error(status.message||'Security scan must clear before reading.');
      }
      if(documentType(chosen)!=='text'&&!previewUrl.current){previewUrl.current=URL.createObjectURL(chosen);setPreview(previewUrl.current);}
      const data=await readDocument(chosen,p=>{if(operation.current===id)setProgress(p);},{signal:abort.current.signal,rotation:angle});
      if(operation.current!==id)return;
      setReading(data);setText(data.text);
      if(!data.text.replace(/--- Page \d+ ---/g,'').trim())throw new Error('No readable text found. Try rotating or rescanning, or paste text from the report.');
      await parse(data.text,id);
    }catch(failure){if(failure.upload)upload.current={file:chosen,attachment:failure.upload};if(operation.current===id && failure.name!=='AbortError')setError(failure.message||'Document could not be read.');}
    finally{if(operation.current===id)setBusy('');}
  };
  const run=async()=>{
    if(!text.trim()||busy)return;
    const id=++operation.current;setError('');setConfirmed(false);
    try{await parse(text,id);}catch(failure){if(operation.current===id)setError(failure.message||'Extraction failed.');}
    finally{if(operation.current===id)setBusy('');}
  };
  const cancel=()=>{operation.current++;abort.current?.abort();setBusy('');setError('Reading cancelled. You can choose another document or paste text.');};
  const change=(index,field,value)=>{setRows(previous=>previous.map((row,i)=>i===index?{...row,[field]:value,reviewed:false}:row));setConfirmed(false);};
  const save=async()=>{
    if(!canSave||saving.current)return;
    saving.current=true;setBusy('saving');setError('');
    try{
      if(file&&documentType(file)!=='text'&&upload.current?.file!==file){
        const attachment=await FrontendAPI.uploadFile(file);
        if(!attachment?.url||!attachment.filename)throw new Error('Original document upload could not be confirmed.');
        upload.current={file,attachment};
      }
      const attachment=upload.current?.file===file?upload.current.attachment:null;
      const response=await FrontendAPI.uploadLabResult({patientId,test:'Reviewed OCR Lab Panel',type:'ocr_extracted',
        ...(attachment?{fileUrl:attachment.url,filename:attachment.filename}:{}),
        biomarkers:rows.map(row=>({name:row.name.trim(),value:row.value.trim(),unit:row.unit.trim()||null,referenceRange:row.referenceRange.trim()||null,status:row.status,
          sourceText:row.sourceText||null,source:row.sourceText?`Page ${row.sourcePage||1}, line ${row.sourceLine||'unknown'}`:'Manually transcribed'})),
        ocrProvenance:{engine:'ehr-nexus-parser',parserVersion:result?.parserVersion||null,sourceFilename:file?.name||null,
          extractedAt:new Date().toISOString(),input:file?'document':'manual-text',rotation,pages:reading?.pages||[],
          textEdited:reading?text!==reading.text:false,reviewedInEditor:true,verification:'pending-clinical-verification'}});
      if(!response.lab)throw new Error('The save response could not be confirmed. Check the report list before trying again.');
      onSaved(response.lab);onClose();
    }catch(failure){setError(failure.message||'Could not save. Your edits are retained.');}
    finally{saving.current=false;setBusy('');}
  };
  const clear=()=>{operation.current++;abort.current?.abort();if(previewUrl.current)URL.revokeObjectURL(previewUrl.current);previewUrl.current=null;upload.current=null;setFile(null);setPreview(null);setReading(null);setResult(null);setRows([]);setText('');setParsedText(null);setConfirmed(false);setError('');setView('all');setSearch('');};

  const compared=rows.filter(row=>row.reviewed).length;
  const needsReview=row=>!row.name.trim()||!row.value.trim()||Boolean(row.reviewIssues?.length);
  const attention=rows.filter(row=>!row.reviewed&&needsReview(row)).length;
  const warnings=[...new Set([...(reading?.warnings||[]),...(result?.warnings||[])])];
  const visible=(row)=>row.name.toLowerCase().includes(search.toLowerCase())&&(view==='all'||(view==='attention'&&!row.reviewed&&needsReview(row))||(view==='pending'&&!row.reviewed)||(view==='compared'&&row.reviewed));
  const visibleCount=rows.filter(visible).length;
  const pill='rounded-md px-3 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-blue-500';

  return <Modal isOpen onClose={busy==='saving'?()=>{}:onClose} title="Smart lab document reader" width="max-w-6xl" panelClassName="lg:h-[88dvh] lg:max-h-[88dvh]" bodyClassName="min-h-0 lg:overflow-hidden">
    <div className="flex flex-col lg:h-full">
      <div className="shrink-0 border-b border-slate-200 bg-slate-50/70 px-4 py-3 dark:border-slate-700 dark:bg-slate-900/30 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="min-w-0 flex-1 text-xs font-medium text-slate-500 lg:max-w-sm">Patient for this report<select aria-label="Assign to patient" className={`${input} mt-1 font-semibold`} value={patientId} disabled={Boolean(busy)} onChange={e=>{onPatientChange(e.target.value);setConfirmed(false);}}><option value="">Choose a patient</option>{patients.map(p=><option key={p.id} value={p.id}>{p.name||`${p.firstName||''} ${p.lastName||''}`.trim()}{medicalRecordNumber(p)?` / MRN: ${medicalRecordNumber(p)}`:''}</option>)}</select></label>
          <div className="flex items-center gap-2 text-xs text-slate-500" aria-label="Reading steps"><span className={`flex items-center gap-1.5 ${file||result?'text-blue-600 dark:text-blue-300':''}`}><ScanText size={15}/>Read</span><span className="px-1 text-slate-300">/</span><span className={`flex items-center gap-1.5 ${result?'font-semibold text-blue-600 dark:text-blue-300':''}`}><CircleCheck size={15}/>Compare</span><span className="px-1 text-slate-300">/</span><span>Save</span></div>
        </div>
      </div>
      <input ref={picker} type="file" aria-label="Choose lab document" accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.bmp,.txt,.csv" className="sr-only" disabled={Boolean(busy)} onChange={e=>{const chosen=e.target.files?.[0];e.target.value='';if(chosen)scan(chosen);}}/>
      {busy&&busy!=='saving'&&<div role="status" className="shrink-0 border-b border-slate-200 px-6 py-3 text-sm dark:border-slate-700"><div className="flex justify-between gap-2"><span className="flex items-center gap-2 text-blue-700 dark:text-blue-300"><Loader2 size={15} className="animate-spin"/>{busy==='extracting'?'Extracting observations...':progress.status}</span>{busy==='reading'&&<button type="button" className="underline" onClick={cancel}>Cancel reading</button>}</div><progress aria-label="Document reading progress" className="mt-2 h-1.5 w-full" max="100" value={progress.progress}/></div>}
      {error&&<p role="alert" className="mx-4 mt-3 shrink-0 rounded-lg border border-red-200 p-3 text-sm text-red-800 dark:border-red-900 dark:text-red-200">{error}</p>}
      {stale&&<p role="alert" className="mx-4 mt-3 shrink-0 rounded-lg border border-amber-200 p-3 text-sm text-amber-900 dark:border-amber-900 dark:text-amber-200">Source text changed. Extract again before saving these observations.</p>}
      <div className="grid min-h-0 flex-1 gap-5 p-4 sm:p-5 lg:grid-cols-[.9fr_1.1fr]">
        <section className="flex min-h-0 min-w-0 flex-col rounded-xl border border-slate-200 bg-slate-50/60 dark:border-slate-700 dark:bg-slate-900/30">
          <div className="flex shrink-0 items-center justify-between gap-2 border-b border-slate-200 px-3 py-2.5 dark:border-slate-700">
            <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold"><FileText size={16} className="shrink-0 text-blue-600"/><span className="truncate" title={file?.name}>{file?.name||'Source document'}</span></h3>
            <div className="flex shrink-0 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">{preview&&<button type="button" className={`${pill} ${sourceTab==='original'?'bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white':'text-slate-500'}`} aria-pressed={sourceTab==='original'} onClick={()=>setSourceTab('original')}>Original</button>}<button type="button" className={`${pill} ${sourceTab==='text'?'bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white':'text-slate-500'}`} aria-pressed={sourceTab==='text'} onClick={()=>setSourceTab('text')}>Text</button></div>
          </div>
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-3 py-2 dark:border-slate-700">
            <button type="button" className="inline-flex min-h-9 items-center gap-2 rounded-md px-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 disabled:opacity-50 dark:text-slate-300 dark:hover:bg-slate-800" disabled={Boolean(busy)} onClick={()=>picker.current?.click()}><Upload size={14}/>Choose document</button>
            {preview&&documentType(file)==='image'&&<select aria-label="Document zoom" className="max-w-[130px] rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs dark:border-slate-600 dark:bg-slate-800" value={zoom} onChange={e=>setZoom(Number(e.target.value))}><option value={0}>Fit page</option><option value={1}>Fit width</option><option value={1.5}>150%</option><option value={2}>200%</option><option value={3}>300%</option></select>}
            {file&&<details className="relative"><summary className="flex min-h-9 cursor-pointer list-none items-center gap-1 rounded-md px-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800">Tools<ChevronDown size={13}/></summary><div className="absolute right-0 top-full z-10 mt-1 w-44 rounded-lg border border-slate-200 bg-white p-1 shadow-lg dark:border-slate-600 dark:bg-slate-800">{documentType(file)!=='text'&&<button type="button" className="flex w-full items-center gap-2 rounded-md p-2 text-xs hover:bg-slate-50 dark:hover:bg-slate-700" disabled={Boolean(busy)} onClick={()=>scan(file,(rotation+90)%360)}><RotateCw size={14}/>Rotate & reread</button>}<button type="button" className="flex w-full items-center gap-2 rounded-md p-2 text-xs hover:bg-slate-50 dark:hover:bg-slate-700" disabled={Boolean(busy)} onClick={()=>scan(file,rotation)}><RefreshCw size={14}/>Reread</button></div></details>}
          </div>
          <div className="min-h-0 flex-1 p-2" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!busy&&e.dataTransfer.files[0])scan(e.dataTransfer.files[0]);}}>
            {sourceTab==='original'&&preview?(documentType(file)==='image'?<div className="h-[380px] overflow-auto rounded-lg bg-slate-100 lg:h-full dark:bg-slate-950"><img src={preview} alt="Original uploaded lab report" className={zoom===0?'mx-auto h-full w-full object-contain p-2':'mx-auto object-contain'} style={zoom===0?{transform:`rotate(${rotation}deg)`}:{width:`${zoom*100}%`,maxWidth:'none',transform:`rotate(${rotation}deg)`}}/></div>:<iframe title="Original PDF lab report" src={preview} className="h-[380px] w-full rounded-lg lg:h-full"/>):<textarea aria-label="Recognized lab text" value={text} disabled={Boolean(busy)} maxLength={200000} onChange={e=>{setText(e.target.value);setConfirmed(false);}} placeholder="Drop a report here to read it automatically, or paste its text.\n\nPDF and images, up to 15 MB. PDF reports can contain up to 20 pages." className={`${input} h-[320px] resize-none border-0 font-mono text-xs leading-6 lg:h-full`}/>}
          </div>
          <div className="shrink-0 border-t border-slate-200 px-3 py-2 dark:border-slate-700">
            <div className="flex flex-wrap items-center justify-between gap-2"><span className="text-[11px] text-slate-500">{reading?`${reading.pages.length} ${reading.pages.length===1?'page':'pages'} read`:'PDF, image or text'}</span><button type="button" className="inline-flex min-h-9 items-center gap-1.5 rounded-md px-2 text-xs font-semibold text-blue-600 disabled:opacity-50 dark:text-blue-300" disabled={Boolean(busy)||!text.trim()} onClick={run}><RefreshCw size={13}/>Extract observations</button>{!file&&!result&&<button type="button" className={button} disabled={Boolean(busy)} onClick={()=>setText(SAMPLE)}>Try synthetic sample</button>}</div>
            {reading&&<details className="text-[11px] text-slate-500"><summary className="cursor-pointer">Reading information</summary><p className="py-2 leading-5">{reading.pages.map(page=>`Page ${page.page}: ${page.method==='pdf-text'?'PDF text':page.method==='text'?'Text file':`OCR${page.confidence!=null?` / confidence ${page.confidence}%`:''}`}`).join('; ')}. OCR confidence describes text recognition, not clinical accuracy.</p></details>}
          </div>
        </section>
        <section className="flex min-h-0 min-w-0 flex-col">
          <div className="flex shrink-0 items-start justify-between gap-2"><div><h3 className="text-base font-semibold">Extracted results <span className="ml-1 text-sm font-normal text-slate-400">{rows.length}</span></h3><p className="mt-1 text-xs text-slate-500">Compare with the original. Expand a result to correct it.</p></div><button type="button" className="inline-flex min-h-9 shrink-0 items-center gap-1 rounded-lg px-2 text-xs font-semibold text-blue-600 disabled:opacity-50 dark:text-blue-300" disabled={Boolean(busy)} onClick={()=>{setRows(previous=>[...previous,editableRow({})]);setView('all');setSearch('');if(parsedText===null)setParsedText(text);setConfirmed(false);}}><Plus size={14}/>Add row</button></div>
          {rows.length>0&&<div className="mt-3 shrink-0 rounded-xl border border-slate-200 p-3 dark:border-slate-700"><div className="flex items-center justify-between gap-2 text-xs"><span className="font-semibold">{compared} of {rows.length} compared</span><button type="button" className="font-semibold text-blue-600 disabled:opacity-50 dark:text-blue-300" disabled={Boolean(busy)||stale||rows.some(row=>!row.name.trim()||!row.value.trim())} onClick={()=>{setRows(previous=>previous.map(row=>({...row,reviewed:true})));setConfirmed(false);}}>Mark all compared</button></div><progress aria-label="Results compared" max={rows.length} value={compared} className="mt-2 h-1.5 w-full overflow-hidden rounded-full [&::-webkit-progress-bar]:bg-slate-100 [&::-webkit-progress-value]:bg-blue-600 [&::-moz-progress-bar]:bg-blue-600 dark:[&::-webkit-progress-bar]:bg-slate-700"/><p className="mt-1 text-[11px] text-slate-500">{attention?`${attention} results have source fields to check.`:'Save after comparing all results with the source.'}</p></div>}
          {(quality?.status==='partial'||quality?.status==='unclear'||warnings.length>0)&&<details className="mt-3 shrink-0 rounded-lg border border-amber-200 px-3 py-2 text-xs dark:border-amber-800"><summary className="cursor-pointer font-semibold text-amber-800 dark:text-amber-200">{quality?.status==='unclear'?'Document not clear enough':'Document partially readable'}</summary><div className="mt-2 max-h-28 space-y-2 overflow-y-auto leading-5 text-slate-600 dark:text-slate-300"><p>{quality?.message}</p>{warnings.map((warning,index)=><p key={index}>{warning}</p>)}</div></details>}
          {rows.length>0&&<div className="mt-3 shrink-0 space-y-2"><div className="flex flex-wrap gap-1" aria-label="Filter extracted results">{[['all','All'],['attention','Needs attention'],['pending','Not compared'],['compared','Compared']].map(([value,label])=><button key={value} type="button" aria-pressed={view===value} className={`${pill} ${view===value?'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900':'text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-700'}`} onClick={()=>setView(value)}>{label}</button>)}</div><label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 dark:border-slate-700"><Search size={14} className="text-slate-400"/><input aria-label="Search extracted results" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Find a test..." className="min-h-9 min-w-0 flex-1 bg-transparent text-xs outline-hidden"/></label></div>}
          <div className="mt-3 min-h-0 max-h-[560px] flex-1 space-y-2 overflow-y-auto pr-1 lg:max-h-none">
            {!rows.length&&<div className="flex min-h-52 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 p-6 text-center dark:border-slate-700"><ScanText className="mb-3 text-blue-500" size={28}/><h4 className="text-sm font-semibold">{result?'No readable observations found':'Ready to read your report'}</h4><p className="mt-2 max-w-xs text-xs leading-6 text-slate-500">{result?'Check the original, rotate and reread, or correct the text. You can also transcribe a result with Add row.':'Choose a document on the left. Its test names, results and reference intervals will appear here.'}</p></div>}
            {rows.length>0&&!visibleCount&&<p role="status" className="py-8 text-center text-sm text-slate-500">No results match this view.<button type="button" className="ml-2 text-blue-600" onClick={()=>{setView('all');setSearch('');}}>Show all</button></p>}
            {rows.map((row,index)=>visible(row)&&<details key={index} className="group rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800" open={!row.name.trim()||!row.value.trim()?true:undefined}>
              <summary className="flex cursor-pointer list-none items-start gap-2.5 rounded-xl p-3 focus-visible:outline-blue-500">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-50 text-[10px] text-slate-400 dark:bg-slate-900">{row.reviewed?<CircleCheck size={15} className="text-teal-600"/>:index+1}</span>
                <span className="min-w-0 flex-1"><span className="flex flex-wrap justify-between gap-x-3 gap-y-1 text-sm"><span className="font-semibold">{row.name||'Unnamed observation'}</span><span className="font-semibold tabular-nums">{row.value||'Result missing'} <span className="text-xs font-normal text-slate-500">{row.unit||'Unit not stated'}</span></span></span><span className="mt-1 flex flex-wrap items-center justify-between gap-1 text-[11px] text-slate-500"><span>Reference {row.referenceRange||'not stated'}{row.status!=='uninterpreted'?` / ${row.status}`:''}</span><span className={row.reviewed?'text-teal-700 dark:text-teal-300':needsReview(row)?'text-amber-700 dark:text-amber-300':''}>{row.reviewed?'Compared':needsReview(row)?'Check source':'Not compared'}</span></span></span>
                <ChevronDown size={14} className="mt-1 shrink-0 text-slate-400 transition-transform group-open:rotate-180"/>
              </summary>
              <div className="border-t border-slate-100 p-3 dark:border-slate-700"><div className="flex items-start gap-2"><label className="flex-1 text-xs font-semibold">Test name<input aria-label={`Test name ${index+1}`} className={`${input} mt-1`} disabled={Boolean(busy)} value={row.name} onChange={e=>change(index,'name',e.target.value)}/></label><button type="button" aria-label={`Remove observation ${index+1}`} className="mt-5 rounded-lg p-2 text-slate-400 hover:text-red-600" disabled={Boolean(busy)} onClick={()=>{setRows(previous=>previous.filter((_,i)=>i!==index));setConfirmed(false);}}><Trash2 size={16}/></button></div>
                <div className="mt-3 grid grid-cols-2 gap-3"><label className="text-xs font-semibold">Result<input aria-label={`Result ${index+1}`} className={`${input} mt-1`} disabled={Boolean(busy)} value={row.value} onChange={e=>change(index,'value',e.target.value)}/></label><label className="text-xs font-semibold">Unit<input aria-label={`Unit ${index+1}`} className={`${input} mt-1`} disabled={Boolean(busy)} placeholder="Not stated" value={row.unit} onChange={e=>change(index,'unit',e.target.value)}/></label><label className="text-xs font-semibold">Source reference interval<input aria-label={`Reference interval ${index+1}`} className={`${input} mt-1`} disabled={Boolean(busy)} placeholder="Not stated" value={row.referenceRange} onChange={e=>change(index,'referenceRange',e.target.value)}/></label><label className="text-xs font-semibold">Source flag<select aria-label={`Source flag ${index+1}`} className={`${input} mt-1`} disabled={Boolean(busy)} value={row.status} onChange={e=>change(index,'status',e.target.value)}>{['uninterpreted','high','low','normal','abnormal'].map(value=><option key={value} value={value}>{value==='uninterpreted'?'Not stated':value}</option>)}</select></label></div>
                {row.reviewIssues?.length>0&&<p className="mt-3 flex items-start gap-2 rounded-lg bg-amber-50 p-2 text-xs leading-5 text-amber-800 dark:bg-amber-950/30 dark:text-amber-200"><CircleAlert size={14} className="mt-0.5 shrink-0"/>{row.reviewIssues.join(' ')}</p>}
                {row.sourceText&&<details className="mt-3 text-xs text-slate-500"><summary className="cursor-pointer">Source / page {row.sourcePage||1}, line {row.sourceLine||'unknown'}</summary><blockquote className="mt-2 whitespace-pre-wrap break-words border-l-2 border-slate-200 pl-2 leading-5">{row.sourceText}</blockquote></details>}
                <label className="mt-3 flex min-h-10 items-center gap-2 text-xs font-medium"><input type="checkbox" aria-label={`Reviewed observation ${index+1}`} checked={row.reviewed} disabled={Boolean(busy)||!row.name.trim()||!row.value.trim()} onChange={e=>{const value=e.target.checked;setRows(previous=>previous.map((r,i)=>i===index?{...r,reviewed:value}:r));setConfirmed(false);}}/>Compared with source</label>
              </div>
            </details>)}
            {result?.unresolvedLines?.length>0&&<details className="rounded-xl border border-amber-200 p-3 text-xs text-amber-900 dark:border-amber-900 dark:text-amber-200"><summary className="cursor-pointer font-semibold">Unresolved test labels ({result.unresolvedLines.length})</summary>{result.unresolvedLines.map((line,index)=><p key={index} className="mt-2 whitespace-pre-wrap break-words leading-5">Page {line.page}, line {line.line}: {line.sourceText}</p>)}</details>}
          </div>
        </section>
      </div>
      <div className="shrink-0 border-t border-slate-200 bg-slate-50/70 px-4 py-3 dark:border-slate-700 dark:bg-slate-900/30 sm:px-6 lg:flex lg:items-center lg:justify-between lg:gap-4">
        <label className="flex items-start gap-2 text-xs"><input type="checkbox" aria-label="Confirm patient and source review" className="mt-0.5" checked={confirmed} disabled={Boolean(busy)||!selected||!rows.length||!rows.every(row=>row.reviewed)||stale} onChange={e=>setConfirmed(e.target.checked)}/><span className="font-medium">Patient and results compared with the source.<span className="mt-1 block text-[11px] font-normal text-slate-500">Saved results await clinical verification.</span></span></label>
        <div className="mt-3 flex shrink-0 flex-wrap items-center justify-between gap-3 lg:mt-0"><button type="button" className="min-h-10 rounded-lg px-3 text-xs font-semibold text-slate-500 hover:bg-slate-100 disabled:opacity-50 dark:hover:bg-slate-700" disabled={Boolean(busy)} onClick={clear}>Clear</button><button type="button" disabled={!canSave} onClick={save} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:bg-slate-200 disabled:text-slate-500 dark:disabled:bg-slate-700 dark:disabled:text-slate-400">{busy==='saving'?<Loader2 size={15} className="animate-spin"/>:<Check size={15}/>}Save for clinical verification</button></div>
      </div>
    </div>
  </Modal>;
}
