import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-doctor-a' }, read: vi.fn(), profile: vi.fn(), update: vi.fn(), toast: vi.fn(), record: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getPatients: mocks.read, getPatient: mocks.profile, updatePatient: mocks.update } }));
vi.mock('../frontend-web/src/components/patients/MedicalRecordDrawer', () => ({ default: ({ patient, onClose }) => { mocks.record(patient); return React.createElement('div', { role: 'dialog' }, patient.name, React.createElement('button', { onClick: onClose }, 'Close record')); } }));
vi.mock('../frontend-web/src/components/patients/NewPatientModal', () => ({ default: ({ isOpen, onPatientCreated }) => isOpen ? React.createElement('button', { onClick: () => onPatientCreated({ id: 'fabricated-patient', name: 'Unconfirmed result' }) }, 'Finish sample registration') : null }));
import PatientRecord from '../frontend-web/src/pages/PatientRecord.jsx';
const a = { id: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', name: 'Alex Rivera', status: 'Active', gender: 'male', ageProvenance: 'unknown', lastVisit: '2026-06-10T21:19:14.123401', contactNumber: '0900 000 0000', activeProblems: ['Recorded condition'] };
const b = { id: 'private-b', name: 'Jamie Cruz', status: 'Critical', lastVisit: 'Never' };
const page = (patients = [a], hasMore = true) => ({ patients, hasMore, nextCursor: hasMore ? a.id : null });
let host, root;
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.user = { uid: 'private-doctor-a' }; mocks.read.mockImplementation(async params => params.startAfter ? page([b], false) : page()); mocks.update.mockResolvedValue({}); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = (state = null) => act(async () => root.render(React.createElement(MemoryRouter, {
  initialEntries: [{pathname: '/dashboard/patients', state}],
}, React.createElement(PatientRecord))));
const button = name => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => button(name).click());
async function change(label, text) { await act(async () => { const node = host.querySelector(`[aria-label="${label}"]`); const proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, text); node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); }); }
test('directory shows human dates, normalized demographics and clear actions without internal keys or sync jargon', async () => {
  await render(); expect(mocks.read).toHaveBeenCalledWith(expect.objectContaining({ paginate: true, pageSize: 20, status: 'All' }));
  expect(host.textContent).toContain('Jun 10, 2026'); expect(host.textContent).toContain('Age not confirmed'); expect(host.textContent).toContain('Male'); expect(host.textContent).not.toContain(a.id); expect(host.textContent).not.toContain('T21:'); expect(host.textContent).not.toContain('Optimistic');
  await click('Open record for Alex Rivera'); expect(mocks.record).toHaveBeenLastCalledWith(expect.objectContaining({ id: a.id, name: a.name })); expect(host.querySelector('[role="dialog"]').textContent).toContain(a.name);
});
test('page navigation replaces rows instead of growing the directory indefinitely', async () => { await render(); await click('Next patient page'); expect(mocks.read).toHaveBeenLastCalledWith(expect.objectContaining({ startAfter: a.id })); expect(host.textContent).toContain('Jamie Cruz'); expect(host.textContent).not.toContain('Alex Rivera'); expect(button('Next patient page').disabled).toBe(true); await click('Previous patient page'); expect(host.textContent).toContain('Alex Rivera'); });
test('linked patient opens even when their record is on a different directory page', async () => {
  mocks.profile.mockResolvedValueOnce(b);
  await render({patientRecordId:b.id});
  expect(mocks.profile).toHaveBeenCalledExactlyOnceWith(b.id);
  expect(mocks.record).toHaveBeenCalledWith(expect.objectContaining({id:b.id,name:b.name}));
  expect(host.querySelector('[role="dialog"]').textContent).toContain(b.name);
  await click('Close record');
  expect(host.querySelector('[role="dialog"]')).toBeNull();
  expect(host.textContent).toContain(a.name);
});

