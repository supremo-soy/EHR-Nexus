import LoadingRows from '../ui/LoadingRows';
import {useCallback,useEffect,useRef,useState} from 'react';
import {Mail,RefreshCw,Users} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import {useAuth} from '../../context/AuthContext';
import StatusPill from '../ui/StatusPill';
import ClinicRequests from './ClinicRequests';
const input='mt-1 block min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900';
const button='inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold disabled:opacity-50 dark:border-slate-600';
const empty=()=>({f_name:'',m_name:'',l_name:'',suffix:'',email:'',clinic:'',position:'secretary'});
// A label for what the person does; the account still has secretary access only.
const POSITIONS=[['secretary','Secretary'],['receptionist','Receptionist'],['nurse','Nurse'],['medical-assistant','Medical assistant'],['other','Other']];
const positionLabel=value=>(POSITIONS.find(([key])=>key===value)||POSITIONS[0])[1];
const states={preparing:'Account setup pending',pending:'Awaiting password setup',expired:'Invitation expired',revoked:'Invitation cancelled',active:'Account activated',blocked:'Existing account needs review','needs-review':'Preparation needs review'};
export default function SecretaryInvitations(props){const {currentUser}=useAuth();return <InvitationsSession key={currentUser?.uid} {...props}/>;}
function InvitationsSession({listOnly=false}){
 const {userProfile,userRole}=useAuth();
 const [form,setForm]=useState(empty),[invitable,setInvitable]=useState(null),[staff,setStaff]=useState([]),[invitations,setInvitations]=useState([]),[configured,setConfigured]=useState(false);
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const live=useRef(false),lock=useRef(false),generation=useRef(0),command=useRef(null);
 const clinics=(userProfile?.affiliations?.map(row=>row.name).filter(Boolean)||[]);
 if(!clinics.length)clinics.push(userProfile?.clinic||'General Clinic');
 // Clinics with their own administrator register their staff; the rest keep the doctor's invitation form.
 const choices=invitable?clinics.filter(name=>invitable.includes(name)):clinics;
 const managedByClinic=!loading&&!choices.length;
 const load=useCallback(async()=>{const run=++generation.current;setLoading(true);try{
  const [people,result]=await Promise.all([FrontendAPI.getSecretaries(),FrontendAPI.getSecretaryInvitations()]);
  if(!Array.isArray(people)||!Array.isArray(result?.data))throw new Error('Staff records could not be confirmed.');
  if(live.current&&run===generation.current){setStaff(people);setInvitations(result.data);setConfigured(result.emailConfigured===true);setInvitable(Array.isArray(result.invitableClinics)?result.invitableClinics:null);}
 }catch(cause){if(live.current&&run===generation.current)setError(cause.message||'Staff records could not be loaded.');}
 finally{if(live.current&&run===generation.current)setLoading(false);}},[]);
 useEffect(()=>{const loads=generation;live.current=true;Promise.resolve().then(()=>{if(live.current)load();});return()=>{live.current=false;loads.current++;};},[load]);
 const submit=async event=>{event.preventDefault();if(lock.current)return;lock.current=true;setBusy(true);setError('');setNotice('');
  const payload={...form,clinic:form.clinic||choices[0]};const hash=JSON.stringify(payload);
  if(command.current?.hash!==hash)command.current={hash,key:crypto.randomUUID()};
  try{const result=await FrontendAPI.createSecretary({...payload,idempotencyKey:command.current.key});
   if(!live.current)return;if(!result?.data?.id)throw new Error('Invitation could not be confirmed. Refresh before retrying.');
   setNotice(result.data.deliveryState==='sent'?'Invitation sent. The secretary will choose their own password.':'Invitation reserved; email delivery is unconfirmed. Refresh its status before resending.');
   setForm(empty());command.current=null;await load();
  }catch(cause){if(live.current){setError(cause.message||'Invitation could not be confirmed. Refresh before retrying.');await load();}}
  finally{lock.current=false;if(live.current)setBusy(false);}
 };
 const manage=async(row,action,extra={})=>{if(lock.current)return;if(action==='revoke'&&!window.confirm('Cancel this invitation? Its setup link will no longer activate access.'))return;
  lock.current=true;setBusy(true);setError('');setNotice('');try{const result=await FrontendAPI.manageSecretaryInvitation(row.id,{action,expectedRevision:row.revision,...extra});if(!live.current)return;
   setNotice(action==='set-position'?'Position updated.':action==='revoke'?'Invitation cancelled. Access remains blocked.':result.data.deliveryState==='sent'?'A new invitation was sent.':'Delivery is unconfirmed. Refresh before trying again.');await load();
  }catch(cause){if(live.current)setError(cause.message||'Invitation action was not confirmed. Refresh before retrying.');}
  finally{lock.current=false;if(live.current)setBusy(false);}
 };
 const delivery=row=>row.deliveryState==='sent'?'Email sent':row.deliveryState==='unconfirmed'?'Email delivery unconfirmed':row.deliveryState==='sending'?'Email processing':row.deliveryState==='existing-account'?'Existing account preserved':'Email not sent';
 const tones={active:'done',pending:'waiting',preparing:'waiting',expired:'problem',revoked:'neutral',blocked:'review','needs-review':'review'};
 // One row per person: invitations joined to secretary accounts by email.
 const key=value=>String(value||'').trim().toLowerCase();
 const byEmail=new Map(staff.map(row=>[key(row.email),row]));
 const team=[...invitations.map(row=>({id:'invitation:'+row.id,invitation:row,account:byEmail.get(key(row.email)),name:row.name,email:row.email,clinic:row.clinic,position:row.position||byEmail.get(key(row.email))?.position,phone:byEmail.get(key(row.email))?.phone})),
  ...staff.filter(row=>!invitations.some(item=>key(item.email)===key(row.email))).map(row=>({id:'account:'+row.id,account:row,name:row.name,email:row.email,clinic:row.clinic,position:row.position,phone:row.phone}))];
 const status=row=>row.invitation?{tone:tones[row.invitation.state]||'review',label:states[row.invitation.state]||'Needs review'}:row.account.invitationPending?{tone:'waiting',label:'Setup pending'}:row.account.isActive===false?{tone:'neutral',label:'Inactive'}:{tone:'done',label:'Active'};
 const initials=name=>String(name||'?').split(/\s+/).filter(Boolean).map(part=>part[0]).slice(0,2).join('').toUpperCase();
 return <section className="mx-auto max-w-5xl space-y-5" aria-label="Secretary invitations">
 {!listOnly&&<header><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><Users size={16} aria-hidden="true"/>{userRole === 'Doctor' ? 'Clinic co-admin' : 'Clinic staff'}</p><h1 className="text-3xl font-bold tracking-tight">Staff management</h1><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{managedByClinic?'Your clinic administrator registers the secretaries.':'Invite secretaries to your clinic. Each secretary privately sets their own password.'}</p></header>}
 {!listOnly&&userRole==='Doctor'&&<ClinicRequests/>}
 {error&&<p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 dark:bg-red-950 dark:text-red-200">{error}</p>}
 {notice&&<p role="status" className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">{notice}</p>}
 {!loading&&!configured&&!managedByClinic&&<p role="status" className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">You already have permission to manage your clinic staff. Invitation email needs administrator configuration: secure email delivery must be configured on the server before invitations can be sent. Existing secretary accounts remain available.</p>}
 {!listOnly&&!managedByClinic&&<form onSubmit={submit} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
  <div className="flex items-center gap-3"><span aria-hidden="true" className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><Mail size={18}/></span><div><h2 className="text-base font-semibold">Invite a secretary</h2><p className="text-xs text-slate-500 dark:text-slate-400">Invitations expire after 48 hours; password links may expire sooner. Access stays blocked until the recipient completes activation.</p></div></div>
  <fieldset disabled={busy||loading||!configured} className="mt-4 space-y-3"><div className="grid gap-3 sm:grid-cols-3">{[['f_name','First name',true],['m_name','Middle name',false],['l_name','Last name',true],['suffix','Suffix (optional)',false]].map(([key,label,required])=><label key={key} className="text-xs font-semibold text-slate-600 dark:text-slate-300">{label}<input className={input} required={required} maxLength={key === 'suffix' ? 25 : 150} autoComplete="off" value={form[key]} onChange={e=>setForm({...form,[key]:e.target.value})}/></label>)}</div>
  <div className="grid items-end gap-3 sm:grid-cols-[2fr_1fr_1fr_auto]"><label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">Invitation email address<input type="email" required maxLength={254} autoComplete="off" className={input} value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></label>
  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">Clinic<select className={input} value={form.clinic||choices[0]} onChange={e=>setForm({...form,clinic:e.target.value})}>{choices.map(clinic=><option key={clinic}>{clinic}</option>)}</select></label>
  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">Position <span className="font-normal text-slate-400">(optional)</span><select aria-label="Position" className={input} value={form.position} onChange={e=>setForm({...form,position:e.target.value})}>{POSITIONS.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
  <button className={button+' border-blue-600 bg-blue-600 text-white hover:bg-blue-700'}><Mail size={15} aria-hidden="true"/>{busy?'Preparing invitation...':'Send invitation'}</button></div></fieldset>
 </form>}
 <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800"><div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700"><h2 className="flex items-center gap-2 text-base font-semibold">{listOnly?'Invitations':'Team'}<span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600 dark:bg-slate-700 dark:text-slate-300">{team.length}</span></h2><button disabled={busy||loading} className="inline-flex min-h-9 items-center gap-2 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-300" onClick={()=>{setError('');load();}}><RefreshCw size={14}/>Refresh invitations</button></div>
 {loading&&<><p role="status" className="p-5 text-sm">Loading staff and invitations...</p><LoadingRows /></>}
 {!loading&&!error&&!team.length&&<p className="p-5 text-sm text-slate-500">No secretary invitations yet.</p>}
 <ul className="divide-y divide-slate-100 dark:divide-slate-700">{team.map(row=>{const state=status(row);return <li key={row.id} className="flex flex-wrap items-center gap-4 px-5 py-3.5 transition-colors hover:bg-slate-50/60 dark:hover:bg-slate-700/20">
  <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-blue-50 text-xs font-bold text-blue-700 dark:bg-blue-900/40 dark:text-blue-200">{initials(row.name)}</span>
  <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">{row.name} <span className="font-normal text-slate-500 dark:text-slate-400">· {positionLabel(row.position)}</span></p><p className="truncate text-xs text-slate-500 dark:text-slate-400">{row.email}{row.phone?' · '+row.phone:''}{row.clinic?' · '+row.clinic:''}{row.invitation?' · '+delivery(row.invitation):''}</p></div>
  <StatusPill tone={state.tone}>{state.label}</StatusPill>
  {!listOnly&&row.invitation&&!['revoked','blocked'].includes(row.invitation.state)&&<label className="text-xs text-slate-500 dark:text-slate-400"><span className="sr-only">Change position for {row.name}</span><select aria-label={'Change position for '+row.name} disabled={busy} value={row.invitation.position||'secretary'} onChange={e=>manage(row.invitation,'set-position',{position:e.target.value})} className="min-h-9 rounded-lg border border-slate-200 bg-white px-2 text-xs dark:border-slate-600 dark:bg-slate-900">{POSITIONS.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>}
  {row.invitation&&(row.invitation.canResend||row.invitation.canRevoke)&&<div className="flex gap-2">{row.invitation.canResend&&<button className="inline-flex min-h-9 items-center rounded-lg bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50" disabled={busy||!configured} onClick={()=>manage(row.invitation,'resend')}>Resend invitation</button>}{row.invitation.canRevoke&&<button className="inline-flex min-h-9 items-center rounded-lg border border-slate-200 px-3 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-slate-600 dark:text-red-300" disabled={busy} onClick={()=>manage(row.invitation,'revoke')}>Cancel invitation</button>}</div>}
 </li>;})}</ul></div>
 </section>;
}
