import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, Routes, Route, useLocation } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-patient-a' }, orders: vi.fn(), visits: vi.fn(), view: vi.fn(), location: null }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getOrders: mocks.orders, getConsultations: mocks.visits, viewDocument: mocks.view } }));
vi.mock('../frontend-web/src/components/labs/UploadLabModal', () => ({ default: ({ order, onClose, onSuccess }) => React.createElement('div', { role: 'dialog' },
  React.createElement('p', null, order.details), React.createElement('button', { onClick: () => { onSuccess({ ...order, resultUrl: '/submitted', resultId: 'private-result', status: 'submitted' }); onClose(); } }, 'Submit synthetic lab')) }));
import PatientOrders from '../frontend-web/src/pages/patient/PatientOrders.jsx';
import PatientHistory from '../frontend-web/src/pages/patient/PatientHistory.jsx';
import { patientOrderGroups, labPresentation } from '../frontend-web/src/utils/patientOrders';
const visit = (changes = {}) => ({ id: 'visit-a', date: '2026-10-12', status: 'Finalized', doctorName: 'Dr. Sample Reviewer',
  finalDiagnosis: 'Recorded diagnosis', soap: { assessment: 'Recorded assessment', plan: 'Recorded instructions' }, ...changes });
const rx = (changes = {}) => ({ id: 'private-rx', consultationId: 'visit-a', type: 'Prescription', status: 'Active', date: '2026-10-12',
  pdfUrl: '/original-rx', medications: [{ name: 'Synthetic medicine', dosage: 'Recorded dosage', frequency: 'Recorded frequency', duration: 'Recorded duration', sig: 'Recorded directions' }], ...changes });
const lab = (changes = {}) => ({ id: 'private-lab', consultationId: 'visit-a', type: 'Laboratory Request', details: 'Synthetic CBC', status: 'pending', date: '2026-10-12', ...changes });
let host, root;
function Path() { mocks.location = useLocation(); return React.createElement('p', { id: 'path' }, mocks.location.pathname); }
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.clearAllMocks(); mocks.user = { uid: 'private-patient-a' }; mocks.orders.mockResolvedValue([rx(), lab()]); mocks.visits.mockResolvedValue([visit()]); mocks.view.mockResolvedValue();
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });
const render = () => act(async () => root.render(React.createElement(MemoryRouter, { initialEntries: ['/patient/orders'] }, React.createElement(PatientOrders), React.createElement(Path))));
const findButton = name => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => findButton(name).click());
async function change(selector, value) {
  await act(async () => {
    const node = host.querySelector(selector), proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, value);
    node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  });
}

