import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ uid: 'clinic-admin', role: 'ClinicAdmin', api: new Proxy({}, { get: (target, key) => target[key] ||= vi.fn() }) }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.uid ? { uid: mocks.uid } : null, userRole: mocks.uid ? mocks.role : null, userProfile: { clinic: 'General Clinic' }, login: vi.fn() }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: mocks.api }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: vi.fn() }) }));
vi.mock('../frontend-web/src/services/sessionAuth', () => ({ signIn: vi.fn(), recoverPassword: vi.fn() }));
vi.mock('../frontend-web/src/services/secretaryActivation', () => ({ activateSecretary: vi.fn(async () => ({ data: { state: 'active' } })) }));
import Login from '../frontend-web/src/pages/Login';
import ClinicRegistration from '../frontend-web/src/pages/ClinicRegistration';
import SecretaryActivation from '../frontend-web/src/pages/SecretaryActivation';
import Clinics from '../frontend-web/src/pages/admin/Clinics';
import ClinicStaff from '../frontend-web/src/pages/clinic/ClinicStaff';
import ClinicHome from '../frontend-web/src/pages/clinic/ClinicHome';
import ClinicDetails from '../frontend-web/src/pages/clinic/ClinicDetails';
import SecretaryInvitations from '../frontend-web/src/components/settings/SecretaryInvitations';
import { activateSecretary } from '../frontend-web/src/services/secretaryActivation';
import { registrationProblem } from '../frontend-web/src/utils/clinicRegistration';
import { portalForRole } from '../frontend-web/src/utils/portalRoles';
const h = React.createElement, api = mocks.api;
let host, root;
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; mocks.uid = 'clinic-admin'; mocks.role = 'ClinicAdmin';
  for (const key of Object.keys(api)) api[key].mockReset();
  window.history.replaceState(null, '', '/'); sessionStorage.clear();
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = async (component, props) => { await act(async () => root.render(h(MemoryRouter, null, h(component, props)))); await act(async () => {}); };
const button = label => [...document.querySelectorAll('button')].find(node => node.textContent.trim() === label);
const click = async label => { await act(async () => button(label).click()); await act(async () => {}); };
const set = async (selector, value) => act(async () => {
  const node = document.querySelector(selector), type = node.tagName === 'TEXTAREA' ? HTMLTextAreaElement : node.tagName === 'SELECT' ? HTMLSelectElement : HTMLInputElement;
  Object.getOwnPropertyDescriptor(type.prototype, 'value').set.call(node, value);
  node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
});
const submit = async selector => { await act(async () => document.querySelector(selector).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))); await act(async () => {}); };
const details = { clinicName: 'Synthetic Clinic', address: '1 Sample Street', phone: '032 000 0000', f_name: 'Casey', l_name: 'Manager', adminPhone: '0917 000 1111', adminEmail: 'manager@clinic.test', businessPermitNumber: 'BP-1234' };

test('the sign-in page offers clinic registration and the role has its own portal', async () => {
  mocks.uid = undefined; await render(Login);
  expect(host.querySelector('a[href="/clinic/register"]').textContent).toContain('Register your clinic');
  expect(portalForRole('ClinicAdmin')).toBe('/clinic');
});

test('registration explains each missing detail before anything is sent', () => {
  const good = { ...details, confirmed: true };
  expect(registrationProblem(good)).toBe('');
  for (const [change, text] of [[{ clinicName: ' ' }, 'clinic name'], [{ address: '' }, 'address'], [{ phone: '' }, 'phone or the clinic email'], [{ email: 'x' }, 'valid clinic email'],
    [{ businessPermitNumber: '' }, 'permit number or the DOH'], [{ dohLicenseNumber: '<b>' }, 'as printed'], [{ l_name: '' }, 'first and last name'], [{ adminPhone: '12' }, 'mobile number'], [{ adminEmail: 'no' }, 'valid email'], [{ confirmed: false }, 'Confirm']]) {
    expect(registrationProblem({ ...good, ...change })).toContain(text);
  }
  expect(registrationProblem({ ...good, phone: '', email: 'front@clinic.test', businessPermitNumber: '', dohLicenseNumber: 'DOH-77' })).toBe('');
});

