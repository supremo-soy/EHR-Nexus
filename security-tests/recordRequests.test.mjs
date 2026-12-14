import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import SecretaryRequests from '../frontend-web/src/pages/secretary/SecretaryRequests.jsx';
import PatientRecords from '../frontend-web/src/pages/patient/PatientRecords.jsx';
import RecordRequestModal from '../frontend-web/src/components/records/RecordRequestModal.jsx';
const mocks = vi.hoisted(() => ({ pages: vi.fn(), load: vi.fn(), patients: vi.fn(), create: vi.fn(), update: vi.fn(), upload: vi.fn(), toast: vi.fn(), document: vi.fn(), action: vi.fn(), doctors: vi.fn(), sources: vi.fn(), options: vi.fn(), generate: vi.fn(), preview: vi.fn(), finalize: vi.fn(), user: { uid: 'internal-account-key', displayName: 'Synthetic Patient' } }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getRequestsPage: mocks.pages, getRequests: mocks.load, getPatients: mocks.patients, createRequest: mocks.create, updateRequest: mocks.update, uploadFile: mocks.upload, viewDocument: mocks.document, requestAction: mocks.action, getDoctors: mocks.doctors, getRequestSources: mocks.sources, getRequestSourceOptions: mocks.options, generateRequestDraft: mocks.generate, previewRequestDraft: mocks.preview, finalizeRequestDraft: mocks.finalize } }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user }) }));
let host, root;
const row = { id: 'internal-request-key', patient: 'Synthetic Patient', patientId: 'internal-patient-key', type: 'Medical Records', date: '2026-10-13', status: 'Pending Review', reason: 'Follow-up copy' };
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks();
  mocks.pages.mockImplementation(async () => ({items: await mocks.load(), hasMore: false, nextCursor: null}));
  mocks.load.mockResolvedValue([row]); mocks.patients.mockResolvedValue({ patients: [{ id: 'internal-patient-key', name: 'Synthetic Patient', dob: '1980-01-01' }] });
  mocks.sources.mockResolvedValue({ sources: [{ id: 'source-key', type: 'consultation', doctorId: 'doctor-key', date: '2026-10-13', label: 'Finalized consultation' }] });
  mocks.options.mockResolvedValue({ sources: [] });
  mocks.generate.mockResolvedValue({ request: { ...row, status: 'Awaiting Doctor Approval', revision: 2 } });
  mocks.finalize.mockResolvedValue({ request: { ...row, status: 'Approved', revision: 3 } });
  mocks.action.mockResolvedValue({ request: { ...row, status: 'Approved', revision: 2 } }); mocks.doctors.mockResolvedValue([{ id: 'doctor-key', name: 'Synthetic Doctor' }]);
  mocks.create.mockResolvedValue({ request: row }); mocks.update.mockResolvedValue({ status: 'success' }); mocks.upload.mockResolvedValue({ url: '/api/v1/upload/synthetic.pdf' });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = (Component, props = {}) => act(async () => root.render(React.createElement(Component, props)));
