import {useCallback,useEffect,useRef,useState} from 'react';
import {FrontendAPI} from '../../services/api';
import {adminDate} from '../../utils/adminPresentation';
export default function OperationalAlerts(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(true),[busy,setBusy]=useState(null);
 const version=useRef(0);
 const read=useCallback(async(run)=>{try{const result=await FrontendAPI.adminGetOperationalAlerts();if(run!==version.current)return;if(!Array.isArray(result?.alerts)||typeof result.monitorFresh!=='boolean')throw new Error('Operational alerts are unavailable.');setData(result);setError('');}catch(cause){if(run===version.current)setError(cause.message||'Operational alerts are unavailable.');}finally{if(run===version.current)setLoading(false);}},[]);
 const refresh=()=>{setLoading(true);read(++version.current);};
 useEffect(()=>{const current=version;read(++current.current);return()=>{current.current++;};},[read]);
 const acknowledge=async alert=>{if(busy)return;const run=version.current;setBusy(alert.id);setError('');try{await FrontendAPI.adminAcknowledgeOperationalAlert(alert.id,alert.revision);if(run===version.current)await read(++version.current);}catch(cause){if(run===version.current)setError(cause.message||'Acknowledgement was not confirmed.');}finally{if(run===version.current||run+1===version.current)setBusy(null);}};
 return <section aria-label="Local operations and recovery" className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
  <header className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">Local operations & recovery</h2><button type="button" disabled={loading||Boolean(busy)} onClick={refresh} className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm font-semibold disabled:opacity-50 dark:border-slate-600">Refresh alerts</button></header>
  {error&&<p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
  {loading&&<p role="status" className="text-sm text-slate-500 dark:text-slate-400">Loading local monitor status…</p>}
  {!loading&&data&&<><p className={'rounded-xl p-3 text-sm '+(data.monitorFresh&&!error?'bg-blue-50 text-blue-900 dark:bg-blue-950 dark:text-blue-100':'bg-slate-50 text-slate-950 dark:bg-slate-950 dark:text-slate-100')}>{error?'Refresh failed; showing previously recorded incidents.':data.monitorFresh?'Local monitor is reporting.':'Local monitor is missing or stale. Current health is not confirmed.'}</p>
  <p className="text-xs text-slate-600 dark:text-slate-300">Last verified local backup: {data.lastVerifiedBackupAt?adminDate(data.lastVerifiedBackupAt):'Not recorded'}. External notifications and recovery objectives are not confirmed by this inbox.</p>
  <ul className="space-y-2">{data.alerts.map(alert=><li key={alert.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-slate-950 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"><div><h3 className="text-sm font-semibold">{alert.label}</h3><p className="mt-1 text-xs">Administrator · {alert.acknowledgedAt?'Acknowledged; issue remains active':'Needs operator review'}</p></div>{!alert.acknowledgedAt&&<button type="button" disabled={Boolean(busy)||loading||Boolean(error)} onClick={()=>acknowledge(alert)} className="min-h-11 rounded-xl bg-slate-900 px-3 text-sm font-semibold text-white disabled:opacity-60">Acknowledge</button>}</li>)}</ul>
  {!data.alerts.length&&<p className="text-sm text-slate-600 dark:text-slate-300">No active incidents recorded. Missing monitoring does not mean the system is healthy.</p>}
  {data.hasMore&&<p className="text-xs">Only the first 50 active incidents are shown.</p>}</>}
 </section>;
}
