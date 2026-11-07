import { expect, test } from 'vitest';
import { readFileSync } from 'node:fs';
import { URL as NodeURL } from 'node:url';
import { filterRequests, statusLabel, requestTrackingCsv } from '../frontend-web/src/utils/recordRequests';
const data=JSON.parse(readFileSync(new NodeURL('./fixtures/android-clinic-management-contract.json',import.meta.url),'utf8'));
test('shared assigned-review fixture retains exact request status and filters',()=>{
  expect(filterRequests([data.request,{...data.request,id:'processed',status:'Processing'}],'Synthetic Patient','Awaiting Doctor Approval').map(row=>row.id)).toEqual(['synthetic-review']);
  expect(data.returnBody).toMatchObject({action:'return',expectedRevision:data.request.revision,expectedDraftDigest:data.request.draftDigest});
});
test('approved requests remain ready for front-desk release rather than already released',()=>{
  expect(statusLabel('Approved')).toBe('Ready for release');expect(statusLabel('Released')).toBe('Released');
  const csv=requestTrackingCsv([{...data.request,status:'Approved',approval:{doctorName:'Synthetic Doctor'},history:[]}]);
  expect(csv).toContain('Ready for release');expect(csv).toContain('Synthetic Doctor');expect(csv).not.toContain(data.request.draftDigest);
});
test('shared invitation command has clinic and stable key but no password or activation proof',()=>{
  expect(data.invitation).toMatchObject({clinic:'General Clinic',email:'staff@example.test'});
  expect(data.invitation.idempotencyKey.length).toBeGreaterThanOrEqual(16);expect(data.invitationId).toMatch(/^[a-f0-9]{64}$/);
  expect(data.invitation).not.toHaveProperty('password');expect(data.invitation).not.toHaveProperty('token');
});