const button = text => [...document.querySelectorAll('button')].find(node => node.textContent.trim() === text);
const click = element => act(async () => element.click());
const fill = (label, value) => act(async () => {
  const element = document.querySelector(`[aria-label="${label}"]`);
  const prototype = element.tagName === 'SELECT' ? HTMLSelectElement.prototype : element.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(prototype, 'value').set.call(element, value);
  element.dispatchEvent(new Event(element.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
});
const pick = id => act(async () => document.querySelector(`input[name="source-record"][value="${id}"]`).click());
const submit = () => act(async () => document.querySelector('[role="dialog"] form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));
test('empty queue explains the workflow and offers front-desk submission', async () => {
  mocks.load.mockResolvedValue([]); await render(SecretaryRequests);
  expect(host.textContent).toContain('No record requests yet'); expect(button('New request')).toBeTruthy();
  expect(host.textContent).not.toContain('unavailable');
});
test('load failures do not pretend the queue is empty; retry restores records', async () => {
  mocks.load.mockRejectedValueOnce(new Error('Synthetic queue outage')); await render(SecretaryRequests);
  expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic queue outage');
  expect(host.textContent).not.toContain('No record requests yet');
  await click(button('Retry')); expect(host.textContent).toContain('Synthetic Patient');
});
test('search and status filter apply to actual rows without showing record keys', async () => {
  mocks.load.mockResolvedValue([row, { ...row, id: 'second', patient: 'Another Patient', status: 'Released' }]);
  await render(SecretaryRequests); await fill('Search record requests', 'Another');
  expect(host.textContent).toContain('Another Patient'); expect(host.textContent).not.toContain('Synthetic Patient');
  await fill('Filter request status', 'Pending Review'); expect(host.textContent).toContain('No matching requests');
  expect(host.textContent).not.toContain('internal-request-key');
});
test('front desk creates a request for the selected patient, then refreshes the queue', async () => {
  await render(SecretaryRequests); await click(button('New request'));
  await act(async () => new Promise(resolve => setTimeout(resolve, 275)));
  await fill('Patient', 'internal-patient-key'); await fill('Reason for request', 'Synthetic record copy'); await submit();
  expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({ patientId: 'internal-patient-key', type: 'Medical Certificate', reason: 'Synthetic record copy', idempotencyKey: expect.any(String) }));
  expect(document.querySelector('[role="dialog"]')).toBeNull(); expect(mocks.load).toHaveBeenCalledTimes(2);
  await click(button('New request')); expect([...document.querySelectorAll('[role="dialog"] option')].map(node => node.textContent)).not.toContain('Medical Records');
});
test('patient submission lets the server bind its identity, without sending a guessed UID', async () => {
  await render(PatientRecords);
  await act(async () => [...host.querySelectorAll('h3')].find(node => node.textContent === 'Medical Certificate').parentElement.click());
  await fill('Reason for request', 'Synthetic school copy'); await submit();
  expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({ type: 'Medical Certificate', reason: 'Synthetic school copy' }));
  expect(mocks.create.mock.calls[0][0]).not.toHaveProperty('patientId');
});
test('unconfirmed submission retries the original payload and key', async () => {
  mocks.create.mockRejectedValueOnce(Object.assign(new Error('Synthetic timeout'), { status: 408 }));
  const created = vi.fn(); await render(RecordRequestModal, { onClose: vi.fn(), onCreated: created });
  await fill('Reason for request', 'Synthetic retry copy'); await submit();
  const first = mocks.create.mock.calls[0][0]; expect(document.querySelector('fieldset').disabled).toBe(true);
  expect(document.querySelector('[role="alert"]').textContent).toContain('Retry this same submission');
  await submit(); expect(mocks.create.mock.calls[1][0]).toEqual(first); expect(created).toHaveBeenCalledTimes(1);
});
test('failed preparation retains uploaded attachment and uses the current revision', async () => {
  mocks.load.mockResolvedValue([{ ...row, status: 'Processing', revision: 1 }]);
  mocks.action.mockRejectedValueOnce(Object.assign(new Error('Synthetic preparation failure'), { status: 400 }));
  await render(SecretaryRequests); await click(button('More')); await click(button('Prepare document'));
  const picker = document.querySelector('input[type="file"]');
  await act(async () => { Object.defineProperty(picker, 'files', { value: [new File(['%PDF-synthetic'], 'synthetic.pdf', { type: 'application/pdf' })] }); picker.dispatchEvent(new Event('change', { bubbles: true })); });
  await submit(); expect(document.querySelector('[role="dialog"]')).toBeTruthy();
  await submit(); expect(mocks.upload).toHaveBeenCalledTimes(1);
  expect(mocks.action).toHaveBeenLastCalledWith('internal-request-key', expect.objectContaining({ action: 'prepare', expectedRevision: 1, fileUrl: '/api/v1/upload/synthetic.pdf' }));
  expect(document.querySelector('[role="dialog"]')).toBeNull();
});
test('declined requests cannot be processed as open requests', async () => {
  mocks.load.mockResolvedValue([{ ...row, status: 'Declined' }]); await render(SecretaryRequests);
  expect(button('Start processing')).toBeUndefined();
});

 test('front desk cannot release a clinical document awaiting doctor approval', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Medical Certificate', status: 'Awaiting Doctor Approval', revision: 2 }]); await render(SecretaryRequests);
  expect(button('Release to Patient')).toBeUndefined(); await click(button('More')); expect(button('Decline')).toBeTruthy();
});
 test('doctor approval requires signed PDF and acknowledgement', async () => {
  const { default: Queue } = await import('../frontend-web/src/components/records/RecordRequestQueue.jsx');
  mocks.load.mockResolvedValue([{ ...row, type: 'Medical Certificate', status: 'Awaiting Doctor Approval', revision: 2, assignedDoctorName: 'Synthetic Doctor', draftFileUrl: '/api/v1/upload/draft.pdf' }]);
  await render(Queue, { doctor: true }); await click(button('Review & sign'));
  expect(button('Confirm').disabled).toBe(true);
  const picker = document.querySelector('input[type="file"]');
  await act(async () => { Object.defineProperty(picker, 'files', { value: [new File(['%PDF-signed'], 'signed.pdf', { type: 'application/pdf' })] }); picker.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(button('Confirm').disabled).toBe(true);
  await click(document.querySelector('[aria-label="Confirm signed document"]')); await submit();
  expect(mocks.action).toHaveBeenCalledWith(row.id, expect.objectContaining({ action: 'approve', signedAcknowledged: true, expectedRevision: 2 }));
});
 test('decline requires a reason and conflicts require reload', async () => {
  await render(SecretaryRequests); await click(button('More')); await click(button('Decline'));
  expect(document.querySelector('[aria-label="Action reason"]').required).toBe(true);
  await fill('Action reason', 'Synthetic decline reason');
  mocks.action.mockRejectedValueOnce(Object.assign(new Error('Request changed'), { status: 409 })); await submit();
  expect(button('Confirm').disabled).toBe(true); expect(button('Reload request')).toBeTruthy();
  expect(mocks.action).toHaveBeenCalledWith(row.id, expect.objectContaining({ action: 'decline', reason: 'Synthetic decline reason' }));
});

test('target dates require a reason and preserve the request revision', async () => {
  await render(SecretaryRequests); await click(button('More')); await click(button('Set target date'));
  await fill('Target date', '2026-12-01'); await fill('Action reason', 'Synthetic schedule change'); await submit();
  expect(mocks.action).toHaveBeenCalledWith(row.id, expect.objectContaining({ action: 'due', dueDate: '2026-12-01', reason: 'Synthetic schedule change', expectedRevision: 0 }));
});
test('overdue filter and turnaround summary reflect scoped request data', async () => {
  mocks.load.mockResolvedValue([{ ...row, tracking: { overdue: true } }, { ...row, id: 'closed', patient: 'Completed Patient', status: 'Released', tracking: { overdue: false, turnaroundHours: 12 } }]);
  await render(SecretaryRequests); expect(host.textContent).toContain('12.0 h');
  await click(button('Overdue only')); expect(host.textContent).not.toContain('Completed Patient'); expect(host.textContent).toContain('Synthetic Patient');
});
test('generation uses the selected finalized record rather than free-text findings', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Medical Certificate', status: 'Processing', revision: 1 }]);
  await render(SecretaryRequests); await click(button('Generate from records')); await pick('source-key'); await submit();
  expect(mocks.generate).toHaveBeenCalledWith(row.id, { expectedRevision: 1, sourceType: 'consultation', sourceId: 'source-key', doctorId: 'doctor-key' });
  expect(mocks.upload).not.toHaveBeenCalled();
});
test('doctor-generated signing requires confirmed statement and source review', async () => {
  const { default: Queue } = await import('../frontend-web/src/components/records/RecordRequestQueue.jsx');
  mocks.load.mockResolvedValue([{ ...row, type: 'Medical Certificate', status: 'Awaiting Doctor Approval', revision: 2, draftSource: { id: 'source-key' }, draftFileUrl: '/api/v1/upload/draft.pdf' }]);
  const result = { layout: 'fits', fields: { complaints: 'Full history', diagnosis: 'Diagnosis' }, previewKey: 'reviewed', pdf: 'JVBERg==' };
  mocks.preview.mockResolvedValue(result).mockResolvedValueOnce({
    layout: 'incomplete', fields: result.fields, message: 'Recommendation is required', pdf: null,
  });
  await render(Queue, { doctor: true }); await click(button('Sign generated draft'));
  const refresh = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 620)); });
  await refresh();
  expect(document.body.textContent).toContain('Recommendation is required');
  expect(document.querySelector('[aria-label="Confirm generated signature"]').disabled).toBe(true);
  expect(button('Preview PDF')).toBeFalsy();
  expect(document.querySelector('[aria-label="Complaints"]').value).toBe('Full history');
  expect(button('Confirm').disabled).toBe(true);
  await fill('Recommendation', 'Synthetic clinician-confirmed statement');
  await refresh();
  expect(document.body.textContent).toContain('Fits on one page');
  const confirmation = document.querySelector('[aria-label="Confirm generated signature"]');
  await click(confirmation);
  mocks.preview.mockResolvedValueOnce({ ...result, layout: 'overflow', pdf: null });
  await fill('Complaints', 'Too long');
  expect(confirmation.checked).toBe(false);
  expect(button('Confirm').disabled).toBe(true);
  await refresh();
  expect(document.body.textContent).toContain('Exceeds one page');
  await submit();
  expect(mocks.finalize).not.toHaveBeenCalled();
  mocks.preview.mockResolvedValueOnce({ ...result, layout: 'compact' });
  await fill('Complaints', 'Shorter history');
  await refresh();
  expect(document.body.textContent).toContain('Compact formatting');
  await click(confirmation); await submit();
  expect(mocks.finalize).toHaveBeenCalledWith(row.id, { expectedRevision: 2, statement: 'Synthetic clinician-confirmed statement', signedAcknowledged: true, previewKey: 'reviewed', letterEdits: { complaints: 'Shorter history' } });
});

