import { appointmentDate, presentAppointment, sortAppointments } from './appointmentPresentation.js';

export function patientAppointment(row) {
  const item = presentAppointment(row, { showProfileSource: false });
  return { ...item, statusKey: ({ approved: 'confirmed', canceled: 'cancelled', 'awaiting payment': 'awaiting_payment' })[item.statusKey] || item.statusKey };
}
export function isUpcomingAppointment(item, today) {
  return ['confirmed', 'pending', 'awaiting_payment', 'payment_review'].includes(item.statusKey) && Boolean(item.dateKey) && item.dateKey >= today;
}
export function isHistoricalAppointment(item, today) {
  return ['completed', 'cancelled', 'declined', 'expired'].includes(item.statusKey) || Boolean(item.dateKey && item.dateKey < today);
}
export function appointmentDaysAway(date, today) {
  const key = appointmentDate(date);
  return key ? Math.round((Date.parse(`${key}T12:00:00Z`) - Date.parse(`${today}T12:00:00Z`)) / 86400000) : -1;
}
export function patientAppointmentList(rows, { today, view, search = '', status = '' }) {
  const needle = search.trim().toLowerCase();
  const filtered = rows.filter(item => (view === 'all' || (view === 'history' ? isHistoricalAppointment(item, today) : isUpcomingAppointment(item, today)))
    && (!status || item.statusKey === status)
    && (!needle || [item.doctorLabel, item.typeLabel, item.reason].some(value => typeof value === 'string' && value.toLowerCase().includes(needle))));
  const sorted = sortAppointments(filtered);
  return view === 'upcoming' ? sorted : sorted.reverse();
}
