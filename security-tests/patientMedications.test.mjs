import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-patient-a' }, read: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getMedications: mocks.read } }));
import PatientMedications from '../frontend-web/src/pages/patient/PatientMedications.jsx';
const medication = (changes = {}) => ({ id: 'private-medication', name: 'Synthetic medicine', dosage: 'Recorded dose',
  frequency: 'Recorded frequency', duration: 'Recorded duration', sig: 'Recorded instructions', status: 'Active',
  prescribedBy: 'Dr. Sample Prescriber', doctorId: 'private-doctor', startDate: '2026-10-12', ...changes });
let host, root;
function Path() { return React.createElement('p', { id: 'path' }, useLocation().pathname); }
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.clearAllMocks(); mocks.user = { uid: 'private-patient-a' }; mocks.read.mockResolvedValue([medication()]);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });
const render = () => act(async () => root.render(React.createElement(MemoryRouter, { initialEntries: ['/patient/medications'] }, React.createElement(PatientMedications), React.createElement(Path))));
const button = name => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => button(name).click());
const cards = () => [...host.querySelectorAll('article')];
async function change(selector, value) {
  await act(async () => {
    const node = host.querySelector(selector);
    const proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, value);
    node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  });
}

test('prescription fields render exactly as recorded with a single doctor prefix', async () => {
  await render();
  expect(cards()).toHaveLength(1);
  for (const text of ['Synthetic medicine','Recorded dose','Recorded frequency','Recorded duration','Recorded instructions','Dr. Sample Prescriber','Oct 12, 2026']) expect(cards()[0].textContent).toContain(text);
  expect(host.textContent).not.toContain('Dr. Dr.');
  expect(host.textContent).not.toContain('private-medication');
  expect(host.textContent).not.toContain('private-doctor');
  expect(host.textContent).not.toContain('Recorded refill date');
});

test('missing values are explicit, and an elapsed fixed course is labelled finished', async () => {
  mocks.read.mockResolvedValue([medication({ name: '', dosage: null, frequency: null, duration: null, sig: null,
    startDate: null, status: null, prescribedBy: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', doctorId: 'sAJteNsRp0ZHRWcagdBqw0TRJri2' }),
    medication({ id: 'old', name: 'Older record', startDate: '2000-01-01', duration: '1 day' })]);
  await render();
  expect(cards()[1].textContent).toContain('Medication name not recorded');
  expect(cards()[1].textContent).toContain('Status not recorded');
  expect(cards()[1].textContent).toContain('Date not recorded');
  expect(cards()[1].textContent).toContain('Clinician not recorded');
  expect(host.textContent).not.toContain('sAJteNsRp0ZHRWcagdBqw0TRJri2');
  expect(cards()[0].textContent).toContain('Course finished');
});

test('only an explicitly recorded refill date and quantity are displayed', async () => {
  mocks.read.mockResolvedValue([medication({ refillDate: '2026-11-05', quantity: 20 })]); await render();
  expect(cards()[0].textContent).toContain('Recorded refill date'); expect(cards()[0].textContent).toContain('Nov 5, 2026');
  expect(cards()[0].textContent).toContain('Prescribed quantity'); expect(cards()[0].textContent).toContain('20');
});

test('search, recorded-status filters and six-record pagination work together', async () => {
  mocks.read.mockResolvedValue(Array.from({ length: 8 }, (_, i) => medication({ id: 'm-' + i, name: i === 7 ? 'Target medicine' : 'Medicine ' + i,
    startDate: '2026-10-' + String(20 - i).padStart(2, '0'), status: i === 7 ? 'Discontinued' : 'Active' })));
  await render(); expect(cards()).toHaveLength(6);
  await click('Next medication page'); expect(cards()).toHaveLength(2);
  await change('input[type="search"]','Target'); expect(cards()).toHaveLength(1);
  await change('select','active'); expect(host.textContent).toContain('No matching medications');
  await click('Clear filters'); expect(cards()).toHaveLength(6);
  await change('select','discontinued'); expect(cards()).toHaveLength(1); expect(cards()[0].textContent).toContain('Target medicine');
});

test('completed and discontinued records retain recorded clinic status notes', async () => {
  mocks.read.mockResolvedValue([medication({ status: 'Discontinued', reconciliationReason: 'Recorded clinic reconciliation' })]);
  await render(); expect(cards()[0].textContent).toContain('Discontinued'); expect(cards()[0].textContent).toContain('Recorded clinic reconciliation');
  expect(host.querySelector('[aria-label="Medication summary"]').textContent).toContain('Previous prescriptions1');
});

test('empty state is actionable and routes to the existing doctor orders page', async () => {
  mocks.read.mockResolvedValue([]); await render(); expect(host.textContent).toContain('No prescriptions recorded yet');
  await click("View doctor's orders"); expect(host.querySelector('#path').textContent).toBe('/patient/orders');
});

test('initial loading and errors are distinct from a true empty medication list', async () => {
  let rejectRead; mocks.read.mockImplementationOnce(() => new Promise((resolve, reject) => { rejectRead = reject; }));
  await render(); expect(host.querySelector('[role="status"]')).not.toBeNull();
  expect(host.textContent).not.toContain('No prescriptions recorded yet');
  await act(async () => rejectRead(new Error('Unavailable')));
  expect(host.querySelector('[role="alert"]').textContent).toContain('could not be loaded');
  expect(host.textContent).not.toContain('No prescriptions recorded yet');
  await click('Retry medications'); expect(cards()).toHaveLength(1);
});

test('a failed refresh preserves previously loaded records with an explicit notice', async () => {
  await render(); mocks.read.mockRejectedValueOnce(new Error('Unavailable')); await click('Refresh medications');
  expect(cards()).toHaveLength(1); expect(host.querySelector('[role="alert"]').textContent).toContain('Previously loaded records');
});

test('HTML in medicine fields is shown safely as text', async () => {
  mocks.read.mockResolvedValue([medication({ name: '<b>Recorded medicine</b><script>badCode()</script>',
    sig: '<p>First instruction</p><p>Second instruction</p><img src=x onerror=alert(1)>' })]);
  await render(); expect(cards()[0].textContent).toContain('Recorded medicine');
  expect(cards()[0].textContent).toContain('First instruction\nSecond instruction');
  expect(host.textContent).not.toContain('badCode'); expect(host.querySelector('img,script,[onerror]')).toBeNull();
});

test('refresh receives a newly issued prescription and recorded status changes', async () => {
  mocks.read.mockResolvedValueOnce([]); await render(); await click('Refresh medications'); expect(cards()).toHaveLength(1);
  mocks.read.mockResolvedValueOnce([medication({ status: 'Completed' })]); await click('Refresh medications');
  expect(cards()[0].textContent).toContain('Completed'); expect(mocks.read).toHaveBeenLastCalledWith('private-patient-a');
});

test('account changes ignore delayed medication reads for the previous patient', async () => {
  let finish; mocks.read.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await render(); mocks.user = { uid: 'private-patient-b' }; mocks.read.mockResolvedValue([medication({ name: 'Current patient medicine' })]); await render();
  await act(async () => finish([medication({ name: 'Previous patient medicine' })]));
  expect(host.textContent).toContain('Current patient medicine'); expect(host.textContent).not.toContain('Previous patient medicine');
  expect(mocks.read).toHaveBeenLastCalledWith('private-patient-b');
});

test('returning to the visible page refreshes once after thirty seconds', async () => {
  await render(); vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 31000);
  await act(async () => { window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('focus')); });
  expect(mocks.read).toHaveBeenCalledTimes(2);
});
