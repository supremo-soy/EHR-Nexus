import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({ user: { uid: 'synthetic-staff' }, role: 'Secretary', create: vi.fn(), get: vi.fn(), directory: vi.fn(), toast: vi.fn(), close: vi.fn(), saved: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: mocks.role }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { createPatient: mocks.create, getPatient: mocks.get, getPatients: mocks.directory } }));
import NewPatientModal from '../frontend-web/src/components/patients/NewPatientModal.jsx';
import SecretaryPatients from '../frontend-web/src/pages/secretary/SecretaryPatients.jsx';
import { civilStatusOf, confirmedRegistration, emptyRegistration, registrationErrors, registrationName, registrationPayload, validRegistrationPhone } from '../frontend-web/src/utils/patientRegistration';
let host, root;
const result = payload => ({ status: 'success', patient: { ...payload, name: registrationName(payload) } });
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.user = { uid: 'synthetic-staff' }; mocks.role = 'Secretary'; vi.stubGlobal('crypto', { randomUUID: vi.fn(() => 'synthetic-stable-id') }); mocks.create.mockImplementation(async payload => result(payload)); mocks.directory.mockResolvedValue({ patients: [], hasMore: false, nextCursor: null }); mocks.get.mockRejectedValue({ status: 404, message: 'Not found' }); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });
const render = (open = true) => act(async () => root.render(React.createElement(NewPatientModal, { isOpen: open, onClose: mocks.close, onPatientCreated: mocks.saved })));
const dialog = () => document.querySelector('[role="dialog"]');
const button = label => [...(dialog() || document).querySelectorAll('button')].find(node => node.textContent.trim() === label || node.getAttribute('aria-label') === label);
const click = label => act(async () => button(label).click());
const change = (label, value) => act(async () => { const node = document.querySelector(`[aria-label="${label}"]`); const prototype = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : node.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, value); node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); });
const consent = () => act(async () => document.querySelector('[aria-label="Privacy consent"]').click());
const complete = { ...emptyRegistration(), dob: '1990-05-01', gender: 'female', phone: '0917 555 0101', city: 'Quezon City', privacyConsent: true };
const names = async () => { await change('First name', '  Alex  '); await change('Last name', 'Rivera'); await change('Date of birth', '1990-05-01'); await change('Sex', 'female'); await change('Phone number', '0917 555 0101'); await change('City / municipality', 'Quezon City'); if (!document.querySelector('[aria-label="Privacy consent"]').checked) await consent(); };

test('required names accept Unicode and punctuation while rejecting blank names and markup', () => {
  expect(registrationErrors({ ...complete, firstName: ' María-José ', lastName: 'O’Neill' })).toEqual({});
  expect(registrationErrors({ ...emptyRegistration(), firstName: '   ', lastName: '<p>Rivera</p>' })).toMatchObject({ firstName: expect.any(String), lastName: expect.any(String) });
});
test('birth dates reject impossible dates, future dates and unsupported ages without fabricating unknown ages', () => {
  for (const dob of ['2026-02-30', '2026-10-16', '1800-01-01']) expect(registrationErrors({ ...emptyRegistration(), firstName: 'Alex', lastName: 'Rivera', dob }, '2026-10-15')).toHaveProperty('dob');
  expect(registrationErrors({ ...emptyRegistration(), firstName: 'Alex', lastName: 'Rivera', dob: '2024-02-29' }, '2026-10-15')).not.toHaveProperty('dob');
});
test('telephone validation accepts local, international and extension formats without rewriting leading zeroes', () => {
  for (const value of ['', '0917 123 4567', '+63 917 123 4567', '(02) 8123-4567 ext. 102', '555-0101']) expect(validRegistrationPhone(value)).toBe(true);
  for (const value of ['abc', '+', '123', '1234567890123456', '09hello123']) expect(validRegistrationPhone(value)).toBe(false);
});
test('initial form has accessible labels, optional unknowns and collapsed additional sections', async () => {
  await render(); expect(document.querySelector('[aria-label="First name"]').required).toBe(true); expect(document.querySelector('[aria-label="Patient email address"]').required).toBe(false); expect(document.querySelector('[aria-label="Sex"]').value).toBe(''); expect(document.querySelector('[aria-label="Date of birth"]').required).toBe(true); expect(document.querySelector('[aria-label="Phone number"]').required).toBe(true); expect(document.querySelector('[aria-label="City / municipality"]').required).toBe(true); expect([...document.querySelectorAll('details')].every(node => !node.open)).toBe(true); expect(mocks.directory).not.toHaveBeenCalled(); expect(dialog().textContent).toContain('Fields marked * are required');
});