test('a registration keeps its key on retry, has no password field and shows a reference', async () => {
  api.submitClinicRegistration.mockRejectedValueOnce(new Error('Connection lost')).mockResolvedValue({ reference: 'ABC1234567' });
  await render(ClinicRegistration);
  expect(host.querySelector('input[type="password"]')).toBeNull();
  for (const [name, value] of Object.entries(details)) await set(`input[name="${name}"]`, value);
  await submit('form'); expect(api.submitClinicRegistration).not.toHaveBeenCalled(); expect(host.querySelector('[role="alert"]').textContent).toContain('Confirm');
  await act(async () => host.querySelector('input[name="confirmed"]').click());
  await submit('form'); expect(host.querySelector('[role="alert"]').textContent).toContain('Connection lost');
  await submit('form'); expect(host.textContent).toContain('ABC1234567');
  const [first, second] = api.submitClinicRegistration.mock.calls.map(call => call[0]);
  expect(first).toMatchObject({ ...details, confirmed: true }); expect(second.idempotencyKey).toBe(first.idempotencyKey);
});

test('the clinic administrator sets up the account from a private link', async () => {
  window.history.replaceState(null, '', '/clinic/activate#invitation=' + 'a'.repeat(64) + '&token=' + 'b'.repeat(43) + '&oobCode=code');
  await render(SecretaryActivation, { accountKind: 'clinic' });
  expect(host.querySelector('h1').textContent).toBe('Set up your clinic administrator account');
  expect(host.querySelectorAll('canvas,[name="prc"]')).toHaveLength(0);
  await set('input[type="email"]', 'manager@clinic.test'); await set('input[type="password"]', 'Synthetic123'); await submit('form');
  expect(activateSecretary).not.toHaveBeenCalled();
  await set('input[type="tel"]', '0917 000 1111'); await submit('form');
  expect(activateSecretary.mock.calls[0][1]).toBe('clinic'); expect(activateSecretary.mock.calls[0][0]).toMatchObject({ phone: '0917 000 1111', passwordSetupCode: 'code' });
  expect(host.textContent).toContain('Your account is ready');
});

const registration = { id: 'r1', reference: 'REF0000001', state: 'pending-review', revision: 0, clinic: { name: 'New Clinic', address: 'Street', phone: '032 1', email: '' }, ...details, f_name: 'Casey', l_name: 'Manager', submittedAt: '2026-11-25T01:00:00Z', sameClinicName: false, repeatedEmail: false };
const adminReads = (over = {}) => { mocks.role = 'Administrator'; mocks.uid = 'admin'; api.getRegisteredClinics.mockResolvedValue(over.clinics || []); api.getClinicRegistrations.mockResolvedValue(over.registrations || []); api.getDoctorInvitations.mockResolvedValue(over.earlier || []); };

test('the administrator verifies a registration with its current revision', async () => {
  adminReads({ registrations: [registration] });
  api.reviewClinicRegistration.mockResolvedValue({ state: 'approved', invitation: { deliveryState: 'sent' } });
  await render(Clinics); expect(host.textContent).toContain('BP-1234');
  await click('Approve verified clinic');
  expect(api.reviewClinicRegistration).toHaveBeenCalledWith('r1', { action: 'approve', expectedRevision: 0 });
  expect(host.querySelector('[role="status"]').textContent).toContain('Clinic approved. Invitation sent');
});

test('a duplicate clinic name cannot be approved and a refusal sends its reason', async () => {
  adminReads({ registrations: [{ ...registration, sameClinicName: true }] });
  api.reviewClinicRegistration.mockResolvedValue({ state: 'rejected', emailSent: false });
  await render(Clinics); expect(button('Approve verified clinic').disabled).toBe(true); expect(host.textContent).toContain('already registered');
  await click('Refuse'); await set('textarea[name="reason"]', 'Permit not found'); await submit('form[aria-label="Refuse registration"]');
  expect(api.reviewClinicRegistration).toHaveBeenCalledWith('r1', { action: 'reject', expectedRevision: 0, reason: 'Permit not found' });
  expect(host.textContent).toContain('email could not be sent');
});

