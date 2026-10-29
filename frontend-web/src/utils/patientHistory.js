import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { appointmentTime } from './appointmentPresentation';
import { consultationVitalHistory } from './clinicalHistory';
import { orderDoctor } from './patientOrders';

function visitState(value) {
  const status = String(value || '').trim().toLowerCase();
  if (status === 'finalized') return { key: 'finalized', label: 'Finalized', tone: 'green' };
  if (['draft', 'in progress', 'in-progress', 'pending'].includes(status)) return { key: 'progress', label: status === 'draft' ? 'Draft' : 'In progress', tone: 'amber' };
  if (status === 'completed') return { key: 'completed', label: 'Completed', tone: 'neutral' };
  if (['cancelled', 'canceled'].includes(status)) return { key: 'cancelled', label: 'Cancelled', tone: 'neutral' };
  return { key: 'unknown', label: 'Status not recorded', tone: 'neutral' };
}
export function patientVisitRecords(rows) {
  return rows.filter(row => row && typeof row === 'object' && !Array.isArray(row)).map((row, index) => {
    const state = visitState(row.status);
    const finalized = state.key === 'finalized';
    const day = recordDay(row.encounterDate) || recordDay(row.date);
    return { key: row.id || 'visit-' + index, day, state, doctor: orderDoctor(row),
      type: clinicalNoteText(row.type) || 'Consultation', time: row.time ? appointmentTime(row.time).label : '',
      diagnosis: finalized ? clinicalNoteText(row.finalDiagnosis) : '',
      assessment: finalized ? clinicalNoteText(row.soap?.assessment) : '', plan: finalized ? clinicalNoteText(row.soap?.plan) : '',
      updates: finalized && Array.isArray(row.addenda) ? row.addenda.filter(note => note && clinicalNoteText(note.text)).map(note => ({ text: clinicalNoteText(note.text), day: recordDay(note.signedAt || note.created_at || note.date) }))
        .sort((a, b) => (b.day || '').localeCompare(a.day || '')) : [],
      measurements: finalized && day ? consultationVitalHistory([{ ...row, status: 'Finalized', encounterDate: day }])[0] : null };
  }).sort((a, b) => (b.day || '').localeCompare(a.day || ''));
}
export function visitSearchText(row) {
  return [row.day, row.type, row.doctor, row.diagnosis, row.assessment, row.plan, ...row.updates.map(note => note.text)].join(' ').toLowerCase();
}