test('saving with an email sends the portal invitation automatically and closes', async () => {
  mocks.create.mockImplementation(async payload => ({ ...result(payload), invitationStatus: 'sent' }));
  await render(); await names(); await change('Patient email address', 'patient@example.test');
  await click('Register patient');
  expect(mocks.create).toHaveBeenCalledOnce(); expect(mocks.create.mock.calls[0][0]).toMatchObject({ email: 'patient@example.test' });
  expect(mocks.toast).toHaveBeenCalledWith('Patient portal invitation sent.', 'success');
  expect(mocks.close).toHaveBeenCalledOnce();
});
test('an email whose invitation was not sent shows portal access after the record is confirmed, without recreating it', async () => {
  await render(); await names(); await change('Patient email address', 'patient@example.test');
  await click('Register patient');
  expect(mocks.create).toHaveBeenCalledOnce(); expect(mocks.saved).toHaveBeenCalledOnce(); expect(mocks.close).not.toHaveBeenCalled();
  expect(dialog().textContent).toContain('The patient record is saved.');
  expect(dialog().textContent).toContain('Patient portal access');
  await click('Done'); expect(mocks.close).toHaveBeenCalledOnce();
});
test('name-only registration sends canonical fields and confirmed server data, without inventing DOB or allergies', async () => {
  await render(); await names(); await click('Register patient'); const payload = mocks.create.mock.calls[0][0];
  expect(payload).toMatchObject({ id: 'registration-synthetic-stable-id', f_name: 'Alex', l_name: 'Rivera', dob: '1990-05-01', gender: 'female', contactNumber: '0917 555 0101', address: 'Quezon City', email: '', status: 'Active' });
  expect(payload).not.toHaveProperty('age'); expect(payload).not.toHaveProperty('allergies'); expect(payload).not.toHaveProperty('uid'); expect(mocks.saved).toHaveBeenCalledWith(result(payload).patient); expect(mocks.close).toHaveBeenCalledOnce(); expect(mocks.toast).toHaveBeenCalledWith('Patient registered successfully.', 'success');
});
test('middle name, suffix and additional details round-trip through supported patient fields', async () => {
  await render(); await names(); for (const [label, value] of [['Middle name', ' de la Cruz '], ['Suffix', 'Jr.'], ['Date of birth', '2000-02-29'], ['Sex', 'male'], ['Phone number', '0917 123 4567'], ['Patient email address', 'alex@example.test'], ['Street and barangay', 'Synthetic street'], ['Parent / guardian name', 'Sample Guardian'], ['Emergency contact name', 'Jamie Cruz'], ['Emergency contact phone', '+63 917 000 0000'], ['Relationship', 'Sibling'], ['Insurance provider', 'Sample HMO'], ['Policy / member number', 'SYNTHETIC-001']]) await change(label, value);
  await click('Register patient'); expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({ m_name: 'de la Cruz', suffixName: 'Jr.', dob: '2000-02-29', contactNumber: '0917 123 4567', address: 'Synthetic street, Quezon City', guardianName: 'Sample Guardian', emergencyContact: { name: 'Jamie Cruz', phone: '+63 917 000 0000', relationship: 'Sibling' }, insuranceProvider: 'Sample HMO', policyNumber: 'SYNTHETIC-001' })); expect(mocks.saved.mock.calls[0][0].name).toBe('Alex de la Cruz Rivera Jr.');
});
test('validation errors are inline, linked to inputs, and stop requests', async () => {
  await render(); await click('Register patient'); expect(mocks.create).not.toHaveBeenCalled(); expect(document.querySelector('[aria-label="First name"]').getAttribute('aria-invalid')).toBe('true'); expect(document.querySelector('[role="alert"]').textContent).toContain('highlighted'); await names(); await change('Phone number', 'abc'); await change('Patient email address', 'bad email'); await change('Date of birth', '2099-01-01'); await click('Register patient'); expect(mocks.create).not.toHaveBeenCalled(); expect(dialog().textContent).toContain('cannot be in the future'); expect(dialog().textContent).toContain('Enter 7–15 digits');
});
test('partial emergency contacts are revealed for correction and do not create incomplete records', async () => {
  await render(); await names(); await change('Emergency contact name', 'Jamie Cruz'); await click('Register patient'); expect(mocks.create).not.toHaveBeenCalled(); expect([...document.querySelectorAll('details')].find(node => node.textContent.includes('Emergency contact')).open).toBe(true); expect(document.querySelector('[aria-label="Emergency contact phone"]').getAttribute('aria-invalid')).toBe('true'); await change('Emergency contact phone', '09170000000'); await click('Register patient'); expect(mocks.create).toHaveBeenCalledOnce();
});
test('known server validation failures preserve entries and allow correction', async () => {
  mocks.create.mockRejectedValueOnce({ status: 400, message: 'Synthetic rejected details' }); await render(); await names(); await click('Register patient'); expect(document.querySelector('[role="alert"]').textContent).toContain('Synthetic rejected details'); expect(document.querySelector('[aria-label="First name"]').value).toBe('  Alex  '); expect(document.querySelector('[aria-label="First name"]').disabled).toBe(false); expect(mocks.close).not.toHaveBeenCalled(); await change('Middle name', 'Sample'); await click('Register patient'); expect(mocks.saved).toHaveBeenCalledOnce();
});
test('submission locks double clicks, dismissal and all patient inputs until resolved', async () => {
  let finish; mocks.create.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); await names(); await act(async () => { button('Register patient').click(); document.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); });
  expect(mocks.create).toHaveBeenCalledOnce(); expect(document.querySelector('[aria-label="First name"]').disabled || document.querySelector('[aria-label="First name"]').closest('fieldset').disabled).toBe(true); expect(mocks.close).not.toHaveBeenCalled(); await act(async () => finish(result(mocks.create.mock.calls[0][0]))); expect(mocks.saved).toHaveBeenCalledOnce();
});
test('uncertain submissions can be safely retried with the same immutable payload and record ID', async () => {
  mocks.create.mockRejectedValueOnce({ status: 408, message: 'Timeout' }); await render(); await names(); await click('Register patient'); const payload = mocks.create.mock.calls[0][0]; expect(button('Register patient').disabled).toBe(true); expect(document.querySelector('[aria-label="First name"]').closest('fieldset').disabled).toBe(true); await click('Check registration status'); expect(mocks.get).toHaveBeenCalledWith(payload.id); expect(document.querySelector('[role="alert"]').textContent).toContain('not confirmed yet'); await click('Retry registration'); expect(mocks.create.mock.calls[1][0]).toEqual(payload); expect(mocks.saved).toHaveBeenCalledOnce();
});
test('retry after a completed but lost create looks up the same existing record instead of adding a duplicate', async () => {
  mocks.create.mockRejectedValueOnce({ status: 0, message: 'Offline' }).mockRejectedValueOnce({ status: 409, message: 'Patient ID already exists' }); await render(); await names(); await click('Register patient'); const payload = mocks.create.mock.calls[0][0]; mocks.get.mockResolvedValue(result(payload).patient); await click('Retry registration'); expect(mocks.get).toHaveBeenCalledWith(payload.id); expect(mocks.saved).toHaveBeenCalledWith(result(payload).patient); expect(mocks.toast).toHaveBeenCalledOnce();
});
test('checking registration status recovers a saved result without another create', async () => {
  mocks.create.mockRejectedValueOnce({ status: 500, message: 'Synthetic outage' }); await render(); await names(); await click('Register patient'); mocks.get.mockResolvedValue(result(mocks.create.mock.calls[0][0]).patient); await click('Check registration status'); expect(mocks.create).toHaveBeenCalledOnce(); expect(mocks.saved).toHaveBeenCalledOnce();
});
test('malformed successes and mismatched records cannot fabricate local registration success', async () => {
  mocks.create.mockResolvedValue({ status: 'success', patient: { id: 'wrong-id', name: 'Alex Rivera' } }); await render(); await names(); await click('Register patient'); expect(mocks.saved).not.toHaveBeenCalled(); expect(mocks.toast).not.toHaveBeenCalled(); expect(button('Register patient').disabled).toBe(true); const payload = mocks.create.mock.calls[0][0]; expect(() => confirmedRegistration({ ...result(payload).patient, dob: '1999-01-01' }, payload)).toThrow('could not be confirmed');
});
test('closing and reopening clears patient details; account changes ignore late saves', async () => {
  await render(); await names(); await render(false); await render(); expect(document.querySelector('[aria-label="First name"]').value).toBe(''); await names(); let finish; mocks.create.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await click('Register patient'); const payload = mocks.create.mock.calls[0][0]; mocks.user = { uid: 'other-staff' }; await render(); expect(document.querySelector('[aria-label="First name"]').value).toBe(''); await act(async () => finish(result(payload))); expect(mocks.saved).not.toHaveBeenCalled(); expect(mocks.toast).not.toHaveBeenCalled();
});
test('secretary registration uses the shared inputs and refreshes canonical directory data', async () => {
  await act(async () => root.render(React.createElement(SecretaryPatients))); await click('Register patient'); await names(); await change('Middle name', 'Sample'); await click('Register patient'); expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({ f_name: 'Alex', m_name: 'Sample', l_name: 'Rivera' })); expect(dialog()).toBeNull(); expect(mocks.directory).toHaveBeenCalledTimes(2); expect(mocks.toast).toHaveBeenCalledOnce();
});