test('verified lab results stay read-only and remarks refresh the page count before signing', async () => {
  const { default: Queue } = await import('../frontend-web/src/components/records/RecordRequestQueue.jsx');
  mocks.load.mockResolvedValue([{ ...row, type: 'Lab Report', status: 'Awaiting Doctor Approval', revision: 2,
    draftSource: { id: 'verified-report' }, draftFileUrl: '/api/v1/upload/draft.pdf' }]);
  const result = { fields: {}, layout: 'multiple', pageCount: 2, previewKey: 'first', pdf: 'JVBERg==' };
  mocks.preview.mockResolvedValueOnce(result).mockResolvedValueOnce({ ...result, pageCount: 3, previewKey: 'updated' });
  await render(Queue, { doctor: true }); await click(button('Sign generated draft'));
  const refresh = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 650)); });
  await refresh();
  expect(document.body.textContent).toContain('2 pages');
  expect(document.querySelectorAll('[role="dialog"] textarea')).toHaveLength(1);
  const confirmation = document.querySelector('[aria-label="Confirm generated signature"]');
  await click(confirmation);
  await fill('Remarks', 'Reviewed.');
  expect(confirmation.checked).toBe(false);
  expect(confirmation.disabled).toBe(true);
  await refresh();
  expect(document.body.textContent).toContain('3 pages');
  expect(mocks.preview).toHaveBeenLastCalledWith(row.id, { expectedRevision: 2, statement: 'Reviewed.' });
  await click(confirmation); await submit();
  expect(mocks.finalize).toHaveBeenCalledWith(row.id, { expectedRevision: 2, statement: 'Reviewed.',
    signedAcknowledged: true, previewKey: 'updated' });
});

