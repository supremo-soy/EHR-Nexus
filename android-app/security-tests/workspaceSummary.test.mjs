import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';

const mocks = vi.hoisted(() => ({ role: 'Doctor', navigate: vi.fn(), toast: vi.fn(), context: null, initial: {}, draft: { ready: true, saveDraft: vi.fn() } }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ userRole: mocks.role }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('react-router-dom', () => ({ useNavigate: () => mocks.navigate, useLocation: () => ({ search: '?appointmentId=synthetic-booking' }), useOutletContext: () => mocks.context }));
vi.mock('../frontend-web/src/components/ui/RichTextEditor', () => ({ default: ({ content, onChange, label }) => React.createElement('textarea', { 'aria-label': label, value: content || '', onChange: e => onChange(e.target.value) }) }));
import WorkspaceSummary from '../frontend-web/src/pages/workspace/WorkspaceSummary.jsx';
import WorkspaceAssessment from '../frontend-web/src/pages/workspace/WorkspaceAssessment.jsx';
import { consultationReviewIssues, followUpDay, reviewMeasurement } from '../frontend-web/src/utils/consultationReview';

let root, host;
function Harness({ Page = WorkspaceSummary }) {
  const [formData, setFormData] = useState(mocks.initial);
  mocks.context = { patient: { id: 'synthetic-patient', name: 'Alex Rivera', allergies: ['Existing allergy'] }, formData, setFormData,
    ordersMeds: formData.ordersMeds || [], ordersLabs: formData.ordersLabs || [], draft: mocks.draft,
    setOrdersMeds: value => setFormData(previous => ({ ...previous, ordersMeds: value(previous.ordersMeds || []) })),
    setOrdersLabs: value => setFormData(previous => ({ ...previous, ordersLabs: value(previous.ordersLabs || []) })) };
  return React.createElement(Page);
}
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.resetAllMocks(); mocks.role = 'Doctor'; mocks.draft = { ready: true, saveDraft: vi.fn().mockResolvedValue({ isCurrent: true }) };
  mocks.initial = { subjective: '<p>Synthetic symptoms</p>', objective: '<p><strong>Synthetic examination</strong></p>', assessment: '<p>Synthetic assessment</p>', plan: '<p>Synthetic care plan</p>', finalDiagnosis: 'Synthetic diagnosis', bp: '120/80', temp: '98.6', temperatureUnit: 'F', supplementalOxygen: false, isPregnant: false, cardiovascularInputs: { isSmoker: false },
    ordersMeds: [{ id: 'med-1', name: 'Synthetic medicine', dosage: '5 mg', frequency: 'Once daily', duration: '7 days', genericName: 'Synthetic generic', ingredients: ['Synthetic ingredient'] }],
    ordersLabs: [{ id: 'lab-1', name: 'Synthetic lab', priority: 'Routine' }] };
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root?.unmount()); host.remove(); });
const render = (Page = WorkspaceSummary) => act(async () => root.render(React.createElement(Harness, { Page })));
const button = label => [...host.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === label || node.textContent.trim() === label);
const click = label => act(async () => button(label).click());
const change = (node, value) => act(async () => {
  const prototype = node.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, value);
  node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
});

test('reviews all actual inputs, preserves rich notes, units and explicit negative findings without generating a narrative', async () => {
  await render();
  for (const text of ['Synthetic symptoms', 'Synthetic examination', 'Synthetic diagnosis', 'Synthetic assessment', 'Synthetic care plan', '120/80', '98.6', 'Synthetic medicine', '5 mg', 'Once daily', '7 days', 'Synthetic lab']) expect(host.textContent).toContain(text);
  expect(host.querySelector('section[aria-label="Vitals & measurements"]').textContent).toContain('98.6F');
  expect(host.querySelector('section[aria-label="Additional clinical information"]').textContent).toContain('Supplemental oxygenNo');
  expect(host.textContent).not.toContain('Existing allergy');
  expect(host.querySelector('textarea')).toBeNull();
  await click('Save draft');
  expect(mocks.draft.saveDraft).toHaveBeenCalledWith(mocks.initial);
  expect(mocks.context.formData).not.toHaveProperty('consultationSummary');
});

test('note edits update the original SOAP field while keeping other rich notes unchanged', async () => {
  await render(); await click('Edit Clinical notes');
  await change(host.querySelector('[aria-label="Subjective / symptoms"]'), '<p>Corrected symptoms</p>');
  expect(mocks.context.formData.subjective).toBe('<p>Corrected symptoms</p>');
  expect(mocks.context.formData.objective).toBe(mocks.initial.objective);
  await click('Done editing Clinical notes');
  expect(host.textContent).toContain('Corrected symptoms');
});

