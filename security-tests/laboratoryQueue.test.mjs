import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-doctor' }, role: 'Doctor', labs: vi.fn(), patients: vi.fn(), toast: vi.fn(), upload: vi.fn(), save: vi.fn(), quality: vi.fn() }));
vi.mock('../frontend-web/src/utils/photoQuality.js', async original => ({ ...await original(), checkPhotoQuality: mocks.quality }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: mocks.role }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getUploadSecurity:async()=>({data:[]}), getLaboratoryResults: mocks.labs, getPatients: mocks.patients, uploadFile: mocks.upload, uploadLabResult: mocks.save, submitPatientDocument: mocks.save } }));
vi.mock('../frontend-web/src/components/labs/LabDetailsModal', () => ({ default: ({ isOpen, lab, onReviewed }) => isOpen ? React.createElement('section', { 'aria-label': 'Sample report review' }, lab.test, React.createElement('button', { onClick: () => onReviewed({ ...lab, state: 'verified' }) }, 'Confirm sample review')) : null }));
vi.mock('../frontend-web/src/components/labs/SmartLabParserModal', () => ({ default: ({ isOpen, patientId, onSaved }) => isOpen ? React.createElement('section', { 'aria-label': 'Sample document reader' }, patientId ? 'Selected patient confirmed' : 'Choose patient', React.createElement('button', { onClick: () => onSaved({ id: 'new-report', patientId, patient: 'Alex Rivera', state: 'extracted', test: 'Sample extracted panel' }) }, 'Save sample extraction')) : null }));
import Laboratory from '../frontend-web/src/pages/Laboratory.jsx';
import { labQueueRecords, doctorReportWork } from '../frontend-web/src/utils/labQueuePresentation.js';
const reports = () => Array.from({ length: 12 }, (_, i) => ({ id: 'private-report-' + i, sourceCollection: 'laboratory', filename: 'a'.repeat(32) + '_sample-' + i + '.pdf', type: 'pdf', patientId: i === 1 ? null : 'private-patient-' + i, patient: i === 1 ? '' : 'Sample Patient ' + i, test: i % 2 ? 'Lipid Profile' : 'Complete Blood Count', date: '2026-10-' + String(14 - i).padStart(2, '0'), state: i === 0 ? 'verified' : i === 2 ? 'extracted' : i === 3 ? 'submitted' : 'unreviewed-legacy', biomarkers: i % 2 ? [] : [{ value: 3.06, unit: 'K/uL' }, { name: 'Hemoglobin', value: '14.2', unit: 'g/dL' }] }));
const patients = [{ id: 'private-patient-a', name: 'Alex Rivera' }];
let host, root;
function Path() { const location = useLocation(); return React.createElement('p', { id: 'path', 'data-patient': location.state?.patientRecordId }, location.pathname); }
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.quality.mockResolvedValue(null); mocks.user = { uid: 'private-doctor' }; mocks.role = 'Doctor'; mocks.labs.mockResolvedValue(reports()); mocks.patients.mockResolvedValue({ patients, hasMore: false, nextCursor: null }); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.useRealTimers(); });
const render = async (all = true) => { await act(async () => root.render(React.createElement(MemoryRouter, null, React.createElement(Laboratory), React.createElement(Path)))); await act(async () => new Promise(resolve => setTimeout(resolve, 10))); if(all && mocks.role==='Doctor') await click('All documents'); };
const button = name => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => button(name).click());
async function change(label, value) { await act(async () => { const node = host.querySelector(`[aria-label="${label}"]`); const proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, value); node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); }); }
test('queue has formatted dates, named missing observations and no false baseline or internal IDs', async () => { await render(); await click('Result verification'); expect(host.textContent).toContain('Oct 12, 2026'); expect(host.textContent).toContain('Observation name not recorded: 3.06'); expect(host.textContent).toContain('Values not clinically verified'); expect(host.textContent).not.toContain('Baseline'); expect(host.textContent).not.toContain('private-report'); expect(host.textContent).not.toContain('aaaaaaaaaaaaaaaa'); expect(host.querySelectorAll('tbody tr')).toHaveLength(5); });
test('page navigation bounds rows and page size resets to the first page', async () => { await render(); await click('Next report page'); expect(host.querySelectorAll('tbody tr')).toHaveLength(2); expect(host.textContent).toContain('Showing 11–12 of 12'); await change('Reports per page', '20'); expect(host.querySelectorAll('tbody tr')).toHaveLength(12); expect(button('Previous report page').disabled).toBe(true); });
test('summary filters and actual test names filter the loaded queue', async () => { await render(); await change('Review status', 'unassigned'); expect(host.querySelectorAll('tbody tr')).toHaveLength(1); expect(host.textContent).toContain('Assign a patient before review'); expect(button('Open patient chart for Patient assignment required').disabled).toBe(true); await click('Clear queue filters'); await change('Test type', 'Lipid Profile'); expect(host.querySelectorAll('tbody tr')).toHaveLength(6); await change('Review status','verified'); expect(host.querySelectorAll('tbody tr')).toHaveLength(0); expect(host.textContent).toContain('No matching reports'); });
test('search finds later-page observations and clears correctly', async () => { const rows = reports(); rows[11].biomarkers = [{ name: 'Unique observation', value: 'Positive' }]; mocks.labs.mockResolvedValue(rows); await render(); await change('Search laboratory reports', 'Unique observation'); expect(host.querySelectorAll('tbody tr')).toHaveLength(1); expect(host.textContent).not.toContain('Positive'); await click('Result verification'); await change('Search laboratory reports','Unique observation'); expect(host.textContent).toContain('Positive'); await click('Clear laboratory search'); expect(host.querySelectorAll('tbody tr')).toHaveLength(6); });
test('report review updates its existing row and chart action uses the assigned patient', async () => { await render(); await click('Open report: sample-2.pdf for Sample Patient 2'); await click('Confirm sample review'); await change('Review status','verified'); expect(host.querySelectorAll('tbody tr')).toHaveLength(2); await click('Open patient chart for Sample Patient 2'); expect(host.querySelector('#path').textContent).toBe('/dashboard/patients'); expect(host.querySelector('#path').dataset.patient).toBe('private-patient-2'); });
test('manual reading remains available for the selected patient', async () => { await render(); expect(button('Read lab document manually').disabled).toBe(true); await change('Patient for document uploads', patients[0].id); await click('Read lab document manually'); expect(host.querySelector('[aria-label="Sample document reader"]').textContent).toContain('Selected patient confirmed'); await click('Save sample extraction'); expect(host.textContent).toContain('Sample extracted panel'); expect(mocks.toast).toHaveBeenCalledWith('Report saved. Clinical verification is pending.', 'success'); });
test('patient loading failure does not hide report review and offers a separate retry', async () => { mocks.patients.mockRejectedValueOnce(new Error('Unavailable')); await render(); expect(host.textContent).toContain('Patient choices are unavailable'); expect(host.querySelectorAll('tbody tr')).toHaveLength(10); expect(button('Choose files').disabled).toBe(true); await click('Retry patient choices'); await act(async () => new Promise(resolve => setTimeout(resolve, 10))); expect(host.querySelector('[aria-label="Patient for document uploads"]').textContent).toContain('Alex Rivera'); });
test('report read errors are distinct from empty results and refresh failures retain reports', async () => { mocks.labs.mockRejectedValueOnce(new Error('Unavailable')); await render(); expect(host.textContent).toContain('The report queue could not be loaded'); expect(host.textContent).not.toContain('No laboratory reports yet'); await click('Retry report queue'); expect(host.querySelectorAll('tbody tr')).toHaveLength(10); mocks.labs.mockRejectedValueOnce(new Error('Unavailable')); await click('Refresh reports'); expect(host.textContent).toContain('Previously loaded reports remain below'); expect(host.querySelectorAll('tbody tr')).toHaveLength(10); });
test('late previous-account report responses cannot overwrite current account records', async () => { let finish; mocks.labs.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); mocks.user = { uid: 'other-doctor' }; mocks.labs.mockResolvedValue([{ id: 'private-new', test: 'Current account report', state: 'submitted' }]); await render(); await act(async () => finish(reports())); expect(host.textContent).toContain('Current account report'); expect(host.textContent).not.toContain('Sample Patient'); });
test('patient search queries the server by prefix and supports later choices', async () => { await render(); mocks.patients.mockResolvedValueOnce({ patients: [{ id: 'private-taylor', name: 'Taylor Garcia' }], hasMore: true, nextCursor: 'cursor-taylor' }); await change('Find upload patient', 'Taylor'); await act(async () => new Promise(resolve => setTimeout(resolve, 350))); expect(mocks.patients).toHaveBeenLastCalledWith(expect.objectContaining({ paginate: true, pageSize: 20, search: 'Taylor' })); mocks.patients.mockResolvedValueOnce({ patients: [{ id: 'private-taylor-b', name: 'Taylor Reyes' }], hasMore: false }); await click('More patient choices'); await act(async () => new Promise(resolve => setTimeout(resolve, 350))); expect(mocks.patients).toHaveBeenLastCalledWith(expect.objectContaining({ startAfter: 'cursor-taylor' })); expect(host.querySelector('[aria-label="Patient for document uploads"]').textContent).toContain('Taylor Reyes'); });
test('normalization preserves verified state, protects names and does not mark legacy status verified', () => { const rows = labQueueRecords([{ id: 'private-a', patientId: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', patient: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', status: 'verified', biomarkers: [{ value: 0 }, { value: '<p>Negative</p>', name: '<b>Test</b>' }] }]); expect(rows[0]).toMatchObject({ state: 'unreviewed-legacy', patient: 'Patient name unavailable' }); expect(rows[0].observations[0].value).toBe('0'); expect(rows[0].observations[1]).toMatchObject({ name: 'Test', value: 'Negative' }); });
test('doctor uploads queue automatic reading without manual entry', async () => {
  mocks.upload.mockResolvedValueOnce({ url: '/synthetic-only', filename: 'synthetic-file.pdf' });
  mocks.save.mockResolvedValueOnce({ lab: { id: 'private-upload', patientId: patients[0].id, state: 'submitted', processingState: 'queued' } });
  await render();
  expect(button('Choose files').disabled).toBe(true);
  await change('Patient for document uploads', patients[0].id);
  await change('Upload test category', 'Lipid Profile');
  expect(button('Choose files').disabled).toBe(false);
  await act(async () => {
    const picker = host.querySelector('[aria-label="Choose original laboratory files"]');
    Object.defineProperty(picker, 'files', { value: [new File(['synthetic'], 'report.pdf', { type: 'application/pdf' })] });
    picker.dispatchEvent(new Event('change', { bubbles: true }));
  });
  expect(mocks.save).toHaveBeenCalledWith({ patientId: patients[0].id, test: 'Lipid Profile', type: 'pdf', documentCategory: 'laboratory', fileUrl: '/synthetic-only', filename: 'synthetic-file.pdf' });
  expect(host.querySelector('[aria-label="Sample document reader"]')).toBeNull();
  expect(host.textContent).toContain('1 report submitted for automatic reading.');
});
test('original uploads capture the selected patient, block duplicates and do not guess a test category from filename', async () => {
  mocks.role = 'Administrator'; let finish; mocks.upload.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); mocks.save.mockResolvedValue({ lab: { id: 'private-upload', patientId: patients[0].id, patient: 'Alex Rivera', test: 'General Lab Test', state: 'submitted' } });
  await render(); await change('Patient for document uploads', patients[0].id);
  const choose = async () => act(async () => { const picker = host.querySelector('[aria-label="Choose original laboratory files"]'); Object.defineProperty(picker, 'files', { configurable: true, value: [new File(['synthetic'], 'lipid-sample.pdf', { type: 'application/pdf' })] }); picker.dispatchEvent(new Event('change', { bubbles: true })); });
  await choose(); await choose(); expect(mocks.upload).toHaveBeenCalledOnce(); expect(host.querySelector('[aria-label="Patient for document uploads"]').disabled).toBe(true);
  await act(async () => finish({ url: '/synthetic-only', filename: 'synthetic-file.pdf' })); expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ patientId: patients[0].id, documentCategory: 'laboratory' })); expect(mocks.save.mock.calls[0][0]).not.toHaveProperty('biomarkers'); expect(mocks.save.mock.calls[0][0]).not.toHaveProperty('test'); expect(host.textContent).toContain('1 report submitted for automatic reading.');
});
test('unsupported original files are rejected before upload', async () => {
  mocks.role = 'Administrator'; await render(); await change('Patient for document uploads', patients[0].id);
  await act(async () => { const picker = host.querySelector('[aria-label="Choose original laboratory files"]'); Object.defineProperty(picker, 'files', { value: [new File(['synthetic'], 'sample.svg', { type: 'image/svg+xml' })] }); picker.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(mocks.upload).not.toHaveBeenCalled(); expect(mocks.save).not.toHaveBeenCalled(); expect(mocks.toast).toHaveBeenCalledWith('Choose a PDF or supported image up to 15 MB.', 'error');
});
test('StrictMode effect replay accepts the pending initial read and clears the loading state', async () => {
  let finish;
  mocks.labs.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await act(async () => root.render(React.createElement(React.StrictMode, null, React.createElement(MemoryRouter, null, React.createElement(Laboratory)))));
  expect(mocks.labs).toHaveBeenCalledOnce();
  expect(host.textContent).toContain('Loading reports...');
  await act(async () => finish(reports()));
  expect(host.textContent).not.toContain('Loading reports...');
  expect(host.querySelectorAll('tbody tr')).toHaveLength(10);
  expect(button('Awaiting doctor').getAttribute('aria-pressed')).toBe('true');
  expect(button('Refresh reports').disabled).toBe(false);
});
test('StrictMode initial failure exits loading and retry can recover', async () => {
  let reject;
  mocks.labs.mockImplementationOnce(() => new Promise((_, fail) => { reject = fail; }));
  await act(async () => root.render(React.createElement(React.StrictMode, null, React.createElement(MemoryRouter, null, React.createElement(Laboratory)))));
  await act(async () => reject(new Error('Unavailable')));
  expect(host.textContent).not.toContain('Loading reports...');
  expect(host.textContent).toContain('The report queue could not be loaded.');
  await click('Retry report queue');
  expect(host.querySelectorAll('tbody tr')).toHaveLength(10);
});


test('doctor default separates original document review from optional result verification', async () => {
  const original={id:'synthetic-a',patientId:'synthetic-patient',patient:'Alex Rivera',filename:'blood-count.pdf',fileUrl:'/synthetic',documentCategory:'laboratory',uploaderRole:'Patient',state:'extracted',processingState:'extracted',biomarkers:[{name:'Synthetic glucose',value:95,unit:'mg/dL'}]};
  mocks.labs.mockResolvedValue([original,{...original,id:'synthetic-b',filename:'reviewed.pdf',documentReviewState:'reviewed'},{...original,id:'synthetic-c',filename:'replacement.pdf',documentReviewState:'replacement-requested'},{...original,id:'synthetic-d',filename:'replaced.pdf',replacedBy:'synthetic-e'},{...original,id:'synthetic-e',filename:'verified.pdf',state:'verified'},{...original,id:'synthetic-f',filename:'reading.pdf',biomarkers:[],processingState:'reading'}]);
  await render(false);
  expect(button('Awaiting doctor').getAttribute('aria-pressed')).toBe('true');
  expect(host.querySelectorAll('tbody tr')).toHaveLength(2);
  expect(host.textContent).toContain('Patient upload');expect(host.textContent).toContain('Intake not yet checked');expect(host.textContent).toContain('Reading document');
  expect(host.textContent).not.toContain('Synthetic glucose: 95');
  expect(button('Add or read a lab report')).toBeUndefined();
  expect(host.querySelector('details[aria-label="Add laboratory report"]').open).toBe(false);
  await click('Reviewed');expect(host.querySelectorAll('tbody tr')).toHaveLength(2);expect(host.textContent).not.toContain('Synthetic glucose: 95');
  await click('Result verification');expect(host.querySelectorAll('tbody tr')).toHaveLength(2);expect(host.textContent).toContain('Synthetic glucose: 95');
  await click('Awaiting replacement');expect(host.querySelectorAll('tbody tr')).toHaveLength(1);
  await click('All documents');expect(host.querySelectorAll('tbody tr')).toHaveLength(6);
});

test('worklist rules preserve doctor review independently of processing and secretary intake', () => {
  const row={id:'synthetic',state:'extracted',filename:'report.pdf',biomarkers:[{name:'Synthetic',value:1}],documentCategory:'laboratory'};
  expect(doctorReportWork({...row,intakeState:'pending',processingState:'reading'})).toMatchObject({awaitingDoctor:true,needsVerification:false});
  expect(doctorReportWork({...row,documentReviewState:'reviewed'})).toMatchObject({awaitingDoctor:false,reviewed:true,needsVerification:true});
  expect(doctorReportWork({...row,documentReviewState:'replacement-requested'})).toMatchObject({awaitingDoctor:false,awaitingReplacement:true,needsVerification:false});
  expect(doctorReportWork({...row,replacedBy:'newer'})).toMatchObject({awaitingDoctor:false,reviewed:false,needsVerification:false});
  expect(doctorReportWork({...row,sourceCollection:'laboratories'}).needsVerification).toBe(false);
  expect(doctorReportWork({...row,documentCategory:'imaging'}).needsVerification).toBe(false);
});

test('processing refresh picks up new drafts and pauses while a report is open', async () => {
  vi.useFakeTimers();const row={id:'synthetic',patientId:'patient',patient:'Alex Rivera',test:'Synthetic panel',filename:'report.pdf',state:'submitted',processingState:'reading'};
  mocks.labs.mockResolvedValue([row]);
  await act(async()=>root.render(React.createElement(MemoryRouter,null,React.createElement(Laboratory))));
  await act(async()=>vi.advanceTimersByTimeAsync(20));
  expect(mocks.labs).toHaveBeenCalledOnce();
  await act(async()=>vi.advanceTimersByTimeAsync(15000));expect(mocks.labs).toHaveBeenCalledTimes(2);
  await click('Open report: report.pdf for Alex Rivera');
  await act(async()=>vi.advanceTimersByTimeAsync(30000));expect(mocks.labs).toHaveBeenCalledTimes(2);
});

test('a blurry photo pauses the batch upload until the doctor cancels or uploads anyway', async () => {
  mocks.quality.mockImplementation(async file => file.name === 'blurry.jpg' ? { problems: [{ code: 'blurry', message: 'The photo looks blurry. Choose a sharper photo of the report.' }] } : null);
  mocks.upload.mockResolvedValue({ url: '/synthetic-only', filename: 'synthetic-file.jpg' });
  mocks.save.mockResolvedValue({ lab: { id: 'private-upload', patientId: patients[0].id, state: 'submitted', processingState: 'queued' } });
  await render(); await change('Patient for document uploads', patients[0].id);
  const pick = () => act(async () => { const picker = host.querySelector('[aria-label="Choose original laboratory files"]'); Object.defineProperty(picker, 'files', { configurable: true, value: [new File(['a'], 'blurry.jpg', { type: 'image/jpeg' }), new File(['b'], 'report.pdf', { type: 'application/pdf' })] }); picker.dispatchEvent(new Event('change', { bubbles: true })); });
  await pick();
  expect(mocks.upload).not.toHaveBeenCalled();
  expect(host.querySelector('[aria-label="Photo quality warning"]').textContent).toContain('blurry.jpg may be hard to read');
  await click('Cancel and choose other files');
  expect(host.querySelector('[aria-label="Photo quality warning"]')).toBeNull();
  expect(mocks.upload).not.toHaveBeenCalled();
  await pick();
  await click('Upload all 2 files anyway');
  expect(mocks.upload).toHaveBeenCalledTimes(2);
  expect(host.textContent).toContain('2 reports submitted for automatic reading.');
});
