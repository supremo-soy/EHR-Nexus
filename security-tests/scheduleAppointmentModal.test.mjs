import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({ slots: vi.fn(), update: vi.fn(), saved: vi.fn(), close: vi.fn(), schedules: vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: { uid: 'doctor-a' }, userProfile: { name: 'Dr. Synthetic' } }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getDoctorAvailability: mocks.slots, updateAppointment: mocks.update, getDoctorSchedules: mocks.schedules } }));
import ScheduleAppointmentModal from '../frontend-web/src/components/appointments/ScheduleAppointmentModal.jsx';
const booking = (extra = {}) => ({ id: 'appt-a', patientId: 'patient-a', patientName: 'Alex Rivera', doctorId: 'doctor-a', date: '2099-10-16', time: '09:00', status: 'pending', revision: 2, durationMinutes: 30, reason: 'Synthetic request', ...extra });
let host, root;
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.schedules.mockResolvedValue({ doctors: [] }); mocks.slots.mockResolvedValue(['1:00 PM', '09:00', '09:00']); mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ revision: 3 }) }); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = (appointment = booking(), intent = 'edit') => act(async () => root.render(React.createElement(ScheduleAppointmentModal, { appointment, intent, onClose: mocks.close, onSaved: mocks.saved })));
const button = label => [...document.querySelectorAll('button')].find(node => node.textContent.trim() === label || node.getAttribute('aria-label') === label);
const click = label => act(async () => button(label).click());
const change = (label, value) => act(async () => { const node = document.querySelector(`[aria-label="${label}"]`); Object.getOwnPropertyDescriptor(node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype, 'value').set.call(node, value); node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); });
const choose = label => act(async () => document.querySelector(`input[type="radio"][aria-label="${label}"]`).click());

test('editing checks availability excluding only this booking and uses its full duration', async () => {
  mocks.update.mockResolvedValue({status:'success',appointment:booking({time:'13:00',revision:3})});
  await render(); expect(mocks.slots).toHaveBeenCalledWith('doctor-a', '2099-10-16', { excludeAppointmentId: 'appt-a', durationMinutes: 30 }); expect(document.querySelectorAll('input[type="radio"]')).toHaveLength(2); expect(button('Save changes').disabled).toBe(false); await choose('1:00 PM'); await click('Save changes'); expect(mocks.update).toHaveBeenCalledWith('appt-a', { doctorId: 'doctor-a', date: '2099-10-16', time: '13:00', durationMinutes: 30, expectedRevision: 2 }); expect(mocks.saved).toHaveBeenCalledWith(expect.objectContaining({ revision: 3 })); expect(mocks.close).toHaveBeenCalledOnce();
});
test('approval assigns an unassigned request to the signed-in doctor and explicitly confirms', async () => {
  mocks.update.mockResolvedValue({status:'success',appointment:booking({status:'confirmed',revision:3})});
  await render(booking({ doctorId: 'unknown' }), 'approve'); expect(document.querySelector('[role="dialog"]').textContent).toContain('Assigning to Dr. Synthetic'); await click('Confirm appointment'); expect(mocks.update).toHaveBeenCalledWith('appt-a', expect.objectContaining({ doctorId: 'doctor-a', status: 'confirmed', expectedRevision: 2 }));
});
test('date and duration changes clear the time; stale responses cannot replace current slots', async () => {
  await render(booking({ durationMinutes: undefined })); let finish; mocks.slots.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await change('New appointment date', '2099-10-17'); expect(button('Save changes').disabled).toBe(true); mocks.slots.mockResolvedValue(['10:30']); await change('Appointment duration', '60'); await act(async () => finish(['16:00'])); expect(document.querySelector('[aria-label="4:00 PM"]')).toBeNull(); expect(document.querySelector('input[type="radio"]:checked')).toBeNull(); expect(mocks.slots).toHaveBeenLastCalledWith('doctor-a', '2099-10-17', { excludeAppointmentId: 'appt-a', durationMinutes: 60 }); await choose('10:30 AM'); expect(button('Save changes').disabled).toBe(false);
});
test('availability failures retry and malformed slot responses do not look empty', async () => {
  mocks.slots.mockResolvedValueOnce({ error: 'not slots' }); await render(); expect(document.querySelector('[role="alert"]').textContent).toContain('could not be read'); await click('Retry availability'); expect(button('Save changes').disabled).toBe(false); mocks.slots.mockResolvedValue([]); await change('New appointment date', '2099-10-18'); expect(document.querySelector('[role="dialog"]').textContent).toContain('No available times');
});
test('past dates stay visible but cannot be saved without selecting a new date', async () => {
  await render(booking({ date: '2000-01-01' })); expect(mocks.slots).not.toHaveBeenCalled(); expect(button('Save changes').disabled).toBe(true); await change('New appointment date', '2099-10-16'); expect(button('Save changes').disabled).toBe(true); await choose('9:00 AM'); expect(button('Save changes').disabled).toBe(false);
});
test('a version conflict retains selections and requires reviewing the latest booking', async () => {
  mocks.update.mockRejectedValue({ status: 409, message: 'Appointment was changed; reload before retrying' }); await render(); await choose('1:00 PM'); await click('Save changes'); expect(document.querySelector('[aria-label="1:00 PM"]').checked).toBe(true); expect(document.querySelector('[role="alert"]').textContent).toContain('reload'); expect(button('Save changes').disabled).toBe(true); expect(mocks.saved).not.toHaveBeenCalled(); expect(mocks.close).not.toHaveBeenCalled();
});
test('if another patient secures the selected time, availability reloads and the form stays open', async () => {
  mocks.update.mockRejectedValue({ status: 409, code: 'SLOT_UNAVAILABLE', message: 'This interval is already reserved' });
  await render(); await choose('1:00 PM');
  mocks.slots.mockResolvedValue(['9:00 AM']);
  await click('Save changes');
  expect(document.querySelector('[aria-label="1:00 PM"]')).toBeNull();
  expect(button('Save changes').disabled).toBe(true);
  expect(mocks.close).not.toHaveBeenCalled();
  await choose('9:00 AM');
  expect(button('Save changes').disabled).toBe(false);
});
test('a mismatched saved time cannot be reported as a successful reschedule', async () => {
  await render(); await choose('1:00 PM'); await click('Save changes');
  expect(document.querySelector('[role="alert"]').textContent).toContain('could not be confirmed');
  expect(mocks.saved).not.toHaveBeenCalled(); expect(mocks.close).not.toHaveBeenCalled();
});
test('double submission is locked and an unconfirmed response never closes the form', async () => {
  let finish; mocks.update.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); await act(async () => { button('Save changes').click(); document.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); }); expect(mocks.update).toHaveBeenCalledOnce(); await act(async () => finish({ status: 'success' })); expect(document.querySelector('[role="alert"]').textContent).toContain('could not be confirmed'); expect(mocks.saved).not.toHaveBeenCalled(); expect(button('Save changes').disabled).toBe(true);
});


