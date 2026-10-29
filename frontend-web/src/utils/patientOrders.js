import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { presentAppointment } from './appointmentPresentation';
import { formatDoctorName } from './clinicalFormatters';

export const orderText = clinicalNoteText;
export function orderDoctor(row) {
  const label = presentAppointment({ ...row, doctorName: orderText(row.doctorName), doctor: orderText(row.doctor) }).doctorLabel;
  return label === 'Clinician not recorded' || label.includes('@') ? 'Clinician not recorded' : formatDoctorName(label);
}
export function orderKind(row) {
  const type = String(row.type || '').trim().toLowerCase();
  return type === 'prescription' ? 'prescriptions' : ['laboratory request', 'lab', 'lab test'].includes(type) ? 'labs' : 'other';
}
export function labPresentation(row) {
  const status = String(row.status || '').trim().toLowerCase();
  const attached = Boolean(row.resultUrl || row.resultId);
  const cancelled = ['cancelled', 'canceled'].includes(status);
  const canUpload = !cancelled && status !== 'completed' && status !== 'submitted' && !attached;
  return { label: cancelled ? 'Cancelled' : status === 'completed' ? 'Reviewed by clinic' : attached || status === 'submitted' ? 'Submitted for review' : 'Awaiting upload',
    tone: cancelled ? 'neutral' : status === 'completed' ? 'green' : attached || status === 'submitted' ? 'blue' : 'amber', canUpload };
}
// Ownership comes from the patient API. Never match people by name or email.
export function patientOrderGroups(orders, consultations) {
  const groups = new Map();
  consultations.filter(row => row && typeof row === 'object' && !Array.isArray(row)).forEach((row, index) => {
    const group = { key: 'visit-' + (row.id || index), day: recordDay(row.encounterDate) || recordDay(row.date) || recordDay(row.created_at),
      doctor: orderDoctor(row), visitId: typeof row.id === 'string' ? row.id : null,
      orders: [], linked: Boolean(row.id) };
    groups.set(row.id || group.key, group);
  });
  orders.filter(row => row && typeof row === 'object' && !['draft', 'unsigned'].includes(String(row.status).trim().toLowerCase())).forEach((row, index) => {
    // Unlinked orders stay independent, even if their doctor and date match.
    const key = row.consultationId || 'unlinked-order-' + index;
    if (!groups.has(key)) groups.set(key, { key: 'order-group-' + key, day: recordDay(row.date) || recordDay(row.created_at), doctor: orderDoctor(row), visitId: null, orders: [], linked: Boolean(row.consultationId) });
    const group = groups.get(key);
    if (group.doctor === 'Clinician not recorded') group.doctor = orderDoctor(row);
    if (!group.day) group.day = recordDay(row.date) || recordDay(row.created_at);
    group.orders.push({ ...row, kind: orderKind(row), day: recordDay(row.date) || recordDay(row.created_at) || group.day });
  });
  return [...groups.values()].filter(group => group.orders.length)
    .sort((a, b) => (b.day || '').localeCompare(a.day || ''));
}
export function groupSearchText(group) {
  return [group.doctor, group.day,
    ...group.orders.flatMap(row => [row.details, row.name, row.type, row.resultNotes, ...(Array.isArray(row.medications) ? row.medications : []).flatMap(med => med ? [med.name, med.genericName, med.sig] : [])])]
    .map(orderText).join(' ').toLowerCase();
}
