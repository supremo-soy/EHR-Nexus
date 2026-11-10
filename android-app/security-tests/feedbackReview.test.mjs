import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter } from 'react-router-dom';
import FeedbackReview from '../frontend-web/src/pages/doctor/FeedbackReview.jsx';
const mocks = vi.hoisted(() => ({ load: vi.fn(), review: vi.fn(), toast: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({userRole:'Doctor'})}));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getAIFeedback: mocks.load, reviewAIFeedback: mocks.review } }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
let host, root;
const row = { id: 'synthetic', condition: 'Synthetic finding', action: 'accepted', patientId: 'synthetic-patient',
  patientName: 'Synthetic Patient', timestamp: '2026-10-12T09:00:00Z', predictionLinked: true, reviewStatus: 'pending-clinician-review', metadata: { predictionId: 'internal-analysis-reference' } };
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks();
  mocks.load.mockResolvedValue({ feedback: [row] }); mocks.review.mockResolvedValue({ status: 'success' });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = () => act(async () => root.render(React.createElement(MemoryRouter, {}, React.createElement(FeedbackReview))));
const button = text => [...document.querySelectorAll('button')].find(b => b.textContent.trim() === text);
const click = b => act(async () => b.click());
const fill = (label, value) => act(async () => {
  const element = document.getElementById([...document.querySelectorAll('label')].find(l => l.textContent.trim() === label).htmlFor);
  Object.getOwnPropertyDescriptor(element.tagName === 'INPUT' ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype, 'value').set.call(element, value);
  element.dispatchEvent(new Event('input', { bubbles: true }));
});

test('load failure retains heading and retry recovers actual feedback', async () => {
  mocks.load.mockRejectedValueOnce(new Error('Synthetic service outage'));
  await render(); expect(host.querySelector('h1').textContent).toBe('AI feedback review');
  expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic service outage');
  expect(host.textContent).not.toContain('No feedback has been recorded');
  await click(button('Retry')); expect(host.textContent).toContain('Synthetic finding'); expect(mocks.load).toHaveBeenCalledTimes(2);
});

test('a successful empty scope is distinct from a failed refresh', async () => {
  mocks.load.mockResolvedValueOnce({ feedback: [] }); await render();
  expect(host.textContent).toContain('No feedback has been recorded');
  mocks.load.mockRejectedValueOnce(new Error('Synthetic refresh failure')); await click(button('Refresh'));
  expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic refresh failure');
  expect(host.textContent).not.toContain('No feedback has been recorded');
});

test('successful review followed by reload failure cannot be mistaken for a failed write', async () => {
  await render(); await click(button('Review outcome'));
  await fill('Reviewed clinical outcome', 'Synthetic outcome'); await fill('Evidence and review rationale', 'Synthetic chart review rationale');
  mocks.load.mockRejectedValueOnce(new Error('Synthetic reload outage'));
  await act(async () => document.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));
  expect(mocks.review).toHaveBeenCalledTimes(1); expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('No model was changed'), 'success');
  expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic reload outage');
  expect(document.querySelector('[role="dialog"]')).toBeNull();
  await click(button('Retry')); expect(mocks.review).toHaveBeenCalledTimes(1);
});

const findTab = label => [...host.querySelectorAll('[aria-pressed]')].find(b => b.textContent.startsWith(label));
const search = value => act(async () => {
  const input = host.querySelector('[aria-label="Search feedback"]');
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value);
  input.dispatchEvent(new Event('input', { bubbles: true }));
});

test('readable cards hide database IDs and expand source and review details', async () => {
  mocks.load.mockResolvedValueOnce({ feedback: [{ ...row, reviewStatus: 'clinician-reviewed', outcome: 'Synthetic documented outcome', reviewReason: 'Synthetic evidence retained' }] });
  await render(); expect(host.textContent).toContain('Synthetic Patient'); expect(host.textContent).toContain('Reviewed');
  expect(host.textContent).not.toContain('synthetic-patient'); expect(host.textContent).not.toContain('internal-analysis-reference');
  expect(host.textContent).not.toContain('clinician-reviewed'); expect(button('Review outcome')).toBeUndefined();
  await click(button('Details')); expect(host.textContent).toContain('Synthetic evidence retained');
  expect(host.querySelector('a').getAttribute('href')).toBe('/workspace/synthetic-patient/overview');
});

test('filters combine and zero matches can clear back to the loaded dataset', async () => {
  mocks.load.mockResolvedValueOnce({ feedback: [row, { ...row, id: 'other', patientName: 'Another Patient', condition: 'Other finding', action: 'rejected', predictionLinked: false }] });
  await render(); await click(findTab('Legacy records')); expect(host.querySelectorAll('article')).toHaveLength(1);
  expect(host.querySelector('article').textContent).toContain('Other finding');
  await search('Synthetic Patient'); expect(host.textContent).toContain('No matches found');
  await click(button('Clear filters')); expect(host.querySelectorAll('article')).toHaveLength(2);
  await act(async () => { const select = host.querySelector('[aria-label="Feedback action"]'); select.value = 'rejected'; select.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(host.querySelectorAll('article')).toHaveLength(1); expect(host.querySelector('article').textContent).toContain('Rejected suggestion');
});

test('local pagination and searches retain clear counts and reset the page', async () => {
  mocks.load.mockResolvedValueOnce({ feedback: Array.from({ length: 8 }, (_, i) => ({ ...row, id: `test-${i}`, condition: `Finding ${i}` })) });
  await render(); expect(host.querySelectorAll('article')).toHaveLength(6); expect(host.textContent).toContain('Showing 1-6 of 8 results');
  await click(button('Next')); expect(host.querySelectorAll('article')).toHaveLength(2); expect(host.textContent).toContain('Page 2 of 2');
  await search('Finding 0'); expect(host.querySelectorAll('article')).toHaveLength(1); expect(host.textContent).toContain('Showing 1-1 of 1 results');
});

test('review form keeps context and cannot save an incomplete rationale', async () => {
  await render(); await click(button('Review outcome'));
  expect(document.querySelector('[role="dialog"]').textContent).toContain('Synthetic Patient'); expect(button('Save reviewed outcome').disabled).toBe(true);
  await fill('Reviewed clinical outcome', 'Synthetic outcome'); await fill('Evidence and review rationale', 'Short');
  expect(button('Save reviewed outcome').disabled).toBe(true); expect(mocks.review).not.toHaveBeenCalled();
  await fill('Evidence and review rationale', 'Sufficient synthetic review evidence'); expect(button('Save reviewed outcome').disabled).toBe(false);
  await click(button('Cancel')); expect(document.querySelector('[role="dialog"]')).toBeNull(); expect(mocks.review).not.toHaveBeenCalled();
});

test('malformed feedback data shows recovery instead of crashing the admin page',async()=>{mocks.load.mockResolvedValueOnce({feedback:{unexpected:true}});await render();expect(host.querySelector('[role="alert"]').textContent).toContain('Feedback could not be read');});

test('simultaneous review submissions send one command',async()=>{let finish;mocks.review.mockImplementation(()=>new Promise(resolve=>finish=resolve));await render();await click(button('Review outcome'));await fill('Reviewed clinical outcome','Synthetic outcome');await fill('Evidence and review rationale','Synthetic review rationale');await act(async()=>{const form=document.querySelector('form');form.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));form.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));});expect(mocks.review).toHaveBeenCalledOnce();await act(async()=>finish({status:'success'}));});