test('diagnosis and vitals edits update the source fields without changing temperature units', async () => {
  await render(); await click('Edit Diagnosis, assessment & plan');
  await change(host.querySelector('section[aria-label="Diagnosis, assessment & plan"] input'), 'Corrected diagnosis');
  await click('Edit Vitals & measurements');
  const field = [...host.querySelectorAll('label')].find(label => label.textContent === 'Blood pressure (mmHg)').querySelector('input');
  await change(field, '110/70');
  expect(mocks.context.formData).toMatchObject({ finalDiagnosis: 'Corrected diagnosis', bp: '110/70', temperatureUnit: 'F' });
});

test('editing orders preserves stable IDs, ingredient metadata and unaffected orders', async () => {
  await render(); await click('Edit Prescriptions'); await click('Edit Laboratory requests');
  await change(host.querySelector('[aria-label="Dosage / strength 1"]'), '10 mg');
  await change(host.querySelector('[aria-label="Lab priority 1"]'), 'Stat');
  expect(mocks.context.formData.ordersMeds[0]).toEqual({ ...mocks.initial.ordersMeds[0], dosage: '10 mg' });
  expect(mocks.context.formData.ordersLabs[0]).toEqual({ ...mocks.initial.ordersLabs[0], priority: 'Stat' });
});

test('additional clinical review edits use the same allergy and risk fields as clinical notes', async () => {
  await render(); await click('Edit Additional clinical information');
  const labels = [...host.querySelectorAll('label')];
  await change(labels.find(label => label.textContent.startsWith('Current smoker')).querySelector('select'), 'yes');
  await change(labels.find(label => label.textContent === 'Allergies (comma-separated)').querySelector('input'), 'Synthetic allergy');
  expect(mocks.context.formData.cardiovascularInputs).toMatchObject({ isSmoker: true, source: 'clinician-entry' });
  expect(mocks.context.formData.allergies).toBe('Synthetic allergy');
});

test('continue saves the original consultation inputs before navigating with the appointment context', async () => {
  await render(); await click('Continue to follow-up');
  expect(mocks.draft.saveDraft).toHaveBeenCalledWith(mocks.initial);
  expect(mocks.navigate).toHaveBeenCalledWith('/workspace/synthetic-patient/follow-up?appointmentId=synthetic-booking');
  expect(mocks.draft.saveDraft.mock.invocationCallOrder[0]).toBeLessThan(mocks.navigate.mock.invocationCallOrder[0]);
});

test('failed or stale saves preserve inputs and do not advance', async () => {
  mocks.draft.saveDraft.mockRejectedValueOnce(new Error('Synthetic save failed')).mockResolvedValueOnce({ isCurrent: false });
  await render(); await click('Continue to follow-up'); expect(host.textContent).toContain('Synthetic save failed');
  await click('Continue to follow-up'); expect(host.textContent).toContain('changed during saving');
  expect(mocks.navigate).not.toHaveBeenCalled(); expect(mocks.context.formData).toEqual(mocks.initial);
});

test('save locks edits and duplicate submissions; a late save cannot navigate after leaving', async () => {
  let finish; mocks.draft.saveDraft.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await render();
  await act(async () => { button('Continue to follow-up').click(); button('Continue to follow-up').click(); });
  expect(mocks.draft.saveDraft).toHaveBeenCalledOnce(); expect(button('Edit Prescriptions').disabled).toBe(true);
  await act(async () => root.unmount()); root = null;
  await act(async () => finish({ isCurrent: true }));
  expect(mocks.navigate).not.toHaveBeenCalled();
});

test('pending signing commands remain immutable and go back to the original retry screen', async () => {
  mocks.initial.completionCommand = { idempotencyKey: 'synthetic-key', soap: { subjective: 'Frozen' } };
  await render(); expect(button('Edit Clinical notes').disabled).toBe(true); expect(button('Save draft').disabled).toBe(true);
  await click('Resolve signing status');
  expect(mocks.draft.saveDraft).not.toHaveBeenCalled(); expect(mocks.context.formData).toEqual(mocks.initial);
  expect(mocks.navigate).toHaveBeenCalledWith('/workspace/synthetic-patient/follow-up?appointmentId=synthetic-booking');
});

test.each(['Secretary', 'Patient'])('a %s cannot edit or advance the doctor review', async role => {
  mocks.role = role; await render();
  expect(button('Edit Clinical notes').disabled).toBe(true); expect(button('Continue to follow-up').disabled).toBe(true);
  await click('Continue to follow-up'); expect(mocks.draft.saveDraft).not.toHaveBeenCalled(); expect(mocks.navigate).not.toHaveBeenCalled();
});

