// Database keys identify records internally; they are never display references.
export function medicalRecordNumber(patient) {
  const value = typeof patient?.mrn === 'string' ? patient.mrn.trim() : '';
  if (!value || [patient?.id, patient?.uid, patient?.patientId].includes(value)
    || /[A-Za-z0-9_-]{20,}/.test(value)) return '';
  return value;
}

const resourceLabels = {
  patients: 'Patient record', appointments: 'Appointment', consultations: 'Consultation',
  laboratory: 'Lab report', laboratories: 'Lab report', orders: 'Clinical order',
  medications: 'Medication', users: 'User account', requests: 'Document request',
  ai_feedback_logs: 'AI feedback', auditLogs: 'Audit record',
};

export function auditPresentation(log, users = []) {
  const actor = users.find(user => user.id === (log.userId || log.actorId));
  const resource = resourceLabels[String(log.resource || '').split('/')[0]] || 'System activity';
  const details = [];
  // Older details may contain arbitrary keys or paths. Show only typed summaries.
  for (const [key, label] of [['count', 'Records'], ['revision', 'Revision'], ['expectedRevision', 'Previous revision']]) {
    if (Number.isSafeInteger(log.details?.[key]) && log.details[key] >= 0) details.push(`${label}: ${log.details[key]}`);
  }
  return { actor: actor?.name || 'Account name unavailable', resource,
    details: details.join(' · ') || 'Activity recorded' };
}
