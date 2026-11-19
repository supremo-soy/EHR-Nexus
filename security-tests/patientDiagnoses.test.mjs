import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-patient-a' }, read: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getConsultations: mocks.read } }));
import PatientDiagnosis from '../frontend-web/src/pages/patient/PatientDiagnosis.jsx';
import { recordDay } from '../frontend-web/src/utils/patientDiagnoses.js';
let host, root;
const record = (changes = {}) => ({ id: 'private-consultation', status: 'Finalized', date: '2026-10-12', doctorName: 'Sample Clinician',
  finalDiagnosis: 'Recorded diagnosis [TEST]', soap: { assessment: '<p>Recorded assessment</p>', plan: '<p>Recorded care instructions.</p>' }, ...changes });
function Path() { return React.createElement('p', { id: 'path' }, useLocation().pathname); }
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.clearAllMocks(); mocks.user = { uid: 'private-patient-a' }; mocks.read.mockResolvedValue([record()]);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });
const render = () => act(async () => root.render(React.createElement(MemoryRouter, { initialEntries: ['/patient/diagnosis'] }, React.createElement(PatientDiagnosis), React.createElement(Path))));
const button = name => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => button(name).click());
const articles = () => [...host.querySelectorAll('article')];
async function change(selector, value) {
  await act(async () => {
    const node = host.querySelector(selector);
    const proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, value);
    node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  });
}

test('only finalized nonempty diagnoses are published, with clinician, assessment and plan', async () => {
  mocks.read.mockResolvedValue([record(), record({ id: 'draft', status: 'Draft', finalDiagnosis: 'Unpublished draft' }),
    record({ id: 'closed', status: 'completed', finalDiagnosis: 'Unsigned legacy diagnosis' }),
    record({ id: 'empty', finalDiagnosis: '<p>&nbsp;</p>', soap: { assessment: 'Not a final diagnosis' } })]);
  await render();
  expect(articles()).toHaveLength(1);
  expect(host.textContent).toContain('Dr. Sample Clinician');
  expect(host.textContent).toContain('Recorded diagnosis [TEST]');
  expect(host.textContent).not.toContain('Unpublished draft'); expect(host.textContent).not.toContain('Unsigned legacy diagnosis');
  expect(host.textContent).not.toContain('Not a final diagnosis');
  const details = host.querySelector('article details');
  await act(async () => details.querySelector('summary').click());
  expect(details.open).toBe(true);
  expect(details.textContent).toContain('Recorded assessment'); expect(details.textContent).toContain('Recorded care instructions');
  expect(host.textContent).not.toContain('private-consultation');
});

test('initial loading and failure are distinct from an empty diagnosis list; retry succeeds', async () => {
  let fail; mocks.read.mockImplementationOnce(() => new Promise((resolve, reject) => { fail = reject; }));
  await render(); expect(host.querySelector('[role="status"]')).not.toBeNull();
  expect(host.textContent).not.toContain('No finalized diagnoses yet');
  await act(async () => fail(new Error('Unavailable')));
  expect(host.querySelector('[role="alert"]').textContent).toContain('could not be loaded');
  expect(host.textContent).not.toContain('No finalized diagnoses yet');
  await click('Retry loading records'); expect(articles()).toHaveLength(1);
});

test('empty state explains publication and opens the real visit history page', async () => {
  mocks.read.mockResolvedValue([]); await render();
  expect(host.textContent).toContain('No finalized diagnoses yet');
  expect(host.textContent).toContain('doctor finalizes a consultation');
  await click('Review visit history'); expect(host.querySelector('#path').textContent).toBe('/patient/history');
});

test('search, year filters and five-row pagination work together', async () => {
  mocks.read.mockResolvedValue(Array.from({ length: 7 }, (_, i) => record({ id: 'r-' + i, date: (i === 6 ? '2025' : '2026') + '-10-' + String(20 - i).padStart(2, '0'), finalDiagnosis: i === 6 ? 'Target diagnosis CODE1' : 'Recorded diagnosis ' + i })));
  await render(); expect(articles()).toHaveLength(5);
  await click('Next diagnosis page'); expect(articles()).toHaveLength(2);
  await change('input[type="search"]', 'CODE1'); expect(articles()).toHaveLength(1);
  await change('select', '2026'); expect(host.textContent).toContain('No matching diagnosis records');
  await click('Clear filters'); expect(articles()).toHaveLength(5);
  await change('select', '2025'); expect(articles()).toHaveLength(1);
  expect(articles()[0].textContent).toContain('Target diagnosis CODE1');
});

