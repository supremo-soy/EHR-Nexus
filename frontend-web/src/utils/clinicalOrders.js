import {clinicalNoteText,recordDay} from './patientDiagnoses';
import {presentAppointment} from './appointmentPresentation';

function orderDay(value){
  const match=typeof value==='string'&&value.trim().match(/^([A-Za-z]{3})\s+(\d{1,2}),?\s+(\d{4})$/);
  if(match){
    const month=['jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'].indexOf(match[1].toLowerCase())+1;
    if(month)return recordDay(`${match[3]}-${String(month).padStart(2,'0')}-${match[2].padStart(2,'0')}`);
  }
  return recordDay(value);
}
export function clinicalOrder(row){
  const type=clinicalNoteText(row.type).trim(),key=type.toLowerCase();
  const kind=['prescription','medication'].includes(key)?'prescription':['laboratory request','laboratory','lab','lab test'].includes(key)?'laboratory':['imaging','radiology','imaging request'].includes(key)?'imaging':['referral','specialist referral'].includes(key)?'referral':'other';
  const status=String(row.status||'').trim().toLowerCase();
  const closed=['completed','cancelled','canceled'].includes(status);
  const attached=Boolean(row.resultUrl||row.resultId);
  const bucket=['cancelled','canceled'].includes(status)?'cancelled':status==='completed'?'completed':status==='submitted'||['laboratory','imaging'].includes(kind)&&attached?'submitted':['pending','processing'].includes(status)?'open':'other';
  const priority=String(row.priority||'').trim().toLowerCase();
  const medications=(Array.isArray(row.medications)?row.medications:[]).filter(item=>item&&typeof item==='object');
  const details=clinicalNoteText(row.details)||medications.map(item=>clinicalNoteText(item.name)).filter(Boolean).join(', ')||'Details not recorded';
  const patient=presentAppointment({patient:clinicalNoteText(row.patient||row.patientName),patientId:row.patientId}).patientLabel;
  const label=bucket==='submitted'?'Submitted for review':({pending:'Pending',processing:'In progress',completed:'Completed',cancelled:'Cancelled',canceled:'Cancelled',draft:'Draft',unsigned:'Unsigned'})[status]||clinicalNoteText(row.status)||'Status not recorded';
  return {raw:row,id:row.id,patient,details,medications,kind,type:({prescription:'Prescription',laboratory:'Laboratory request',imaging:'Imaging',referral:'Referral'})[kind]||type||'Type not recorded',status,label,bucket,closed,
    day:orderDay(row.date)||orderDay(row.created_at),time:typeof row.createdAt==='string'?row.createdAt:'',priority:({stat:'STAT',urgent:'Urgent',routine:'Routine'})[priority]||clinicalNoteText(row.priority)||'Not recorded',
    urgent:['stat','urgent'].includes(priority)&&!closed,
    canUpload:['laboratory','imaging'].includes(kind)&&!attached&&['pending','processing'].includes(status),
    canManage:kind!=='prescription'&&!closed&&!attached&&['pending','processing'].includes(status),
    search:[patient,details,type,label,...medications.flatMap(item=>[item.name,item.genericName,item.sig])].map(clinicalNoteText).join(' ').toLowerCase()};
}
export function sortClinicalOrders(rows,sort){
  const key=row=>row.day?row.day+'|'+(row.time||''):'';
  const dated=(a,b)=>{const x=key(a),y=key(b);return x&&y?(sort==='oldest'?x.localeCompare(y):y.localeCompare(x)):x?-1:y?1:0;};
  const rank=row=>row.priority==='STAT'?0:row.priority==='Urgent'?1:row.priority==='Routine'?2:3;
  return [...rows].sort((a,b)=>(sort==='patient'?a.patient.localeCompare(b.patient):sort==='priority'?rank(a)-rank(b):dated(a,b))||String(a.id).localeCompare(String(b.id)));
}
