import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, CreditCard, RefreshCw, Search, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import Modal from '../../components/ui/Modal';
import PaymentHistory from '../../components/appointments/PaymentHistory';
import PaymentReconciliation from '../../components/appointments/PaymentReconciliation';
import { displayFinancialDate } from '../../utils/financialDates';
import { refundLabels } from '../../utils/paymentOperations';
import PaymentOperationModal from '../../components/appointments/PaymentOperationModal';
import { consultationMoney } from '../../utils/appointmentPayments';
import { displayAppointmentDate, appointmentTime } from '../../utils/appointmentPresentation';

const quiet = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800';
const primary = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50';
const panel = 'rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const input = 'min-h-11 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
const bookingLabels = {pending:'Under review',awaiting_payment:'Awaiting payment',confirmed:'Confirmed',cancelled:'Cancelled',expired:'Expired',payment_review:'Payment needs review',completed:'Completed'};
const attention = row => row.refunds.some(refund=>['failed','unconfirmed','creating'].includes(refund.state)) || row.status==='payment_review';

export default function SecretaryPayments() {
  const {currentUser,userRole} = useAuth();
  return <PaymentWorklist key={currentUser?.uid} administrator={userRole==='Administrator'}/>;
}
function PaymentWorklist({administrator}) {
  const [data,setData]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(true);
  const [cursor,setCursor]=useState(null),[previous,setPrevious]=useState([]),[search,setSearch]=useState(''),[filter,setFilter]=useState('all');
  const [selected,setSelected]=useState(null),[action,setAction]=useState(null),[busy,setBusy]=useState(false),[actionError,setActionError]=useState('');
  const [providerRef,setProviderRef]=useState({}),[retryRefund,setRetryRefund]=useState(null);
  const [sessionId,setSessionId]=useState('');
  const alive=useRef(true),reads=useRef(0),mutation=useRef(false);
  const load=useCallback(async()=>{
    const run=++reads.current; setLoading(true);setError('');
    try { const result=await FrontendAPI.getPaymentWorklist(cursor); if(!alive.current||run!==reads.current)return;
      if(result?.mode!=='sandbox'||!Array.isArray(result.items))throw new Error('Payment worklist could not be read.'); setData(result);
    } catch(failure){if(alive.current&&run===reads.current)setError(failure.message||'Payments could not be loaded.');}
    finally{if(alive.current&&run===reads.current)setLoading(false);}
  },[cursor]);
  useEffect(()=>{alive.current=true;load();return()=>{alive.current=false;};},[load]);
  const rows=data?.items||[],current=rows.find(row=>row.id===selected);
  const filtered=rows.filter(row=>(!search.trim()||[row.patientName,row.doctorName,...row.paymentReferences.map(p=>p.reference)].join(' ').toLowerCase().includes(search.trim().toLowerCase()))&&
    (filter==='all'||filter==='attention'&&attention(row)||filter==='refunds'&&row.refunds.some(r=>!['succeeded','retried'].includes(r.state))||filter==='unpaid'&&row.status==='awaiting_payment'));
  const runRefund=async(refund, retry=false)=>{
    if(mutation.current)return;mutation.current=true;setBusy(true);setActionError('');
    try{const result=retry?await FrontendAPI.retryAppointmentRefund(refund.id):await FrontendAPI.refreshAppointmentRefund(refund.id,providerRef[refund.id]||undefined);
      if(!alive.current)return;if(!result?.id)throw new Error('Refund result is unconfirmed. Refresh before repeating.');setProviderRef('');setRetryRefund(null);await load();
    }catch(failure){if(alive.current)setActionError(failure.message||'Refund status could not be confirmed.');}
    finally{mutation.current=false;if(alive.current)setBusy(false);}
  };
  const saved=()=>{setAction(null);setSelected(null);load();};
  const recover=async()=>{
    if(mutation.current)return;mutation.current=true;setBusy(true);setActionError('');
    try{if(sessionId.trim())await FrontendAPI.reconcileCheckout({appointmentId:current.id,sessionId:sessionId.trim()});if(!alive.current)return;await FrontendAPI.checkSavedCheckout(current.id);if(alive.current){setSessionId('');await load();}}
    catch(cause){if(alive.current)setActionError(cause.message||'Provider check is unconfirmed.');}
    finally{mutation.current=false;if(alive.current)setBusy(false);}
  };
  return <div className="space-y-6 text-slate-900 dark:text-slate-100">
    <header className="flex flex-wrap items-end justify-between gap-4"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-teal-700 dark:text-teal-300"><CreditCard size={16}/>Front desk</p><h1 className="text-3xl font-bold tracking-tight">Payments & refunds</h1><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Review patient payments, refund progress and paid schedule changes.</p></div><button type="button" onClick={load} disabled={loading||busy} className={quiet}><RefreshCw size={16}/>Refresh worklist</button></header>
    <p className="flex items-start gap-2 rounded-xl bg-blue-50 p-3 text-sm text-blue-800 dark:bg-blue-900/25 dark:text-blue-200"><ShieldCheck size={18} className="shrink-0"/>Sandbox · Test mode: no real charges. Cancellation and refund rules are demo policy.</p>
    {data&&!data.checkoutAvailable&&<p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-900/25 dark:text-amber-200">Provider configuration is incomplete. Approved refund requests remain queued until sandbox access is configured.</p>}
    <PaymentReconciliation/>
    <div className="grid grid-cols-3 gap-3">{[['Loaded records',rows.length],['Awaiting payment',rows.filter(r=>r.status==='awaiting_payment').length],['Needs attention',rows.filter(attention).length]].map(([label,value])=><div key={label} className={panel+' p-4'}><p className="text-xs text-slate-500 dark:text-slate-400">{label}</p><p className="mt-2 text-2xl font-bold">{loading?'…':error?'—':value}</p><p className="mt-1 text-[10px] text-slate-400">This page only</p></div>)}</div>
    <section aria-label="Payment worklist" className={panel+' overflow-hidden'}>
      <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row dark:border-slate-700"><label className="relative min-w-0 flex-1"><Search size={16} className="absolute left-3 top-3.5 text-slate-400"/><span className="sr-only">Search loaded payments</span><input type="search" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search this page by patient or payment reference" className={input+' w-full pl-9'}/></label><select aria-label="Payment worklist filter" value={filter} onChange={e=>setFilter(e.target.value)} className={input}><option value="all">All loaded records</option><option value="unpaid">Awaiting payment</option><option value="refunds">Refunds to follow up</option><option value="attention">Needs attention</option></select></div>
      {loading?<p role="status" className="p-8 text-center text-sm">Loading payment records…</p>:error?<div role="alert" className="p-6 text-sm text-red-700 dark:text-red-300">{error}<button className="ml-3 font-semibold underline" onClick={load}>Retry payments</button></div>:!filtered.length?<p className="p-10 text-center text-sm text-slate-500 dark:text-slate-400">{search||filter!=='all'?'No matching records on this page.':'No sandbox payment records yet.'}</p>:<ul className="divide-y divide-slate-100 dark:divide-slate-700">{filtered.map(row=><li key={row.id} className="grid gap-4 p-5 sm:grid-cols-[1fr_auto] lg:grid-cols-[1.3fr_1fr_1fr_auto]"><div><h2 className="break-words text-sm font-semibold">{row.patientName}</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{row.doctorName}</p><p className="mt-2 text-xs font-medium">Latest payment/refund: {displayFinancialDate(row.financialActivityAt)}</p><p className="mt-1 text-xs">Visit: {displayAppointmentDate(row.date)} · {appointmentTime(row.time).label}</p></div><div className="text-sm"><p className="font-semibold">{consultationMoney(row.remainingCreditMinor)} net paid</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{row.amountDueMinor?consultationMoney(row.amountDueMinor)+' due':'No balance due'}</p>{row.pendingRefundMinor>0&&<p className="mt-1 text-xs text-amber-700 dark:text-amber-300">{consultationMoney(row.pendingRefundMinor)} refund pending</p>}</div><div><span className={'inline-flex rounded-full px-2.5 py-1 text-xs font-semibold '+(attention(row)?'bg-amber-50 text-amber-800 dark:bg-amber-900/25 dark:text-amber-200':row.status==='confirmed'?'bg-emerald-50 text-emerald-800 dark:bg-emerald-900/25 dark:text-emerald-200':'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200')}>{bookingLabels[row.status]||'Needs review'}</span></div><button type="button" className={primary+' self-start'} onClick={()=>{setSelected(row.id);setSessionId('');setActionError('');}}>Manage payment</button></li>)}</ul>}
      <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 p-4 dark:border-slate-700"><span className="text-xs text-slate-500 dark:text-slate-400">{filtered.length} of {rows.length} records on this page</span><div className="flex gap-2"><button className={quiet} disabled={loading||!previous.length} onClick={()=>{setCursor(previous.at(-1));setPrevious(values=>values.slice(0,-1));}}><ArrowLeft size={15}/>Previous</button><button className={quiet} disabled={loading||!data?.hasMore} onClick={()=>{setPrevious(values=>[...values,cursor]);setCursor(data.nextCursor);}}><ArrowRight size={15}/>Next</button></div></footer>
    </section>
    {current&&<Modal isOpen onClose={()=>{if(!mutation.current)setSelected(null);}} title="Payment record" width="max-w-xl"><div className="space-y-5 p-5"><div><h3 className="font-semibold">{current.patientName}</h3><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{displayAppointmentDate(current.date)} · {appointmentTime(current.time).label}</p></div><p className="rounded-xl bg-blue-50 p-3 text-xs font-semibold text-blue-800 dark:bg-blue-900/25 dark:text-blue-200">Sandbox · Demo payment and refund policy</p><PaymentHistory details={current}/>{actionError&&<p role="alert" className="text-sm text-red-700 dark:text-red-300">{actionError}</p>}
      {current.refunds.filter(r=>r.state!=='succeeded'&&r.state!=='retried').map(refund=><div key={refund.id} className="space-y-3 rounded-xl border border-slate-200 p-3 dark:border-slate-600"><p className="text-sm font-semibold">{refundLabels[refund.state]||refund.state} · {consultationMoney(refund.amountMinor)}</p>{['creating','unconfirmed'].includes(refund.state)&&<label className="block text-xs">Provider refund ID from dashboard<input aria-label="Provider refund ID" value={providerRef[refund.id]||''} onChange={e=>setProviderRef(values=>({...values,[refund.id]:e.target.value}))} placeholder="ref_…" className={input+' mt-1 w-full'}/><span className="mt-1 block text-slate-500">Use the matching refund reference; never submit another refund to resolve uncertainty.</span></label>}<div className="flex flex-wrap gap-2"><button className={quiet} disabled={busy||(['creating','unconfirmed'].includes(refund.state)&&!/^ref_[A-Za-z0-9_-]+$/.test(providerRef[refund.id]||''))} onClick={()=>runRefund(refund)}>Check provider status</button>{refund.state==='failed'&&<button className={primary} disabled={busy} onClick={()=>setRetryRefund(refund)}>Review retry</button>}</div></div>)}
      {administrator&&<section aria-label="Administrator checkout recovery" className="space-y-3 rounded-xl border border-blue-200 p-3 dark:border-blue-800"><h3 className="font-semibold">Check existing checkout</h3><p className="text-xs text-slate-600 dark:text-slate-300">Retrieve the saved PayMongo session. If its ID was lost, enter the matching cs_ ID from PayMongo. This never creates a new charge.</p><label className="block text-xs">Matching checkout session ID (optional)<input value={sessionId} onChange={e=>setSessionId(e.target.value)} placeholder={current.checkoutAttempt?.sessionId||'cs_…'} className={input+' mt-1 w-full'}/></label><button className={primary} disabled={busy||Boolean(sessionId&&!/^cs_[A-Za-z0-9_-]+$/.test(sessionId.trim()))} onClick={recover}>Verify with PayMongo</button></section>}
      <div className="flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-4 dark:border-slate-700">{current.status==='confirmed'&&current.paymentStatus==='paid'&&<button className={quiet} disabled={busy} onClick={()=>setAction({row:current,kind:'reschedule'})}>Reschedule paid visit</button>}{current.remainingCreditMinor>0&&!['completed','cancelled','declined'].includes(current.status)&&<button className="min-h-11 rounded-xl bg-rose-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={busy} onClick={()=>setAction({row:current,kind:'refund'})}>Cancel & refund</button>}</div>
    </div></Modal>}
    {action&&<PaymentOperationModal row={action.row} kind={action.kind} onClose={()=>setAction(null)} onSaved={saved}/>}
    {retryRefund&&<Modal isOpen onClose={()=>{if(!mutation.current)setRetryRefund(null);}} title="Retry a failed sandbox refund?" width="max-w-md"><div className="space-y-4 p-5"><p className="text-sm">The provider must confirm the earlier refund failed before another request for <strong>{consultationMoney(retryRefund.amountMinor)}</strong> is created.</p>{actionError&&<p role="alert" className="text-sm text-red-700">{actionError}</p>}<div className="flex justify-end gap-2"><button className={quiet} disabled={busy} onClick={()=>setRetryRefund(null)}>Keep pending review</button><button className={primary} disabled={busy} onClick={()=>runRefund(retryRefund,true)}>Confirm refund retry</button></div></div></Modal>}
  </div>;
}
