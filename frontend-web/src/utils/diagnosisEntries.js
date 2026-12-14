export const emptyDiagnosis = (role = 'Primary') => ({ role, title: '', certainty: '', version: '10', code: '' });

export function diagnosisText(rows, remarks = '') {
  if (!rows[0]?.title.trim()) return '';
  const lines = rows.filter(row => row.title.trim()).map(row => {
    const label = [rows.length > 1 ? row.role : '', row.certainty].filter(Boolean).join(' · ');
    return (label ? label + ': ' : '') + row.title.trim() + (row.code ? ' [ICD-' + row.version + ': ' + row.code + ']' : '');
  });
  if (remarks.trim()) lines.push('Remarks: ' + remarks.trim());
  return lines.join('\n');
}

function parseEntry(line, role) {
  const tag = line.match(/^(.+) \[ICD-(10|11): ([A-Za-z0-9.]+)\]$/s);
  return { ...emptyDiagnosis(role), title: tag ? tag[1] : line, version: tag?.[2] || '10', code: tag?.[3] || '' };
}

// Signed visits retain the display text only. Accept the editor's exact format
// and keep older semicolon-separated codes and unstructured notes editable.
export function restoreDiagnosis(data) {
  const raw = String(data.finalDiagnosis || '');
  const cached = data.diagnosisEntries;
  const savedRemarks = typeof data.diagnosisRemarks === 'string' ? data.diagnosisRemarks : '';
  if (Array.isArray(cached) && cached.length && cached.every(row => typeof row?.title === 'string') &&
      diagnosisText(cached, savedRemarks) === raw) {
    return { rows: cached, remarks: savedRemarks };
  }
  const [body, ...notes] = raw.split('\nRemarks: ');
  const remarks = notes.join('\nRemarks: ');
  const lines = /^Primary(?: \u00b7 |: )/.test(body)
    ? body.split(/\n(?=(?:Secondary|Comorbidity)(?: \u00b7 |: ))/) : [body];
  const legacy = body.split(/(?<=\]); (?=[^;]+ \[ICD-10: )/);
  if (lines.length === 1 && legacy.length > 1) {
    return { rows: legacy.map((line,i) => parseEntry(line, i ? 'Secondary' : 'Primary')), remarks };
  }
  const rows = lines.map((line,i) => {
    const prefix = lines.length > 1 && line.match(/^(Primary|Secondary|Comorbidity)(?: \u00b7 |: )/);
    const text = prefix ? line.slice(prefix[0].length) : line;
    const certainty = text.match(/^(Confirmed|Provisional|Suspected|Differential diagnosis): /)?.[1] || '';
    const title = certainty ? text.slice(certainty.length + 2) : text;
    return { ...parseEntry(title, prefix ? prefix[1] : i ? 'Secondary' : 'Primary'), certainty };
  });
  if (diagnosisText(rows, remarks) === raw) return { rows, remarks };
  return { rows: [parseEntry(raw, 'Primary')], remarks: '' };
}

export function diagnosisRows(data) {
  return restoreDiagnosis(data).rows;
}

export function updateDiagnoses(data, rows, remarks = restoreDiagnosis(data).remarks) {
  return { ...data, diagnosisEntries: rows, diagnosisRemarks: remarks, finalDiagnosis: diagnosisText(rows, remarks) };
}

// The original engine prefixes display labels and can return several candidate
// codes. Compare those codes individually without assigning one to the record.
export const suggestionTitle = value => typeof value === 'string' ? value.trim().replace(/^consider\s*:\s*/i, '') : '';
const nameKey = value => suggestionTitle(value).replace(/\s+/g, ' ').toLowerCase();
const codeKey = value => String(value || '').trim().toUpperCase();

export function alreadyEntered(rows, item) {
  const name = nameKey(item.condition);
  const codes = new Set(String(item.icd10Code || '').split(/[,;]/).map(codeKey).filter(Boolean));
  return rows.some(row => (name && nameKey(row.title) === name) ||
    (row.version === '10' && codes.has(codeKey(row.code))));
}

export function addReferenceCode(data, item) {
  const rows = diagnosisRows(data);
  if (rows.some(row => row.version === '10' && codeKey(row.code) === codeKey(item.code))) return data;
  const index = rows.findIndex(row => !row.title.trim());
  const next = [...rows];
  next[index < 0 ? rows.length : index] = { ...emptyDiagnosis(index === 0 ? 'Primary' : 'Secondary'), title: item.description, code: item.code };
  return updateDiagnoses(data, next);
}

export function diagnosisIssue(rows) {
  const seen = new Set();
  for (const row of rows || []) {
    if (row.needsCode) return 'Select a replacement ICD code or choose Use free text.';
    const name = nameKey(row.title);
    if (!name) return 'Complete the ' + row.role.toLowerCase() + ' diagnosis or remove the empty row.';
    if (seen.has(name) || (row.code && seen.has(row.version + ':' + codeKey(row.code)))) return 'Remove the duplicate diagnosis.';
    seen.add(name);
    if (row.code) seen.add(row.version + ':' + codeKey(row.code));
  }
  return '';
}

export function searchCodes(index, query) {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  const words = q.split(/\s+/);
  const found = [];
  for (const item of index) {
    const rank = item.key === q || item.name === q ? 0 : item.key.startsWith(q) ? 1 :
      item.name.startsWith(q) ? 2 : words.every(word => item.name.includes(word)) ? 3 : -1;
    if (rank >= 0) found.push({ ...item, rank });
  }
  return found.sort((a,b) => a.rank - b.rank || a.title.length - b.title.length).slice(0, 12);
}