test('adding a clinic invites its administrator, and a failed invitation is not reported as sent', async () => {
  adminReads();
  api.registerClinic.mockResolvedValue({ id: 'c1' }); api.inviteClinicAdministrator.mockRejectedValue(new Error('An account already uses this email.'));
  await render(Clinics); await click('Add clinic');
  for (const [name, value] of [['name', 'Added'], ['address', 'Street'], ['phone', '032 1']]) await set(`form[aria-label="Add a clinic"] input[name="${name}"]`, value);
  for (const [name, value] of [['f_name', 'Alex'], ['l_name', 'Rivera']]) await set(`form[aria-label="Add a clinic"] input[name="${name}"]`, value);
  await submit('form[aria-label="Add a clinic"]');
  expect(api.inviteClinicAdministrator.mock.calls[0][0]).toBe('c1');
  expect(host.querySelector('[role="alert"]').textContent).toContain('was not invited'); expect(host.textContent).not.toContain('Invitation sent');
});

test('each clinic shows its administrator and only the actions that apply', async () => {
  const pending = { id: 'i1', state: 'pending', deliveryState: 'sent', revision: 2, canResend: true, canRevoke: true };
  adminReads({ clinics: [{ id: 'a', name: 'Active Clinic', clinicAdmin: { state: 'active', name: 'Casey', email: 'c@x.test' } }, { id: 'b', name: 'Waiting Clinic', clinicAdmin: { state: 'invited', invitation: pending } }, { id: 'c', name: 'Empty Clinic', clinicAdmin: { state: 'none' } }] });
  api.manageClinicAdministratorInvitation.mockResolvedValue({ deliveryState: 'sent' });
  await render(Clinics);
  expect([...host.querySelectorAll('button')].filter(node => node.textContent === 'Invite administrator')).toHaveLength(1);
  await click('Resend invitation'); expect(api.manageClinicAdministratorInvitation).toHaveBeenCalledWith('i1', { action: 'resend', expectedRevision: 2 });
  expect(button('Invite a doctor')).toBeUndefined(); expect(host.querySelector('[aria-label="Earlier doctor invitations"]')).toBeNull();
});

test('a failed clinic list is an error, never an empty list', async () => {
  adminReads(); api.getClinicRegistrations.mockRejectedValue(new Error('Offline'));
  await render(Clinics); expect(host.querySelector('[role="alert"]').textContent).toContain('Offline'); expect(host.textContent).not.toContain('No clinic is waiting');
});

const member = (over = {}) => ({ id: 'd1', role: 'Doctor', name: 'Alex Rivera', email: 'alex@x.test', specialty: 'Pediatrics', prcNumber: '001', isActive: true, invitationPending: false, accessRevision: 3, otherClinics: false, canReactivate: false, ...over });
const clinicReads = ({ team = [], doctors = [], secretaries = [], requests = [], email = true } = {}) => { api.getClinicTeam.mockResolvedValue({ data: team, emailConfigured: email }); api.getClinicDoctorInvitations.mockResolvedValue(doctors); api.getClinicSecretaryInvitations.mockResolvedValue(secretaries); api.getClinicDoctorRequests.mockResolvedValue(requests); };

test('a clinic approves a doctor after checking the PRC number', async () => {
  clinicReads({ doctors: [{ id: 'i1', name: 'Alex', email: 'alex@x.test', state: 'awaiting-approval', revision: 4, specialty: 'Pediatrics', prcNumber: '0012345', ptrNumber: 'P1', signatureProvided: true, canRevoke: true }] });
  api.manageClinicDoctorInvitation.mockResolvedValue({ state: 'active' });
  await render(ClinicStaff, { role: 'Doctor' }); expect(host.textContent).toContain('PRC 0012345');
  await click('Approve verified doctor'); expect(api.manageClinicDoctorInvitation).toHaveBeenCalledWith('i1', { action: 'approve', expectedRevision: 4 });
});

test('inviting never asks for a password, role or clinic and keeps its key on retry', async () => {
  clinicReads(); api.inviteClinicSecretary.mockRejectedValueOnce(new Error('Unconfirmed')).mockResolvedValue({ deliveryState: 'sent' });
  await render(ClinicStaff, { role: 'Secretary' });
  expect(host.querySelector('input[type="password"]')).toBeNull();
  await set('input[name="f_name"]', 'Sam'); await set('input[name="l_name"]', 'Desk'); await set('input[name="email"]', 'desk@x.test'); await set('select[name="position"]', 'nurse');
  await submit('form[aria-label="Invite a secretary"]'); expect(host.querySelector('[role="alert"]').textContent).toContain('Unconfirmed');
  await submit('form[aria-label="Invite a secretary"]');
  const [first, second] = api.inviteClinicSecretary.mock.calls.map(call => call[0]);
  expect(Object.keys(first).sort()).toEqual(['email', 'f_name', 'idempotencyKey', 'l_name', 'm_name', 'position']); expect(second.idempotencyKey).toBe(first.idempotencyKey);
  expect(host.querySelector('[role="status"]').textContent).toContain('Invitation sent'); expect(host.textContent).not.toContain('Ask a doctor');
});

