import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'private-patient-a' }, read: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getConsultations: mocks.read } }));
import PatientHistory from '../frontend-web/src/pages/patient/PatientHistory.jsx';
import { patientVisitRecords } from '../frontend-web/src/utils/patientHistory';
const visit = (changes = {}) => ({ id: 'private-visit', date: '2026-10-12', type: 'Follow-up', status: 'Finalized', doctorName: 'Dr. Sample Reviewer',
  finalDiagnosis: 'Recorded diagnosis', soap: { assessment: 'Recorded assessment', plan: 'Recorded plan' }, ...changes });
let host, root;
function Path() { return React.createElement('p', { id: 'path' }, useLocation().pathname); }
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.clearAllMocks(); mocks.user = { uid: 'private-patient-a' }; mocks.read.mockResolvedValue([visit()]);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });
const render = (state) => act(async () => root.render(React.createElement(MemoryRouter, { initialEntries: [{pathname:'/patient/history',state}] }, React.createElement(PatientHistory), React.createElement(Path))));
const findButton = name => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const click = name => act(async () => findButton(name).click());
const records = () => [...host.querySelectorAll('[data-visit-record]')];
async function change(selector, value) {
  await act(async () => {
    const node = host.querySelector(selector), proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, value);
    node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  });
}
test('history shows recorded details with safe clinician labels and expandable complete notes', async () => {
  const longPlan = 'Recorded paragraph.\n'.repeat(50) + 'Full note ending';
  mocks.read.mockResolvedValue([visit({ soap: { assessment: 'Recorded assessment', plan: longPlan }, time: '13:30' })]); await render();
  for (const text of ['Oct 12, 2026','Dr. Sample Reviewer','Follow-up','1:30 PM','Recorded diagnosis']) expect(records()[0].textContent).toContain(text);
  const note = host.querySelector('[data-care-note="plan"]'); expect(note.open).toBe(false);
  await act(async () => note.querySelector('summary').click()); expect(note.open).toBe(true);
  expect(note.querySelector('[role="region"]').textContent).toBe(longPlan);
  expect(host.textContent).not.toContain('private-visit'); expect(host.textContent).not.toContain('Dr. Dr.');
});
test('completed historical visits are not mislabeled as drafts; unsigned clinical content stays private', async () => {
  mocks.read.mockResolvedValue([visit({ status: 'completed', finalDiagnosis: 'Unpublished completed diagnosis', soap: { plan: 'Unpublished legacy instructions' } }),
    visit({ id: 'draft', status: 'Draft', finalDiagnosis: 'Unpublished draft diagnosis', addenda: [{ text: 'Unpublished update' }] })]);
  await render(); expect(records()[0].textContent).toContain('Historical completed visit');
  expect(records()[0].textContent).not.toContain('Visit notes are not finalized yet');
  for (const text of ['Unpublished completed diagnosis','Unpublished legacy instructions','Unpublished draft diagnosis','Unpublished update']) expect(host.textContent).not.toContain(text);
  await change('input[type="search"]', 'Unpublished'); expect(records()).toHaveLength(0);
});
test('dates normalize clinic timezone and unknown dates sort last without fabricated clinician names', () => {
  const rows = patientVisitRecords([visit({ id:'unknown', date:'not a date', doctorName:'sAJteNsRp0ZHRWcagdBqw0TRJri2' }),
    visit({ id:'offset', date:'2026-10-12T18:00:00Z' }), visit({ id:'http', date:'Tue, 13 Oct 2026 18:00:00 GMT' })]);
  expect(rows.map(row => row.day)).toEqual(['2026-10-14','2026-10-13','']);
  expect(rows[2].doctor).toBe('Clinician not recorded');
});
test('missing diagnosis and status have explicit neutral labels', async () => {
  mocks.read.mockResolvedValue([visit({ finalDiagnosis:'', soap:{} }), visit({ id:'unknown', status:null, date:null, type:null, doctorName:null })]); await render();
  expect(host.textContent).toContain('No final diagnosis recorded for this visit.');
  expect(host.textContent).toContain('Status not recorded'); expect(host.textContent).toContain('Date not recorded');
  expect(host.textContent).not.toContain('Invalid Date'); expect(host.textContent).not.toContain('Not specified');
});
test('finalized addenda and structured measurements remain available with known units', async () => {
  mocks.read.mockResolvedValue([visit({ clinicalSnapshot:{vitals:{bp:'120/80',hr:72,temp:98.6,temperatureUnit:'F'}},
    addenda:[{ text:'Recorded clinician update', signedAt:'2026-10-13T02:00:00Z' }] })]); await render();
  for (const value of ['Recorded measurements','120/80 mmHg','72 beats/min','37.0','Doctor updates (1)','Recorded clinician update']) expect(records()[0].textContent).toContain(value);
  const unknown = patientVisitRecords([visit({ clinicalSnapshot:{vitals:{temp:37,temperatureUnit:null}} })]); expect(unknown[0].measurements).toBeUndefined();
  const draft = patientVisitRecords([visit({ status:'Draft', clinicalSnapshot:{vitals:{bp:'120/80',hr:72}} })]); expect(draft[0].measurements).toBeNull();
});
test('clinical text is rendered safely and paragraphs are preserved', async () => {
  mocks.read.mockResolvedValue([visit({ finalDiagnosis:'<b>Safe diagnosis</b><script>badCode()</script>', soap:{assessment:'<p>First paragraph</p><p>Second paragraph</p>',plan:'<img src=x onerror=alert(1)>Safe plan'},addenda:[{text:'<b>Safe update</b>'}] })]); await render();
  expect(host.textContent).toContain('First paragraph\nSecond paragraph'); expect(host.textContent).toContain('Safe diagnosis'); expect(host.textContent).toContain('Safe update');
  expect(host.textContent).not.toContain('badCode'); expect(host.querySelector('img,script,[onerror]')).toBeNull();
});
test('search, year, status and five-record paging work together', async () => {
  mocks.read.mockResolvedValue(Array.from({length:8},(_,i)=>visit({id:'v'+i,date:(i===7?'2025':'2026')+'-10-'+String(20-i).padStart(2,'0'),finalDiagnosis:i===7?'Target diagnosis':'Diagnosis '+i,status:i===6?'Draft':'Finalized'}))); await render();
  expect(records()).toHaveLength(5); await click('Next visit page'); expect(records()).toHaveLength(3);
  await change('input[type="search"]','Target'); expect(records()).toHaveLength(1);
  await change('label:has(option[value="2026"]) select','2026'); expect(host.textContent).toContain('No matching visits');
  await click('Clear filters'); expect(records()).toHaveLength(5);
  await change('label:has(option[value="progress"]) select','progress'); expect(records()).toHaveLength(1); expect(records()[0].textContent).toContain('Draft');
});
test('loading, initial failure, and genuine empty history are distinct', async () => {
  let reject; mocks.read.mockImplementationOnce(()=>new Promise((resolve, failure)=>{reject=failure;})); await render();
  expect(host.textContent).toContain('Loading your visit history'); expect(host.textContent).not.toContain('No visit records yet');
  await act(async()=>reject(new Error('Unavailable'))); expect(host.querySelector('[role="alert"]')).not.toBeNull();
  expect(host.textContent).not.toContain('No visit records yet'); mocks.read.mockResolvedValueOnce([]); await click('Retry history'); expect(host.textContent).toContain('No visit records yet');
});
test('failed refresh retains previous visit records', async () => {
  await render(); mocks.read.mockRejectedValueOnce(new Error('Unavailable')); await click('Refresh history');
  expect(records()).toHaveLength(1); expect(host.querySelector('[role="alert"]').textContent).toContain('Previously loaded records');
});
test('history links use the existing patient appointments and order pages', async () => {
  mocks.read.mockResolvedValue([]); await render(); await click('View appointments'); expect(host.querySelector('#path').textContent).toBe('/patient/appointments');
  await click("Doctor's orders"); expect(host.querySelector('#path').textContent).toBe('/patient/orders');
});
test('account changes ignore delayed records from the previous patient', async () => {
  let finish; mocks.read.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;})); await render();
  mocks.user={uid:'private-patient-b'}; mocks.read.mockResolvedValue([visit({finalDiagnosis:'Current patient diagnosis'})]); await render();
  await act(async()=>finish([visit({finalDiagnosis:'Previous patient diagnosis'})]));
  expect(host.textContent).toContain('Current patient diagnosis'); expect(host.textContent).not.toContain('Previous patient diagnosis');
  expect(mocks.read).toHaveBeenLastCalledWith('private-patient-b');
});
test('returning to the page refreshes only after thirty seconds and deduplicates reads', async () => {
  await render(); await act(async()=>window.dispatchEvent(new Event('focus'))); expect(mocks.read).toHaveBeenCalledTimes(1);
  vi.spyOn(Date,'now').mockReturnValue(Date.now()+31000);
  await act(async()=>{window.dispatchEvent(new Event('focus'));window.dispatchEvent(new Event('focus'));}); expect(mocks.read).toHaveBeenCalledTimes(2);
});

