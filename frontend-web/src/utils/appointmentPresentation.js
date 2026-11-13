const months = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];
export function clinicToday(now = new Date()) {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Manila', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  return ['year', 'month', 'day'].map(key => parts.find(part => part.type === key).value).join('-');
}
export function appointmentDate(value) {
  if (typeof value !== 'string') return '';
  let match = value.trim().match(/^(\d{4})-(\d{2})-(\d{2})(?:T.*)?$/);
  if (!match) {
    const legacy = value.trim().match(/^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$/);
    const month = legacy && months.indexOf(legacy[1].toLowerCase());
    if (!legacy || month < 0) return '';
    match = [value, legacy[3], String(month + 1).padStart(2, '0'), legacy[2].padStart(2, '0')];
  }
  const key = match.slice(1).join('-');
  const parsed = new Date(`${key}T12:00:00Z`);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === key ? key : '';
}
export function displayAppointmentDate(key, options = { month: 'short', day: 'numeric', year: 'numeric' }) {
  return key ? new Intl.DateTimeFormat('en-US', { ...options, timeZone: 'UTC' }).format(new Date(`${key}T12:00:00Z`)) : 'Date not recorded';
}
export function appointmentTime(value) {
  const match = String(value || '').trim().match(/^(\d{1,2}):(\d{2})(?:\s*(AM|PM))?$/i);
  if (!match) return { label: 'Time not recorded', minutes: 1440 };
  let hours = Number(match[1]); const minutes = Number(match[2]); const period = match[3]?.toUpperCase();
  if (minutes > 59 || hours > (period ? 12 : 23) || (period && hours < 1)) return { label: 'Time not recorded', minutes: 1440 };
  if (period) hours = hours % 12 + (period === 'PM' ? 12 : 0);
  return { label: `${hours % 12 || 12}:${String(minutes).padStart(2, '0')} ${hours < 12 ? 'AM' : 'PM'}`, minutes: hours * 60 + minutes };
}
function displayName(values, ids, fallback) {
  return values.find(value => typeof value === 'string' && value.trim() && !ids.includes(value)
    && !/^[A-Za-z0-9_-]{20,}$/.test(value.trim()) && !['unknown', 'none', 'unknown doctor', 'unknown patient'].includes(value.trim().toLowerCase()))?.trim() || fallback;
}
export function presentAppointment(row, { showProfileSource = true } = {}) {
  const status = String(row.status || '').toLowerCase().trim();
  const doctorLabel = displayName([row.doctorName, row.doctor], [row.doctorId], 'Clinician not recorded');
  return { ...row, dateKey: appointmentDate(row.date), clock: appointmentTime(row.time),
    patientLabel: displayName([row.patientName, row.patient], [row.patientId, row.uid], 'Patient name unavailable'),
    doctorLabel: showProfileSource && row.doctorNameSource === 'current-profile' && doctorLabel !== 'Clinician not recorded' ? `${doctorLabel} (current profile)` : doctorLabel,
    statusKey: status === 'pending approval' ? 'pending' : status,
    typeLabel: typeof row.type === 'string' && row.type.trim() ? row.type : 'Consultation' };
}
export function sortAppointments(rows) {
  return [...rows].sort((a, b) => (a.dateKey || '9999').localeCompare(b.dateKey || '9999') || a.clock.minutes - b.clock.minutes || a.patientLabel.localeCompare(b.patientLabel));
}
