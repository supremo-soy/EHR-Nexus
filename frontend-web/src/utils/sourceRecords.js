// Presentation and filtering for records a document request can be made from.
export const SOURCE_RANGES = [['all', 'All dates'], ['30', 'Last 30 days'], ['180', 'Last 6 months'], ['365', 'Last year']];

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function sourceDay(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
  if (!match || !MONTHS[Number(match[2]) - 1]) return 'Date not recorded';
  return `${MONTHS[Number(match[2]) - 1]} ${Number(match[3])}, ${match[1]}`;
}

// Results that belong to a common panel are named by the panel, not one by one.
const PANELS = [
  ['Complete blood count (CBC)', /white blood|\bwbc\b|neutro|lympho|monocyte|eosino|basophil|red blood|\brbc\b|hemoglobin|\bhgb\b|hematocrit|\bhct\b|\bmcv\b|\bmchc?\b|\brdw\b|platelet|\bplt\b|\bmpv\b|segmenter|stab|band cells/i],
  ['Urinalysis', /urin|pus cells|epithelial|\bcasts?\b|crystals|specific gravity|bacteria|mucus threads|amorphous/i],
  ['Lipid profile', /cholesterol|triglycer|\bhdl\b|\bldl\b|\bvldl\b/i],
  ['Electrolytes', /sodium|potassium|chloride|^na\b|^k\b|^cl\b/i],
];

/** Panel and test names in report order, each once: "Complete blood count (CBC)", "Uric Acid". */
export function labGroups(tests) {
  const names = [];
  for (const test of tests || []) {
    const name = PANELS.find(([, pattern]) => pattern.test(test))?.[0] || test;
    if (!names.includes(name)) names.push(name);
  }
  return names;
}

export function sourceTitle(row) {
  if (row.type === 'lab') {
    const groups = labGroups(Array.isArray(row.tests) ? row.tests : []);
    if (!groups.length) return row.label || 'Verified lab report';
    const shown = groups.slice(0, 2), hidden = groups.length - shown.length + (row.moreTests ? 1 : 0);
    return shown.join(', ') + (hidden > 0 ? ` and ${hidden} more` : '');
  }
  return row.doctorName ? `Consultation with ${row.doctorName}` : 'Finalized consultation';
}

export function sourceDetails(row) {
  const parts = [sourceDay(row.date)];
  if (row.type === 'lab') {
    const count = (Array.isArray(row.tests) ? row.tests.length : 0) + (row.moreTests || 0);
    if (count) parts.push(`${count} ${count === 1 ? 'result' : 'results'}`);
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
    const haystack = [sourceTitle(row), ...(Array.isArray(row.tests) ? row.tests : []), row.label, row.fileName, row.doctorName, row.verifiedBy, row.date, sourceDay(row.date)]
      .filter(Boolean).join(' ').toLowerCase();
    return words.every(word => haystack.includes(word));
  });
}
