import { clinicalNoteText, recordDay } from './patientDiagnoses';
import { presentAppointment } from './appointmentPresentation';
import { labReportName } from './labPresentation';
import { documentCategories, documentProcessingLabel, documentReviewLabel } from './patientDocuments';

export function doctorReportWork(row) {
  const original = Boolean(row.filename || row.fileUrl);
  const replaced = Boolean(row.replacedBy);
  const replacement = row.documentReviewState === 'replacement-requested';
  const reviewed = row.documentReviewState === 'reviewed' || row.state === 'verified';
  return {
    awaitingDoctor: !replaced && !replacement && !reviewed,
    reviewed: !replaced && reviewed,
    awaitingReplacement: !replaced && replacement,
    needsVerification: !replaced && !replacement && row.sourceCollection !== 'laboratories' && !row.id?.startsWith('legacy:')
      && (!row.documentCategory || row.documentCategory === 'laboratory')
      && !['queued', 'reading'].includes(row.processingState) && row.state !== 'verified'
      && Array.isArray(row.biomarkers) && row.biomarkers.some(item => item && typeof item === 'object'),
    reviewLabel: original ? documentReviewLabel(row) : reviewed ? 'Reviewed by doctor' : 'Awaiting doctor review',
    processingLabel: documentProcessingLabel(row),
    category: documentCategories[row.documentCategory] || 'Laboratory report',
    intakeLabel: row.intakeState === 'checked' ? 'Intake checked' : 'Intake not yet checked',
    source: row.uploaderRole === 'Patient' ? 'Patient upload' : row.uploaderRole === 'Secretary' ? 'Secretary upload' : row.uploaderRole ? 'Clinic upload' : 'Upload source not recorded',
  };
}

export function labQueueKey(row) { return `${row.sourceCollection || 'laboratory'}:${row.id}`; }
export function labQueueRecords(labs = []) {
  return labs.filter(row => row && typeof row === 'object').map(row => {
    const state = typeof row.state === 'string' ? row.state.toLowerCase() : 'unreviewed-legacy';
    const status = { verified: 'Verified', extracted: 'Needs verification', submitted: 'Awaiting review', 'unreviewed-legacy': 'Older report' }[state] || 'Review pending';
    const observations = (Array.isArray(row.biomarkers) ? row.biomarkers : []).filter(item => item && typeof item === 'object').map(item => ({
      name: clinicalNoteText(item.name) || 'Observation name not recorded',
      value: typeof item.value === 'number' && Number.isFinite(item.value) ? String(item.value) : clinicalNoteText(item.value) || 'Result not recorded',
      unit: clinicalNoteText(item.unit || item.units), raw: item,
    }));
    return { key: labQueueKey(row), raw: row, state, status, work: doctorReportWork(row), assigned: Boolean(row.patientId),
      patient: row.patientId ? presentAppointment({ patient: row.patient, patientId: row.patientId }).patientLabel : 'Patient assignment required',
      report: labReportName(row), test: clinicalNoteText(row.test) || 'Test type not recorded',
      day: recordDay(row.reportedAt) || recordDay(row.collectedAt) || recordDay(row.date) || recordDay(row.created_at), observations };
  });
}
