import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, createMemoryRouter, RouterProvider } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ uid: 'clinic-admin', role: 'ClinicAdmin', logout: vi.fn(async () => {}), api: new Proxy({}, { get: (target, key) => target[key] ||= vi.fn() }) }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.uid ? { uid: mocks.uid } : null, userRole: mocks.uid ? mocks.role : null, userProfile: { clinic: 'General Clinic' }, login: vi.fn(), logout: mocks.logout }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: mocks.api }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: vi.fn() }) }));
vi.mock('../frontend-web/src/services/sessionAuth', () => ({ signIn: vi.fn(), recoverPassword: vi.fn() }));
vi.mock('../frontend-web/src/services/secretaryActivation', () => ({ activateSecretary: vi.fn(async () => ({ data: { state: 'active' } })) }));
import ClinicLayout from '../frontend-web/src/layouts/ClinicLayout';
import Login from '../frontend-web/src/pages/Login';
import ClinicRegistration from '../frontend-web/src/pages/ClinicRegistration';
import SecretaryActivation from '../frontend-web/src/pages/SecretaryActivation';
import Clinics from '../frontend-web/src/pages/admin/Clinics';
import ClinicStaff from '../frontend-web/src/pages/clinic/ClinicStaff';
import ClinicHome from '../frontend-web/src/pages/clinic/ClinicHome';
import ClinicSubscription from '../frontend-web/src/pages/clinic/ClinicSubscription';
import ClinicDetail from '../frontend-web/src/pages/admin/ClinicDetail';
import SubscriptionNotice from '../frontend-web/src/components/ui/SubscriptionNotice';
import { peso, planAction, safeCheckout, subscriptionSentence } from '../frontend-web/src/utils/subscriptions';
import { attentionItems, daysLeft } from '../frontend-web/src/utils/clinicOverview';
import ClinicDetails from '../frontend-web/src/pages/clinic/ClinicDetails';
import ClinicPatientAccounts from '../frontend-web/src/pages/clinic/ClinicPatientAccounts';
import SecretarySchedules from '../frontend-web/src/pages/secretary/SecretarySchedules';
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
  expect(host.querySelector('a[href="/clinic/register"]').textContent).toBe('Register a clinic'); expect(host.textContent).toContain('New to EHR Nexus?');
  expect(portalForRole('ClinicAdmin')).toBe('/clinic');
});