test.each([{ ready: false }, { recoverableDraft: {} }, { conflict: true }])('draft recovery and conflicts block review mutations: %j', async state => {
  Object.assign(mocks.draft, state); await render();
  expect(button('Edit Clinical notes').disabled).toBe(true); expect(button('Continue to follow-up').disabled).toBe(true);
});

test('invalid measured values stop progression but can be retained in a draft for correction', async () => {
  mocks.initial.temp = '900'; await render(); await click('Continue to follow-up');
  expect(mocks.navigate).not.toHaveBeenCalled(); expect(mocks.draft.saveDraft).not.toHaveBeenCalled();
  await click('Save draft'); expect(mocks.draft.saveDraft).toHaveBeenCalledWith(mocks.initial);
});

test('incomplete prescriptions and empty rich notes link to the original sections and block progression', async () => {
  mocks.initial.ordersMeds[0].dosage = ''; mocks.initial.subjective = '<p>&nbsp;<br></p>';
  await render(); await click('Continue to follow-up');
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(host.querySelector('a[href="#prescriptions"]')).not.toBeNull();
  expect(host.textContent).toContain('Prescription 1: enter dosage.');
  expect(host.textContent).toContain('Subjective / symptoms is not entered.');
  await click('Save draft'); expect(mocks.draft.saveDraft).toHaveBeenCalledWith(mocks.initial);
});

test('renaming a medication drops stale ingredient identity but dosage-only edits retain it', async () => {
  await render(); await click('Edit Prescriptions');
  await change(host.querySelector('[aria-label="Medication 1"]'), 'Different synthetic medicine');
  const med = mocks.context.formData.ordersMeds[0];
  expect(med).not.toHaveProperty('genericName'); expect(med).not.toHaveProperty('ingredients');
  expect(med).toMatchObject({ id: 'med-1', dosage: '5 mg', name: 'Different synthetic medicine' });
});

test('review measurements preserve embedded and structured units without duplication or reinterpretation', () => {
  expect(reviewMeasurement('150 lbs', 'kg')).toEqual({ value: '150 lbs', unit: '' });
  expect(reviewMeasurement({ value: 98.6, unit: 'F' }, 'C')).toEqual({ value: 98.6, unit: 'F' });
  expect(reviewMeasurement(0, '%')).toEqual({ value: 0, unit: '%' });
  expect(reviewMeasurement(false)).toEqual({ value: false, unit: '' });
});

test('review completeness checks do not invent optional vitals but reject incomplete orders', () => {
  const data = { subjective: 'S', objective: 'O', assessment: 'A', plan: 'P', finalDiagnosis: 'D' };
  expect(consultationReviewIssues(data)).toEqual([]);
  expect(consultationReviewIssues(data, [{ name: 'Medicine' }], [{ name: '' }])).toEqual(expect.arrayContaining([expect.objectContaining({ section: 'prescriptions' }), expect.objectContaining({ section: 'laboratory-requests' })]));
});

test('month-end and leap-year follow-ups use Manila calendar dates without rolling into another month', () => {
  expect(followUpDay('1m', '2026-01-31')).toBe('2026-02-28');
  expect(followUpDay('1m', '2028-01-31')).toBe('2028-02-29');
  expect(followUpDay('3m', '2026-11-30')).toBe('2027-02-28');
  expect(followUpDay('1w', '2026-12-28')).toBe('2027-01-04');
});

test('assessment progression waits for a current saved snapshot and preserves appointment context', async () => {
  await render(WorkspaceAssessment); await click('Proceed to Orders & Labs');
  expect(mocks.navigate).toHaveBeenCalledWith('/workspace/synthetic-patient/orders?appointmentId=synthetic-booking');
});

test('assessment cannot advance after a stale or failed save', async () => {
  mocks.draft.saveDraft.mockResolvedValueOnce({ isCurrent: false }).mockRejectedValueOnce(new Error('Synthetic save failure'));
  await render(WorkspaceAssessment); await click('Proceed to Orders & Labs'); await click('Proceed to Orders & Labs');
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('save failure'), 'error');
});

test('assessment locks duplicate saves and ignores late navigation after leaving', async () => {
  let finish; mocks.draft.saveDraft.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await render(WorkspaceAssessment);
  await act(async () => { button('Proceed to Orders & Labs').click(); button('Proceed to Orders & Labs').click(); });
  expect(mocks.draft.saveDraft).toHaveBeenCalledOnce();
  await act(async () => root.unmount()); root = null;
  await act(async () => finish({ isCurrent: true })); expect(mocks.navigate).not.toHaveBeenCalled();
});