test('privacy consent is required before registering and is sent with the record', async () => {
  await render(); for (const [label, value] of [['First name', 'Alex'], ['Last name', 'Rivera'], ['Date of birth', '1990-05-01'], ['Sex', 'female'], ['Phone number', '0917 555 0101'], ['City / municipality', 'Quezon City']]) await change(label, value); await click('Register patient');
  expect(mocks.create).not.toHaveBeenCalled();
  expect(document.querySelector('[aria-label="Privacy consent"]').getAttribute('aria-invalid')).toBe('true');
  expect(dialog().textContent).toContain('informed of the privacy notice');
  await consent(); await click('Register patient');
  expect(mocks.create).toHaveBeenCalledOnce(); expect(mocks.create.mock.calls[0][0]).toMatchObject({ privacyConsent: true });
});
test('civil status and occupation are optional and sent when given', async () => {
  await render(); await names(); await change('Civil status', 'married'); await change('Occupation', ' Teacher ');
  await click('Register patient');
  expect(mocks.create.mock.calls[0][0]).toMatchObject({ civilStatus: 'married', occupation: 'Teacher' });
  expect(registrationPayload({ ...emptyRegistration(), firstName: 'A', lastName: 'B' }, 'x')).toMatchObject({ civilStatus: 'unknown', occupation: '' });
  expect(registrationPayload({ ...emptyRegistration(), firstName: 'A', lastName: 'B' }, 'x')).not.toHaveProperty('privacyConsent');
  const base = { ...complete, firstName: 'A', lastName: 'B' };
  expect(registrationErrors({ ...base, civilStatus: 'complicated' })).toHaveProperty('civilStatus');
  expect(registrationErrors({ ...base, occupation: 'x'.repeat(101) })).toHaveProperty('occupation');
});

