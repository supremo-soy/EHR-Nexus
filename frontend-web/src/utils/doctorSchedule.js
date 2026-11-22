import { appointmentTime, presentAppointment, displayAppointmentDate } from './appointmentPresentation';
import { clinicalNoteText, recordDay } from './patientDiagnoses';

export const scheduleStatuses = { pending: 'Pending', awaiting_payment: 'Awaiting payment', expired: 'Expired', payment_review: 'Payment needs review', confirmed: 'Confirmed', completed: 'Completed', cancelled: 'Cancelled', declined: 'Declined' };
export const statusColors = {
  awaiting_payment: 'border-violet-200 bg-violet-50 text-violet-800 dark:border-violet-700 dark:bg-violet-900/30 dark:text-violet-200',
  pending: 'border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-900/30 dark:text-slate-200',
  confirmed: 'border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-700 dark:bg-blue-900/30 dark:text-blue-200',
  completed: 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-200',
  cancelled: 'border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-600 dark:bg-slate-700 dark:text-slate-300',
  declined: 'border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-700 dark:bg-rose-900/30 dark:text-rose-200',
};
export function scheduleAppointment(raw) {
  const row = presentAppointment({ ...raw, patientName: clinicalNoteText(raw.patientName), patient: clinicalNoteText(raw.patient), doctorName: clinicalNoteText(raw.doctorName), doctor: clinicalNoteText(raw.doctor) });
  const status = { approved: 'confirmed', canceled: 'cancelled' }[row.statusKey] || row.statusKey;
  const dateKey = recordDay(raw.date), typeLabel = clinicalNoteText(row.typeLabel), reason = clinicalNoteText(raw.reason);
  return { ...row, dateKey, statusKey: status, typeLabel, reason, raw,
    unassigned: !raw.doctorId || ['unknown', 'None'].includes(raw.doctorId),
    open: ['pending', 'confirmed'].includes(status),
    search: [row.patientLabel, row.doctorLabel, typeLabel, reason].join(' ').toLowerCase() };
}
export function shiftDay(day, amount) {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + amount);
  return date.toISOString().slice(0, 10);
}
export function movePeriod(day, view, direction) {
  if (view !== 'monthly') return shiftDay(day, direction * (view === 'weekly' ? 7 : 1));
  const date = new Date(`${day}T12:00:00Z`), original = date.getUTCDate();
  date.setUTCDate(1); date.setUTCMonth(date.getUTCMonth() + direction);
  const last = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)).getUTCDate();
  date.setUTCDate(Math.min(original, last));
  return date.toISOString().slice(0, 10);
}
export function periodDays(day, view) {
  if (view === 'daily') return [day];
  const date = new Date(`${day}T12:00:00Z`);
  if (view === 'weekly') {
    const first = shiftDay(day, -date.getUTCDay());
    return Array.from({ length: 7 }, (_, i) => shiftDay(first, i));
  }
  const first = `${day.slice(0, 7)}-01`, count = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)).getUTCDate();
  return Array.from({ length: count }, (_, i) => shiftDay(first, i));
}
export function calendarDays(day, view) {
  const days = periodDays(day, view);
  if (view !== 'monthly') return days;
  const first = shiftDay(days[0], -new Date(`${days[0]}T12:00:00Z`).getUTCDay());
  const count = Math.ceil((days.length + new Date(`${days[0]}T12:00:00Z`).getUTCDay()) / 7) * 7;
  return Array.from({ length: count }, (_, i) => shiftDay(first, i));
}
export function periodLabel(day, view) {
  const days = periodDays(day, view);
  if (view === 'monthly') return displayAppointmentDate(day, { month: 'long', year: 'numeric' });
  return view === 'weekly' ? `${displayAppointmentDate(days[0])} – ${displayAppointmentDate(days.at(-1))}` : displayAppointmentDate(day, { weekday: 'long', month: 'short', day: 'numeric', year: 'numeric' });
}
export function orderedSchedule(rows) {
  return [...rows].sort((a, b) => (a.dateKey || '9999').localeCompare(b.dateKey || '9999') || a.clock.minutes - b.clock.minutes || a.patientLabel.localeCompare(b.patientLabel) || String(a.id).localeCompare(String(b.id)));
}
export function canonicalTime(value) {
  const { minutes } = appointmentTime(value);
  return minutes < 1440 ? `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}` : '';
}
export function confirmedAppointmentResponse(result, id) {
  const row = result?.appointment;
  if (result?.status !== 'success' || !row || row.id !== id || !Number.isInteger(row.revision) || row.revision < 1) throw new Error('The change could not be confirmed. Close this window and refresh appointments before retrying.');
  return row;
}
