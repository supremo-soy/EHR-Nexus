import { expect, test } from 'vitest';
import { readFileSync } from 'node:fs';
import { URL as NodeURL } from 'node:url';
import { finalizedDiagnosisRecords } from '../frontend-web/src/utils/patientDiagnoses';
import { patientOrderGroups } from '../frontend-web/src/utils/patientOrders';
import { medicationRecords } from '../frontend-web/src/utils/patientMedications';
const data=JSON.parse(readFileSync(new NodeURL('./fixtures/android-patient-records-contract.json',import.meta.url),'utf8'));

test('shared native fixture uses clinician final diagnoses rather than AI or unfinished assessments',()=>{
  expect(finalizedDiagnosisRecords(data.visits).map(row=>row.key)).toEqual(['signed']);
});
test('shared orders retain exact visit links and independent originals',()=>{
  const groups=patientOrderGroups(data.orders,data.visits);
  expect(groups.flatMap(group=>group.orders.map(row=>row.id))).not.toContain('draft');
  expect(groups.filter(group=>group.orders.some(row=>row.id.startsWith('independent')))).toHaveLength(2);
  expect(groups.find(group=>group.orders.some(row=>row.id==='rx')).visitId).toBe('signed');
});
test('shared medication directions, duration and zero quantity remain recorded',()=>{
  const rows=medicationRecords(data.medications);
  expect(rows.find(row=>row.key==='active')).toMatchObject({instructions:'Recorded directions',duration:'Recorded duration',quantity:'0',status:'active'});
  expect(rows.find(row=>row.key==='unknown').status).toBe('unknown');
});
test('shared request types and upload bound match existing Patient workflow',()=>{
  expect(data.requestTypes).toEqual(['Medical Certificate','Lab Report','Referral Letter','Medical Records']);
  expect(data.upload.maxBytes).toBe(15*1024*1024);
  expect(data.request).not.toHaveProperty('patientId');
  expect(data.request).not.toHaveProperty('status');
});

test('fixed-length courses past their last day are labelled finished', async () => {
  const { courseFinished, medicationRecords: records } = await import('../frontend-web/src/utils/patientMedications');
  const today = '2026-11-20';
  expect(courseFinished({ duration: '7 days', startDate: '2026-11-10' }, today)).toBe(true);
  expect(courseFinished({ duration: '1 week', startDate: '2026-11-14' }, today)).toBe(false);
  expect(courseFinished({ duration: 'maintenance', startDate: '2020-01-01' }, today)).toBe(false);
  expect(courseFinished({ duration: '1 month', startDate: '2026-09-01T00:00:00' }, today)).toBe(true);
  expect(records([{ id: 'a', name: 'Amoxicillin', status: 'Active', duration: '7 days', startDate: '2020-01-01' }])[0].status).toBe('finished');
  expect(records([{ id: 'b', name: 'Amlodipine', status: 'Active', duration: 'maintenance', startDate: '2020-01-01' }])[0].status).toBe('active');
});