const toggle = label => act(async () => document.querySelector(`[aria-label="${label}"]`).click());
test('sex must be chosen on purpose; Not disclosed is a valid choice', () => {
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', gender: '' })).toHaveProperty('gender');
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', gender: 'unknown' })).not.toHaveProperty('gender');
});
test('birth date is required unless marked unknown, then an estimated age is recorded', async () => {
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', dob: '' })).toHaveProperty('dob');
  const estimated = { ...complete, firstName: 'A', lastName: 'B', dob: '', dobUnknown: true };
  expect(registrationErrors({ ...estimated, estimatedAge: '' })).toHaveProperty('estimatedAge');
  expect(registrationErrors({ ...estimated, estimatedAge: '131' })).toHaveProperty('estimatedAge');
  expect(registrationErrors({ ...estimated, estimatedAge: '45' })).toEqual({});
  expect(registrationPayload({ ...estimated, estimatedAge: '45' }, 'x')).toMatchObject({ dob: null, age: 45 });
  await render(); await names(); await toggle('Birth date unknown'); await change('Estimated age (years)', '60'); await click('Register patient');
  expect(mocks.create.mock.calls[0][0]).toMatchObject({ dob: null, age: 60 });
});
test('a phone is required unless No phone is ticked, which makes the emergency contact required', async () => {
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', phone: '' })).toHaveProperty('phone');
  const none = { ...complete, firstName: 'A', lastName: 'B', phone: '', noPhone: true };
  expect(registrationErrors(none)).toMatchObject({ emergencyName: expect.any(String), emergencyPhone: expect.any(String) });
  expect(registrationErrors({ ...none, emergencyName: 'Jamie Cruz', emergencyPhone: '09170000000' })).toEqual({});
  await render(); await names(); await toggle('No phone'); await click('Register patient'); expect(mocks.create).not.toHaveBeenCalled();
  expect([...document.querySelectorAll('details')].find(node => node.textContent.includes('Emergency contact')).open).toBe(true);
  await change('Emergency contact name', 'Jamie Cruz'); await change('Emergency contact phone', '09170000000'); await click('Register patient');
  expect(mocks.create.mock.calls[0][0]).toMatchObject({ contactNumber: '', emergencyContact: { name: 'Jamie Cruz', phone: '09170000000' } });
});
test('city or municipality is required; the street is optional and joined into one address', () => {
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', city: '' })).toHaveProperty('city');
  expect(registrationPayload({ ...complete, firstName: 'A', lastName: 'B', address: '12 Rizal St., Brgy. 1' }, 'x').address).toBe('12 Rizal St., Brgy. 1, Quezon City');
});
test('a parent or guardian is required for patients under 18', async () => {
  const child = { ...complete, firstName: 'A', lastName: 'B', dob: '2015-01-01' };
  expect(registrationErrors(child, '2026-11-22')).toHaveProperty('guardian');
  expect(registrationErrors({ ...child, guardian: 'Maria Cruz' }, '2026-11-22')).toEqual({});
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', dob: '', dobUnknown: true, estimatedAge: '10' })).toHaveProperty('guardian');
  expect(registrationErrors({ ...complete, firstName: 'A', lastName: 'B', dob: '2000-01-01' }, '2026-11-22')).not.toHaveProperty('guardian');
  await render(); await names(); await change('Date of birth', '2020-03-03');
  expect(document.querySelector('[aria-label="Parent / guardian name"]').required).toBe(true);
  await click('Register patient'); expect(mocks.create).not.toHaveBeenCalled();
});
test('guardian phone is optional, validated and sent when given', () => {
  const child = { ...complete, firstName: 'A', lastName: 'B', dob: '2015-01-01', guardian: 'Maria Cruz' };
  expect(registrationErrors({ ...child, guardianPhone: 'abc' }, '2026-11-22')).toHaveProperty('guardianPhone');
  expect(registrationErrors({ ...child, guardianPhone: '0917 222 3333' }, '2026-11-22')).toEqual({});
  expect(registrationPayload({ ...child, guardianPhone: '0917 222 3333' }, 'x')).toMatchObject({ guardianName: 'Maria Cruz', guardianPhone: '0917 222 3333' });
  expect(registrationPayload(child, 'x')).not.toHaveProperty('guardianPhone');
});

test('older capitalised civil status values are read correctly instead of looking unrecorded', () => {
  expect(civilStatusOf('Single')).toBe('single');
  expect(civilStatusOf('Divorced')).toBe('divorced');
  expect(civilStatusOf('')).toBe('unknown');
  expect(civilStatusOf('something else')).toBe('unknown');
});
