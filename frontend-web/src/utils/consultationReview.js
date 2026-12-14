import { diagnosisIssue } from './diagnosisEntries';
import { clinicalNoteText } from './patientDiagnoses';
import { diagnosticInputIssues } from './diagnosticInputs';
import { clinicToday } from './appointmentPresentation';
import { movePeriod, shiftDay } from './doctorSchedule';

export const consultationNoteFields = [['subjective', 'Subjective / symptoms'], ['objective', 'Objective / examination'], ['assessment', 'Assessment'], ['plan', 'Care plan']];

// Completeness checks only. Clinical decisions and final validation remain server-side.
export function consultationReviewIssues(data = {}, medications = [], labs = []) {
  const issues = [];
  const issue = diagnosisIssue(data.diagnosisEntries);
  if (issue && data.finalDiagnosis) issues.push({ section: 'diagnosis-assessment-plan', message: issue });
  for (const [key, label] of [...consultationNoteFields, ['finalDiagnosis', 'Diagnosis']]) {
    const section = ['subjective', 'objective'].includes(key) ? 'clinical-notes' : 'diagnosis-assessment-plan';
    if (!clinicalNoteText(data[key])) issues.push({ section, message: `${label} is not entered.` });
    else if (String(data[key]).length > 20000) issues.push({ section, message: `${label} exceeds 20,000 characters.` });
  }
  for (const issue of diagnosticInputIssues(data)) issues.push({ ...issue, section: ['bp', 'hr', 'temp', 'weight', 'height'].includes(issue.field) ? 'vitals-measurements' : 'additional-clinical-information' });
  medications.forEach((med, index) => {
    const missing = ['name', 'dosage', 'frequency', 'duration'].filter(key => !String(med[key] ?? '').trim());
    if (missing.length) issues.push({ section: 'prescriptions', message: `Prescription ${index + 1}: enter ${missing.join(', ')}.` });
  });
  labs.forEach((lab, index) => {
    if (!String(lab.name ?? '').trim()) issues.push({ section: 'laboratory-requests', message: `Lab request ${index + 1}: enter a test name.` });
    if (lab.priority && !['Routine', 'Stat'].includes(lab.priority)) issues.push({ section: 'laboratory-requests', message: `Lab request ${index + 1}: choose Routine or Stat priority.` });
  });
  if (medications.length + labs.length > 100) issues.push({ section: 'prescriptions', message: 'A consultation supports at most 100 orders.' });
  return issues;
}

export function followUpDay(interval, today = clinicToday()) {
  if (interval === '1w' || interval === '2w') return shiftDay(today, interval === '1w' ? 7 : 14);
  if (interval === '1m' || interval === '3m') return movePeriod(today, 'monthly', interval === '1m' ? 1 : 3);
  return '';
}

export function reviewMeasurement(value, unit = '') {
  if (value === undefined || value === null || value === '') return { value: '', unit: '' };
  if (typeof value === 'object') return { value: value.value ?? '', unit: value.unit || unit };
  // Older entries may already contain a unit; preserve it without adding a second unit.
  return { value, unit: typeof value === 'string' && /[a-zA-Z%\u00b0]/.test(value) ? '' : unit };
}
