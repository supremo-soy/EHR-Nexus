import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const auth = vi.hoisted(() => ({ value: { userRole: 'Doctor', userProfile: null } }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => auth.value }));
import SetupNotice from '../frontend-web/src/components/ui/SetupNotice.jsx';
import { missingSetup, setupChecklist } from '../frontend-web/src/utils/setupChecklist.js';
let host, root;
beforeEach(() => { globalThis.IS_REACT_ACT_ENVIRONMENT = true; host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const show = async (role, profile, open = vi.fn()) => { auth.value = { userRole: role, userProfile: profile }; await act(async () => root.render(React.createElement(SetupNotice, { onOpenSettings: open }))); return open; };

test('the activation checklist matches what each setup page asks for', () => {
  expect(setupChecklist('secretary')).toEqual(['Your mobile number']);
  expect(setupChecklist('patient')).toEqual(['Your date of birth, as recorded by the clinic']);
  expect(setupChecklist('patient', { clinicLink: true })).toEqual(['The password you already use for EHR Nexus']);
  expect(setupChecklist('doctor')).toHaveLength(5);
  expect(setupChecklist('doctor', { solo: true })).toContain('Your practice name and address');
});
test('existing accounts are told exactly what is missing', () => {
  expect(missingSetup('Doctor', { prcNumber: '1' }).map(([label]) => label)).toEqual(['PTR number', 'signature', 'mobile number']);
  expect(missingSetup('Doctor', { prcNumber: '1', ptrNumber: '2', signatureUrl: 'data:image/png;base64,AA', phone: '0917' })).toEqual([]);
  expect(missingSetup('Secretary', {}).map(([label]) => label)).toEqual(['mobile number']);
  // Older accounts keep the number under contactNumber or mobileNumber; they are not asked again.
  expect(missingSetup('Secretary', { contactNumber: '0917 555 0101' })).toEqual([]);
  expect(missingSetup('Secretary', { mobileNumber: '0917 555 0101' })).toEqual([]);
  expect(missingSetup('Patient', {})).toEqual([]);
});
test('the notice lists missing items, opens Settings, and disappears once complete', async () => {
  const open = await show('Doctor', { prcNumber: '1', phone: '0917 555 0101' });
  expect(host.textContent).toContain('Add your PTR number and signature in Settings.');
  expect(host.textContent).toContain('Prescriptions cannot be signed');
  await act(async () => [...host.querySelectorAll('button')].find(node => node.textContent === 'Open Settings').click());
  expect(open).toHaveBeenCalledWith('profile');
  await show('Doctor', { prcNumber: '1', ptrNumber: '2', signatureUrl: 'data:image/png;base64,AA', phone: '0917 555 0101' });
  expect(host.textContent).toBe('');
  await show('Secretary', {});
  expect(host.textContent).toContain('Add your mobile number in Settings.');
  expect(host.textContent).not.toContain('Prescriptions');
});
