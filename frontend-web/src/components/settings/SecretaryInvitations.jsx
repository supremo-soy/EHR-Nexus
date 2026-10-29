import {useCallback,useEffect,useRef,useState} from 'react';
import {Mail,RefreshCw,Users} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import {useAuth} from '../../context/AuthContext';
const input='mt-1 block min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
const button='inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold disabled:opacity-50 dark:border-slate-600';
const empty=()=>({f_name:'',m_name:'',l_name:'',email:'',clinic:''});
const states={preparing:'Account setup pending',pending:'Awaiting password setup',expired:'Invitation expired',revoked:'Invitation cancelled',active:'Account activated',blocked:'Existing account needs review','needs-review':'Preparation needs review'};
export default function SecretaryInvitations(props){const {currentUser}=useAuth();return <InvitationsSession key={currentUser?.uid} {...props}/>;}
function InvitationsSession({listOnly=false}){
 const {userProfile,userRole}=useAuth();
 const [form,setForm]=useState(empty),[staff,setStaff]=useState([]),[invitations,setInvitations]=useState([]),[configured,setConfigured]=useState(false);
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const live=useRef(false),lock=useRef(false),generation=useRef(0),command=useRef(null);
 const clinics=(userProfile?.affiliations?.map(row=>row.name).filter(Boolean)||[]);
 if(!clinics.length)clinics.push(userProfile?.clinic||'General Clinic');
 const load=useCallback(async()=>{const run=++generation.current;setLoading(true);try{
  const [people,result]=await Promise.all([FrontendAPI.getSecretaries(),FrontendAPI.getSecretaryInvitations()]);
  if(!Array.isArray(people)||!Array.isArray(result?.data))throw new Error('Staff records could not be confirmed.');
  if(live.current&&run===generation.current){setStaff(people);setInvitations(result.data);setConfigured(result.emailConfigured===true);}
 }catch(cause){if(live.current&&run===generation.current)setError(cause.message||'Staff records could not be loaded.');}
 finally{if(live.current&&run===generation.current)setLoading(false);}},[]);
 useEffect(()=>{live.current=true;Promise.resolve().then(()=>{if(live.current)load();});return()=>{live.current=false;generation.current++;};},[load]);
 const submit=async event=>{event.preventDefault();if(lock.current)return;lock.current=true;setBusy(true);setError('');setNotice('');
  const payload={...form,clinic:form.clinic||clinics[0]};const hash=JSON.stringify(payload);
  if(command.current?.hash!==hash)command.current={hash,key:crypto.randomUUID()};
  try{const result=await FrontendAPI.createSecretary({...payload,idempotencyKey:command.current.key});
   if(!live.current)return;if(!result?.data?.id)throw new Error('Invitation could not be confirmed. Refresh before retrying.');
   setNotice(result.data.deliveryState==='sent'?'Invitation sent. The secretary will choose their own password.':'Invitation reserved; email delivery is unconfirmed. Refresh its status before resending.');
   setForm(empty());command.current=null;await load();
  }catch(cause){if(live.current){setError(cause.message||'Invitation could not be confirmed. Refresh before retrying.');await load();}}
  finally{lock.current=false;if(live.current)setBusy(false);}
 };
 const manage=async(row,action)=>{if(lock.current)return;if(action==='revoke'&&!window.confirm('Cancel this invitation? Its setup link will no longer activate access.'))return;
  lock.current=true;setBusy(true);setError('');setNotice('');try{const result=await FrontendAPI.manageSecretaryInvitation(row.id,{action,expectedRevision:row.revision});if(!live.current)return;
   setNotice(action==='revoke'?'Invitation cancelled. Access remains blocked.':result.data.deliveryState==='sent'?'A new invitation was sent.':'Delivery is unconfirmed. Refresh before trying again.');await load();
  }catch(cause){if(live.current)setError(cause.message||'Invitation action was not confirmed. Refresh before retrying.');}
  finally{lock.current=false;if(live.current)setBusy(false);}
 };
 return <section className="mx-auto max-w-5xl space-y-5" aria-label="Secretary invitations">
 {!listOnly&&<header><p className="text-xs font-semibold uppercase tracking-widest text-blue-600">{userRole === 'Doctor' ? 'Clinic co-admin' : 'Clinic staff'}</p><h1 className="mt-2 text-3xl font-bold">Staff management</h1><p className="mt-2 text-sm text-slate-500">Manage staff for your own clinic and send, resend or cancel your secretary invitations. Each secretary privately sets their own password.</p></header>}
 {error&&<p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 dark:bg-red-950 dark:text-red-200">{error}</p>}
 {notice&&<p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">{notice}</p>}
 {!loading&&!configured&&<p role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">You already have permission to manage your clinic staff. Invitation email needs administrator configuration: secure email delivery must be configured on the server before invitations can be sent. Existing secretary accounts remain available.</p>}
 {!listOnly&&<form onSubmit={submit} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
  <h2 className="flex items-center gap-2 text-lg font-semibold"><Mail size={19}/>Invite a secretary</h2>
  <fieldset disabled={busy||loading||!configured} className="space-y-4"><div className="grid gap-4 sm:grid-cols-3">{[['f_name','First name',true],['m_name','Middle name',false],['l_name','Last name',true]].map(([key,label,required])=><label key={key} className="text-sm font-medium">{label}<input className={input} required={required} maxLength={150} autoComplete="off" value={form[key]} onChange={e=>setForm({...form,[key]:e.target.value})}/></label>)}</div>
  <label className="block text-sm font-medium">Invitation email address<input type="email" required maxLength={254} autoComplete="off" className={input} value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></label>
  <label className="block text-sm font-medium">Clinic<select className={input} value={form.clinic||clinics[0]} onChange={e=>setForm({...form,clinic:e.target.value})}>{clinics.map(clinic=><option key={clinic}>{clinic}</option>)}</select></label>
  <p className="text-xs text-slate-500">Invitations expire after 48 hours; password links may expire sooner. Access stays blocked until the recipient completes activation.</p>
  <button className={button+' border-blue-600 bg-blue-600 text-white'}>{busy?'Preparing invitation...':'Send invitation'}</button></fieldset>
 </form>}
 <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Invitations</h2><button disabled={busy||loading} className={button} onClick={()=>{setError('');load();}}><RefreshCw size={15}/>Refresh invitations</button></div>
 {loading&&<p role="status" className="mt-4 text-sm">Loading staff and invitations...</p>}
 {!loading&&!error&&!invitations.length&&<p className="mt-4 text-sm text-slate-500">No secretary invitations yet.</p>}
 <ul className="mt-4 divide-y divide-slate-100 dark:divide-slate-700">{invitations.map(row=><li key={row.id} className="flex flex-wrap items-start justify-between gap-3 py-4"><div><p className="font-semibold">{row.name}</p><p className="mt-1 break-all text-sm text-slate-500">{row.email}</p><p className="mt-1 text-xs text-slate-500">{row.clinic}</p><span className={'mt-2 inline-block rounded-full px-3 py-1 text-xs font-semibold '+(row.state==='active'?'bg-emerald-100 text-emerald-900':'bg-amber-100 text-amber-900')}>{states[row.state]||'Needs review'}</span><p className="mt-2 text-xs text-slate-500">Email: {row.deliveryState==='sent'?'sent':row.deliveryState==='unconfirmed'?'delivery unconfirmed':row.deliveryState==='sending'?'processing':row.deliveryState==='existing-account'?'existing account was preserved':'not sent'}</p></div><div className="flex flex-wrap gap-2">{row.canResend&&<button className={button+' bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-200'} disabled={busy||!configured} onClick={()=>manage(row,'resend')}>Resend invitation</button>}{row.canRevoke&&<button className={button+' text-red-700 dark:text-red-300'} disabled={busy} onClick={()=>manage(row,'revoke')}>Cancel invitation</button>}</div></li>)}</ul></div>
 {!listOnly&&<div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800"><h2 className="flex items-center gap-2 text-lg font-semibold"><Users size={19}/>Clinic secretaries</h2><ul className="mt-3 divide-y divide-slate-100 dark:divide-slate-700">{staff.map(row=><li key={row.id} className="flex flex-wrap justify-between gap-2 py-3"><div><p className="font-semibold">{row.name}</p><p className="text-sm text-slate-500">{row.email}</p></div><span className="text-sm text-slate-500">{row.invitationPending?'Setup pending':row.isActive===false?'Inactive':'Active'} · {row.clinic}</span></li>)}</ul></div>}
 </section>;
}
