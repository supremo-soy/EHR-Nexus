// Presentation and filtering for records a document request can be made from.
export const SOURCE_RANGES = [['all', 'All dates'], ['30', 'Last 30 days'], ['180', 'Last 6 months'], ['365', 'Last year']];

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function sourceDay(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
  if (!match || !MONTHS[Number(match[2]) - 1]) return 'Date not recorded';
  return `${MONTHS[Number(match[2]) - 1]} ${Number(match[3])}, ${match[1]}`;
}

export function sourceTitle(row) {
  if (row.type === 'lab') {
    const tests = Array.isArray(row.tests) ? row.tests : [];
    if (!tests.length) return row.label || 'Verified lab report';
    return tests.join(', ') + (row.moreTests ? ` +${row.moreTests} more` : '');
  }
  return row.doctorName ? `Consultation with ${row.doctorName}` : 'Finalized consultation';
}

export function sourceDetails(row) {
  const parts = [sourceDay(row.date)];
  if (row.type === 'lab') {
    if (row.uploadedBy) parts.push(row.uploadedBy === 'Patient' ? 'Uploaded by the patient' : 'Uploaded by the clinic');
    if (row.verifiedBy) parts.push(`Verified by ${row.verifiedBy}${row.verifiedAt ? ` on ${sourceDay(row.verifiedAt)}` : ''}`);
  }
  return parts;
}

function withinDays(iso, days, today) {
  const day = Date.parse(`${(iso || '').slice(0, 10)}T00:00:00Z`), now = Date.parse(`${today}T00:00:00Z`);
  return Number.isFinite(day) && Number.isFinite(now) && now - day <= days * 86400000;
}

// The record the patient chose always stays visible, whatever the filter.
export function filterSources(rows, { search = '', range = 'all', today } = {}) {
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  return (rows || []).filter(row => {
    if (row.requested) return true;
    if (range !== 'all' && !withinDays(row.date, Number(range), today)) return false;
    const haystack = [sourceTitle(row), row.label, row.fileName, row.doctorName, row.verifiedBy, row.date, sourceDay(row.date)]
      .filter(Boolean).join(' ').toLowerCase();
    return words.every(word => haystack.includes(word));
  });
}
