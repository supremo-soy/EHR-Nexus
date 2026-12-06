import {useCallback,useEffect,useRef,useState} from 'react';
import {Link,Navigate,useSearchParams} from 'react-router-dom';
import {Search,RefreshCw,ChevronLeft,ChevronRight,Users,LifeBuoy} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import {useAuth} from '../../context/AuthContext';
import {useToast} from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import StatusPill from '../../components/ui/StatusPill';
import AccountRecovery from '../../components/settings/AccountRecovery';
import {adminRoles,adminDate,adminPanel,adminInput,adminButton} from '../../utils/adminPresentation';

// Administrators manage account access. Clinics register their own doctors and secretaries,
// and secretaries register the patients.
const primary='inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const TABS=[['accounts','Accounts',Users],['recovery','Account recovery',LifeBuoy]];
const PAGE=20;
const ROLE_VIEWS = { Patient: 'Patients', Doctor: 'Doctors', Secretary: 'Secretaries', ClinicAdmin: 'Clinic administrators', Administrator: 'System administrators', retired: 'Retired accounts' };
const supported=row=>Object.hasOwn(adminRoles,row.role);
const accessOf=row=>!supported(row)?['Portal unavailable','neutral']:row.invitationPending?['Setup pending','waiting']:row.isActive===false?['Inactive','neutral']:['Active','done'];
const initials=row=>String(row.name||row.email||'?').split(/\s+/).filter(Boolean).slice(0,2).map(part=>part[0]).join('').toUpperCase();

