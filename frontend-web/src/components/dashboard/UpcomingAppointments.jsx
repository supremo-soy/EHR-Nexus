import { Link } from 'react-router-dom';
import { CalendarDays } from 'lucide-react';

const TZ = 'Asia/Manila';
const card = 'rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';

function manilaToday() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  const [year, month, day] = parts.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

/** Current week (Monday to Sunday) with today highlighted, in clinic time. */
export function WeekCalendar() {
  const today = manilaToday();
  const monday = new Date(today);
  monday.setUTCDate(today.getUTCDate() - ((today.getUTCDay() + 6) % 7));
  const days = Array.from({ length: 7 }, (_, index) => { const day = new Date(monday); day.setUTCDate(monday.getUTCDate() + index); return day; });
  const month = today.toLocaleDateString('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' });
  return <section aria-label="This week" className={card + ' p-5'}>
    <div className="flex items-center justify-between"><h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">{month}</h2><Link to="/dashboard/appointments" aria-label="Open schedule" className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-700"><CalendarDays size={18} aria-hidden="true" /></Link></div>
    <div className="mt-4 grid grid-cols-7 gap-1 text-center">
      {['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((label, index) => <span key={index} className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{label}</span>)}
      {days.map(day => {
        const isToday = day.getTime() === today.getTime();
        const past = day < today;
        return <span key={day.toISOString()} aria-current={isToday ? 'date' : undefined} className={'mx-auto mt-2 flex h-9 w-9 items-center justify-center rounded-xl text-sm font-semibold tabular-nums ' + (isToday ? 'bg-blue-600 text-white shadow-sm' : past ? 'text-slate-400 dark:text-slate-500' : 'text-slate-800 dark:text-slate-100')}>{day.getUTCDate()}</span>;
      })}
    </div>
  </section>;
}

function initials(name) {
  const parts = String(name || '').replace(/[^A-Za-zÀ-ÿ\s'-]/g, '').trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] || '') + (parts.length > 1 ? parts.at(-1)[0] : '')).toUpperCase() || '?';
}

/** Today's open appointments: initials, name, reason and time; each opens the consultation workspace. */
export default function UpcomingAppointments({ queue = [] }) {
  return <section aria-labelledby="upcoming-heading" className={card + ' flex flex-1 flex-col p-5'}>
    <div className="flex items-center justify-between gap-2"><h2 id="upcoming-heading" className="text-base font-semibold text-slate-900 dark:text-slate-100">Upcoming Appointments</h2><Link to="/dashboard/appointments" className="text-xs font-semibold text-primary hover:underline dark:text-blue-300">View all</Link></div>
    {queue.length ? <ul className="mt-3 divide-y divide-slate-100 dark:divide-slate-700">{queue.map((patient, index) =>
      <li key={patient.appointmentId || `${patient.id}-${index}`}>
        <Link to={`/workspace/${patient.id}/overview?appointmentId=${encodeURIComponent(patient.appointmentId || '')}`} aria-label={`Start consult with ${patient.name} at ${patient.time}`} className="-mx-2 flex items-center gap-3 rounded-xl px-2 py-3 hover:bg-slate-50 dark:hover:bg-slate-700/40">
          <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-blue-50 text-xs font-bold text-blue-700 dark:bg-blue-900/40 dark:text-blue-200">{initials(patient.name)}</span>
          <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold text-slate-900 dark:text-slate-100">{patient.name}</span><span className="block truncate text-xs text-slate-500 dark:text-slate-400">{patient.reason || 'Consultation'}</span></span>
          <span className="flex shrink-0 items-center gap-1.5 text-xs font-medium tabular-nums text-slate-700 dark:text-slate-200"><span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-orange-500" />{patient.time}</span>
        </Link>
      </li>)}</ul>
      : <div className="flex flex-1 flex-col items-center justify-center py-8 text-center"><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">No open appointments today</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Check the schedule to view or book an appointment.</p></div>}
  </section>;
}
