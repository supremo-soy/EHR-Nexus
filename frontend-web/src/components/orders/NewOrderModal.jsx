import {useEffect,useRef,useState} from 'react';
import {Search,ClipboardPlus,LoaderCircle} from 'lucide-react';
import Modal from '../ui/Modal';
import {FrontendAPI} from '../../services/api';
import {useToast} from '../ui/ToastProvider';
import {patientName} from '../../utils/patientDirectory';

const input='mt-2 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm dark:border-slate-600 dark:bg-slate-900 disabled:opacity-50';
const quiet='min-h-10 rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-40 dark:border-slate-600 dark:hover:bg-slate-700';
export default function NewOrderModal(props){return props.isOpen?<NewOrderSession {...props}/>:null;}
function NewOrderSession({onClose,onOrderCreated}){
  const {addToast}=useToast();
  const [search,setSearch]=useState(''),[cursor,setCursor]=useState(''),[directory,setDirectory]=useState({items:[],hasMore:false,nextCursor:null}),[lookup,setLookup]=useState(true),[lookupError,setLookupError]=useState(''),[retry,setRetry]=useState(0);
  const [form,setForm]=useState({patientId:'',type:'Laboratory Request',details:'',priority:'Routine'}),[saving,setSaving]=useState(false),[error,setError]=useState('');
  const active=useRef(false),locked=useRef(false),requestKey=useRef(null);
  useEffect(()=>{active.current=true;return()=>{active.current=false;};},[]);
  useEffect(()=>{
    let cancelled=false;
    const timer=setTimeout(async()=>{
      try{
        const page=await FrontendAPI.getPatients({paginate:true,pageSize:20,search:search.trim(),startAfter:cursor,status:'Active'});
        if(!Array.isArray(page?.patients)||typeof page.hasMore!=='boolean'||(page.hasMore&&(!page.patients.length||typeof page.nextCursor!=='string'||page.nextCursor===cursor)))throw new Error('Patient choices could not be confirmed.');
        if(!cancelled){setDirectory(previous=>({...page,items:cursor?[...previous.items,...page.patients.filter(row=>!previous.items.some(old=>old.id===row.id))]:page.patients}));setLookupError('');}
      }catch(cause){if(!cancelled)setLookupError(cause.message||'Patients could not load.');}
      finally{if(!cancelled)setLookup(false);}
    },search?250:0);
    return()=>{cancelled=true;clearTimeout(timer);};
  },[search,cursor,retry]);
  const change=(field,value)=>setForm(previous=>({...previous,[field]:value}));
  const submit=async event=>{
    event.preventDefault();if(locked.current)return;
    const payload={...form,details:form.details.trim()};
    if(!payload.patientId||!payload.details){setError('Choose a patient and enter the request instructions.');return;}
    const fingerprint=JSON.stringify(payload);
    if(requestKey.current?.fingerprint!==fingerprint)requestKey.current={fingerprint,key:crypto.randomUUID()};
    locked.current=true;setSaving(true);setError('');
    try{
      const result=await FrontendAPI.createOrder({...payload,idempotencyKey:requestKey.current.key});
      if(result?.status!=='success'||!result.order?.id)throw new Error('The order response could not be confirmed. Retry the same request to confirm it.');
      if(active.current){onOrderCreated?.(result.order);addToast('Clinical order created.','success');onClose();}
    }catch(cause){if(active.current)setError(cause.message||'The order could not be created. Your entries are retained.');}
    finally{locked.current=false;if(active.current)setSaving(false);}
  };
  const selected=directory.items.find(row=>row.id===form.patientId);
  return <Modal isOpen title="New clinical order" onClose={()=>{if(!locked.current)onClose();}} width="max-w-2xl" bodyClassName="flex min-h-0 flex-col overflow-hidden">
    <form onSubmit={submit} className="flex min-h-0 flex-col">
      <div className="min-h-0 space-y-5 overflow-y-auto p-5 sm:p-6">
      <div className="flex gap-3"><ClipboardPlus size={22} className="shrink-0 text-blue-600"/><p className="text-sm leading-6 text-slate-500">Request a laboratory test, imaging, or a specialist referral. Prescriptions are issued when signing a consultation.</p></div>
      <fieldset disabled={saving} className="space-y-4 rounded-xl border border-slate-200 p-4 dark:border-slate-700"><legend className="px-2 text-sm font-semibold">Patient</legend>
        <label className="block text-xs font-medium text-slate-500">Find patient by name<span className="relative block"><Search size={15} className="absolute left-3 top-5 text-slate-400"/><input type="search" aria-label="Find order patient by name" value={search} onChange={event=>{setSearch(event.target.value);setCursor('');setDirectory({items:[],hasMore:false});setLookup(true);setLookupError('');change('patientId','');}} placeholder="Beginning of the patient's full name" className={input+' pl-9'}/></span></label>
        {lookup&&<p role="status" className="flex items-center gap-2 text-xs text-slate-500"><LoaderCircle size={14} className="motion-safe:animate-spin"/>Loading patient choices...</p>}
        {lookupError&&<div role="alert" className="text-sm"><p>{lookupError}</p><button type="button" disabled={lookup} onClick={()=>{setLookup(true);setRetry(value=>value+1);}} className="mt-2 min-h-9 font-semibold underline">Retry patient choices</button></div>}
        <label className="block text-sm font-medium">Assign to patient <span className="text-slate-400">*</span><select required disabled={lookup||Boolean(lookupError)} aria-label="Order patient" value={form.patientId} onChange={event=>change('patientId',event.target.value)} className={input}><option value="">Choose a patient</option>{directory.items.map(row=><option key={row.id} value={row.id}>{patientName(row)}</option>)}</select></label>
        {!lookup&&!lookupError&&!directory.items.length&&<p className="text-xs text-slate-500">No matching active patients. Try the beginning of the full name.</p>}
        {directory.hasMore&&<button type="button" disabled={lookup||Boolean(lookupError)} onClick={()=>{setLookup(true);setCursor(directory.nextCursor);}} className={quiet}>Load more patients</button>}
      </fieldset>
      <fieldset disabled={saving} className="grid gap-4 sm:grid-cols-2"><label className="text-sm font-medium">Order type <span className="text-slate-400">*</span><select aria-label="New order type" value={form.type} onChange={event=>change('type',event.target.value)} className={input}><option value="Laboratory Request">Laboratory request</option><option value="Imaging">Imaging / radiology</option><option value="Referral">Specialist referral</option></select></label><label className="text-sm font-medium">Priority <span className="text-slate-400">*</span><select aria-label="New order priority" value={form.priority} onChange={event=>change('priority',event.target.value)} className={input}>{['Routine','Urgent','STAT'].map(value=><option key={value}>{value}</option>)}</select></label><label className="text-sm font-medium sm:col-span-2">Request and instructions <span className="text-slate-400">*</span><textarea required maxLength={20000} rows={5} aria-label="Order instructions" value={form.details} onChange={event=>change('details',event.target.value)} placeholder="Specify the test, procedure or referral and the recorded instructions." className={input+' resize-y leading-6'}/></label></fieldset>
      {selected&&<p className="text-xs text-slate-500">Creating {form.type.toLowerCase()} for <strong>{patientName(selected)}</strong> with {form.priority.toLowerCase()} priority.</p>}
      {error&&<div role="alert" className="rounded-xl border border-slate-200 p-3 text-sm text-slate-800 dark:border-slate-800 dark:text-slate-200">{error}</div>}
      </div>
      <div className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-slate-100 p-4 dark:border-slate-700"><button type="button" disabled={saving} onClick={onClose} className={quiet}>Cancel</button><button type="submit" disabled={saving||lookup||Boolean(lookupError)||!selected||!form.details.trim()} className="min-h-11 rounded-xl bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">{saving?'Creating order...':'Create order'}</button></div>
    </form>
  </Modal>;
}