export default function UserManagement(){
 const {currentUser}=useAuth(),{addToast}=useToast();
 const uid=currentUser?.uid;
 const [params,setParams]=useSearchParams();
 const tab=TABS.some(([key])=>key===params.get('tab'))?params.get('tab'):'accounts';
 const role = Object.hasOwn(ROLE_VIEWS, params.get('role')) ? params.get('role') : 'Patient';
 const [users,setUsers]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState('');
 const [search,setSearch]=useState(''),[status,setStatus]=useState(''),[page,setPage]=useState(0);
 const [selected,setSelected]=useState(null),[busy,setBusy]=useState(false);
 const owner=useRef(uid),generation=useRef(0),lock=useRef(false);
 const load=useCallback(async()=>{const run=++generation.current;setLoading(true);setError('');try{const result=await FrontendAPI.adminGetUsers(role);if(!Array.isArray(result))throw new Error('User accounts could not be read.');if(owner.current===uid&&run===generation.current)setUsers(result);}catch(cause){if(owner.current===uid&&run===generation.current)setError(cause.message||'User accounts could not be loaded.');}finally{if(owner.current===uid&&run===generation.current)setLoading(false);}},[uid,role]);
 useEffect(()=>{const account=owner,read=generation;account.current=uid;setUsers(null);setSelected(null);setBusy(false);setPage(0);setSearch('');setStatus('');if (tab === 'accounts') load();return()=>{account.current=undefined;read.current++;};},[uid,load,tab]);
 const changeAccess=async()=>{if(lock.current||!selected||selected.id===uid)return;lock.current=true;setBusy(true);const target=selected;try{const result=await FrontendAPI.adminUpdateUser(target.id,{isActive:target.isActive===false,expectedRevision:target.accessRevision??0});if(owner.current!==uid)return;if(result?.data?.id!==target.id||result.data.isActive!==(target.isActive===false))throw new Error('The access change was not confirmed. Refresh users before retrying.');setUsers(previous=>previous.map(row=>row.id===target.id?result.data:row));setSelected(null);addToast(result.data.isActive?'Account activated.':'Account deactivated. Existing sessions will lose access.','success');}catch(cause){if(owner.current===uid){setSelected(null);addToast(cause.message||'Account access could not be changed. Refresh users before retrying.','error');await load();}}finally{lock.current=false;if(owner.current===uid)setBusy(false);}};

 const needle=search.trim().toLowerCase();
 const filtered=(users||[]).filter(row=>(!needle||[row.name,row.email,row.role].some(value=>String(value||'').toLowerCase().includes(needle)))&&(!role||(role==='retired'?!supported(row):row.role===role))&&(!status||(status==='active'?row.isActive!==false&&supported(row)&&!row.invitationPending:status==='pending'?row.invitationPending:row.isActive===false)));
 const pages=Math.max(1,Math.ceil(filtered.length/PAGE)),index=Math.min(page,pages-1),rows=filtered.slice(index*PAGE,index*PAGE+PAGE);
 const filter=(setter,value)=>{setter(value);setPage(0);};
 const count=predicate=>users?users.filter(predicate).length:null;
 const stats=[['Accounts in this role',users?.length,''],['Active',count(row=>row.isActive!==false&&supported(row)&&!row.invitationPending),'active'],['Setup pending',count(row=>row.invitationPending),'pending'],['Inactive',count(row=>row.isActive===false),'inactive']];
 const openTab=key=>setParams(key==='accounts'?{role}:{tab:key,role});

 const action=row=>{
  if(row.id===uid)return <span className="text-xs text-slate-400">Your account</span>;
  if(row.invitationPending)return <span className="text-xs text-slate-500 dark:text-slate-400">Awaiting setup</span>;
  if(!supported(row)&&row.isActive===false)return null;
  return <button type="button" disabled={busy} onClick={()=>setSelected(row)} className={adminButton+' '+(row.isActive===false?'':'text-rose-600 hover:bg-rose-50 dark:text-rose-300 dark:hover:bg-rose-950/40')}>{row.isActive===false?'Activate':'Deactivate'}</button>;
 };

 if(params.get('tab')==='clinics')return <Navigate to="/admin/clinics" replace/>;
 return <div className="space-y-5">
  <header className="flex flex-wrap items-end justify-between gap-3">
   <div><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">User accounts</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Manage account access. Clinics register their own doctors and secretaries.</p></div>
   {tab==='accounts'&&<button type="button" className={adminButton} disabled={loading||busy} onClick={load}><RefreshCw size={15} className={loading?'animate-spin':''}/>Refresh</button>}
  </header>

  <nav role="tablist" aria-label="User administration sections" className="flex gap-1 overflow-x-auto rounded-2xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-800">
   {TABS.map(([key,label,Icon])=><button key={key} type="button" role="tab" aria-selected={tab===key} onClick={()=>openTab(key)} className={'inline-flex min-h-10 shrink-0 items-center gap-2 rounded-xl px-4 text-sm font-semibold transition '+(tab===key?'bg-blue-600 text-white':'text-slate-600 hover:bg-slate-50 dark:text-slate-300 dark:hover:bg-slate-700')}><Icon size={16} aria-hidden="true"/>{label}{key==='accounts'&&users&&<span className={'rounded-full px-1.5 text-[11px] '+(tab===key?'bg-white/20':'bg-slate-100 dark:bg-slate-700')}>{users.length}</span>}</button>)}
  </nav>

  {tab==='recovery'&&<div role="tabpanel" aria-label="Account recovery"><AccountRecovery key={uid} onRecovered={load}/></div>}

  {tab==='accounts' && <nav aria-label="Account roles" className="flex flex-wrap gap-2">
    {Object.entries(ROLE_VIEWS).map(([key, label]) => <Link key={key} to={'?'+new URLSearchParams({role:key})} aria-current={key===role?'page':undefined}
      className={key===role?primary:adminButton}>{label}</Link>)}
  </nav>}
  {tab==='accounts'&&<div role="tabpanel" aria-label={ROLE_VIEWS[role]} className="space-y-4">
   <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{stats.map(([label,value,key])=><button key={label} type="button" aria-pressed={status===key} onClick={()=>filter(setStatus,key)} className={adminPanel+' p-4 text-left transition hover:border-blue-300 aria-pressed:border-blue-500 aria-pressed:ring-2 aria-pressed:ring-blue-500/20 dark:hover:border-blue-600'}><p className="text-xs text-slate-500 dark:text-slate-400">{label}</p><p className="mt-1 text-2xl font-bold tabular-nums">{value??'–'}</p></button>)}</div>
   {error&&<div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm dark:border-slate-700 dark:bg-slate-900"><p className="flex-1">{error}{users&&' Previously loaded accounts remain below.'}</p><button type="button" disabled={loading} onClick={load} className="font-semibold text-blue-700 underline dark:text-blue-300">Retry</button></div>}
   <section className={adminPanel+' overflow-hidden'} aria-label="User accounts">
    <div className="flex flex-wrap gap-2 border-b border-slate-100 p-3 sm:p-4 dark:border-slate-700">
     <label className="relative min-w-0 flex-1 basis-60"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"/><input aria-label="Search users" type="search" className={adminInput+' w-full pl-10'} placeholder="Search name or email" value={search} onChange={e=>filter(setSearch,e.target.value)}/></label>
     <select aria-label="Filter account status" className={adminInput} value={status} onChange={e=>filter(setStatus,e.target.value)}><option value="">All statuses</option><option value="active">Active</option><option value="pending">Setup pending</option><option value="inactive">Inactive</option></select>
    </div>
    <div className="hidden grid-cols-[minmax(0,2.2fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto] gap-4 bg-slate-50 px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 md:grid dark:bg-slate-900/40 dark:text-slate-400"><span>Account</span><span>Role</span><span>Access</span><span>Created (Manila)</span><span className="w-24 text-right">Action</span></div>
    <ul className="divide-y divide-slate-100 dark:divide-slate-700">
     {loading&&!users?<li className="p-8 text-center text-sm text-slate-500">Loading accounts…</li>:!users?null:!rows.length?<li className="p-8 text-center text-sm text-slate-500">{users.length?'No accounts match these filters.':'No user accounts found.'}</li>:rows.map(row=>{const [label,tone]=accessOf(row);return <li key={row.id} className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 px-4 py-3 hover:bg-slate-50/60 md:grid-cols-[minmax(0,2.2fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto] md:gap-4 dark:hover:bg-slate-700/20">
      <div className="col-span-2 flex min-w-0 items-center gap-3 md:col-span-1"><span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-50 text-xs font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-200">{initials(row)}</span><div className="min-w-0"><p className="truncate text-sm font-semibold">{row.name||'Name not recorded'}{row.id===uid&&<span className="ml-2 rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-semibold text-blue-700 dark:bg-blue-950 dark:text-blue-200">You</span>}</p><p className="truncate text-xs text-slate-500 dark:text-slate-400">{row.email||'Email not recorded'}</p></div></div>
      <div className="row-start-1 col-start-3 justify-self-end md:hidden">{action(row)}</div>
      <p className="col-span-3 flex flex-wrap items-center gap-2 pl-12 text-xs md:col-span-1 md:pl-0 md:text-sm"><span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs text-slate-700 dark:bg-slate-700 dark:text-slate-200">{supported(row)?adminRoles[row.role]:'Retired / unsupported'}</span><span className="md:hidden"><StatusPill tone={tone}>{label}</StatusPill></span></p>
      <div className="hidden md:block"><StatusPill tone={tone}>{label}</StatusPill></div>
      <p className="hidden text-xs text-slate-500 md:block dark:text-slate-400">{adminDate(row.createdAt)}</p>
      <div className="hidden w-24 justify-self-end text-right md:block">{action(row)}</div>
     </li>;})}
    </ul>
    <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400"><p>{users?`Showing ${filtered.length?index*PAGE+1:0}–${Math.min((index+1)*PAGE,filtered.length)} of ${filtered.length}`:'Accounts unavailable'}</p><div className="flex gap-2"><button type="button" className={adminButton} aria-label="Previous user page" disabled={!index} onClick={()=>setPage(index-1)}><ChevronLeft size={15}/></button><button type="button" className={adminButton} aria-label="Next user page" disabled={index>=pages-1} onClick={()=>setPage(index+1)}><ChevronRight size={15}/></button></div></footer>
   </section>
   <p className="text-xs text-slate-500 dark:text-slate-400">Add and verify clinics in <Link className="font-semibold text-blue-700 underline dark:text-blue-300" to="/admin/clinics">Clinics</Link>. Each clinic registers its doctors and secretaries, and secretaries register patients.</p>
  </div>}

  <Modal isOpen={Boolean(selected)} onClose={()=>{if(!lock.current)setSelected(null);}} title={selected?.isActive===false?'Activate account':'Deactivate account'} width="max-w-lg"><div className="space-y-4 p-5"><p className="text-sm">{selected?.isActive===false?'Restore access for':'Remove portal access for'} <strong>{selected?.name||selected?.email||'this account'}</strong>?</p><p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">Historical records are kept. Access changes are recorded in the audit log.{selected?.isActive!==false&&' Existing sessions will be signed out.'}</p><div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={()=>setSelected(null)}>Keep current access</button><button type="button" className={primary} disabled={busy} onClick={changeAccess}>{busy?'Updating…':selected?.isActive===false?'Confirm activation':'Confirm deactivation'}</button></div></div></Modal>
 </div>;
}
