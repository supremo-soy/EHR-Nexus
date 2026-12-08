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
export function noticeDays(row) {
  const days = row.feeQuote?.cancellationNoticeDays;
  return Number.isInteger(days) && days >= 0 ? Math.max(3, days) : 3;
}
/** A request the patient has not paid for. Withdrawing it only frees the time, so it needs no notice. */
export function unpaidRequest(row) {
  const item = patientAppointment(row);
  return item.paymentStatus !== 'paid' && !item.paidCreditMinor && ['pending', 'pending approval', 'awaiting_payment'].includes(item.statusKey);
}
export function withinChangeWindow(row) {

  const item = patientAppointment(row);
  if (!item.dateKey || item.clock.minutes >= 1440) return false;
  const midnight = Date.parse(item.dateKey + 'T00:00:00+08:00');
  return midnight + item.clock.minutes * 60000 - Date.now() >= noticeDays(row) * 86400000;
}
export function patientAppointmentList(rows, { today, view, search = '', status = '' }) {
  const needle = search.trim().toLowerCase();
  const filtered = rows.filter(item => (view === 'all' || (view === 'history' ? isHistoricalAppointment(item, today) : isUpcomingAppointment(item, today)))
    && (!status || item.statusKey === status)
    && (!needle || [item.doctorLabel, item.typeLabel, item.reason].some(value => typeof value === 'string' && value.toLowerCase().includes(needle))));
  const sorted = sortAppointments(filtered);
  return view === 'upcoming' ? sorted : sorted.reverse();
}
