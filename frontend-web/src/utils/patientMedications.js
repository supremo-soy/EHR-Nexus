import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { presentAppointment } from './appointmentPresentation';
import { formatDoctorName } from './clinicalFormatters';

const UNIT_DAYS = { day: 1, week: 7, month: 30 };

/** Same rule as the prescribing screen: a fixed-length course ends after its last day (Asia/Manila). */
export function courseFinished(row, today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Manila' }).format(new Date())) {
  const match = /^\s*(\d{1,3})\s*(day|week|month)s?\s*$/.exec(String(row?.duration || '').toLowerCase());
  const start = /^\d{4}-\d{2}-\d{2}/.exec(String(row?.startDate || ''));
  if (!match || !start || Number(match[1]) < 1) return false;
  const end = new Date(start[0] + 'T00:00:00Z');
  if (Number.isNaN(end.getTime())) return false;
  end.setUTCDate(end.getUTCDate() + Number(match[1]) * UNIT_DAYS[match[2]] - 1);
  return end.toISOString().slice(0, 10) < today;
}

export function medicationRecords(rows) {
  return rows.filter(row => row && typeof row === 'object' && !Array.isArray(row)).map(row => {
    const names = [row.prescribedBy, row.doctorName, row.doctor].filter(value => typeof value === 'string' && !value.includes('@'));
    let clinician = 'Clinician not recorded';
    for (const name of names) {
      const label = presentAppointment({ doctorName: name, doctorId: row.doctorId, doctorNameSource: row.doctorNameSource }).doctorLabel;
      if (label !== 'Clinician not recorded') { clinician = formatDoctorName(label); break; }
    }
    const status = String(row.status || '').trim().toLowerCase();
    const quantity = typeof row.quantity === 'number' && Number.isFinite(row.quantity) ? String(row.quantity) : clinicalNoteText(row.quantity);
    return { key: row.id, name: clinicalNoteText(row.name) || 'Medication name not recorded',
      generic: clinicalNoteText(row.genericName), dosage: clinicalNoteText(row.dosage),
      frequency: clinicalNoteText(row.frequency), duration: clinicalNoteText(row.duration),
      instructions: clinicalNoteText(row.sig), clinician, quantity,
      status: status === 'active' && courseFinished(row) ? 'finished' : ['active', 'completed', 'discontinued'].includes(status) ? status : 'unknown',
      day: recordDay(row.startDate) || recordDay(row.date) || recordDay(row.created_at),
      refillDay: recordDay(row.refillDate),
      ingredients: Array.isArray(row.ingredients) ? row.ingredients.map(clinicalNoteText).filter(Boolean) : [],
      reason: clinicalNoteText(row.reconciliationReason) };
  }).sort((a, b) => (b.day || '').localeCompare(a.day || ''));
}