test('HTML notes are readable text and scripts, images and handlers never reach the page', async () => {
  mocks.read.mockResolvedValue([record({ finalDiagnosis: '<p>First line</p><p>Second line</p><script>secretScript()</script><img src=x onerror=alert(1)>',
    soap: { plan: '<p>Keep recorded instructions</p><iframe src="https://invalid.test"></iframe>' } })]);
  await render(); expect(host.textContent).toContain('First line\nSecond line');
  expect(host.textContent).not.toContain('secretScript');
  expect(host.querySelector('script,img,iframe,[onerror]')).toBeNull();
});

test('doctor addenda are visible without rewriting the original diagnosis', async () => {
  mocks.read.mockResolvedValue([record({ addenda: [{ text: 'Updated clinician note', signedAt: '2026-10-13T02:00:00Z' }] })]);
  await render(); expect(articles()[0].textContent).toContain('Updates from your doctor');
  expect(articles()[0].textContent).toContain('Updated clinician note'); expect(articles()[0].textContent).toContain('Recorded diagnosis [TEST]');
});

test('unknown clinician and date use honest labels without displaying database keys', async () => {
  mocks.read.mockResolvedValue([record({ date: null, doctorName: null, doctorId: 'sAJteNsRp0ZHRWcagdBqw0TRJri2', doctor: 'sAJteNsRp0ZHRWcagdBqw0TRJri2' })]);
  await render(); expect(articles()[0].textContent).toContain('Date not recorded');
  expect(articles()[0].textContent).toContain('Clinician not recorded'); expect(host.textContent).not.toContain('sAJteNsRp0ZHRWcagdBqw0TRJri2');
});

test('failed refresh retains records and identifies them as previously loaded', async () => {
  await render(); mocks.read.mockRejectedValueOnce(new Error('Network error')); await click('Refresh records');
  expect(articles()).toHaveLength(1); expect(host.querySelector('[role="alert"]').textContent).toContain('Previously loaded records');
});

test('refresh receives newly finalized diagnoses without creating local clinical records', async () => {
  mocks.read.mockResolvedValueOnce([]); await render(); expect(articles()).toHaveLength(0);
  await click('Refresh records'); expect(articles()).toHaveLength(1);
  expect(mocks.read).toHaveBeenLastCalledWith('private-patient-a');
});

test('late responses from a previous account cannot populate the next patient', async () => {
  let finish; mocks.read.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await render(); mocks.user = { uid: 'private-patient-b' }; mocks.read.mockResolvedValue([record({ finalDiagnosis: 'Current patient diagnosis' })]); await render();
  await act(async () => finish([record({ finalDiagnosis: 'Previous patient diagnosis' })]));
  expect(host.textContent).toContain('Current patient diagnosis'); expect(host.textContent).not.toContain('Previous patient diagnosis');
  expect(mocks.read).toHaveBeenLastCalledWith('private-patient-b');
});

test('returning to a visible page refreshes after thirty seconds and deduplicates focus events', async () => {
  await render(); const later = Date.now() + 31000; vi.spyOn(Date, 'now').mockReturnValue(later);
  await act(async () => { window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('focus')); });
  expect(mocks.read).toHaveBeenCalledTimes(2);
  await act(async () => window.dispatchEvent(new Event('focus')));
  expect(mocks.read).toHaveBeenCalledTimes(2);
});

test('clinic dates support HTTP dates, timezone rollover and unknown values', () => {
  expect(recordDay('Mon, 12 Oct 2026 20:00:00 GMT')).toBe('2026-10-13');
  expect(recordDay('2026-10-12T20:00:00Z')).toBe('2026-10-13');
  expect(recordDay('2026-10-12')).toBe('2026-10-12');
  expect(recordDay('not a date')).toBe('');
});

test('diagnosis records show completion time beneath the visit date in Manila', async () => {
  mocks.read.mockResolvedValue([record({finalizedAt:'2026-11-06T13:35:00Z'}),
    record({id:'http-date',finalizedAt:'Fri, 06 Nov 2026 13:35:00 GMT'})]);
  await render();
  for (const article of articles()) {
    const times = [...article.querySelectorAll('span')].map(node => node.textContent);
    expect(times).toContain('Completed and saved: Nov 6, 2026, 9:35 PM (Asia/Manila)');
  }
});

test('missing or date-only completion timestamps are not inferred from visit or update dates', async () => {
  mocks.read.mockResolvedValue([record({finalizedAt:null,updated_at:'2026-11-06T13:35:00Z'}),
    record({id:'date-only',finalizedAt:'2026-11-06'})]);
  await render();
  expect(articles()).toHaveLength(2);
  for (const article of articles()) expect(article.textContent).toContain('Completion time not recorded');
  expect(host.textContent).not.toContain('Completed and saved:');
});
