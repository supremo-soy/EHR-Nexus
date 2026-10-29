import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { consultationReviewIssues, reviewMeasurement } from './consultationReview';
import { displayAppointmentDate } from './appointmentPresentation';
import { formatDoctorName } from './clinicalFormatters';

export const diagnosticSourceFields = ['subjective', 'objective', 'vitals', 'systolic', 'bp', 'hr', 'temp', 'temperatureUnit', 'rr', 'spo2', 'supplementalOxygen', 'consciousness', 'mentalStatus', 'spo2Scale', 'scale2Authorized', 'hypercapnicRespiratoryFailure', 'cardiovascularInputs', 'sexAtBirth', 'isPregnant'];
export const diagnosticSourceKey = data => JSON.stringify(Object.fromEntries(diagnosticSourceFields.filter(key => data?.[key] !== undefined).map(key => [key, data[key]])));

export function updateWorkspaceDraft(previous, value) {
  const next = typeof value === 'function' ? value(previous) : value;
  if (next === previous) return previous;
  if (previous.completionCommand && next.completionCommand) return previous;
  if (diagnosticSourceKey(previous) !== diagnosticSourceKey(next)) {
    return { ...next, diagnosticInputVersion: crypto.randomUUID(), diagnosticSupport: undefined };
  }
  return next;
}

export function workspacePatientContext(patient = {}, data = {}) {
  const allergyDetails = data.allergyDetails ?? patient.allergyDetails ?? [];
  const allergies = typeof data.allergies === 'string' ? data.allergies.split(',').map(value => value.trim()).filter(Boolean) : patient.allergies || [];
  const allergyChanged = ['allergies', 'allergyDetails', 'allergyStatus'].some(key => data[key] !== undefined);
  const status = data.allergyStatus || (typeof data.allergies === 'string' ? (allergies.length ? 'known' : 'unknown') : patient.allergyStatus) || 'unknown';
  const substances = [...new Set([...allergies, ...allergyDetails.map(item => item.substance).filter(Boolean)])];
  const allergyText = substances.join(', ') || (status === 'none-known' ? 'No known allergies (reviewed)' : 'History not reviewed');
  const measurements = [['bp', 'Blood pressure', 'mmHg'], ['weight', 'Weight', 'kg'], ['height', 'Height', 'cm']].map(([key, label, unit]) => {
    const updated = data[key] !== undefined;
    const raw = updated ? data[key] : patient.vitals?.[key];
    const measured = reviewMeasurement(raw, updated || key === 'bp' ? unit : '');
    return { key, label, text: measured.value === '' ? 'Not recorded' : `${measured.value}${measured.unit ? ` ${measured.unit}` : ''}`, source: updated && raw !== '' ? 'This visit' : updated ? 'Not entered this visit' : 'Previous record' };
  });
  return { allergies, allergyDetails, allergyStatus: status, allergyText, allergyChanged, measurements, hasAllergies: substances.length > 0 };
}

export function workspaceStepStates(data = {}, aiData) {
  const present = key => Boolean(clinicalNoteText(data[key]));
  const noteCount = ['subjective', 'objective'].filter(present).length;
  const assessmentCount = ['assessment', 'plan', 'finalDiagnosis'].filter(present).length;
  const orders = (data.ordersMeds || []).length + (data.ordersLabs || []).length;
  const issues = consultationReviewIssues(data, data.ordersMeds || [], data.ordersLabs || []);
  return {
    overview: { text: 'History & recorded context' },
    consultation: { text: noteCount === 2 ? 'S & O entered' : `${noteCount} of 2 notes entered`, done: noteCount === 2 },
    'diagnostic-engine': { text: 'Optional - can be skipped', done: Boolean(aiData?.inputVersion === data.diagnosticInputVersion && aiData?.correlations?.length) },
    assessment: { text: assessmentCount === 3 ? 'Assessment recorded' : `${assessmentCount} of 3 fields entered`, done: assessmentCount === 3 },
    orders: { text: orders ? `${orders} proposed ${orders === 1 ? 'order' : 'orders'}` : 'No Rx or lab orders proposed' },
    summary: { text: issues.length ? `${issues.length} inputs need attention` : 'Ready to review' },
    'follow-up': { text: data.completionCommand ? 'Signing unconfirmed' : 'Follow-up & final signing' },
  };
}

export function workspaceHistoryEvents(rows = [], patient = {}) {
  const visits = rows.filter(row => row.status === 'Finalized').map(row => {
    const day = recordDay(row.encounterDate || row.finalizedAt || row.date || row.created_at);
    return { id: row.id, day, type: 'consultation', category: 'Signed consultation', date: displayAppointmentDate(day), title: clinicalNoteText(row.finalDiagnosis) || 'Signed consultation', soap: row.soap, doctor: formatDoctorName(row.doctorName) || 'Doctor not recorded' };
  }).sort((a, b) => (b.day || '').localeCompare(a.day || ''));
  const registered = recordDay(patient.created_at || patient.createdAt);
  if (registered) visits.push({ id: 'registration', type: 'registration', category: 'Registration', date: displayAppointmentDate(registered), title: 'Patient registered', description: 'Patient registration recorded.' });
  return visits;
}
