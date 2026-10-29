import { appointmentDate, displayAppointmentDate } from './appointmentPresentation';
import { clinicDateKey } from './clinicalFormatters';

export function patientName(row) {
  const name = typeof row?.name === 'string' ? row.name.trim() : '';
  return name && ![row.id, row.uid, row.patientId].includes(name) && !/^[A-Za-z0-9_-]{20,}$/.test(name) ? name : 'Patient name unavailable';
}
export function patientDate(value, fallback = 'Not recorded') {
  const key = appointmentDate(value);
  return key ? displayAppointmentDate(key) : fallback;
}
export function patientVisit(value) {
  if (!value || /^(never|new|unknown)$/i.test(String(value))) return 'No visit recorded';
  if (typeof value === 'string' && /T.*(?:Z|[+-]\d{2}:?\d{2})$/.test(value)) {
    try { return patientDate(clinicDateKey(value)); } catch { return 'Date unavailable'; }
  }
  return patientDate(value, 'Date unavailable');
}
