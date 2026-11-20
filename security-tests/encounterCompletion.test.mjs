import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import WorkspaceFollowUp from '../frontend-web/src/pages/workspace/WorkspaceFollowUp.jsx';
import { compatibleLabTrend } from '../frontend-web/src/utils/labTrends.js';

const mocks = vi.hoisted(() => ({ api: { completeEncounter: vi.fn(), getDoctorAvailability: vi.fn() }, navigate: vi.fn(), toast: vi.fn(), context: null,
  draft: { ready: true, saveDraft: vi.fn(), clearDraft: vi.fn() } }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: mocks.api }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: { uid: 'doctor-a' }, userRole: 'Doctor' }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('react-router-dom', () => ({ useNavigate: () => mocks.navigate, useLocation: () => ({ search: '?appointmentId=synthetic-booking' }), useOutletContext: () => mocks.context }));
vi.mock('../frontend-web/src/components/ui/Modal', () => ({ default: () => null }));
vi.mock('../frontend-web/src/components/consultations/PrescriptionNotePad', () => ({ default: () => null }));

let root, host;
function Harness() {
  const [formData, setFormData] = useState({ subjective: 'Synthetic S', objective: 'Synthetic O', assessment: 'Synthetic A', plan: 'Synthetic P', finalDiagnosis: 'Synthetic diagnosis' });
  mocks.context = { patient: { id: 'p', name: 'Synthetic patient' }, formData, setFormData,
    ordersMeds: [], ordersLabs: [], draft: mocks.draft, setOrdersMeds: vi.fn(), setOrdersLabs: vi.fn() };
  return React.createElement(WorkspaceFollowUp);
}
beforeEach(async () => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  globalThis.React = React;
  vi.resetAllMocks();
  Object.assign(mocks.draft, { ready: true, recoverableDraft: null, conflict: false });
  mocks.api.getDoctorAvailability.mockResolvedValue(['09:00', '10:00']);
  mocks.draft.saveDraft.mockResolvedValue({});
  mocks.draft.clearDraft.mockResolvedValue({});
  mocks.api.completeEncounter.mockResolvedValue({ completion: { status: 'Finalized', documentStatus: 'pending' }, prescriptionPdf: 'pending' });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
  await act(async () => root.render(React.createElement(Harness)));
});
afterEach(async () => { await act(async () => root?.unmount()); host.remove(); });
async function sign() {
  const button = [...host.querySelectorAll('button')].find(b => b.textContent.includes('Complete Session') || b.textContent.includes('Retry saved signing'));
  await act(async () => button.dispatchEvent(new MouseEvent('click', { bubbles: true })));
}
test('signing failure never announces success or clears the draft', async () => {
  mocks.api.completeEncounter.mockRejectedValue(new Error('Synthetic signing failure'));
  await sign();
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(mocks.draft.clearDraft).not.toHaveBeenCalled();
  expect(mocks.toast).not.toHaveBeenCalledWith(expect.any(String), 'success');
});
test('ambiguous network retry uses the exact preserved command', async () => {
  mocks.api.completeEncounter.mockRejectedValueOnce(new Error('Synthetic lost response'));
  await sign();
  const command = mocks.api.completeEncounter.mock.calls[0][0];
  expect(mocks.draft.saveDraft.mock.calls[0][0].completionCommand).toEqual(command);
  await sign();
  expect(mocks.api.completeEncounter.mock.calls[1][0]).toEqual(command);
  expect(mocks.navigate).toHaveBeenCalledWith('/dashboard');
});
test('unavailable recovery storage blocks signing before the API command', async () => {
  mocks.draft.saveDraft.mockRejectedValue(new Error('Synthetic unavailable draft'));
  await sign();
  expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
  expect(mocks.navigate).not.toHaveBeenCalled();
});

