import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { presentAppointment } from './appointmentPresentation';

const unit = raw => String(raw || '').trim().toLowerCase().replace(/[°\s]/g, '');
function measurement(raw, metadata, units, defaultUnit = '') {
  const match = String(raw ?? '').trim().match(/^(\d+(?:\.\d+)?)\s*([a-z°/\s]*)$/i);
  if (!match || !Number.isFinite(Number(match[1]))) return { value: 'Not recorded', unit: '', note: '' };
  const suffix = unit(match[2]), explicit = unit(metadata);
  const suffixLabel = units[suffix], metadataLabel = units[explicit];
  if ((suffix && !suffixLabel) || (explicit && !metadataLabel) || (suffixLabel && metadataLabel && suffixLabel !== metadataLabel)) return { value: match[1], unit: '', note: 'Unit unclear' };
  const label = suffixLabel || metadataLabel || defaultUnit;
  return { value: match[1], unit: label, note: label ? '' : 'Unit not recorded' };
}
export function recordVitals(patient = {}) {
  const vitals = patient.vitals || {};
  const pressure = String(vitals.bp || '').trim().match(/^(\d{2,3})\s*\/\s*(\d{2,3})(?:\s*mmhg)?$/i);
  return [
    { label: 'Blood pressure', value: pressure ? pressure[1] + '/' + pressure[2] : 'Not recorded', unit: pressure ? 'mmHg' : '', note: '' },
    { label: 'Heart rate', ...measurement(vitals.hr, vitals.heartRateUnit, { bpm: 'bpm', 'beats/min': 'bpm' }, 'bpm') },
    { label: 'Temperature', ...measurement(vitals.temp, vitals.temperatureUnit || vitals.tempUnit, { c: '°C', f: '°F' }) },
    { label: 'Weight', ...measurement(vitals.weight, vitals.weightUnit, { kg: 'kg', lb: 'lb', lbs: 'lb' }) },
  ];
}
export function recordList(raw) {
  return (Array.isArray(raw) ? raw : typeof raw === 'string' ? raw.split(',') : []).map(clinicalNoteText).filter(Boolean);
}
export function recordAllergies(patient = {}) {
  const listed = recordList(patient.allergies).filter(text => !/^(none known|none|nka|unknown|not recorded)$/i.test(text));
  return { listed, message: listed.length ? '' : patient.allergyStatus === 'none-known' ? 'No known allergies recorded.' : 'Allergy status not recorded.' };
}
export function medicalEncounters(rows = []) {
  return rows.filter(row => row && typeof row === 'object' && !Array.isArray(row)).map((row, index) => {
    const status = String(row.status || '').trim().toLowerCase();
    const label = { finalized: 'Finalized', draft: 'Draft', completed: 'Completed', pending: 'Pending', cancelled: 'Cancelled', canceled: 'Cancelled', 'in progress': 'In progress', 'in-progress': 'In progress' }[status] || 'Status not recorded';
    const notes = [['subjective', 'History / symptoms'], ['objective', 'Examination / findings'], ['assessment', 'Assessment'], ['plan', 'Care plan']].map(([key, title]) => ({ key, title, text: clinicalNoteText(row.soap?.[key]) })).filter(note => note.text);
    return { key: row.id || 'encounter-' + index, day: recordDay(row.encounterDate) || recordDay(row.date) || recordDay(row.created_at),
      type: clinicalNoteText(row.type) || 'Consultation', doctor: presentAppointment(row).doctorLabel, status: label,
      draft: ['draft', 'pending', 'in progress', 'in-progress'].includes(status), diagnosis: clinicalNoteText(row.finalDiagnosis), notes,
      updates: (Array.isArray(row.addenda) ? row.addenda : []).filter(note => note && clinicalNoteText(note.text)).map(note => ({ text: clinicalNoteText(note.text), day: recordDay(note.signedAt || note.created_at || note.date) })) };
  }).sort((a, b) => (b.day || '').localeCompare(a.day || ''));
}