test('tracking CSV includes human references and protects spreadsheet cells without database keys', async () => {
  const { requestTrackingCsv } = await import('../frontend-web/src/utils/recordRequests.js');
  const csv = requestTrackingCsv([{ ...row, patient: '=synthetic', dueDate: '2026-12-01', tracking: { overdue: true, turnaroundHours: 12 }, history: [{ status: 'Processing', role: 'Secretary', actorName: 'Synthetic Staff', actorId: 'private-actor' }], approval: { doctorName: 'Synthetic Doctor', doctorId: 'private-doctor' } }]);
  expect(csv).toContain("'=synthetic"); expect(csv).toContain('Synthetic Staff'); expect(csv).toContain('Synthetic Doctor');
  for (const key of ['internal-request-key', 'internal-patient-key', 'private-actor', 'private-doctor']) expect(csv).not.toContain(key);
});


test('processing shows one next step and keeps alternative and destructive actions in a keyboard-accessible menu', async () => {
  mocks.load.mockResolvedValue([{ ...row, status: 'Processing', revision: 1 }]);
  await render(SecretaryRequests);
  expect(button('Generate from records')).toBeTruthy();
  expect(button('Prepare document')).toBeUndefined(); expect(button('Decline')).toBeUndefined();
  const more = button('More'); expect(more.getAttribute('aria-expanded')).toBe('false');
  await click(more);
  const menu = document.querySelector('[role="menu"]');
  expect(more.getAttribute('aria-expanded')).toBe('true');
  expect(document.activeElement).toBe(button('Set target date'));
  await act(async () => menu.dispatchEvent(new KeyboardEvent('keydown', { key: 'End', bubbles: true })));
  expect(document.activeElement).toBe(button('Decline'));
  await act(async () => menu.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })));
  expect(document.querySelector('[role="menu"]')).toBeNull(); expect(document.activeElement).toBe(more);
  expect(mocks.action).not.toHaveBeenCalled();
});