test('all linked prescriptions and original documents appear, without fabricated letterheads', async () => {
  mocks.orders.mockResolvedValue([rx(), rx({ id: 'second-rx', pdfUrl: '/second-rx', medications: [{ name: 'Second medicine' }] }), lab()]);
  await render();
  for (const value of ['Synthetic medicine','Second medicine','Recorded dosage','Recorded frequency','Recorded duration','Recorded directions','Dr. Sample Reviewer']) expect(host.textContent).toContain(value);
  expect(host.textContent).not.toContain('private-rx'); expect(host.textContent).not.toContain('Dr. Dr.'); expect(host.textContent).not.toContain('123 Medical Center');
  const buttons = [...host.querySelectorAll('button')].filter(node => node.textContent.includes('Open prescription PDF'));
  expect(buttons).toHaveLength(2); await act(async () => buttons[1].click()); expect(mocks.view).toHaveBeenCalledWith('/second-rx');
});
test('visit grouping is by consultation link, never by the same doctor and date', () => {
  const groups = patientOrderGroups([rx({ consultationId: 'visit-b' }), lab({ consultationId: null }), lab({ id: 'second-unlinked', consultationId: null })], [visit(), visit({ id: 'visit-b' })]);
  expect(groups).toHaveLength(3); expect(groups.find(row => row.key === 'visit-visit-a')).toBeUndefined();
  expect(groups.find(row => row.key === 'visit-visit-b').orders).toHaveLength(1);
});
test('draft assessments are excluded, HTML is safely rendered, identifiers are not clinician labels', async () => {
  mocks.visits.mockResolvedValue([visit({ doctorName: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', soap: { assessment: '<p>Safe assessment</p><script>badCode()</script>', plan: '<img src=x onerror=alert(1)>Safe plan' } }), visit({ id: 'draft', status: 'Draft', finalDiagnosis: 'Unpublished finding' })]);
  await render(); expect(host.textContent).not.toContain('Safe assessment'); expect(host.textContent).toContain('Clinician not recorded');
  for (const value of ['badCode','Unpublished finding','sAJteNsRp0ZHRWcagdBqw0TRJri2']) expect(host.textContent).not.toContain(value);
  expect(host.querySelector('img,script,[onerror]')).toBeNull();
});
test('lab file submission is pending review, completed is reviewed, cancelled cannot upload', () => {
  expect(labPresentation(lab({ resultUrl: '/file' }))).toMatchObject({ label: 'Submitted for review', canUpload: false });
  expect(labPresentation(lab({ status: 'submitted' }))).toMatchObject({ label: 'Submitted for review', canUpload: false });
  expect(labPresentation(lab({ status: 'completed' }))).toMatchObject({ label: 'Reviewed by clinic', canUpload: false });
  expect(labPresentation(lab({ status: 'cancelled' }))).toMatchObject({ label: 'Cancelled', canUpload: false });
});
test('upload updates the matching order and prevents a second upload', async () => {
  await render(); await click('Upload lab result'); expect(host.querySelector('[role="dialog"]')).not.toBeNull();
  await click('Submit synthetic lab'); expect(host.querySelector('[role="dialog"]')).toBeNull();
  expect(host.textContent).toContain('Submitted for review'); expect(host.textContent).not.toContain('Result Ready');
  expect(findButton('Upload lab result')).toBeUndefined(); await click('View submitted result'); expect(mocks.view).toHaveBeenCalledWith('/submitted');
});
test('partial API failure preserves available orders without claiming an empty record', async () => {
  mocks.visits.mockRejectedValueOnce(new Error('Unavailable')); await render();
  expect(host.textContent).toContain('Synthetic medicine'); expect(host.querySelector('[role="alert"]').textContent).toContain('Visit details could not be refreshed');
  expect(host.textContent).not.toContain("No doctor's orders yet"); await click('Retry loading orders'); expect(findButton('View visit details')).toBeTruthy();
});
test('initial errors and refresh errors retain distinct loading and previous-record states', async () => {
  let finish; mocks.orders.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render();
  expect(host.textContent).toContain('Loading your prescriptions'); await act(async () => finish([rx(), lab()]));
  mocks.orders.mockRejectedValueOnce(new Error('Unavailable')); mocks.visits.mockRejectedValueOnce(new Error('Unavailable')); await click('Refresh orders');
  expect(host.textContent).toContain('Synthetic medicine'); expect(host.querySelector('[role="alert"]').textContent).toContain('out of date');
});
test('true empty state leads to appointments; medication shortcut uses the existing route', async () => {
  mocks.orders.mockResolvedValue([]); mocks.visits.mockResolvedValue([]); await render(); expect(host.textContent).toContain("No doctor's orders yet");
  await click('View visit history'); expect(host.querySelector('#path').textContent).toBe('/patient/history');
  await click('My medications'); expect(host.querySelector('#path').textContent).toBe('/patient/medications');
});
test('search, type filters, and five-record paging retain complete matching visit context', async () => {
  mocks.visits.mockResolvedValue(Array.from({ length: 7 }, (_, i) => visit({ id: 'v' + i, date: '2026-10-' + String(20-i).padStart(2,'0'), finalDiagnosis: 'Diagnosis ' + i })));
  mocks.orders.mockResolvedValue([...Array.from({length:7}, (_, i) => rx({id:'rx-'+i, consultationId:'v'+i, medications:[{name: i === 6 ? 'Target medicine' : 'Medicine '+i}]})), lab({ consultationId: 'v6' })]);
  await render(); expect(host.querySelectorAll('[data-order-group]')).toHaveLength(5);
  await click('Next order page'); expect(host.querySelectorAll('[data-order-group]')).toHaveLength(2);
  await change('input[type="search"]', 'Target'); expect(host.querySelectorAll('[data-order-group]')).toHaveLength(1); expect(host.textContent).toContain('Synthetic CBC');
  await change('select', 'other'); expect(host.textContent).toContain('No matching records'); await click('Clear filters'); expect(host.querySelectorAll('[data-order-group]')).toHaveLength(5);
});
test('late responses from the previous account cannot replace the new patient record', async () => {
  let finish; mocks.orders.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render();
  mocks.user = { uid: 'private-patient-b' }; mocks.orders.mockResolvedValue([rx({ medications: [{ name: 'Current patient record' }] })]); await render();
  await act(async () => finish([rx({ medications: [{ name: 'Previous patient record' }] })]));
  expect(host.textContent).toContain('Current patient record'); expect(host.textContent).not.toContain('Previous patient record');
  expect(mocks.visits).toHaveBeenLastCalledWith('private-patient-b');
});
test('document failures show an inline error and do not fabricate a prescription PDF', async () => {
  await render(); mocks.view.mockRejectedValueOnce(new Error('Unavailable')); await click('Open prescription PDF');
  expect(host.querySelector('[role="alert"]').textContent).toContain('document could not be opened');
});

test('a delayed refresh cannot erase a newly submitted laboratory file', async () => {
  await render(); let finish;
  mocks.orders.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await click('Refresh orders'); await click('Upload lab result'); await click('Submit synthetic lab');
  await act(async () => finish([rx(), lab()]));
  expect(host.textContent).toContain('Submitted for review'); expect(findButton('Upload lab result')).toBeUndefined();
});

test('focus refresh is throttled and is suspended while choosing a laboratory file', async () => {
  await render(); await click('Upload lab result'); vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 31000);
  await act(async () => window.dispatchEvent(new Event('focus'))); expect(mocks.orders).toHaveBeenCalledTimes(1);
  await click('Submit synthetic lab');
  await act(async () => { window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('focus')); });
  expect(mocks.orders).toHaveBeenCalledTimes(2);
});

test('orders do not duplicate diagnosis, clinical notes, updates, or visits without an issued order', async () => {
  mocks.visits.mockResolvedValue([visit({addenda:[{text:'Clinical update in history'}]}),visit({id:'notes-only',finalDiagnosis:'Notes-only visit'})]);
  await render(); expect(host.querySelectorAll('[data-order-group]')).toHaveLength(1);
  for (const text of ['Recorded diagnosis','Recorded assessment','Recorded instructions','Clinical update in history','Notes-only visit']) expect(host.textContent).not.toContain(text);
  await change('input[type="search"]','Recorded assessment'); expect(host.textContent).toContain('No matching records');
});

test('view visit details selects the exact visit on a later history page without exposing identifiers in the URL', async () => {
  const visits = Array.from({length:8}, (_, i) => visit({id:'private-visit-'+i, date:'2026-10-'+String(20-i).padStart(2,'0'),finalDiagnosis:'Visit diagnosis '+i}));
  mocks.visits.mockResolvedValue(visits);
  mocks.orders.mockResolvedValue([rx({consultationId:'private-visit-7'})]);
  await act(async () => root.render(React.createElement(MemoryRouter, {initialEntries:['/patient/orders']},
    React.createElement(Routes,null,React.createElement(Route,{path:'/patient/orders',element:React.createElement(PatientOrders)}),React.createElement(Route,{path:'/patient/history',element:React.createElement(PatientHistory)})),React.createElement(Path))));
  await click('View visit details');
  expect(mocks.location.pathname).toBe('/patient/history'); expect(mocks.location.search).toBe(''); expect(mocks.location.hash).toBe('');
  expect(mocks.location.state).toEqual({visitKey:'private-visit-7',visitOwner:'private-patient-a'});
  const openVisit = host.querySelector('[data-visit-record][open]'); expect(openVisit.textContent).toContain('Visit diagnosis 7'); expect(openVisit.textContent).toContain("Selected visit from Doctor's Orders");
  expect(host.textContent).toContain('Showing 6'); expect(host.textContent).not.toContain('private-visit-7');
  expect(host.querySelector('[data-care-note="assessment"]')).not.toBeNull();
  await click('Show all visits'); expect(host.textContent).toContain('Visit diagnosis 0');
});

test('an order without a resolved consultation does not invent a matching visit link', async () => {
  mocks.visits.mockResolvedValue([]); await render();
  expect(host.textContent).toContain('Synthetic medicine'); expect(findButton('View visit details')).toBeUndefined();
});
