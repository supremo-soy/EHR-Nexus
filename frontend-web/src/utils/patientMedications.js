import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { presentAppointment } from './appointmentPresentation';
import { formatDoctorName } from './clinicalFormatters';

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
      status: ['active', 'completed', 'discontinued'].includes(status) ? status : 'unknown',
      day: recordDay(row.startDate) || recordDay(row.date) || recordDay(row.created_at),
      refillDay: recordDay(row.refillDate),
      ingredients: Array.isArray(row.ingredients) ? row.ingredients.map(clinicalNoteText).filter(Boolean) : [],
      reason: clinicalNoteText(row.reconciliationReason) };
  }).sort((a, b) => (b.day || '').localeCompare(a.day || ''));
}