test('quoted approval accepts awaiting-payment response without claiming payment confirmed', async () => {
  mocks.update.mockResolvedValue({status:'success',appointment:booking({paymentVersion:1,status:'awaiting_payment',revision:3})});
  await render(booking({paymentVersion:1}), 'approve');
  expect(document.body.textContent).toContain('confirmed only after verified payment');
  await click('Approve for payment');
  expect(mocks.saved).toHaveBeenCalledWith(expect.objectContaining({status:'awaiting_payment'}));
  expect(document.querySelector('[role="alert"]')).toBeNull();
});

test('a booking with no recorded length takes the doctor slot length, locked', async () => {
  mocks.schedules.mockResolvedValue({ doctors: [{ doctorId: 'doctor-a', schedule: { slotMinutes: 45 } }] });
  await render(booking({ durationMinutes: undefined })); await act(async () => {});
  const select = document.querySelector('[aria-label="Appointment duration"]');
  expect(select.value).toBe('45'); expect(select.disabled).toBe(true);
});
test('an existing booking keeps its booked length even when the doctor slot differs', async () => {
  mocks.schedules.mockResolvedValue({ doctors: [{ doctorId: 'doctor-a', schedule: { slotMinutes: 30 } }] });
  await render(booking({ durationMinutes: 60 })); await act(async () => {});
  const select = document.querySelector('[aria-label="Appointment duration"]');
  expect(select.value).toBe('60'); expect(select.disabled).toBe(true); expect(mocks.schedules).not.toHaveBeenCalled();
});
test('an older paid booking with no recorded length is saved without changing its length', async () => {
  mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ durationMinutes: undefined, paymentStatus: 'paid', time: '13:00', revision: 3 }) });
  await render(booking({ durationMinutes: undefined, paymentStatus: 'paid' })); await choose('1:00 PM'); await click('Save changes');
  expect(mocks.update).toHaveBeenCalledWith('appt-a', expect.not.objectContaining({ durationMinutes: expect.anything() }));
  expect(mocks.saved).toHaveBeenCalled();
});
test('a paid visit keeps the length the patient paid for', async () => {
  mocks.schedules.mockResolvedValue({ doctors: [{ doctorId: 'doctor-a', schedule: { slotMinutes: 30 } }] });
  await render(booking({ durationMinutes: 60, paymentStatus: 'paid' })); await act(async () => {});
  const select = document.querySelector('[aria-label="Appointment duration"]');
  expect(select.value).toBe('60'); expect(select.disabled).toBe(true); expect(mocks.schedules).not.toHaveBeenCalled();
});