test('linked patient read errors do not open another chart and can retry the same ID', async () => {
  mocks.profile.mockRejectedValueOnce(new Error('Unavailable')).mockResolvedValueOnce(b);
  await render({patientRecordId:b.id});
  expect(mocks.record).not.toHaveBeenCalled();
  expect(document.querySelector('[role="alert"]').textContent).toContain('could not be opened');
  await act(async () => [...document.querySelectorAll('button')].find(node=>node.textContent==='Retry patient record').click());
  expect(mocks.profile.mock.calls).toEqual([[b.id],[b.id]]);
  expect(host.querySelector('[role="dialog"]').textContent).toContain(b.name);
});
test('status, gender and page-size changes query the server and reset the cursor', async () => { await render(); await click('Next patient page'); await change('Patient status', 'Inactive'); expect(mocks.read.mock.calls.at(-1)[0]).toEqual(expect.objectContaining({ status: 'Inactive' })); expect(mocks.read.mock.calls.at(-1)[0]).not.toHaveProperty('startAfter'); await change('Patient gender', 'Other'); await change('Patients per page', '50'); expect(mocks.read).toHaveBeenLastCalledWith(expect.objectContaining({ gender: 'Other', pageSize: 50 })); });
test('name-prefix search reaches later server pages and can be cleared', async () => { await render(); await click('Next patient page'); await change('Search patient name prefix', 'Taylor'); await act(async () => new Promise(resolve => setTimeout(resolve, 350))); expect(mocks.read).toHaveBeenLastCalledWith(expect.objectContaining({ search: 'Taylor' })); expect(mocks.read.mock.calls.at(-1)[0]).not.toHaveProperty('startAfter'); await click('Clear patient search'); await act(async () => new Promise(resolve => setTimeout(resolve, 350))); expect(mocks.read).toHaveBeenLastCalledWith(expect.objectContaining({ search: '' })); });
test('old reads cannot overwrite newer filters or another account', async () => { let finish; mocks.read.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); await change('Patient status', 'Inactive'); expect(host.textContent).toContain(a.name); await act(async () => finish(page([b], false))); expect(host.textContent).not.toContain(b.name); mocks.user = { uid: 'private-doctor-b' }; mocks.read.mockResolvedValue(page([b], false)); await render(); expect(host.textContent).toContain(b.name); expect(host.textContent).not.toContain(a.name); });
test('failed or malformed reads offer reload instead of a false empty directory', async () => { mocks.read.mockRejectedValueOnce(new Error('Service unavailable')); await render(); expect(host.querySelector('[role="alert"]').textContent).toContain('Service unavailable'); expect(host.textContent).not.toContain('No patient records yet'); await click('Reload directory'); expect(host.textContent).toContain(a.name); mocks.read.mockResolvedValueOnce({ patients: [], hasMore: true, nextCursor: 'bad' }); await click('Refresh'); expect(host.querySelector('[role="alert"]').textContent).toContain('could not be confirmed'); });
test('status changes wait for confirmation and prevent duplicate writes', async () => { let finish; mocks.update.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); await change('Status for Alex Rivera', 'Inactive'); expect(mocks.update).toHaveBeenCalledOnce(); expect(host.querySelector('[aria-label="Status for Alex Rivera"]').value).toBe('Active'); expect(host.querySelector('[aria-label="Status for Alex Rivera"]').disabled).toBe(true); expect(mocks.toast).not.toHaveBeenCalled(); await act(async () => finish({})); expect(mocks.toast).toHaveBeenCalledWith('Patient status saved.', 'success'); expect(mocks.read).toHaveBeenCalledTimes(2); });
test('failed status writes keep the recorded value and other patient rows', async () => { mocks.read.mockResolvedValue(page([a, b], false)); mocks.update.mockRejectedValueOnce(new Error('Change rejected')); await render(); await change('Status for Alex Rivera', 'Inactive'); expect(host.querySelector('[aria-label="Status for Alex Rivera"]').value).toBe('Active'); expect(host.textContent).toContain(b.name); expect(mocks.toast).toHaveBeenCalledWith('Change rejected', 'error'); });
test('registration refreshes canonical server records rather than inserting a fabricated patient', async () => { await render(); await click('Add patient'); await click('Finish sample registration'); expect(mocks.read).toHaveBeenCalledTimes(2); expect(host.textContent).not.toContain('Unconfirmed result'); });
test('unknown patient names and statuses stay explicit rather than using database keys or default Active', async () => { mocks.read.mockResolvedValue(page([{ id: a.id, name: a.id }], false)); await render(); expect(host.textContent).toContain('Patient name unavailable'); expect(host.textContent).not.toContain(a.id); expect(host.querySelector('[aria-label="Status for Patient name unavailable"]').value).toBe(''); });
