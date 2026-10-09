import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import WorkspaceFollowUp from '../frontend-web/src/pages/workspace/WorkspaceFollowUp.jsx';
import { compatibleLabTrend } from '../frontend-web/src/utils/labTrends.js';

const mocks = vi.hoisted(() => ({ api: { completeEncounter: vi.fn() }, navigate: vi.fn(), toast: vi.fn(), context: null,
  draft: { saveDraft: vi.fn(), clearDraft: vi.fn() } }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: mocks.api }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: { uid: 'doctor-a' }, userRole: 'Doctor' }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('react-router-dom', () => ({ useNavigate: () => mocks.navigate, useOutletContext: () => mocks.context }));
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
  mocks.draft.saveDraft.mockResolvedValue({});
  mocks.draft.clearDraft.mockResolvedValue({});
  mocks.api.completeEncounter.mockResolvedValue({ completion: { status: 'Finalized', documentStatus: 'pending' } });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
  await act(async () => root.render(React.createElement(Harness)));
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
async function sign() {
  const button = [...host.querySelectorAll('button')].find(b => b.textContent.includes('Complete Session'));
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
  expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('PDF is pending'), 'success');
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
