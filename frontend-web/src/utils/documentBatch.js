import {validatePatientDocument} from './patientDocuments';

// Files in one batch; the server joins at most this many pages into one report.
export const MAX_BATCH_FILES = 10;
let serial = 0;

// Adds files to a batch. Files that cannot be used are left out and named in `problem`.
export function batchItems(files, existing = []) {
  const items = [...existing], problems = [];
  for (const file of Array.from(files || [])) {
    try {
      validatePatientDocument(file);
      if (items.some(row => row.file.name === file.name && row.file.size === file.size && row.file.lastModified === file.lastModified)) throw new Error('This file is already in the list.');
      if (items.length >= MAX_BATCH_FILES) throw new Error(`Up to ${MAX_BATCH_FILES} files can be uploaded at once.`);
      items.push({id: `file-${++serial}`, file, state: 'waiting', attachment: null, problems: [], accepted: false, checking: true, error: ''});
    } catch (error) {
      problems.push(`${file.name}: ${error.message}`);
    }
  }
  return {items, problem: problems.join(' ')};
}

export function moveItem(rows, index, step) {
  const target = index + step;
  if (target < 0 || target >= rows.length) return rows;
  const next = [...rows];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}