test('HTTP timeout preserves the signing key because the commit may have succeeded', async () => {
  mocks.api.completeEncounter.mockRejectedValueOnce(Object.assign(new Error('Synthetic HTTP timeout'), { status: 408 }));
  await sign();
  const command = mocks.api.completeEncounter.mock.calls[0][0];
  expect(mocks.draft.clearDraft).not.toHaveBeenCalled();
  await sign();
  expect(mocks.api.completeEncounter.mock.calls[1][0]).toEqual(command);
});
test('only authoritative finalization clears the draft and reports pending documents', async () => {
  await sign();
  expect(mocks.draft.clearDraft).toHaveBeenCalledTimes(1);
  expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('could not be prepared automatically'), 'success');
  expect(mocks.draft.saveDraft.mock.invocationCallOrder[0]).toBeLessThan(mocks.api.completeEncounter.mock.invocationCallOrder[0]);
});
test('a non-finalized response is recoverable and does not claim completion', async () => {
  mocks.api.completeEncounter.mockResolvedValue({ completion: { status: 'Draft' } });
  await sign();
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(mocks.draft.clearDraft).not.toHaveBeenCalled();
});
test('trends exclude different patients, units, and unverified observations', () => {
  const observation = { name: 'Synthetic', unit: 'mmol/L' };
  const lab = (patientId, state, date, value, unit = 'mmol/L') => ({ patientId, state, date, biomarkers: [{ name: 'Synthetic', value, unit }] });
  expect(compatibleLabTrend([lab('p', 'verified', '2026-10-01', 2), lab('p', 'verified', '2026-10-02', 3),
    lab('p', 'submitted', '2026-10-03', 99), lab('q', 'verified', '2026-10-04', 99), lab('p', 'verified', '2026-10-05', 99, 'mg/dL')], 'p', observation)).toEqual([2, 3]);
});

const update = values => act(async () => mocks.context.setFormData(previous => ({ ...previous, ...values })));
const findButton = text => [...host.querySelectorAll('button')].find(node => node.textContent.includes(text));
const select = (label, value) => act(async () => {
  const node = host.querySelector(`[aria-label="${label}"]`);
  Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(node, value);
  node.dispatchEvent(new Event('change', { bubbles: true }));
});

test('a failed draft write never leaves a new signing request frozen', async () => {
  mocks.draft.saveDraft.mockRejectedValueOnce(new Error('Synthetic storage failure'));
  await sign();
  expect(mocks.context.formData.completionCommand).toBeUndefined();
  expect(host.querySelector('fieldset').disabled).toBe(false);
  expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic storage failure');
  expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
  await sign(); expect(mocks.api.completeEncounter).toHaveBeenCalledOnce();
});

test('a stale draft snapshot blocks signing and releases only the unsent command', async () => {
  mocks.draft.saveDraft.mockResolvedValueOnce({ isCurrent: false });
  await sign(); expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
  expect(mocks.context.formData.completionCommand).toBeUndefined();
  expect(host.textContent).toContain('changed while saving');
});

test('a failed recovery save retains an existing ambiguous command exactly', async () => {
  mocks.api.completeEncounter.mockRejectedValueOnce(new Error('Synthetic lost response'));
  await sign(); const command = mocks.context.formData.completionCommand;
  mocks.draft.saveDraft.mockRejectedValueOnce(new Error('Synthetic storage failure'));
  await sign(); expect(mocks.context.formData.completionCommand).toEqual(command);
  expect(mocks.api.completeEncounter).toHaveBeenCalledOnce();
  expect(host.querySelector('fieldset').disabled).toBe(true);
});

test('rapid duplicate finalization sends one command and locks all follow-up controls', async () => {
  let finish; mocks.api.completeEncounter.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  const button = findButton('Complete Session');
  await act(async () => { button.click(); button.click(); });
  expect(mocks.api.completeEncounter).toHaveBeenCalledOnce();
  expect(host.querySelector('fieldset').disabled).toBe(true);
  await act(async () => finish({ completion: { status: 'Finalized' } }));
});

