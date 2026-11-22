import {useEffect,useId,useState} from 'react';
import {ChevronDown,FileText} from 'lucide-react';
import {FrontendAPI} from '../../services/api';
import ConsultationCard from './ConsultationCard';
import RequestState from '../ui/RequestState';
import {clinicalNoteText,recordDay} from '../../utils/patientDiagnoses';
import {displayAppointmentDate} from '../../utils/appointmentPresentation';
import {patientName} from '../../utils/patientDirectory';

function recordedTime(value){
  if(typeof value!=='string'||!value.includes('T'))return null;
  const date=new Date(value);
  return Number.isFinite(date.getTime())?new Intl.DateTimeFormat('en-PH',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Manila'}).format(date):null;
}

function HistoryDetails({consultationId, onRetry}) {
  const [record, setRecord] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let current = true;
    FrontendAPI.getConsultationRecord(consultationId).then(result => {
      if (result?.consultation?.id !== consultationId || !Array.isArray(result.orders)) {
        throw new Error('The consultation record could not be confirmed. Please retry.');
      }
      if (current) setRecord(result);
    }).catch(cause => {
      if (current) setError(cause || new Error('The consultation record could not be loaded. Please retry.'));
    });
    return () => { current = false; };
  }, [consultationId]);

  if (error) return <RequestState error={error} onRetry={onRetry}/>;
  if (!record) return <RequestState loading/>;
  return <>
    <ConsultationCard consultation={record.consultation} orders={record.orders} ordersAreScoped/>
    {record.unresolvedLegacyOrders && <p role="status" className="mt-3 rounded-xl border border-slate-200 p-3 text-sm text-slate-800 dark:border-slate-800 dark:text-slate-200">Older orders for this date could not be linked to a single visit. Review them in Clinical Orders before assigning them to this consultation.</p>}
  </>;
}

export default function HistoryEntry({summary}){
  const [open,setOpen]=useState(false),[attempt,setAttempt]=useState(0);
  const panelId=useId();
  const dateLabel=displayAppointmentDate(recordDay(summary.date)),status=String(summary.status||'').trim().toLowerCase();
  const statusColor=status==='finalized'?'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-700 dark:bg-emerald-950 dark:text-emerald-200':status==='draft'?'border-violet-200 bg-violet-50 text-violet-800 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-200':'border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-600 dark:bg-slate-700 dark:text-slate-200';
  const diagnosis=clinicalNoteText(summary.finalDiagnosis);
  const timestamp=recordedTime(status==='finalized'?summary.finalizedAt:summary.savedAt);
  const timeLabel=timestamp?`${status==='finalized'?'Completed and saved':'Saved'}: ${timestamp} (Asia/Manila)`:status==='draft'?'Save time not recorded':'Completion time not recorded';
  return <article className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
    <button type="button" aria-expanded={open} aria-controls={panelId} onClick={()=>setOpen(value=>!value)} className="flex w-full items-center gap-3 p-4 text-left hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-blue-600 dark:hover:bg-slate-700/40 sm:gap-4 sm:p-5">
      <span className="shrink-0 rounded-xl bg-blue-50 p-3 text-blue-600 dark:bg-blue-950 dark:text-blue-300"><FileText size={22}/></span>
      <span className="min-w-0 flex-1"><span className="block break-words font-semibold text-slate-800 dark:text-slate-100">{patientName(summary.patient)}</span><span className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">{dateLabel}<span className={'rounded-full border px-2 py-1 text-xs font-semibold '+statusColor}>{status==='finalized'?'Signed / finalized':clinicalNoteText(summary.status)||'Status not recorded'}</span></span><span className="mt-1 block text-xs text-slate-500 dark:text-slate-400">{timeLabel}</span>{status==='finalized'&&diagnosis&&<span className="mt-2 block line-clamp-2 whitespace-pre-wrap break-words text-xs leading-5 text-slate-500 dark:text-slate-400">{diagnosis}</span>}</span>
      <span className="hidden shrink-0 rounded-xl border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700 dark:border-blue-700 dark:bg-blue-950 dark:text-blue-200 sm:block">{open?'Close consultation':'View consultation'}</span><ChevronDown size={18} className={'shrink-0 text-blue-600 transition-transform '+(open?'rotate-180':'')}/>
    </button>
    {open && <div id={panelId} className="border-t border-slate-100 p-3 dark:border-slate-700 sm:p-5">
      <HistoryDetails key={JSON.stringify([summary.id, attempt])} consultationId={summary.id} onRetry={() => setAttempt(value => value + 1)}/>
    </div>}
  </article>;
}