test('released document download is directly available and closed requests have no management menu', async () => {
  mocks.load.mockResolvedValue([{ ...row, status: 'Released', fileUrl: '/api/v1/upload/released.pdf', tracking: { turnaroundHours: 0.25 } }]);
  await render(SecretaryRequests); expect(host.textContent).toContain('15 min');
  expect(button('More')).toBeUndefined(); await click(button('Download'));
  expect(mocks.document).toHaveBeenCalledWith('/api/v1/upload/released.pdf');
  expect(mocks.action).not.toHaveBeenCalled();
});

test('ready-for-release next step preserves revision and updates the queue', async () => {
  mocks.load.mockResolvedValue([{ ...row, status: 'Approved', finalFileUrl: '/api/v1/upload/final.pdf', revision: 5 }]);
  mocks.action.mockResolvedValue({ request: { ...row, status: 'Released', fileUrl: '/api/v1/upload/final.pdf', revision: 6 } });
  await render(SecretaryRequests); await click(button('Release to Patient'));
  expect(mocks.action).toHaveBeenCalledWith(row.id, { action: 'release', expectedRevision: 5 });
  expect(button('Release to Patient')).toBeUndefined(); expect(button('Download')).toBeTruthy();
});

test('unavailable reviewer recovery reopens preparation with a reason and current revision', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Medical Certificate', status: 'Awaiting Doctor Approval', assignedDoctorId: 'old-doctor', revision: 4 }]);
  mocks.action.mockResolvedValue({ request: { ...row, type: 'Medical Certificate', status: 'Processing', assignedDoctorId: null, revision: 5 } });
  await render(SecretaryRequests); await click(button('More')); await click(button('Reviewer unavailable'));
  expect(document.querySelector('[aria-label="Action reason"]').required).toBe(true);
  await fill('Action reason', 'Reviewer account deactivated'); await submit();
  expect(mocks.action).toHaveBeenCalledWith(row.id, { action: 'reopen', expectedRevision: 4, reason: 'Reviewer account deactivated' });
  expect(host.textContent).toContain('In progress');
});

