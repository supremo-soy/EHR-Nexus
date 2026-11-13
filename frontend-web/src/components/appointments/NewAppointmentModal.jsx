import { useEffect, useRef, useState } from 'react';
import { AlertCircle, CalendarDays, Check, Clock3, LoaderCircle, Search, ShieldCheck, Stethoscope, UserRound } from 'lucide-react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import { doctorClinics } from '../../utils/appointmentPayments';
import { appointmentDate, appointmentTime, clinicToday, displayAppointmentDate } from '../../utils/appointmentPresentation';

const input = 'mt-2 block min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 focus:border-teal-500 focus:outline-hidden focus:ring-2 focus:ring-teal-500/20 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700';
function safeName(row, fallback) { const name = typeof row?.name === 'string' ? row.name.trim() : ''; return name && ![row.id,row.uid].includes(name) && !/^[A-Za-z0-9_-]{20,}$/.test(name) ? name : fallback; }
function BookingForm({ onClose, onAppointmentCreated, bookingRef }) {
  const { addToast } = useToast();
  const { userRole, userProfile } = useAuth();
  const [patients, setPatients] = useState([]), [doctors, setDoctors] = useState([]);
  const [directory, setDirectory] = useState('loading'), [directoryError, setDirectoryError] = useState(''), [directoryAttempt, setDirectoryAttempt] = useState(0);
  const [search, setSearch] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState(''), [uncertain, setUncertain] = useState(false);
  const [form, setForm] = useState(() => ({patientId:'',doctorId:'',date:clinicToday(),time:'',type:'Walk-in'}));
  const [availability, setAvailability] = useState({key:'',state:'idle',slots:[],error:''}), [slotAttempt, setSlotAttempt] = useState(0);
  const live = useRef(true);
  useEffect(() => { const mounted=live; mounted.current=true; return()=>{mounted.current=false;}; },[]);
  useEffect(() => {
    let active=true; setDirectory('loading'); setDirectoryError('');
    Promise.all([FrontendAPI.getPatients(),FrontendAPI.getDoctors()]).then(([patientRows,doctorRows])=>{
      if(!Array.isArray(patientRows)||!Array.isArray(doctorRows))throw new Error('The patient and clinician lists could not be read.');
      if(active){setPatients(patientRows);setDoctors(doctorRows);setDirectory('ready');}
    }).catch(cause=>{if(active){setDirectoryError(cause.message||'Unable to load patients and clinicians.');setDirectory('error');}});
    return()=>{active=false;};
  },[directoryAttempt]);
  const clinicOptions=doctorClinics(doctors.find(row=>row.id===form.doctorId)||{});
  // The backend determines a secretary's current clinic from their account.
  const selectedClinic=userRole==='Secretary' ? '' : (form.clinicName || clinicOptions[0]);
  const availabilityKey=`${form.doctorId}:${form.date}:${selectedClinic}`;
  useEffect(()=>{
    let active=true;
    if(!form.doctorId || !appointmentDate(form.date) || form.date<clinicToday())return()=>{active=false;};
    setAvailability({key:availabilityKey,state:'loading',slots:[],error:''});
    FrontendAPI.getDoctorAvailability(form.doctorId,form.date,{clinicName:selectedClinic}).then(values=>{
      if(!Array.isArray(values)||values.some(value=>typeof value!=='string'||appointmentTime(value).minutes===1440))throw new Error('Available times could not be read. Please check again.');
      const slots=[...new Map(values.map(value=>[appointmentTime(value).minutes,value])).values()].sort((a,b)=>appointmentTime(a).minutes-appointmentTime(b).minutes);
      if(active)setAvailability({key:availabilityKey,state:'ready',slots,error:''});
    }).catch(cause=>{if(active)setAvailability({key:availabilityKey,state:'error',slots:[],error:cause.message||'Unable to check availability.'});});
    return()=>{active=false;};
  },[form.doctorId,form.date,selectedClinic,availabilityKey,slotAttempt]);
  const slotsReady=availability.key===availabilityKey && availability.state==='ready';
  const patient=patients.find(row=>row.id===form.patientId), doctor=doctors.find(row=>row.id===form.doctorId);
  const matchingPatients=patients.filter(row=>safeName(row,'Patient name unavailable').toLowerCase().includes(search.trim().toLowerCase()));
  // Keep the chosen patient visible when a new name search is typed.
  const options=patient&&!matchingPatients.includes(patient)?[patient,...matchingPatients]:matchingPatients;
  const validDate=Boolean(appointmentDate(form.date))&&form.date>=clinicToday();
  const ready=directory==='ready'&&patient&&doctor&&validDate&&slotsReady&&availability.slots.includes(form.time)&&!uncertain;
  const change=(key,value)=>{setForm(previous=>({...previous,[key]:value,...(['doctorId','date','clinicName'].includes(key)?{time:''}:{}),...(key==='doctorId'?{clinicName:''}:{})}));setError('');};
  const submit=async event=>{
    event.preventDefault(); if(bookingRef.current)return;
    if(!ready){setError('Choose a patient, clinician, date, and available time before booking.');return;}
    bookingRef.current=true;setBusy(true);setError('');
    try{
      const result=await FrontendAPI.createAppointment({...form,clinicName:selectedClinic,patientName:safeName(patient,'Patient name unavailable'),doctorName:safeName(doctor,'Clinician not recorded'),status:'confirmed'});
      const appointment=result.appointment||result;
      if(!appointment?.id)throw Object.assign(new Error('Booking could not be confirmed. Close this form and refresh appointments before trying again.'),{status:0});
      if(!live.current)return;
      onAppointmentCreated?.(appointment);addToast('Appointment booked successfully.','success');
      bookingRef.current=false;onClose();
    }catch(cause){if(live.current){const unknown=!cause.status||cause.status===408||cause.status>=500;setUncertain(unknown);setError(unknown?'Booking could not be confirmed. Close this form and refresh appointments before trying again.':cause.message||'The appointment could not be booked.');if(cause.status===409){setForm(previous=>({...previous,time:''}));setSlotAttempt(previous=>previous+1);}}}
    finally{bookingRef.current=false;if(live.current)setBusy(false);}
  };
  const timeState=!form.doctorId?'Choose a clinician to see available times.':!validDate?'Choose today or a future date.':availability.key!==availabilityKey||availability.state==='loading'?'Checking available times...':availability.state==='error'?availability.error:!availability.slots.length?'No times available for this date. Try another date or clinician.':'';
  return <form onSubmit={submit}>
    <div className="border-b border-slate-100 px-5 py-4 text-sm text-slate-500 sm:px-6 dark:border-slate-700 dark:text-slate-400">Create a confirmed appointment for a registered patient.<span className="mt-1 block text-[11px]">All appointment times use the clinic timezone, Asia/Manila.</span></div>
    {error && <div role="alert" className="mx-5 mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700 sm:mx-6 dark:border-red-800 dark:bg-red-900/20 dark:text-red-300"><AlertCircle size={17} className="mt-0.5 shrink-0" aria-hidden="true" /><p>{error}</p></div>}
    <div className="grid lg:grid-cols-[minmax(0,1fr)_250px]">
      <fieldset disabled={busy || directory!=='ready'} className="min-w-0 space-y-5 p-5 sm:p-6">
        <section className="space-y-3" aria-labelledby="booking-people-heading"><h3 id="booking-people-heading" className="flex items-center gap-2 text-sm font-semibold"><span className="flex h-6 w-6 items-center justify-center rounded-full bg-teal-50 text-[11px] text-teal-700 dark:bg-teal-900/25 dark:text-teal-300">1</span>Patient &amp; clinician</h3>
          {directory==='loading' && <p role="status" className="flex items-center gap-2 text-xs text-slate-500"><LoaderCircle size={14} className="motion-safe:animate-spin" />Loading patients and clinicians...</p>}
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">Find patient by name<div className="relative"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 mt-1 text-slate-400" aria-hidden="true" /><input type="search" aria-label="Find patient by name" placeholder="Type a patient's name..." className={`${input} pl-9`} value={search} onChange={event=>setSearch(event.target.value)} /></div></label>
          <div className="grid gap-4 sm:grid-cols-2"><label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">Patient <span className="text-teal-600">*</span><select required aria-label="Patient" className={input} value={form.patientId} onChange={event=>change('patientId',event.target.value)}><option value="">Choose patient</option>{options.map(row=><option key={row.id} value={row.id}>{safeName(row,'Patient name unavailable')}</option>)}</select></label><label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">Clinician <span className="text-teal-600">*</span><select required aria-label="Clinician" className={input} value={form.doctorId} onChange={event=>change('doctorId',event.target.value)}><option value="">Choose clinician</option>{doctors.map(row=><option key={row.id} value={row.id}>{safeName(row,'Clinician not recorded')}</option>)}</select>{doctor?.specialty&&<span className="mt-1.5 block text-[11px] font-normal text-slate-500 dark:text-slate-400">{doctor.specialty}</span>}</label></div>
          {directory==='ready'&&!matchingPatients.length && <p className="text-xs text-slate-500">{patients.length?'No patients match this name. Try another search.':'No registered patients are available for booking.'}</p>}{directory==='ready'&&!doctors.length&&<p className="text-xs text-slate-500">No active clinicians are available for booking.</p>}
        </section>
        <section className="space-y-3 border-t border-slate-100 pt-5 dark:border-slate-700" aria-labelledby="booking-schedule-heading"><h3 id="booking-schedule-heading" className="flex items-center gap-2 text-sm font-semibold"><span className="flex h-6 w-6 items-center justify-center rounded-full bg-teal-50 text-[11px] text-teal-700 dark:bg-teal-900/25 dark:text-teal-300">2</span>Date &amp; time</h3><div className="grid gap-4 sm:grid-cols-2"><label className="block min-w-0 text-xs font-semibold text-slate-700 dark:text-slate-200">Appointment date <span className="text-teal-600">*</span><input type="date" required min={clinicToday()} aria-label="Appointment date" className={input} value={form.date} onChange={event=>change('date',event.target.value)} /></label><label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">Appointment type <span className="text-teal-600">*</span><select required aria-label="Appointment type" className={input} value={form.type} onChange={event=>change('type',event.target.value)}><option value="Walk-in">Walk-in</option><option value="Online">Online</option></select></label></div>
          {userRole==='Secretary' ? <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600 dark:bg-slate-900/40 dark:text-slate-300"><span className="font-semibold">Clinic:</span> {userProfile?.clinic || 'Your assigned clinic'} · Assigned automatically</div> : <label className="block text-xs font-semibold">Clinic<select aria-label="Booking clinic" disabled={!form.doctorId} className={input} value={selectedClinic} onChange={event=>change('clinicName',event.target.value)}>{clinicOptions.map(clinic=><option key={clinic}>{clinic}</option>)}</select></label>}
          <fieldset><legend className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">Available times <span className="text-teal-600">*</span>{slotsReady&&<span className="ml-2 font-normal text-slate-400">{availability.slots.length} available</span>}</legend>{timeState?<p role={availability.state==='error'?'alert':'status'} className="flex items-center gap-2 rounded-xl bg-slate-50 p-4 text-xs leading-relaxed text-slate-500 dark:bg-slate-900/40 dark:text-slate-400"><Clock3 size={17} className="shrink-0" aria-hidden="true" />{timeState}</p>:<div className="grid max-h-48 grid-cols-3 gap-2 overflow-y-auto rounded-xl border border-slate-100 p-2 sm:grid-cols-4 dark:border-slate-700">{availability.slots.map(slot=><label key={slot} className="relative cursor-pointer"><input type="radio" name="booking-time" aria-label={appointmentTime(slot).label} value={slot} checked={form.time===slot} onChange={()=>change('time',slot)} className="peer sr-only" /><span className={`flex min-h-10 items-center justify-center gap-1 rounded-lg border px-1 text-[11px] font-semibold transition-colors peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-teal-500 ${form.time===slot?'border-teal-500 bg-teal-50 text-teal-700 dark:border-teal-500 dark:bg-teal-900/40 dark:text-teal-200':'border-slate-200 bg-white text-slate-600 hover:border-teal-400 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-300'}`}>{form.time===slot&&<Check size={12} aria-hidden="true" />}{appointmentTime(slot).label}</span></label>)}</div>}</fieldset>
        </section>
      </fieldset>
      <aside aria-label="Booking summary" className="border-t border-slate-100 bg-slate-50/70 p-5 sm:p-6 lg:border-l lg:border-t-0 dark:border-slate-700 dark:bg-slate-900/30"><div className="flex items-center gap-2"><CalendarDays size={17} className="text-teal-600 dark:text-teal-300" aria-hidden="true" /><h3 className="text-sm font-semibold">Booking summary</h3></div><p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">Review your selections before confirming.</p><dl className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-1">{[[UserRound,'Patient',patient?safeName(patient,'Patient name unavailable'):'Choose patient'],[Stethoscope,'Clinician',doctor?safeName(doctor,'Clinician not recorded'):'Choose clinician'],[CalendarDays,'Date',displayAppointmentDate(appointmentDate(form.date))],[Clock3,'Time',form.time?appointmentTime(form.time).label:'Choose an available time']].map(([Icon,label,value])=><div key={label}><dt className="mb-1 flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400"><Icon size={13} aria-hidden="true" />{label}</dt><dd className="break-words text-xs font-semibold text-slate-700 dark:text-slate-200">{value}</dd></div>)}</dl><div className="mt-5 border-t border-slate-200 pt-4 dark:border-slate-700"><p className="text-[11px] text-slate-500">Appointment type</p><p className="mt-1 text-xs font-semibold">{form.type}</p><p className="mt-4 flex items-start gap-2 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400"><ShieldCheck size={16} className="shrink-0 text-teal-600 dark:text-teal-300" aria-hidden="true" />Availability is checked again when you confirm the booking.</p></div></aside>
    </div>
    {directoryError&&<div role="alert" className="mx-5 mb-4 rounded-xl bg-amber-50 p-3 text-xs text-amber-800 sm:mx-6 dark:bg-amber-900/20 dark:text-amber-200">{directoryError}<button type="button" onClick={()=>setDirectoryAttempt(value=>value+1)} className="ml-2 font-semibold underline">Retry loading</button></div>}
    {availability.state==='error'&&availability.key===availabilityKey&&<button type="button" disabled={busy} onClick={()=>setSlotAttempt(value=>value+1)} className="mx-5 mb-4 text-xs font-semibold text-teal-600 underline sm:mx-6 dark:text-teal-300">Check available times again</button>}
    <footer className="sticky bottom-0 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-white px-5 py-4 sm:px-6 dark:border-slate-700 dark:bg-slate-800"><p className="text-[11px] text-slate-500 dark:text-slate-400">{ready?'Ready to confirm this appointment':'Complete the required selections to continue'}</p><div className="flex gap-2"><button type="button" disabled={busy} onClick={onClose} className={quiet}>{uncertain?'Close form':'Cancel'}</button><button type="submit" disabled={busy||!ready} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-sm font-semibold text-white shadow-xs hover:bg-teal-700 disabled:cursor-not-allowed disabled:opacity-50">{busy?<LoaderCircle size={16} className="motion-safe:animate-spin" aria-hidden="true" />:<CalendarDays size={16} aria-hidden="true" />}{busy?'Booking...':'Confirm booking'}</button></div></footer>
  </form>;
}
function AccountBookingModal({ isOpen, onClose, onAppointmentCreated }) {
  const bookingRef=useRef(false);
  return <Modal isOpen={isOpen} onClose={()=>{if(!bookingRef.current)onClose();}} title="Book an appointment" width="max-w-4xl"><BookingForm bookingRef={bookingRef} onClose={onClose} onAppointmentCreated={onAppointmentCreated}/></Modal>;
}

export default function NewAppointmentModal(props) {
  const { currentUser }=useAuth();
  return <AccountBookingModal key={currentUser?.uid} {...props}/>;
}
