import { expect, test } from 'vitest';
import { filterSources, sourceDetails, sourceTitle, sourceDay } from '../frontend-web/src/utils/sourceRecords';
const rows = [
  { id: 'a', type: 'lab', date: '2026-11-18', tests: ['Hemoglobin', 'WBC'], uploadedBy: 'Patient', verifiedBy: 'Dr. Synthetic', verifiedAt: '2026-11-19' },
  { id: 'b', type: 'lab', date: '2025-01-05', tests: ['Total cholesterol'], uploadedBy: 'Clinic', fileName: 'lipids.pdf' },
  { id: 'c', type: 'consultation', date: '2026-11-01', doctorName: 'Dr. Synthetic' },
  { id: 'd', type: 'lab', date: '2024-02-02', tests: [], label: 'Laboratory report', requested: true },
];
test('titles and details tell similar records apart', () => {
  expect(sourceTitle(rows[0])).toBe('Complete blood count (CBC)');
  expect(sourceTitle({ ...rows[0], moreTests: 3 })).toBe('Complete blood count (CBC) and 1 more');
  expect(sourceTitle({ ...rows[0], tests: ['WBC', 'Neutrophils', 'Uric Acid', 'Creatinine', 'Total cholesterol', 'HDL'] })).toBe('Complete blood count (CBC), Uric Acid and 2 more');
  expect(sourceTitle(rows[1])).toBe('Lipid profile');
  expect(sourceTitle(rows[2])).toBe('Consultation with Dr. Synthetic');
  expect(sourceTitle(rows[3])).toBe('Laboratory report');
  expect(sourceDetails(rows[0])).toEqual(['Nov 18, 2026', '2 results', 'Uploaded by the patient', 'Verified by Dr. Synthetic on Nov 19, 2026']);
  expect(sourceDay('Date not recorded')).toBe('Date not recorded');
});
test('search matches tests, doctors, file names and dates; the patient choice stays visible', () => {
  const ids = options => filterSources(rows, { today: '2026-11-23', ...options }).map(row => row.id);
  expect(ids({ search: 'hemo' })).toEqual(['a', 'd']);
  expect(ids({ search: 'lipids.pdf' })).toEqual(['b', 'd']);
  expect(ids({ search: 'nov 2026' })).toEqual(['a', 'c', 'd']);
  expect(ids({ range: '30' })).toEqual(['a', 'c', 'd']);
  expect(ids({ range: '365' })).toEqual(['a', 'c', 'd']);
  expect(ids({})).toEqual(['a', 'b', 'c', 'd']);
});