test('the phone app offers no clinic registration and sends clinic administrators to a browser', async () => {
  const agent = vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Mozilla/5.0 EHRNexusAndroidWeb/1.5.2');
  try {
    mocks.uid = undefined; await render(Login); expect(host.querySelector('a[href="/clinic/register"]')).toBeNull(); expect(button('Sign in')).toBeTruthy();
    mocks.uid = 'clinic-admin'; await render(ClinicLayout);
    expect(host.textContent).toContain('Use a browser for clinic administration'); expect(host.querySelector('a[href="/clinic/subscription"]')).toBeNull();
    await click('Sign out'); expect(mocks.logout).toHaveBeenCalledTimes(1);
  } finally { agent.mockRestore(); }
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

test('the clinic list shows only the name and access; each clinic opens to its own page, and all payments are one tab', async () => {
  adminReads({ clinics: [{ id: 'a', name: 'Active Clinic', clinicAdmin: { state: 'active', name: 'Casey', email: 'c@x.test' } }] });
  api.getSubscriptions.mockResolvedValue({ clinics: [{ clinicId: 'a', clinicName: 'Active Clinic', status: 'active', plan: 'pro', planLabel: 'Pro' }],
    payments: [{ id: 'pay_1', clinicId: 'a', clinicName: 'Active Clinic', plan: 'pro', interval: 'yearly', amountMinor: 999000, paidAt: '2026-11-25T02:00:00Z', periodEnd: '2027-11-25T02:00:00Z' }] });
  await render(Clinics);
  // Plan, address and administrator live on the clinic's own page, not in the list.
  expect(host.textContent).not.toContain('Pro plan'); expect(host.textContent).not.toContain('Casey');
  expect([...host.querySelectorAll('a')].filter(node => node.getAttribute('href') === '/admin/clinics/a').length).toBeGreaterThan(0);
  await click('Payments1'); expect(host.textContent).toContain('₱9,990'); expect(button('Receipt')).toBeDefined();
});

test('clinic records are tabs of searchable pages that open on the work to do', async () => {
  const tabs = () => [...host.querySelectorAll('[aria-label="Clinic records"] button')].map(node => node.textContent);
  const earlier = { id: 'e1', name: 'George', email: 'g@x.test', clinic: 'Toledo', state: 'pending', revision: 3, canResend: true, canRevoke: true };
  adminReads({ registrations: [registration, ...Array.from({ length: 12 }, (_, n) => ({ ...registration, id: 'd' + n, reference: 'DONE' + n, state: n ? 'approved' : 'rejected', reason: n ? '' : 'No permit', clinic: { ...registration.clinic, name: 'Done ' + n } }))],
    clinics: Array.from({ length: 23 }, (_, n) => ({ id: 'c' + n, name: `Clinic ${n}`, clinicAdmin: { state: n === 22 ? 'none' : 'active' } })), earlier: [earlier] });
  await render(Clinics); expect(tabs()).toEqual(['To verify1', 'Clinics23', 'Reviewed12', 'Earlier invitations1']);
  expect(host.querySelector('[aria-label="Registrations to verify"]')).toBeTruthy(); expect(host.querySelectorAll('section')).toHaveLength(1);
  await click('Clinics23'); expect(host.querySelectorAll('section li')).toHaveLength(10); expect(host.textContent).toContain('1–10 of 23'); expect(host.querySelector('section').textContent).toContain('ClinicAdministrator accessActions');
  await click('Next'); await click('Next'); expect(host.querySelectorAll('section li')).toHaveLength(3); expect(button('Next').disabled).toBe(true);
  await set('input[type="search"]', 'clinic 7'); expect(host.textContent).toContain('1–1 of 1');
  await set('input[type="search"]', ''); await set('section select', 'none'); expect(host.querySelectorAll('section li')).toHaveLength(1); expect(button('Invite administrator')).toBeTruthy();
  await set('input[type="search"]', 'zzz'); expect(host.textContent).toContain('Nothing matches your search.');
  await click('Reviewed12'); expect(host.querySelector('input[type="search"]').value).toBe(''); await set('section select', 'rejected'); expect(host.textContent).toContain('No permit');
  api.manageDoctorInvitation.mockImplementation(async () => { adminReads(); return { state: 'revoked' }; });
  await click('Earlier invitations1'); await click('Cancel invitation'); expect(api.manageDoctorInvitation).toHaveBeenCalledWith('e1', { action: 'revoke', expectedRevision: 3 });
  // The tab disappears with its last record.
  expect(tabs()).toEqual(['To verify0', 'Clinics0', 'Reviewed0']); expect(host.querySelector('[aria-label="Registered clinics"]')).toBeTruthy();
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
  expect(host.querySelector('input[type="password"]')).toBeNull(); expect(host.textContent).not.toContain('Position');
  await set('input[name="f_name"]', 'Sam'); await set('input[name="l_name"]', 'Desk'); await set('input[name="suffix"]', 'Jr.'); await set('input[name="email"]', 'desk@x.test');
  await submit('form[aria-label="Invite a secretary"]'); expect(host.querySelector('[role="alert"]').textContent).toContain('Unconfirmed');
  await submit('form[aria-label="Invite a secretary"]');
  const [first, second] = api.inviteClinicSecretary.mock.calls.map(call => call[0]);
  expect(Object.keys(first).sort()).toEqual(['email', 'f_name', 'idempotencyKey', 'l_name', 'm_name', 'suffix']); expect(first.suffix).toBe('Jr.'); expect(second.idempotencyKey).toBe(first.idempotencyKey);
  expect(host.querySelector('[role="status"]').textContent).toContain('Invitation sent'); expect(host.textContent).not.toContain('Ask a doctor');
});

test('the PRC number and its confirmation are required for doctors, and a different number asks for review', async () => {
  clinicReads({ doctors: [{ id: 'm', name: 'Sam', email: 's@x.test', state: 'awaiting-approval', revision: 1, checkedPrcNumber: '0012345', prcNumber: '0099999' }, { id: 'p', name: 'Pat', email: 'p@x.test', state: 'pending', revision: 1, checkedPrcNumber: '0055555' }] });
  api.inviteClinicDoctor.mockResolvedValue({ deliveryState: 'sent' });
  await render(ClinicStaff, { role: 'Doctor' });
  expect(host.textContent).toContain('you checked PRC 0012345, but the doctor entered 0099999'); expect(host.textContent).toContain('PRC 0055555 checked');
  expect(host.querySelector('input[name="prcNumber"]').required).toBe(true); expect(host.textContent).not.toContain('PRC number (optional)');
  for (const [name, value] of [['f_name', 'Alex'], ['l_name', 'Rivera'], ['email', 'a@x.test'], ['prcNumber', '0012345']]) await set(`input[name="${name}"]`, value);
  expect(host.querySelector('input[name="prcChecked"]').required).toBe(true); await act(async () => host.querySelector('input[name="prcChecked"]').click());
  await submit('form[aria-label="Invite a doctor"]'); expect(api.inviteClinicDoctor.mock.calls[0][0]).toMatchObject({ prcNumber: '0012345', prcChecked: true });
  await render(ClinicStaff, { role: 'Secretary' }); expect(host.querySelector('input[name="prcNumber"]')).toBeNull();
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
  clinicReads({ doctors: [{ id: 'i', state: 'awaiting-approval' }] }); api.getClinicOverview.mockResolvedValue({ name: 'Synthetic Clinic', address: 'Street' }); api.getClinicSubscription.mockResolvedValue({ status: 'trial', periodEnd: '2026-12-25T02:00:00Z' });
  api.getClinicActivity.mockRejectedValue(new Error('Offline'));
  await render(ClinicHome); expect(host.textContent).toContain('1 doctor is waiting for your approval'); expect(host.textContent).toContain('Invite a secretary, who registers the patients'); expect(host.textContent).toContain('Your free trial ends on December 25, 2026');
});

const activityRow = (over = {}) => ({ date: '2026-11-25', appointments: { today: { confirmed: 2, waiting: 1, completed: 3, cancelled: 4, total: 6 }, days: ['19', '20', '21', '22', '23', '24', '25'].map((day, index) => ({ date: '2026-11-' + day, count: index })) }, patients: { total: 1250, newThisMonth: 8 }, doctors: [{ id: 'd1', appointmentsToday: 1, lastSignInAt: null }], ...over });
const homeReads = (over = {}) => {
  clinicReads({ team: [member(), member({ id: 's1', role: 'Secretary', name: 'Sam Desk' })] });
  api.getClinicOverview.mockResolvedValue({ name: 'Synthetic Clinic', address: 'Street', phone: '1' });
  api.getClinicSubscription.mockResolvedValue({ status: 'active', plan: 'basic', planLabel: 'Basic', interval: 'monthly', periodEnd: '2099-12-25T02:00:00Z', limits: { doctors: 2, secretaries: 2, aiUses: 300, labReads: 200 }, usage: { aiUses: 10, labReads: 20 }, seats: { doctors: 1, secretaries: 1 }, ...over });
};

test('the overview shows counts, the plan and each doctor, and hides finished steps', async () => {
  homeReads(); api.getClinicActivity.mockResolvedValue(activityRow()); await render(ClinicHome);
  for (const text of ['1,250', '8 new this month', '3 completed', 'Last 7 days', 'Basic', '10 of 300', 'Alex Rivera', '1 appointment today', 'Last sign-in: Not recorded']) expect(host.textContent).toContain(text);
  expect([...host.querySelectorAll('[aria-label="Appointments"] dd')].map(node => node.textContent)).toEqual(['2', '1', '3', '4']);
  expect(host.querySelectorAll('[aria-label="Appointments"] li')).toHaveLength(7); expect(host.querySelector('[aria-label="Appointments"] li:last-child').textContent).toContain('Today');
  expect(host.querySelector('[aria-label="Getting started"]')).toBeNull(); expect(host.querySelector('[aria-label="Needs your attention"]')).toBeNull();
});

test('counts that fail to load are never shown as zero, and the rest of the overview stays', async () => {
  homeReads(); api.getClinicActivity.mockRejectedValue(new Error('Offline')); await render(ClinicHome);
  expect(host.textContent).toContain('could not be loaded'); expect(host.textContent).toContain('Could not be counted'); expect(host.textContent).toContain('Alex Rivera');
  expect(host.textContent).not.toContain('appointments today'); expect(host.textContent).not.toContain('first patient'); expect(host.querySelector('[role="alert"]')).toBeNull();
  await act(async () => root.unmount()); root = createRoot(host);
  homeReads(); api.getClinicActivity.mockResolvedValue(activityRow({ patients: null })); await render(ClinicHome);
  expect(host.textContent).toContain('Could not be counted'); expect(host.textContent).toContain('Last 7 days');
});

test('a new clinic sees what to do instead of an empty chart', async () => {
  homeReads({ status: 'trial', plan: 'trial', planLabel: 'Free trial', interval: null }); clinicReads();
  api.getClinicActivity.mockResolvedValue(activityRow({ doctors: [], patients: { total: 0, newThisMonth: 0 }, appointments: { today: { confirmed: 0, waiting: 0, completed: 0, cancelled: 0, total: 0 }, days: [{ date: '2026-11-25', count: 0 }] } }));
  await render(ClinicHome);
  expect(host.textContent).toContain('Appointments appear here after your first doctor joins.'); expect(host.textContent).toContain('1 of 4 done');
  expect(host.querySelector('[aria-label="Getting started"] a[href="/clinic/details"]')).toBeNull(); expect(host.querySelector('[aria-label="Getting started"] a[href="/clinic/doctors"]')).toBeTruthy();
});

test('attention lists plan endings, limits and invitation problems only', () => {
  const at = Date.parse('2026-11-25T02:00:00Z');
  const plan = { status: 'active', planLabel: 'Basic', periodEnd: '2026-12-01T02:00:00Z', limits: { aiUses: 300, labReads: 200 }, usage: { aiUses: 300, labReads: 160 } };
  const keys = attentionItems({ subscription: plan, emailConfigured: false,
    doctorInvitations: [{ state: 'awaiting-approval', deliveryState: 'sent' }, { state: 'expired' }, { state: 'revoked', deliveryState: 'unconfirmed' }, { state: 'active' }],
    secretaryInvitations: [{ state: 'pending', deliveryState: 'unconfirmed' }, { state: 'blocked' }, { state: 'pending', deliveryState: 'sent' }] }, at).map(item => item.key);
  expect(keys).toEqual(['plan', 'aiUses', 'labReads', 'approvals', 'doctorexpired', 'secretaryunsent', 'secretaryblocked', 'email']);
  expect(attentionItems({ subscription: { ...plan, periodEnd: '2026-12-25T02:00:00Z', usage: { aiUses: 239, labReads: 159 } }, emailConfigured: true }, at)).toEqual([]);
  expect(attentionItems({ subscription: { status: 'not-started' } }, at)).toEqual([]);
  expect(daysLeft(plan, at)).toBe(6); expect(daysLeft({ status: 'read-only', periodEnd: plan.periodEnd }, at)).toBeNull();
});

test('clinic details save only address and contact with the current revision', async () => {
  api.getClinicOverview.mockResolvedValue({ id: 'c', name: 'Synthetic Clinic', address: 'Old', phone: '032 1', email: '', revision: 2, businessPermitNumber: 'BP-1' }); api.saveClinicOverview.mockResolvedValue({});
  await render(ClinicDetails); expect(host.querySelector('input[name="name"]')).toBeNull();
  await set('input[name="phone"]', ''); await submit('form'); expect(api.saveClinicOverview).not.toHaveBeenCalled();
  await set('input[name="phone"]', '032 2'); await set('input[name="address"]', 'New'); await submit('form');
  expect(api.saveClinicOverview).toHaveBeenCalledWith({ address: 'New', phone: '032 2', email: '', startTime: '', endTime: '', expectedRevision: 2 });
  await set('input[name="startTime"]', '18:00'); await set('input[name="endTime"]', '08:00'); await submit('form'); expect(api.saveClinicOverview).toHaveBeenCalledTimes(1); expect(host.querySelector('[role="alert"]').textContent).toContain('start time before');
  await set('input[name="startTime"]', '08:00'); await set('input[name="endTime"]', '20:00'); await submit('form'); expect(api.saveClinicOverview.mock.calls[1][0]).toMatchObject({ startTime: '08:00', endTime: '20:00' });
});

test('a doctor whose clinic has an administrator sees the team, not the invitation form, and answers clinic requests', async () => {
  mocks.role = 'Doctor'; mocks.uid = 'doctor-a'; api.getSecretaries.mockResolvedValue([]); api.getSecretaryInvitations.mockResolvedValue({ data: [], emailConfigured: true, invitableClinics: [] });
  api.getClinicRequests.mockResolvedValue([{ id: 'q1', clinicName: 'Other Clinic', revision: 1 }]); api.answerClinicRequest.mockResolvedValue({});
  await render(SecretaryInvitations);
  expect(button('Send invitation')).toBeUndefined(); expect(host.textContent).toContain('Your clinic administrator registers the secretaries.');
  await click('Accept'); expect(api.answerClinicRequest).toHaveBeenCalledWith('q1', { action: 'accept', expectedRevision: 1 });
});

const planRows = [{ id: 'trial', label: 'Free trial', doctors: 2, secretaries: 1, labReads: 30, aiUses: 30 }, { id: 'basic', label: 'Basic', doctors: 2, secretaries: 2, labReads: 100, aiUses: 50, monthlyMinor: 99900, yearlyMinor: 999000 }, { id: 'pro', label: 'Pro', doctors: 10, secretaries: 10, labReads: 1000, aiUses: 500, monthlyMinor: 249900, yearlyMinor: 2499000 }];
const subscription = (over = {}) => ({ status: 'trial', plan: 'trial', planLabel: 'Free trial', periodEnd: '2026-12-25T02:00:00Z', readOnlyOn: '2027-01-01T02:00:00Z', limits: planRows[0], usage: { aiUses: 30, labReads: 3 }, seats: { doctors: 1, secretaries: 1 }, plans: planRows, trialDays: 30, graceDays: 7, payments: [], paymentWaiting: false, checkoutAvailable: true, ...over });
const renderAt = async (component, path) => { const router = createMemoryRouter([{ path: '/clinic/subscription', element: h(component) }], { initialEntries: [path] }); await act(async () => root.render(h(RouterProvider, { router }))); await act(async () => {}); await act(async () => {}); return router; };

test('only the PayMongo checkout page can be opened and prices are written in pesos', () => {
  expect(safeCheckout('https://checkout.paymongo.com/cs_1')).toContain('cs_1');
  for (const value of ['http://checkout.paymongo.com/x', 'https://checkout.paymongo.com.evil.test/x', 'https://a@checkout.paymongo.com/x', 'https://checkout.paymongo.com:8443/x', 'javascript:alert(1)', '', null]) expect(safeCheckout(value)).toBe('');
  expect(peso(99900).replace(/\s/g, '')).toBe('\u20b1999'); expect(peso(undefined)).toBe('Price unavailable');
  expect(subscriptionSentence({ status: 'read-only' })).toContain('Records can still be viewed');
});

test('the subscription page shows use and sends only the plan choice', async () => {
  api.getClinicSubscription.mockResolvedValue(subscription()); api.startSubscriptionCheckout.mockResolvedValue({ checkoutUrl: 'https://evil.test/' });
  await renderAt(ClinicSubscription, '/clinic/subscription');
  expect(host.textContent).not.toMatch(/test mode|test payment/i); expect(host.querySelector('[aria-label="Basic"] button').textContent).toBe('Choose'); expect(host.textContent).toContain('30 of 30');
  await click('Yearly'); expect(host.querySelector('[aria-label="Basic"]').textContent).toContain('/ year');
  await act(async () => host.querySelector('[aria-label="Basic"] button').click()); await act(async () => {});
  const sent = api.startSubscriptionCheckout.mock.calls[0][0];
  expect(Object.keys(sent).sort()).toEqual(['idempotencyKey', 'interval', 'plan']); expect(sent).toMatchObject({ plan: 'basic', interval: 'yearly' });
  expect(host.querySelector('[role="alert"]').textContent).toContain('Nothing was charged');
  expect(host.querySelector('[aria-label="Free trial"] button')).toBeNull();
});

test('after buying Basic, Pro offers an upgrade', async () => {
  api.getClinicSubscription.mockResolvedValue(subscription({ status: 'active', plan: 'basic', planLabel: 'Basic', interval: 'monthly' }));
  await renderAt(ClinicSubscription, '/clinic/subscription');
  expect(host.querySelector('[aria-label="Basic"] button').textContent).toBe('Renew'); expect(host.querySelector('[aria-label="Pro"] button').textContent).toBe('Upgrade');
  expect(planAction('basic', 'pro')).toBe('Downgrade'); expect(planAction('pro', null)).toBe('Choose');
});

test('a clinic that pays monthly is offered yearly as an upgrade, and the reverse as a monthly renewal', async () => {
  api.getClinicSubscription.mockResolvedValue(subscription({ status: 'active', plan: 'basic', planLabel: 'Basic', interval: 'monthly' }));
  await renderAt(ClinicSubscription, '/clinic/subscription');
  const basic = () => host.querySelector('[aria-label="Basic"]');
  expect(basic().textContent).toContain('Current'); expect(basic().querySelector('button').textContent).toBe('Renew');
  await click('Yearly');
  expect(basic().textContent).not.toContain('Current'); expect(basic().querySelector('button').textContent).toBe('Upgrade to yearly'); expect(host.querySelector('[aria-label="Pro"] button').textContent).toBe('Upgrade');
  expect(planAction('basic', 'basic', 'monthly', 'yearly')).toBe('Renew monthly'); expect(planAction('basic', 'basic', 'yearly', 'yearly')).toBe('Renew');
});

test('a clinic that pays yearly opens on the yearly prices', async () => {
  api.getClinicSubscription.mockResolvedValue(subscription({ status: 'active', plan: 'pro', planLabel: 'Pro', interval: 'yearly' }));
  await renderAt(ClinicSubscription, '/clinic/subscription');
  expect(host.querySelector('[aria-label="Pro"]').textContent).toContain('/ year'); expect(host.querySelector('[aria-label="Pro"]').textContent).toContain('Current');
});

test('only the pressed plan button shows progress, and neither can be pressed twice', async () => {
  let finish; api.startSubscriptionCheckout.mockImplementation(() => new Promise((_, reject) => { finish = reject; }));
  api.getClinicSubscription.mockResolvedValue(subscription({ status: 'active', plan: 'basic', planLabel: 'Basic', payments: [{ id: 'p1', plan: 'basic', interval: 'monthly', amountMinor: 99900, paidAt: '2026-11-25T01:00:00Z', periodEnd: '2026-12-25T01:00:00Z' }] }));
  await renderAt(ClinicSubscription, '/clinic/subscription');
  const basic = () => host.querySelector('[aria-label="Basic"] button'), pro = () => host.querySelector('[aria-label="Pro"] button');
  expect(host.textContent).toContain('Payment history'); expect(host.textContent).not.toContain('(test)');
  await act(async () => pro().click());
  expect([basic().textContent, pro().textContent]).toEqual(['Renew', 'Working…']); expect(basic().disabled && pro().disabled).toBe(true);
  await act(async () => finish(new Error('Lost'))); await act(async () => {});
  expect([basic().textContent, pro().textContent, pro().disabled]).toEqual(['Renew', 'Upgrade', false]);
});

test('returning from checkout asks the server once and never assumes a payment', async () => {
  api.getClinicSubscription.mockResolvedValue(subscription()); api.checkSubscriptionPayment.mockResolvedValue({ paymentFound: false, paymentWaiting: true });
  const router = await renderAt(ClinicSubscription, '/clinic/subscription?checkout=returned');
  expect(api.checkSubscriptionPayment).toHaveBeenCalledTimes(1); expect(router.state.location.search).toBe('');
  expect(host.querySelector('[role="status"]').textContent).toContain('This checkout is still awaiting payment confirmation.'); expect(host.textContent).not.toContain('payment confirmed');
});

test('manual payment recovery can check all pending attempts after a stale checkout', async () => {
  const key = 'subscriptionCheckout:' + mocks.uid;
  const attempt = 'a'.repeat(64);
  sessionStorage.setItem(key, attempt);
  api.getClinicSubscription.mockResolvedValue(subscription({ paymentWaiting: true }));
  api.checkSubscriptionPayment
    .mockResolvedValueOnce({ paymentFound: false, paymentWaiting: true, checkoutState: 'closed' })
    .mockResolvedValueOnce({ paymentFound: true });
  await renderAt(ClinicSubscription, '/clinic/subscription?checkout=returned');
  expect(api.checkSubscriptionPayment).toHaveBeenNthCalledWith(1, attempt);
  expect(sessionStorage.getItem(key)).toBeNull();
  expect(host.textContent).toContain('This checkout is closed');
  await click('Check pending payments');
  expect(api.checkSubscriptionPayment).toHaveBeenNthCalledWith(2, undefined);
  expect(host.textContent).toContain('Payment confirmed.');
});

test('checkout is disabled until the server is set up', async () => {
  api.getClinicSubscription.mockResolvedValue(subscription({ checkoutAvailable: false, status: 'not-started', plan: null, limits: null, usage: null }));
  await renderAt(ClinicSubscription, '/clinic/subscription');
  expect(host.querySelector('[aria-label="Pro"] button').disabled).toBe(true); expect(host.textContent).toContain('usage limits begin when you choose a plan');
  // Every limit is stated for 30 days: the whole trial, or each 30-day period of a paid plan.
  expect(host.querySelector('[aria-label="Pro"]').textContent).toContain('AI-assisted analyses every 30 days');
  expect(host.querySelector('[aria-label="Free trial"]')?.textContent ?? 'for 30 days').toContain('for 30 days');
  expect(host.textContent).not.toMatch(/per month|a month|in total/);
});

const renderClinic = async () => { const router = createMemoryRouter([{ path: '/admin/clinics/:clinicId', element: h(ClinicDetail) }], { initialEntries: ['/admin/clinics/c1'] }); await act(async () => root.render(h(RouterProvider, { router }))); await act(async () => {}); await act(async () => {}); };
const clinicDetail = changes => ({ clinic: { id: 'c1', name: 'Late Clinic', address: '1 Synthetic Street', phone: '0917 000 0000', email: 'clinic@example.test', registeredAt: '2026-11-01T00:00:00Z', clinicAdmin: { state: 'active', name: 'Sample Admin', email: 'admin@example.test' } },
  subscription: { clinicId: 'c1', clinicName: 'Late Clinic', status: 'read-only', plan: 'basic', planLabel: 'Basic', interval: 'monthly', periodEnd: '2026-11-01T00:00:00Z', revision: 5 },
  payments: [{ id: 'pay_1', plan: 'basic', interval: 'monthly', amountMinor: 99900, paidAt: '2026-10-01T02:00:00Z', periodEnd: '2026-11-01T02:00:00Z' }],
  accounts: [{ id: 'd1', role: 'Doctor', name: 'Doctor One', email: 'd1@example.test', specialty: 'Pediatrics', isActive: true }, { id: 'a1', role: 'ClinicAdmin', name: 'Sample Admin', email: 'admin@example.test', isActive: true },
    { id: 's1', role: 'Secretary', name: 'Secretary One', email: 's1@example.test', isActive: false }, { id: 'p1', role: 'Patient', name: 'Patient One', email: 'p1@example.test', isActive: true, invitationPending: true }], ...changes });

test('the administrator opens a clinic: profile, plan, receipts, and adds days with the current revision', async () => {
  mocks.role = 'Administrator'; mocks.uid = 'admin';
  api.getClinicDetail.mockResolvedValue(clinicDetail()); api.changeSubscription.mockResolvedValue({});
  await renderClinic();
  expect(api.getClinicDetail).toHaveBeenCalledWith('c1');
  expect(host.textContent).toContain('1 Synthetic Street'); expect(host.textContent).toContain('Read-only'); expect(host.textContent).toContain('₱999'); expect(host.textContent).toContain('Receipt');
  await click('Add days'); await set('input[name="days"]', '14'); await set('input[name="reason"]', 'Panel demo'); await submit('form[aria-label="Add days"]');
  expect(api.changeSubscription).toHaveBeenCalledWith('c1', { action: 'extend', days: 14, reason: 'Panel demo', expectedRevision: 5 });
});

test('a clinic without a plan can start its trial after confirmation', async () => {
  mocks.role = 'Administrator'; mocks.uid = 'admin';
  api.getClinicDetail.mockResolvedValue(clinicDetail({ subscription: { clinicId: 'c1', clinicName: 'Late Clinic', status: 'not-started', plan: null, revision: 0 }, payments: [] }));
  api.changeSubscription.mockResolvedValue({});
  await renderClinic();
  vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValue(true);
  await click('Start trial'); expect(api.changeSubscription).not.toHaveBeenCalled();
  await click('Start trial'); expect(api.changeSubscription).toHaveBeenLastCalledWith('c1', { action: 'start-trial', expectedRevision: 0 });
});

test('the clinic users tab lists accounts by role with their access', async () => {
  mocks.role = 'Administrator'; mocks.uid = 'admin';
  api.getClinicDetail.mockResolvedValue(clinicDetail());
  await renderClinic(); expect(host.textContent).toContain('Subscription: Read-only'); expect(host.textContent).toContain('Administrator: Active');
  await click('Doctors1'); expect(host.querySelector('[aria-label="Clinic accounts"]').textContent).toContain('Doctor One'); expect(host.querySelectorAll('section li')).toHaveLength(1);
  await click('Profile and subscription'); await click('Users4');
  expect(host.querySelectorAll('section li')).toHaveLength(4);
  await click('Doctors1'); expect(host.querySelectorAll('section li')).toHaveLength(1); expect(host.textContent).toContain('Pediatrics');
  await click('Secretaries1'); expect(host.textContent).toContain('Inactive'); expect(host.textContent).toContain('Activate');
  await click('Patients1'); expect(host.textContent).toContain('Awaiting setup'); expect(host.textContent).toContain('Patient records and clinical information are not shown here.');
});

test('staff see when their clinic is read-only, and a failed check stays silent', async () => {
  mocks.role = 'Doctor'; api.getClinicSubscriptionNotices.mockRejectedValueOnce(new Error('Offline'));
  await render(SubscriptionNotice); expect(host.textContent).toBe('');
  mocks.uid = 'doctor-b'; api.getClinicSubscriptionNotices.mockResolvedValue([{ clinicName: 'Late Clinic', status: 'read-only', readOnlyOn: '2026-11-20T00:00:00Z' }]);
  await render(SubscriptionNotice); expect(host.textContent).toContain('finish open consultations');
});

test('a doctor publishes availability within the clinic hours', async () => {
  mocks.role = 'Doctor';
  api.getDoctorSchedules.mockResolvedValue({ clinic: 'General Clinic', clinicHours: { startTime: '08:00', endTime: '17:00' }, doctors: [{ doctorId: 'd1', name: 'Sam Reyes', specialty: 'Pediatrics', schedule: null }] });
  api.saveDoctorSchedule.mockImplementation(async (id, body) => ({ doctorId: id, name: 'Sam Reyes', specialty: 'Pediatrics', schedule: { ...body, revision: 1 } }));
  await render(SecretarySchedules, { own: true });
  expect(host.textContent).toContain('Clinic hours: 8:00 AM to 5:00 PM'); expect(host.textContent).toContain('Not set');
  await click('Set schedule');
  await act(async () => host.querySelector('input[value="Friday"]').click());
  await act(async () => host.querySelector('input[value="Saturday"]').click());
  await set('input[name="startTime"]', '07:00'); await submit('form[aria-label^="Schedule for"]');
  expect(host.textContent).toContain('Keep the hours inside the clinic hours'); expect(api.saveDoctorSchedule).not.toHaveBeenCalled();
  await set('input[name="startTime"]', '13:00'); await submit('form[aria-label^="Schedule for"]');
  expect(api.saveDoctorSchedule).toHaveBeenCalledWith('d1', { workingDays: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Saturday'], startTime: '13:00', endTime: '17:00', clinicName: 'General Clinic', slotMinutes: 30, blockedDates: [], expectedRevision: 0 });
  expect(host.textContent).toContain('Mon, Tue, Wed, Thu, Sat · 1:00 PM to 5:00 PM · every 30 minutes');
});

test('the clinic administrator sees patient accounts and can switch sign-in off and on', async () => {
  mocks.role = 'ClinicAdmin'; mocks.uid = 'clinic-admin';
  const rows = [{ id: 'p1', name: 'Alex Patient', email: 'alex@example.test', isActive: true, accessRevision: 2, canReactivate: false },
    { id: 'p2', name: 'Blair Patient', email: 'blair@example.test', isActive: false, accessRevision: 4, canReactivate: true },
    { id: 'p3', name: 'Casey Patient', email: 'casey@example.test', isActive: true, invitationPending: true, accessRevision: 0 }];
  api.getClinicPatientAccounts.mockResolvedValue({ accounts: rows }); api.updateClinicPatientAccess.mockResolvedValue({ data: { id: 'p1', isActive: false } });
  await render(ClinicPatientAccounts);
  expect(host.textContent).toContain('alex@example.test'); expect(host.textContent).toContain('Awaiting setup'); expect(host.textContent).toContain('Activate');
  expect(host.textContent).toContain('Patient records and clinical information are not shown here.');
  await click('Deactivate'); await click('Confirm deactivation');
  expect(api.updateClinicPatientAccess).toHaveBeenCalledWith('p1', { isActive: false, expectedRevision: 2 });
});
