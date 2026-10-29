export const feedbackStatus = row => row.reviewStatus === 'clinician-reviewed' ? 'reviewed'
  : row.predictionLinked && row.reviewStatus === 'pending-clinician-review' ? 'pending'
    : !row.predictionLinked ? 'legacy' : 'other';

export const patientLabel = row => row.patientName || (row.patientId ? 'Patient name unavailable' : 'Patient not linked');

export const feedbackDate = value => {
  if (!value || Number.isNaN(new Date(value).getTime())) return { date: 'Date not recorded', time: '' };
  const date = new Date(value);
  return {
    date: date.toLocaleDateString('en-PH', { timeZone: 'Asia/Manila', year: 'numeric', month: 'short', day: 'numeric' }),
    time: date.toLocaleTimeString('en-PH', { timeZone: 'Asia/Manila', hour: 'numeric', minute: '2-digit' })
  };
};
