import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-doctor' }, role: 'Doctor', read: vi.fn(), close: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: mocks.role }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getConsultations: mocks.read } }));
import MedicalRecordDrawer from '../frontend-web/src/components/patients/MedicalRecordDrawer.jsx';
import { recordVitals, recordAllergies, medicalEncounters } from '../frontend-web/src/utils/medicalRecordPresentation.js';
const patient = { id: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', name: 'Alex Rivera', gender: 'male', ageProvenance: 'unknown', vitals: { bp: '120/80 mmHg', hr: '72 bpm', temp: '98.6 f', weight: '150 lbs' }, activeProblems: ['Recorded condition'], allergies: ['Penicillin'], allergyStatus: 'known' };
const visits = () => Array.from({ length: 7 }, (_, i) => ({ id: 'private-visit-' + i, date: '2026-10-' + String(14 - i).padStart(2, '0'), status: i === 0 ? 'Finalized' : 'Draft', doctorName: 'Dr. Sample Reviewer', soap: { subjective: '<p>Recorded symptoms &amp; history.</p>', assessment: '<p>Assessment paragraph.</p><p>' + 'Full recorded detail. '.repeat(100) + 'END OF ASSESSMENT</p>', plan: '<p>Recorded care instructions.</p>' } }));
let host, root;
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.user = { uid: 'private-doctor' }; mocks.role = 'Doctor'; mocks.read.mockResolvedValue(visits()); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = (data = patient, open = true) => act(async () => root.render(React.createElement(MedicalRecordDrawer, { patient: data, isOpen: open, onClose: mocks.close })));
const text = () => document.body.textContent;
const button = name => [...document.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => button(name).click());
test('recorded values display a single known unit and never assume temperature or weight units', () => {
  expect(recordVitals(patient).map(({ value, unit }) => value + (unit ? ' ' + unit : ''))).toEqual(['120/80 mmHg', '72 bpm', '98.6 °F', '150 lb']);
  const unknown = recordVitals({ vitals: { temp: 37, weight: 70 } }); expect(unknown[2]).toMatchObject({ value: '37', unit: '', note: 'Unit not recorded' }); expect(unknown[3]).toMatchObject({ value: '70', unit: '', note: 'Unit not recorded' });
  expect(recordVitals({ vitals: { temp: '37 C', temperatureUnit: 'F' } })[2]).toMatchObject({ unit: '', note: 'Unit unclear' });
});
test('empty allergy data stays unknown unless none-known was explicitly recorded', () => { expect(recordAllergies({ allergies: [] }).message).toBe('Allergy status not recorded.'); expect(recordAllergies({ allergies: ['None'] }).message).toBe('Allergy status not recorded.'); expect(recordAllergies({ allergyStatus: 'none-known' }).message).toBe('No known allergies recorded.'); });
test('encounters sanitize rich text, preserve draft labels and sort recorded days including offset dates', () => {
  const rows = medicalEncounters([{ id: 'b', date: '2026-06-10T21:19:14Z', status: 'draft', soap: { subjective: '<p>History</p><script>alert(1)</script>' } }, { id: 'a', date: '2026-06-10T21:19:14.123401' }]);
  expect(rows[0]).toMatchObject({ day: '2026-06-11', status: 'Draft', draft: true }); expect(rows[0].notes[0].text).toBe('History'); expect(rows[1].day).toBe('2026-06-10'); expect(rows[1].status).toBe('Status not recorded');
});
test('drawer shows a patient summary and expandable full notes without raw HTML or database identifiers', async () => {
  await render(); expect(mocks.read).toHaveBeenCalledWith(patient.id); expect(text()).toContain('Alex Rivera'); expect(text()).toContain('Age not confirmed'); expect(text()).not.toContain(patient.id); expect(text()).not.toContain('<p>'); expect(text()).toContain('Recorded symptoms & history.');
  const visit = document.querySelector('details.group\\/visit'); expect(visit.open).toBe(true);
  const summary = document.querySelector('summary[aria-label="Read assessment"]'); await act(async () => summary.click()); expect(summary.parentElement.open).toBe(true); expect(document.querySelector('[aria-label="Full assessment"]').textContent).toContain('END OF ASSESSMENT'); await act(async () => summary.click()); expect(summary.parentElement.open).toBe(false);
});
test('history pages five records and search can find notes on later pages', async () => {
  const rows = visits(); rows[6].soap.plan = 'Specific last encounter instructions'; mocks.read.mockResolvedValue(rows); await render(); expect(document.querySelectorAll('details.group\\/visit')).toHaveLength(5); await click('Next encounter page'); expect(document.querySelectorAll('details.group\\/visit')).toHaveLength(2);
  await act(async () => { const input = document.querySelector('input[type="search"]'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, 'Specific last'); input.dispatchEvent(new Event('input', { bubbles: true })); }); expect(document.querySelectorAll('details.group\\/visit')).toHaveLength(1); expect(text()).toContain('Specific last encounter instructions');
});
test('failed reads offer retry without claiming no encounters', async () => { mocks.read.mockRejectedValueOnce(new Error('Unavailable')); await render(); expect(document.querySelector('[role="alert"]').textContent).toContain('Encounter history unavailable'); expect(text()).not.toContain('No encounters recorded'); await click('Retry encounter history'); expect(text()).toContain('Oct 14, 2026'); });
test('failed reloads retain existing notes and make stale history explicit', async () => { await render(); mocks.read.mockRejectedValueOnce(new Error('Unavailable')); await click('Reload encounter history'); expect(text()).toContain('Previously loaded encounters'); expect(text()).toContain('Assessment paragraph.'); });
test('switching patients ignores delayed encounter responses from the previous patient', async () => { let finish; mocks.read.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); mocks.read.mockResolvedValue([{ id: 'private-new', date: '2026-10-13', soap: { plan: 'New patient note' } }]); await render({ ...patient, id: 'private-new-patient', name: 'Jamie Cruz' }); await act(async () => finish(visits())); expect(text()).toContain('New patient note'); expect(text()).not.toContain('Assessment paragraph.'); });
test('switching accounts and closing discard prior record state', async () => { await render(); mocks.user = { uid: 'private-other-doctor' }; mocks.read.mockResolvedValue([]); await render(); expect(text()).not.toContain('Assessment paragraph.'); expect(text()).toContain('No encounters recorded'); await render(patient, false); expect(document.querySelector('[role="dialog"]')).toBeNull(); });
test('Escape closes the drawer and unknown labels never fabricate patient identity', async () => { await render({ ...patient, name: patient.id }); expect(text()).toContain('Patient name unavailable'); expect(text()).not.toContain(patient.id); document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })); expect(mocks.close).toHaveBeenCalledOnce(); });

test('doctors can go from the patient record straight into the consultation steps', async () => {
  const start = vi.fn();
  await act(async () => root.render(React.createElement(MedicalRecordDrawer, { patient, isOpen: true, onClose: mocks.close, onStartConsultation: start })));
  await click('Start consultation');
  expect(start).toHaveBeenCalledWith(expect.objectContaining({ id: patient.id }));
  mocks.role = 'Secretary';
  await act(async () => root.render(React.createElement(MedicalRecordDrawer, { patient: { ...patient }, isOpen: true, onClose: mocks.close, onStartConsultation: start })));
  expect(button('Start consultation')).toBeUndefined();
});
