import {presentAppointment,appointmentTime} from './appointmentPresentation';
import {clinicalNoteText} from './patientDiagnoses';

export function queueAppointment(row){
  const item=presentAppointment(row);
  const patient=presentAppointment({patientName:clinicalNoteText(row.patientName),patientId:row.patientId}).patientLabel;
  return {...row,patient,clock:appointmentTime(row.time),type:clinicalNoteText(item.typeLabel),reason:clinicalNoteText(row.reason),
    search:[patient,item.typeLabel,clinicalNoteText(row.reason)].join(' ').toLowerCase()};
}
export function sortedQueue(rows,search='',status='all',sort='time'){
  return rows.filter(row=>row.search.includes(search.trim().toLowerCase())&&(status==='all'||status==='unassigned'&&row.needsAssignment||row.status===status))
    .sort((a,b)=>(sort==='patient'?a.patient.localeCompare(b.patient):a.clock.minutes-b.clock.minutes)||String(a.id).localeCompare(String(b.id)));
}
export function consultationPath(patientId,appointmentId,section='consultation'){
  return `/workspace/${encodeURIComponent(patientId)}/${section}${appointmentId?`?appointmentId=${encodeURIComponent(appointmentId)}`:''}`;
}
export function savedDraftTime(value){
  const date=typeof value==='string'?new Date(value):null;
  return date&&Number.isFinite(date.getTime())?new Intl.DateTimeFormat('en-PH',{timeZone:'Asia/Manila',month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit'}).format(date):'Save time not recorded';
}
