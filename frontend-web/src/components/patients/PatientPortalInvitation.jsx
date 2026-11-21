import {useCallback,useEffect,useRef,useState} from 'react';
import {FrontendAPI} from '../../services/api';

const button='min-h-10 rounded-xl border px-4 py-2 text-sm font-semibold disabled:opacity-50';
const labels={preparing:'Account setup pending',pending:'Awaiting activation',expired:'Invitation expired',revoked:'Invitation cancelled',active:'Portal activated'};
export default function PatientPortalInvitation({patient}){
 const [data,setData]=useState(null),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
 const alive=useRef(false),lock=useRef(false),reads=useRef(0);
 const load=useCallback(async()=>{
  const version=++reads.current;
  const value=await FrontendAPI.getPatientInvitation(patient.id);
  if(typeof value?.linked!=='boolean'||typeof value?.emailConfigured!=='boolean')throw new Error('Invitation status could not be confirmed.');
  if(alive.current&&version===reads.current)setData(value);
 },[patient.id]);
 useEffect(()=>{const requests=reads;alive.current=true;load().catch(cause=>{if(alive.current)setError(cause.message||'Invitation unavailable.');});return()=>{alive.current=false;requests.current++;};},[load]);
 const run=async action=>{
  if(lock.current)return;
  if(action==='revoke'&&!window.confirm('Cancel this patient invitation? It will no longer activate portal access.'))return;
  lock.current=true;setBusy(true);setError('');setNotice('');
  try{
   if(action==='refresh'){await load();return;}
   const result=action==='send'?await FrontendAPI.sendPatientInvitation(patient.id):await FrontendAPI.managePatientInvitation(patient.id,{action,expectedRevision:data.invitation.revision});
   if(alive.current)setNotice(action==='verify-identity'?'Identity verification recorded. The patient can now accept the clinic link.':action==='revoke'?'Invitation cancelled.':result.invitation?.deliveryState==='sent'?'Invitation sent.':'Invitation delivery is unconfirmed. Refresh before resending.');
   await load();
  }catch(cause){if(alive.current){setError(cause.message||'Result unconfirmed. Refresh before retrying.');try{await load();}catch{/* Preserve the original error and last confirmed state. */}}}
  finally{lock.current=false;if(alive.current)setBusy(false);}
 };
 const row=data?.invitation;
 return <section aria-label="Patient portal invitation" className="space-y-3 rounded-2xl border border-blue-200 bg-blue-50/30 p-4 dark:border-blue-800 dark:bg-blue-950/20">
  <h3 className="font-semibold">Patient portal access</h3>
  <p className="text-sm text-slate-600 dark:text-slate-300">Email a private setup link to the address saved on this patient record. The patient chooses their own password. Use an email belonging to this patient; shared addresses require administrative review.</p>
  {error&&<p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
  {notice&&<p role="status" className="text-sm text-teal-700 dark:text-teal-300">{notice}</p>}
  {data?.linked?<p className="text-sm font-semibold">Patient portal is linked.</p>:<>
   {row&&<p className="text-sm">{labels[row.state]||'Needs review'} · {row.email} · Email: {row.deliveryState==='sent'?'sent':row.deliveryState==='sending'?'processing':row.deliveryState==='unconfirmed'?'delivery unconfirmed':'not sent'}</p>}
   {row?.birthDateLocked&&<p role="status" className="text-sm text-rose-700 dark:text-rose-300">Locked after 5 incorrect birth dates. Confirm the patient’s birth date on the record, then resend the invitation.</p>}
   {data&&!data.emailConfigured&&<p className="text-sm text-slate-600 dark:text-slate-300">Invitation email delivery needs server configuration.</p>}
   <div className="flex flex-wrap gap-2">
    {row?.canVerifyIdentity&&<button type="button" disabled={busy} onClick={()=>{if(window.confirm('Confirm that you verified the patient’s identity and that this email belongs to them.'))run('verify-identity');}} className={button}>{row.identityVerified?'Verify identity again':'Confirm patient identity verified'}</button>}
    {data&&!row&&<button type="button" disabled={busy||!data.emailConfigured||!patient.email} onClick={()=>run('send')} className={button+' bg-blue-600 text-white'}>Send patient invitation</button>}
    {data&&!row&&!patient.email&&<p role="note" className="w-full text-xs text-slate-600 dark:text-slate-300">Add an email to this patient’s record to send a portal invitation.</p>}
    {row?.canResend&&<button type="button" disabled={busy||!data.emailConfigured} onClick={()=>run('resend')} className={button}>Resend invitation</button>}
    {row?.canRevoke&&<button type="button" disabled={busy} onClick={()=>run('revoke')} className={button+' text-red-700 dark:text-red-300'}>Cancel invitation</button>}
   </div>
  </>}
  <button type="button" disabled={busy} onClick={()=>run('refresh')} className={button}>Refresh portal status</button>
 </section>;
}
