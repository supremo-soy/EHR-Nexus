import { Link } from 'react-router-dom';
import { ArrowRight, CalendarCheck, Clock } from 'lucide-react';
import { formatClinicalAge } from '../../utils/clinicalFormatters';

export default function WaitingRoomQueue({ queue = [], label = 'First 5 open appointments today' }) {
  return (
    <section aria-labelledby="appointments-heading" className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700">
        <div>
          <h2 id="appointments-heading" className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white"><CalendarCheck size={18} className="text-primary" />Today's appointments</h2>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{label}</p>
        </div>
        <Link to="/dashboard/appointments" className="inline-flex min-h-10 items-center gap-1.5 text-xs font-semibold text-primary dark:text-blue-300">View schedule<ArrowRight size={14} /></Link>
      </div>
      <div className="divide-y divide-slate-100 dark:divide-slate-700">
        {queue.length > 0 ? queue.map((patient, index) => (
          <div key={patient.appointmentId || `${patient.id}-${index}`} className="flex flex-wrap items-center justify-between gap-4 p-5">
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-sm font-semibold text-primary dark:bg-blue-950 dark:text-blue-300">{index + 1}</span>
              <div className="min-w-0">
                <p className="break-words text-sm font-semibold text-slate-900 dark:text-slate-100">{patient.name}</p>
                <p className="mt-1 break-words text-xs text-slate-500 dark:text-slate-400">{formatClinicalAge(patient)} &middot; {patient.gender} &middot; {patient.reason}</p>
                <p className="mt-1 flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400"><Clock size={12} />{patient.time} (Asia/Manila)</p>
              </div>
            </div>
            <Link to={`/workspace/${patient.id}/overview?appointmentId=${encodeURIComponent(patient.appointmentId)}`} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-primary/10 px-3 text-xs font-semibold text-primary hover:bg-primary hover:text-white dark:text-blue-300">Start consult<ArrowRight size={14} /></Link>
          </div>
        )) : (
          <div className="flex items-center gap-4 px-5 py-8">
            <div className="rounded-2xl bg-slate-50 p-3 text-slate-400 dark:bg-slate-700"><CalendarCheck size={24} /></div>
            <div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">No open appointments today</p><p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">Check the schedule to view or book an appointment.</p></div>
          </div>
        )}
      </div>
    </section>
  );
}