test('unavailable approved document recovery requires a reason and preserves revision', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Medical Certificate', status: 'Approved', approval: { doctorName: 'Synthetic Doctor' }, finalFileUrl: '/api/v1/upload/missing.pdf', revision: 6 }]);
  mocks.action.mockResolvedValue({ request: { ...row, type: 'Medical Certificate', status: 'Processing', approval: null, finalFileUrl: null, revision: 7 } });
  await render(SecretaryRequests); await click(button('More')); await click(button('Recover unavailable document'));
  expect(document.querySelector('[aria-label="Action reason"]').required).toBe(true);
  await fill('Action reason', 'Signed file is missing'); await submit();
  expect(mocks.action).toHaveBeenCalledWith(row.id, { action: 'recover', expectedRevision: 6, reason: 'Signed file is missing' });
  expect(button('Release to Patient')).toBeUndefined();
  expect(button('Generate from records')).toBeTruthy();
});


test('request queue loads continuations and resets to the first page after a status change', async () => {
  mocks.pages.mockResolvedValueOnce({items:[row],hasMore:true,nextCursor:'synthetic-next'})
    .mockResolvedValueOnce({items:[{...row,id:'second',patient:'Second synthetic'}],hasMore:false,nextCursor:null})
    .mockResolvedValueOnce({items:[],hasMore:false,nextCursor:null});
  await render(SecretaryRequests);
  expect(host.textContent).toContain('More records remain');
  await click(button('Load more requests'));
  expect(mocks.pages.mock.calls[1][0].cursor).toBe('synthetic-next');
  expect(host.textContent).toContain('Second synthetic');
  await fill('Filter request status','Released');
  expect(mocks.pages.mock.calls[2][0]).toMatchObject({cursor:null,status:'Released'});
  expect(host.textContent).not.toContain('Second synthetic');
});

