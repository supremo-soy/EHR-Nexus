import DOMPurify from 'dompurify';
import { appointmentDate, clinicToday, presentAppointment } from './appointmentPresentation';
import { formatDoctorName } from './clinicalFormatters';

export function clinicalNoteText(value) {
  if (typeof value !== 'string') return '';
  const source = value.replace(/<\/(?:p|div|li|h[1-6]|tr)>|<br\s*\/?>/gi, '\n');
  const purifier = typeof DOMPurify.sanitize === 'function' ? DOMPurify : DOMPurify(window);
  const clean = purifier.sanitize(source, { ALLOWED_TAGS: [], ALLOWED_ATTR: [] });
  const decoder = document.createElement('textarea');
  decoder.innerHTML = clean;
  return decoder.value.replace(/\u00a0/g, ' ').replace(/\n[ \t]*\n(?:[ \t]*\n)+/g, '\n\n').trim();
}

export function recordDay(value) {
  if (typeof value === 'string') {
    if (/T.*(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) || /^(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),/i.test(value)) {
      const date = new Date(value);
      return Number.isFinite(date.getTime()) ? clinicToday(date) : '';
    }
    return appointmentDate(value);
  }
  const seconds = value?.seconds ?? value?._seconds;
  if (typeof seconds === 'number' && Number.isFinite(seconds)) {
    const date = new Date(seconds * 1000);
    return Number.isFinite(date.getTime()) ? clinicToday(date) : '';
  }
  return '';
}

export function finalizedDiagnosisRecords(rows) {
  return rows.filter(row => row && String(row.status).trim().toLowerCase() === 'finalized').map(row => {
    const diagnosis = clinicalNoteText(row.finalDiagnosis);
    const label = presentAppointment(row).doctorLabel;
    const updates = (Array.isArray(row.addenda) ? row.addenda : []).filter(item => item && clinicalNoteText(item.text))
      .map(item => ({ text: clinicalNoteText(item.text), day: recordDay(item.signedAt || item.created_at || item.date) }))
      .sort((a, b) => (b.day || '').localeCompare(a.day || ''));
    return { key: row.id, diagnosis, day: recordDay(row.encounterDate) || recordDay(row.date),
      completedAt: completionTime(row.finalizedAt),
      doctor: label === 'Clinician not recorded' ? label : formatDoctorName(label),
      assessment: clinicalNoteText(row.soap?.assessment), plan: clinicalNoteText(row.soap?.plan), updates };
  }).filter(row => row.diagnosis).sort((a, b) => (b.day || '').localeCompare(a.day || ''));
}

function completionTime(value) {
  let date;
  if (typeof value === 'string' && (/T.*(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) || /^(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),/i.test(value))) {
    date = new Date(value);
  } else {
    const seconds = value?.seconds ?? value?._seconds;
    if (typeof seconds === 'number' && Number.isFinite(seconds)) date = new Date(seconds * 1000);
  }
  return date && Number.isFinite(date.getTime())
    ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Manila' }).format(date)
    : null;
}
