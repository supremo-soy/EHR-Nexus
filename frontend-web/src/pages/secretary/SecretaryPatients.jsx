import LoadingRows from '../../components/ui/LoadingRows';
import { useState, useEffect, useRef } from 'react';
import { Users, Search, UserPlus, Mail, Phone, Pencil, Eye, RefreshCw, ChevronLeft, ChevronRight, LoaderCircle, AlertCircle, X } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import Modal from '../../components/ui/Modal';
import NewPatientModal from '../../components/patients/NewPatientModal';
import FrontDeskPatientProfile from '../../components/patients/FrontDeskPatientProfile';
import { medicalRecordNumber } from '../../utils/recordPresentation';
import { patientName, patientDate, patientVisit } from '../../utils/patientDirectory';
import { clinicToday } from '../../utils/appointmentPresentation';
import { CIVIL_STATUSES, civilStatusOf } from '../../utils/patientRegistration';
import { FrontendAPI } from '../../services/api';
import StatusPill from '../../components/ui/StatusPill';

const box='overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
const quiet='inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700';
const input='min-h-11 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:border-teal-500 focus:outline-hidden focus:ring-2 focus:ring-teal-500/20 dark:border-slate-600 dark:bg-slate-900';
const field=value=>typeof value==='string'&&value.trim()?value.trim():'Not recorded';
function PatientStatus({status}){const value=String(status).toLowerCase();return <StatusPill tone={value==='active'?'done':'neutral'}>{value==='active'?'Active':value==='inactive'?'Inactive':'Status not recorded'}</StatusPill>;}
function Contact({patient}){return <div className="min-w-0 space-y-1.5 text-xs text-slate-500 dark:text-slate-400"><p className="flex min-w-0 items-start gap-2"><Mail size={13} className="mt-0.5 shrink-0 text-slate-400" aria-hidden="true"/><span className="break-all">{field(patient.email)}</span></p><p className="flex items-center gap-2"><Phone size={13} className="shrink-0 text-slate-400" aria-hidden="true"/>{field(patient.contactNumber||patient.phone)}</p></div>;}
function Identity({patient}){const name=patientName(patient);return <div className="flex min-w-0 items-center gap-3"><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-teal-50 text-xs font-semibold text-teal-700 dark:bg-teal-900/20 dark:text-teal-300" aria-hidden="true">{name==='Patient name unavailable'?'?':name.split(/\s+/).slice(0,2).map(part=>part[0]).join('').toUpperCase()}</span><div className="min-w-0"><p className="break-words text-sm font-semibold text-slate-900 dark:text-slate-100">{name}</p>{medicalRecordNumber(patient)&&<p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">MRN: {medicalRecordNumber(patient)}</p>}</div></div>;}
function Actions({patient,onView,onEdit}){return <div className="flex flex-wrap gap-1.5"><button type="button" onClick={()=>onView(patient)} aria-label={`View profile for ${patientName(patient)}`} className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-teal-50 px-2.5 text-xs font-semibold text-teal-700 hover:bg-teal-100 dark:bg-teal-900/20 dark:text-teal-300 dark:hover:bg-teal-900/40"><Eye size={14} aria-hidden="true"/>View</button><button type="button" title="Edit Patient" aria-label={`Edit information for ${patientName(patient)}`} onClick={()=>onEdit(patient)} className="inline-flex min-h-9 items-center gap-1.5 rounded-lg px-2.5 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700"><Pencil size={14} aria-hidden="true"/>Edit</button></div>;}

function DirectoryContent(){
 const {addToast}=useToast();const {currentUser}=useAuth();const uid=currentUser?.uid;
 const [searchQuery,setSearchQuery]=useState(''),[statusFilter,setStatusFilter]=useState('Active'),[pageSize,setPageSize]=useState(20),[cursors,setCursors]=useState([null]),[refresh,setRefresh]=useState(0);
 const [page,setPage]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState('');
 const [isModalOpen,setIsModalOpen]=useState(false),[isEditModalOpen,setIsEditModalOpen]=useState(false),[selectedPatient,setSelectedPatient]=useState(null),[viewPatient,setViewPatient]=useState(null),[isSubmitting,setIsSubmitting]=useState(false);
 const owner=useRef(uid),mutation=useRef(false),previousSearch=useRef('');
 const cursor=cursors.at(-1);const search=searchQuery.trim();const signature=JSON.stringify([uid,search,statusFilter,pageSize,cursor,refresh]);
 useEffect(()=>{const actor=owner;actor.current=uid;return()=>{actor.current=undefined;};},[uid]);
 useEffect(()=>{
  let active=true;setLoading(true);setError('');
  const load=async()=>{try{const result=await FrontendAPI.getPatients({paginate:true,pageSize,status:statusFilter,search,...(cursor?{startAfter:cursor}:{})});
   if(!Array.isArray(result?.patients)||typeof result.hasMore!=='boolean'||(result.hasMore&&(!result.patients.length||typeof result.nextCursor!=='string'||result.nextCursor===cursor)))throw new Error('The directory page could not be confirmed. Refresh the directory.');
   if(active&&owner.current===uid)setPage({...result,key:signature});
  }catch(cause){if(active&&owner.current===uid)setError(cause.message||'Unable to load patients. Please retry.');}
  finally{if(active&&owner.current===uid)setLoading(false);}};
  const changed=previousSearch.current!==search;previousSearch.current=search;const timer=changed?setTimeout(load,300):null;if(!changed)load();
  return()=>{active=false;if(timer)clearTimeout(timer);};
 },[signature,uid,search,statusFilter,pageSize,cursor]);
 const patients=page?.key===signature?page.patients:[];
 const waiting=loading||(!error&&page?.key!==signature);
 const reset=()=>setCursors([null]);const fetchPatients=()=>{reset();setRefresh(value=>value+1);};
 const openEditModal=patient=>{setViewPatient(null);setSelectedPatient(patient);setIsEditModalOpen(true);};
 const save=async(operation,success,close)=>{if(mutation.current)return;mutation.current=true;setIsSubmitting(true);try{await operation();if(owner.current!==uid)return;close();addToast(success,'success');fetchPatients();}catch(cause){if(owner.current===uid)addToast(cause.message||'The change could not be confirmed. Refresh before retrying.','error');}finally{mutation.current=false;if(owner.current===uid)setIsSubmitting(false);}};
 const handleEdit=event=>{event.preventDefault();const data=new FormData(event.target);return save(()=>FrontendAPI.updatePatient(selectedPatient.id,{expectedVersion:selectedPatient.version,name:data.get('name'),dob:data.get('dob')||selectedPatient.dob||null,contactNumber:data.get('phone'),email:data.get('email'),status:data.get('status'),...changedDetails(selectedPatient,data)}),'Patient information updated.',()=>setIsEditModalOpen(false));};
 return (<div className="space-y-6">
  <header className="flex flex-wrap items-start justify-between gap-4"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><Users size={15} aria-hidden="true"/>Patient registration</p><h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Patient directory</h1><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Find patient profiles and keep registration details up to date.</p></div><div className="flex flex-wrap gap-2"><button type="button" onClick={fetchPatients} disabled={waiting||isSubmitting} className={quiet}><RefreshCw size={15} className={waiting?'motion-safe:animate-spin':''} aria-hidden="true"/>Refresh</button><button type="button" onClick={()=>setIsModalOpen(true)} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-sm font-semibold text-white shadow-xs hover:bg-teal-700"><UserPlus size={17} aria-hidden="true"/>Register patient</button></div></header>
  <section className={box} aria-label="Patient directory">
   <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4 sm:px-5 dark:border-slate-700"><div><h2 className="text-sm font-semibold">Registered patients</h2><p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">Alphabetical by name. Load one page at a time.</p></div><span className="rounded-full bg-teal-50 px-3 py-1 text-[11px] font-semibold text-teal-700 dark:bg-teal-900/20 dark:text-teal-300">{statusFilter} patients</span></div>
   <div className="flex flex-wrap items-start gap-3 border-b border-slate-100 p-4 sm:px-5 dark:border-slate-700"><div className="min-w-0 flex-1 basis-64"><div className="relative"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true"/><input type="search" aria-label="Search patient names" placeholder="Type the beginning of a patient's name..." value={searchQuery} onChange={event=>{setSearchQuery(event.target.value);reset();}} className={`${input} w-full pl-10 pr-10`}/>{searchQuery&&<button type="button" aria-label="Clear patient search" onClick={()=>{setSearchQuery('');reset();}} className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"><X size={15}/></button>}</div><p className="mt-1.5 text-[11px] text-slate-500 dark:text-slate-400">Search checks the directory by name, including patients on later pages.</p></div><label className="text-[11px] font-medium text-slate-500 dark:text-slate-400"><span className="sr-only">Patient status</span><select aria-label="Patient status" value={statusFilter} onChange={event=>{setStatusFilter(event.target.value);reset();}} className={input}><option value="Active">Active patients</option><option value="Inactive">Inactive patients</option></select></label><label className="text-[11px] font-medium text-slate-500 dark:text-slate-400"><span className="sr-only">Patients per page</span><select aria-label="Patients per page" value={pageSize} onChange={event=>{setPageSize(Number(event.target.value));reset();}} className={input}>{[20,50,100].map(size=><option key={size} value={size}>{size} per page</option>)}</select></label></div>
   {error?<div role="alert" className="m-5 rounded-xl bg-slate-50 p-4 text-sm text-slate-800 dark:bg-slate-900/20 dark:text-slate-200"><p className="flex items-center gap-2"><AlertCircle size={17} aria-hidden="true"/>{error}</p><button type="button" className="mt-3 font-semibold underline" onClick={fetchPatients}>Reload directory</button></div>:waiting?<><div role="status" className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500"><LoaderCircle size={20} className="motion-safe:animate-spin"/>Loading directory...</div><LoadingRows /></>:!patients.length?<div className="flex flex-col items-center px-4 py-12 text-center"><span className="mb-3 rounded-2xl bg-slate-50 p-3 text-slate-400 dark:bg-slate-900/40"><Users size={25}/></span><h3 className="text-sm font-semibold">{search?'No matching patients':'No patients in this view'}</h3><p className="mt-2 max-w-sm text-xs text-slate-500 dark:text-slate-400">{search?'Try the beginning of the full name or clear your search.':'Switch the status filter or register a new patient.'}</p>{search&&<button type="button" onClick={()=>{setSearchQuery('');reset();}} className="mt-4 text-xs font-semibold text-teal-600 dark:text-teal-300">Clear search</button>}</div>:<>
    <div className="hidden max-h-[55dvh] overflow-auto xl:block"><table className="w-full table-fixed text-left"><caption className="sr-only">Patient directory page {cursors.length}</caption><thead className="sticky top-0 z-10 bg-slate-50 text-[10px] font-semibold uppercase tracking-wide text-slate-400 dark:bg-slate-900/30"><tr>{[['Patient','w-[24%]'],['Contact','w-[21%]'],['Date of birth','w-[14%]'],['Last visit','w-[13%]'],['Status','w-[10%]'],['Actions','w-[18%]']].map(([label,width])=><th key={label} scope="col" className={`${width} px-4 py-3`}>{label}</th>)}</tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-700">{patients.map(patient=><tr key={patient.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-700/20"><td className="px-4 py-4"><Identity patient={patient}/></td><td className="px-4 py-4"><Contact patient={patient}/></td><td className="px-4 py-4 text-xs text-slate-500 dark:text-slate-400">{patientDate(patient.dob)}</td><td className="px-4 py-4 text-xs text-slate-500 dark:text-slate-400">{patientVisit(patient.lastVisit)}</td><td className="px-4 py-4"><PatientStatus status={patient.status}/></td><td className="px-3 py-4"><Actions patient={patient} onView={setViewPatient} onEdit={openEditModal}/></td></tr>)}</tbody></table></div>
    <ul className="divide-y divide-slate-100 xl:hidden dark:divide-slate-700">{patients.map(patient=><li key={patient.id} className="space-y-4 p-4 sm:p-5"><div className="flex items-start justify-between gap-3"><Identity patient={patient}/><PatientStatus status={patient.status}/></div><div className="grid gap-4 sm:grid-cols-2"><Contact patient={patient}/><dl className="grid grid-cols-2 gap-3 text-xs"><div><dt className="text-[11px] text-slate-400">Date of birth</dt><dd className="mt-1 text-slate-600 dark:text-slate-300">{patientDate(patient.dob)}</dd></div><div><dt className="text-[11px] text-slate-400">Last visit</dt><dd className="mt-1 text-slate-600 dark:text-slate-300">{patientVisit(patient.lastVisit)}</dd></div></dl></div><div className="flex justify-end"><Actions patient={patient} onView={setViewPatient} onEdit={openEditModal}/></div></li>)}</ul>
   </>}
   <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-4 sm:px-5 dark:border-slate-700"><p aria-live="polite" className="text-xs text-slate-500 dark:text-slate-400">{waiting?'Loading page...':error?'Directory unavailable':patients.length?`${(cursors.length-1)*pageSize+1}-${(cursors.length-1)*pageSize+patients.length} shown${page.hasMore?' / more available':''}`:'0 patients shown'}</p><nav aria-label="Directory pages" className="flex items-center gap-2"><button type="button" aria-label="Previous patient page" disabled={waiting||cursors.length===1||Boolean(error)} className={quiet} onClick={()=>setCursors(previous=>previous.slice(0,-1))}><ChevronLeft size={15}/>Previous</button><span className="px-1 text-xs text-slate-500 dark:text-slate-400">Page {cursors.length}</span><button type="button" aria-label="Next patient page" disabled={waiting||!page?.hasMore||Boolean(error)} className={quiet} onClick={()=>setCursors(previous=>[...previous,page.nextCursor])}>Next<ChevronRight size={15}/></button></nav></footer>
  </section>
  <FrontDeskPatientProfile patient={viewPatient} onClose={()=>setViewPatient(null)} onEdit={openEditModal}/>
      <NewPatientModal isOpen={isModalOpen} onClose={()=>setIsModalOpen(false)} onPatientCreated={fetchPatients}/>

      <Modal isOpen={isEditModalOpen} onClose={() => {if(!isSubmitting)setIsEditModalOpen(false);}} title="Edit Patient Information" width="max-w-xl">
        {selectedPatient && (
          <form onSubmit={handleEdit} className="p-6 space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Full Name</label>
              <input disabled={isSubmitting} type="text" name="name" defaultValue={selectedPatient.name} required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Date of Birth</label>
                <input disabled={isSubmitting} type="date" name="dob" max={clinicToday()} defaultValue={selectedPatient.dob} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
              </div>
              <div>
                <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Phone Number</label>
                <input disabled={isSubmitting} type="tel" name="phone" defaultValue={selectedPatient.contactNumber || selectedPatient.phone} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200">Civil status <span className="font-normal text-slate-500 dark:text-slate-400">(optional)</span>
                <select disabled={isSubmitting} name="civilStatus" aria-label="Civil status" defaultValue={civilStatusOf(selectedPatient.civilStatus)} className="mt-1 w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20">{CIVIL_STATUSES.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select>
              </label>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200">Occupation <span className="font-normal text-slate-500 dark:text-slate-400">(optional)</span>
                <input disabled={isSubmitting} type="text" name="occupation" aria-label="Occupation" maxLength={100} defaultValue={selectedPatient.occupation || ''} className="mt-1 w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
              </label>
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Email Address <span className="font-normal text-slate-500 dark:text-slate-400">(optional, needed for patient portal access)</span></label>
              <input disabled={isSubmitting} type="email" name="email" defaultValue={selectedPatient.email} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Status</label>
              <select disabled={isSubmitting} name="status" defaultValue={selectedPatient.status} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-hidden focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20">
                <option value="Active">Active</option>
                <option value="Inactive">Inactive</option>
              </select>
            </div>
            <div className="pt-4 flex justify-end gap-3">
              <button type="button" disabled={isSubmitting} onClick={() => setIsEditModalOpen(false)} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 rounded-lg transition-colors">
                Cancel
              </button>
              <button type="submit" disabled={isSubmitting} className="px-4 py-2 font-bold text-white bg-teal-600 hover:bg-teal-700 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed">
                {isSubmitting ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

// Civil status and occupation are sent only when edited, so an unchanged form never overwrites them.
const changedDetails = (patient, data) => {
  const before = { civilStatus: civilStatusOf(patient.civilStatus), occupation: patient.occupation || '' };
  return Object.fromEntries(Object.entries(before).map(([key, value]) => [key, String(data.get(key) ?? value).trim()]).filter(([key, value]) => value !== before[key]));
};

export default function SecretaryPatients(){
 const {currentUser}=useAuth();
 return <DirectoryContent key={currentUser?.uid}/>;
}
