import {useCallback,useEffect,useRef,useState} from 'react';
import {FrontendAPI} from '../../services/api';
const labels={unknown_checkout:'Checkout ID needs administrator review',paid_unconfirmed:'Paid visit needs review',stuck_refund:'Refund needs follow-up',unmatched_event:'Unmatched provider payment',provider_mismatch:'Provider check failed or details differ',fee_difference:'Provider fee differs from approved amount',fee_review_required:'Merchant fee review required',external_refund:'Refund created outside this system'};
export default function PaymentReconciliation(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(true);
 const generation=useRef(0);
 const read=useCallback(async(run)=>{try{const result=await FrontendAPI.getPaymentReconciliation();if(run!==generation.current)return;if(result?.mode!=='sandbox'||!Array.isArray(result.exceptions))throw new Error('Reconciliation could not be read.');setData(result);}catch(cause){if(run===generation.current)setError(cause.message||'Reconciliation unavailable.');}finally{if(run===generation.current)setLoading(false);}},[]);
 const load=()=>{setLoading(true);setError('');read(++generation.current);};
 useEffect(()=>{const version=generation;read(++version.current);return()=>{version.current++;};},[read]);
 return <section aria-label="Daily payment reconciliation" className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
  <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">Daily payment reconciliation</h2><button type="button" disabled={loading} onClick={load} className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm font-semibold disabled:opacity-50 dark:border-slate-600">{loading?'Checking report…':'Refresh reconciliation'}</button></div>
  <p className="text-sm text-slate-600 dark:text-slate-300">{data?.report?.date?`${data.report.date} · ${data.report.state==='complete'?'Scan complete':'Scan in progress'} · ${data.report.checked??0} bookings checked · ${data.report.errors??0} checks need review`:'No completed worker scan recorded yet.'}</p>
  <p className="text-xs text-slate-500 dark:text-slate-400">Checks compare saved records with PayMongo. Bank settlement and merchant fee approval require accounting review. No payment is manually marked paid here.</p>
  {error&&<p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
  {!error&&data&&<><ul className="max-h-64 space-y-2 overflow-y-auto">{data.exceptions.map(row=><li key={row.id} className="rounded-xl bg-amber-50 p-3 text-sm text-amber-950 dark:bg-amber-950 dark:text-amber-100"><p className="font-semibold">{labels[row.code]||'Payment review required'}</p><p className="mt-1 break-all text-xs">{row.ownerRole} · {row.appointmentId?`Appointment ${row.appointmentId}`:'Unmatched record'}{row.providerReference?` · ${row.providerReference}`:''}</p></li>)}</ul>{!data.exceptions.length&&<p className="text-sm text-slate-600 dark:text-slate-300">No open exceptions in the current report. This does not certify bank settlement.</p>}{data.hasMoreExceptions&&<p className="text-sm text-amber-800 dark:text-amber-200">Showing the first 50 open exceptions. Resolve these and refresh for the remaining records.</p>}</>}
 </section>;
}
