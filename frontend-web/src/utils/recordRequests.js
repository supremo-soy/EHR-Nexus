export function requestDate(value) {
  if (!value) return 'Date not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Date not recorded' : date.toLocaleDateString('en-PH', { timeZone: 'Asia/Manila', year: 'numeric', month: 'short', day: 'numeric' });
}
export function filterRequests(rows, search, status = 'All') {
  const query = search.trim().toLowerCase();
  return rows.filter(row => (status === 'All' || row.status === status)
    && [row.patient, row.type, row.reason, row.status].some(value => String(value || '').toLowerCase().includes(query)));
}

export const statusLabel = status => ({ Processing: 'In progress', Approved: 'Ready for release' }[status] || status);

export function requestTrackingCsv(rows) {
  const headers = ['Patient', 'Document', 'Submitted', 'Target date', 'Status', 'Overdue', 'Completed', 'Turnaround hours', 'Processed by', 'Approved by', 'Released by'];
  const values = rows.map(row => [row.patient || '', row.type || '', row.date || '', row.dueDate || '', statusLabel(row.status), row.tracking?.overdue ? 'Yes' : 'No', row.closedAt || row.releasedAt || '', row.tracking?.turnaroundHours ?? '',
    row.history?.find(entry => entry.status === 'Processing' && ['Secretary', 'Administrator'].includes(entry.role))?.actorName || '', row.approval?.doctorName || '', row.history?.find(entry => entry.status === 'Released')?.actorName || '']);
  const quote = value => `"${String(value).replace(/^([\s]*[=+\-@])/, "'$1").replace(/"/g, '""')}"`;
  return [headers, ...values].map(row => row.map(quote).join(',')).join('\r\n');
}