test('deactivation needs confirmation and carries the displayed revision', async () => {
  clinicReads({ team: [member()] }); api.updateClinicStaffAccess.mockResolvedValue({});
  await render(ClinicStaff, { role: 'Doctor' }); await click('Deactivate'); expect(api.updateClinicStaffAccess).not.toHaveBeenCalled();
  await click('Keep as is'); expect(api.updateClinicStaffAccess).not.toHaveBeenCalled();
  await click('Deactivate'); await click('Confirm'); expect(api.updateClinicStaffAccess).toHaveBeenCalledWith('d1', { isActive: false, expectedRevision: 3 });
});

test('a doctor of another clinic is removed, and an account disabled by EHR Nexus cannot be restored here', async () => {
  clinicReads({ team: [member({ otherClinics: true }), member({ id: 'd2', name: 'Sam', isActive: false })] }); api.removeClinicDoctor.mockResolvedValue({});
  await render(ClinicStaff, { role: 'Doctor' });
  expect(button('Deactivate')).toBeUndefined(); expect(button('Activate')).toBeUndefined(); expect(host.textContent).toContain('Disabled by EHR Nexus');
  await click('Remove from clinic'); await click('Confirm'); expect(api.removeClinicDoctor).toHaveBeenCalledWith('d1', { expectedRevision: 3 });
});

test('unconfigured email blocks the invitation form and secretaries never appear among doctors', async () => {
  clinicReads({ email: false, team: [member({ id: 's1', role: 'Secretary', name: 'Front Desk' })] });
  await render(ClinicStaff, { role: 'Doctor' });
  expect(button('Send invitation').closest('fieldset').disabled).toBe(true); expect(host.textContent).not.toContain('Front Desk');
});

test('the overview points to approvals and first steps', async () => {
  clinicReads({ doctors: [{ id: 'i', state: 'awaiting-approval' }] }); api.getClinicOverview.mockResolvedValue({ name: 'Synthetic Clinic', address: 'Street' });
  await render(ClinicHome); expect(host.textContent).toContain('1 doctor is waiting for your approval'); expect(host.textContent).toContain('Invite a secretary, who registers the patients');
});

test('clinic details save only address and contact with the current revision', async () => {
  api.getClinicOverview.mockResolvedValue({ id: 'c', name: 'Synthetic Clinic', address: 'Old', phone: '032 1', email: '', revision: 2, businessPermitNumber: 'BP-1' }); api.saveClinicOverview.mockResolvedValue({});
  await render(ClinicDetails); expect(host.querySelector('input[name="name"]')).toBeNull();
  await set('input[name="phone"]', ''); await submit('form'); expect(api.saveClinicOverview).not.toHaveBeenCalled();
  await set('input[name="phone"]', '032 2'); await set('input[name="address"]', 'New'); await submit('form');
  expect(api.saveClinicOverview).toHaveBeenCalledWith({ address: 'New', phone: '032 2', email: '', expectedRevision: 2 });
});

test('a doctor whose clinic has an administrator sees the team, not the invitation form, and answers clinic requests', async () => {
  mocks.role = 'Doctor'; mocks.uid = 'doctor-a'; api.getSecretaries.mockResolvedValue([]); api.getSecretaryInvitations.mockResolvedValue({ data: [], emailConfigured: true, invitableClinics: [] });
  api.getClinicRequests.mockResolvedValue([{ id: 'q1', clinicName: 'Other Clinic', revision: 1 }]); api.answerClinicRequest.mockResolvedValue({});
  await render(SecretaryInvitations);
  expect(button('Send invitation')).toBeUndefined(); expect(host.textContent).toContain('Your clinic administrator registers the secretaries.');
  await click('Accept'); expect(api.answerClinicRequest).toHaveBeenCalledWith('q1', { action: 'accept', expectedRevision: 1 });
});