test('a missing linked visit is explained and never matched by date or clinician', async () => {
  await render({visitKey:'nonexistent-visit',visitOwner:'private-patient-a'});
  expect(host.textContent).toContain('The linked visit is not available'); expect(host.querySelector('[data-visit-record][open]')).toBeNull();
  expect(host.textContent).not.toContain('nonexistent-visit'); await click('Show all visits'); expect(host.querySelector('[data-visit-record][open]')).not.toBeNull();
});

test('a selection belonging to a previous account cannot focus a visit in the current account', async () => {
  await render({visitKey:'private-visit',visitOwner:'private-patient-b'});
  expect(host.textContent).not.toContain('The visit linked to your order'); expect(host.textContent).not.toContain('Show all visits');
});

test('long assessment and care plan expand independently without losing the end of either note', async () => {
  const assessment = 'Recorded assessment paragraph.\n'.repeat(70) + 'Assessment ending retained.';
  const plan = 'Recorded care instruction.\n'.repeat(70) + 'Plan ending retained.';
  mocks.read.mockResolvedValue([visit({ soap: { assessment, plan } })]); await render();
  const assessmentNote = host.querySelector('[data-care-note="assessment"]');
  const planNote = host.querySelector('[data-care-note="plan"]');
  expect(assessmentNote.open).toBe(false); expect(planNote.open).toBe(false);
  await act(async () => assessmentNote.querySelector('summary').click());
  expect(assessmentNote.open).toBe(true); expect(planNote.open).toBe(false);
  expect(assessmentNote.querySelector('[role="region"]').textContent).toBe(assessment);
  await act(async () => planNote.querySelector('summary').click());
  expect(planNote.open).toBe(true); expect(planNote.querySelector('[role="region"]').textContent).toBe(plan);
  await act(async () => assessmentNote.querySelector('summary').click());
  expect(assessmentNote.open).toBe(false); expect(planNote.open).toBe(true);
  expect(planNote.querySelector('[role="region"]').tabIndex).toBe(0);
});