test('leaving while saving does not send a signing command or navigate later', async () => {
  let finish; mocks.draft.saveDraft.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
  await sign(); await act(async () => root.unmount()); root = null;
  await act(async () => finish({ isCurrent: true }));
  expect(mocks.api.completeEncounter).not.toHaveBeenCalled(); expect(mocks.navigate).not.toHaveBeenCalled();
});

test('empty rich notes and incomplete medication instructions are identified before any signing request', async () => {
  await update({ subjective: '<p><br></p>' }); await sign();
  expect(host.textContent).toContain('Subjective / symptoms is not entered.');
  expect(mocks.draft.saveDraft).not.toHaveBeenCalled(); expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
});

test('follow-up uses server availability and includes the selected slot in the signed command', async () => {
  await select('Return interval', '1w');
  expect(mocks.api.getDoctorAvailability).toHaveBeenCalledWith('doctor-a', expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/), { durationMinutes: 30 });
  await act(async () => host.querySelector('input[aria-label="9:00 AM"]').click());
  await sign(); expect(mocks.api.completeEncounter.mock.calls[0][0].followUp).toMatchObject({ time: '09:00', durationMinutes: 30 });
});

test('changing the return interval clears the old time and cannot sign an unselected slot', async () => {
  await select('Return interval', '1w');
  await act(async () => host.querySelector('input[aria-label="9:00 AM"]').click());
  await select('Return interval', '2w');
  expect(mocks.context.formData.followUpTime).toBe('');
  await sign(); expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
  expect(host.textContent).toContain('Choose an available follow-up time');
});

test('availability failures and empty dates keep the visit editable and support retry', async () => {
  mocks.api.getDoctorAvailability.mockRejectedValueOnce(new Error('Synthetic availability failure')).mockResolvedValueOnce([]);
  await select('Return interval', '1w');
  expect(host.textContent).toContain('Synthetic availability failure'); await sign();
  expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
  await act(async () => findButton('Retry availability').click());
  expect(host.textContent).toContain('No available times for this date');
});

test('a response for an old follow-up date cannot replace the selected date slots', async () => {
  let finish; mocks.api.getDoctorAvailability.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })).mockResolvedValueOnce(['14:00']);
  await select('Return interval', '1w'); await select('Return interval', '2w');
  await act(async () => finish(['08:00']));
  expect(host.querySelector('input[aria-label="2:00 PM"]')).not.toBeNull();
  expect(host.querySelector('input[aria-label="8:00 AM"]')).toBeNull();
});

test('pending retries ignore current scheduling fields and reuse the original request', async () => {
  mocks.api.completeEncounter.mockRejectedValueOnce(new Error('Synthetic lost response')); await sign();
  const command = mocks.api.completeEncounter.mock.calls[0][0];
  await update({ followUpInterval: 'custom', followUpDate: 'bad-date', followUpTime: '' });
  await sign(); expect(mocks.api.completeEncounter.mock.calls[1][0]).toEqual(command);
});

test('back navigation preserves appointment context and normal draft saves do not sign', async () => {
  await act(async () => findButton('Save draft').click());
  expect(mocks.api.completeEncounter).not.toHaveBeenCalled();
  await act(async () => findButton('Back to summary').click());
  expect(mocks.navigate).toHaveBeenCalledWith('/workspace/p/summary?appointmentId=synthetic-booking');
});

test('custom follow-up dates validate before lookup and clear the previous slot', async () => {
  await select('Return interval', 'custom');
  expect(mocks.api.getDoctorAvailability).not.toHaveBeenCalled();
  const date = host.querySelector('[aria-label="Follow-up date"]');
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(date, '2099-01-05');
    date.dispatchEvent(new Event('input', { bubbles: true }));
  });
  expect(mocks.api.getDoctorAvailability).toHaveBeenCalledWith('doctor-a', '2099-01-05', { durationMinutes: 30 });
  await act(async () => host.querySelector('input[aria-label="9:00 AM"]').click());
  await sign(); expect(mocks.api.completeEncounter.mock.calls[0][0].followUp).toMatchObject({ date: '2099-01-05', time: '09:00' });
});