const labs = [
  { id: 'lab-old', type: 'lab', date: '2026-10-02', label: 'Laboratory report', tests: ['Total cholesterol', 'HDL'], uploadedBy: 'Clinic', verifiedBy: 'Synthetic Doctor', verifiedAt: '2026-10-03', fileName: 'lipids.pdf', fileUrl: '/api/v1/upload/lipids.pdf' },
  { id: 'lab-new', type: 'lab', date: '2026-11-18', label: 'Laboratory report', tests: ['Hemoglobin', 'WBC'], uploadedBy: 'Patient', verifiedBy: 'Synthetic Doctor', verifiedAt: '2026-11-19', fileName: 'my cbc.pdf', fileUrl: '/api/v1/upload/cbc.pdf' },
];
test('patient can name the exact lab result; records are told apart by test names', async () => {
  mocks.options.mockResolvedValue({ sources: labs.map(({ fileUrl, fileName, uploadedBy, ...rest }) => rest) });
  const created = vi.fn(); await render(RecordRequestModal, { initialType: 'Lab Report', onClose: vi.fn(), onCreated: created });
  expect(mocks.options).toHaveBeenCalledWith('Lab Report', undefined);
  expect(document.body.textContent).toContain('Complete blood count (CBC)');
  expect(document.body.textContent).toContain('Lipid profile');
  expect(document.querySelector('input[name="source-record"][value=""]').checked).toBe(true);
  await pick('lab-new'); await fill('Reason for request', 'Synthetic copy'); await submit();
  expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({ type: 'Lab Report', sourceId: 'lab-new' }));
});
test('choosing a record stays optional and a load failure does not block the request', async () => {
  mocks.options.mockRejectedValue(new Error('Synthetic outage'));
  await render(RecordRequestModal, { initialType: 'Lab Report', onClose: vi.fn(), onCreated: vi.fn() });
  expect(document.body.textContent).toContain('You can still submit');
  await fill('Reason for request', 'Synthetic copy'); await submit();
  expect(mocks.create.mock.calls[0][0]).not.toHaveProperty('sourceId');
});
test('front desk sees the patient-chosen record first and selected, and can open the original', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Lab Report', status: 'Processing', revision: 1, requestedSource: { type: 'lab', id: 'lab-old', date: '2026-10-02' } }]);
  mocks.sources.mockResolvedValue({ sources: [{ ...labs[0], requested: true }, { ...labs[1], requested: false }] });
  await render(SecretaryRequests); await click(button('Generate from records'));
  const dialog = document.querySelector('[role="dialog"]');
  expect(dialog.textContent).toContain('Chosen by patient');
  expect(dialog.textContent).toContain('Uploaded by the patient');
  expect(dialog.textContent).toContain('Verified by Synthetic Doctor on Nov 19, 2026');
  expect(dialog.querySelector('input[value="lab-old"]').checked).toBe(true);
  await click(dialog.querySelector('[aria-label="View original: Complete blood count (CBC)"]'));
  expect(mocks.document).toHaveBeenCalledWith('/api/v1/upload/cbc.pdf');
  expect(dialog.querySelector('input[value="lab-old"]').checked).toBe(true);
  expect(dialog.textContent).toContain('Choose the doctor who will sign');
  await fill('Reviewing doctor', 'doctor-key'); await submit();
  expect(mocks.generate).toHaveBeenCalledWith(row.id, { expectedRevision: 1, sourceType: 'lab', sourceId: 'lab-old', doctorId: 'doctor-key' });
});
test('generation without a chosen record asks for one instead of sending', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Lab Report', status: 'Processing', revision: 1 }]);
  mocks.sources.mockResolvedValue({ sources: labs });
  await render(SecretaryRequests); await click(button('Generate from records')); await submit();
  expect(mocks.generate).not.toHaveBeenCalled();
  expect(document.querySelector('[role="dialog"]').textContent).toContain('Choose the record to generate the draft from.');
  expect(document.querySelector('[role="dialog"] fieldset').disabled).toBe(false);
});
test('a chosen record that is no longer available is explained, not claimed as selected', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Lab Report', status: 'Processing', revision: 1, requestedSource: { type: 'lab', id: 'replaced', date: '2026-10-02' } }]);
  mocks.sources.mockResolvedValue({ sources: labs });
  await render(SecretaryRequests); await click(button('Generate from records'));
  const dialog = document.querySelector('[role="dialog"]');
  expect(dialog.textContent).toContain('no longer available');
  expect(dialog.textContent).not.toContain('It is listed first and selected');
  expect([...dialog.querySelectorAll('input[name="source-record"]')].some(input => input.checked)).toBe(false);
});
test('a record list that fails to load says so instead of claiming there are none', async () => {
  mocks.load.mockResolvedValue([{ ...row, type: 'Lab Report', status: 'Processing', revision: 1 }]);
  mocks.sources.mockRejectedValue(Object.assign(new Error('Synthetic outage'), { status: 503 }));
  await render(SecretaryRequests); await click(button('Generate from records'));
  const dialog = document.querySelector('[role="dialog"]');
  expect(dialog.textContent).toContain('Records could not load');
  expect(dialog.textContent).not.toContain('No eligible records yet');
});

test('patient request history is split into in progress, released and closed, with a type filter and pages', async () => {
  const rows = [
    ...Array.from({ length: 8 }, (_, i) => ({ ...row, id: 'r' + i, type: i % 2 ? 'Lab Report' : 'Medical Certificate', status: 'Released', fileUrl: '/api/v1/upload/x.pdf', date: `2026-11-${String(10 + i).padStart(2, '0')}` })),
    { ...row, id: 'p1', type: 'Lab Report', status: 'Pending Review', date: '2026-11-26' },
    { ...row, id: 'd1', type: 'Referral Letter', status: 'Declined', date: '2026-11-01' }];
  mocks.load.mockResolvedValue(rows);
  await render(PatientRecords);
  const tab = label => [...document.querySelectorAll('[role="tab"]')].find(node => node.textContent.startsWith(label));
  expect(tab('In progress').textContent).toBe('In progress1'); expect(tab('Released').textContent).toBe('Released8'); expect(tab('Closed').textContent).toBe('Closed1');
  await act(async () => tab('Released').click());
  expect(host.textContent).toContain('1-6 of 8');
  await act(async () => button('Next').click()); expect(host.textContent).toContain('7-8 of 8');
  await fill('Document type', 'Lab Report'); expect(tab('Released').textContent).toBe('Released4'); expect(host.textContent).not.toContain('of 4');
});
