import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ user: { uid: 'doctor-a' }, list: vi.fn(), update: vi.fn(), toast: vi.fn(), frontDesk: vi.fn(async () => ({ any: true, clinics: ['Synthetic Clinic'] })) }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: 'Doctor' }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getAppointments: mocks.list, updateAppointment: mocks.update, getFrontDesk: mocks.frontDesk } }));
vi.mock('../frontend-web/src/components/appointments/NewAppointmentModal', () => ({ default: ({ onClose }) => React.createElement('div', { 'data-booking': true }, React.createElement('button', { onClick: onClose }, 'Close booking')) }));
vi.mock('../frontend-web/src/components/appointments/ScheduleAppointmentModal', () => ({ default: ({ appointment, intent, onClose }) => React.createElement('div', { 'data-edit': intent, 'data-id': appointment.id }, React.createElement('button', { onClick: onClose }, 'Close editor')) }));
import Appointments from '../frontend-web/src/pages/Appointments.jsx';
import { calendarDays, movePeriod, orderedSchedule, periodDays, scheduleAppointment } from '../frontend-web/src/utils/doctorSchedule';
const booking = (extra = {}) => ({ id: 'appt-a', patientId: 'patient-a', patientName: 'Alex Rivera', doctorId: 'doctor-a', doctorName: 'Dr. Synthetic', date: '2026-10-15', time: '09:45', status: 'confirmed', type: 'Walk-in', revision: 2, ...extra });
let host, root;
function Location() { const location = useLocation(); return React.createElement('p', { id: 'path' }, location.pathname + location.search); }
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.useFakeTimers({ toFake: ['Date'] }); vi.setSystemTime(new Date('2026-10-15T02:00:00Z')); vi.clearAllMocks(); mocks.user = { uid: 'doctor-a' }; mocks.list.mockResolvedValue([booking()]); mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ status: 'cancelled', revision: 3 }) }); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.useRealTimers(); });
const render = (strict = false) => act(async () => root.render(React.createElement(MemoryRouter, null, strict ? React.createElement(React.StrictMode, null, React.createElement(Appointments)) : React.createElement(Appointments), React.createElement(Location))));
const button = label => [...document.querySelectorAll('button')].find(node => node.textContent.trim() === label || node.getAttribute('aria-label') === label);
const click = label => act(async () => button(label).click());
const change = (label, value) => act(async () => { const node = host.querySelector(`[aria-label="${label}"]`) || [...host.querySelectorAll('label')].find(node => node.textContent === label)?.querySelector('input'); const proto = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(node, value); node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); });
const agenda = () => host.querySelector('[aria-label="Daily appointment agenda"]');

test('period navigation handles weeks, short months, leap days and year boundaries', () => {
  expect(movePeriod('2026-10-15', 'weekly', 1)).toBe('2026-10-22');
  expect(movePeriod('2026-01-31', 'monthly', 1)).toBe('2026-02-28');
  expect(movePeriod('2028-01-31', 'monthly', 1)).toBe('2028-02-29');
  expect(movePeriod('2026-12-31', 'daily', 1)).toBe('2027-01-01');
  expect(periodDays('2026-10-15', 'weekly')).toHaveLength(7);
  expect(calendarDays('2026-10-15', 'monthly')).toHaveLength(35);
});
test('agenda includes exact minute times, evening bookings and missing times without inventing telehealth', async () => {
  mocks.list.mockResolvedValue([booking({ id: 'late', time: '18:15', patientName: 'Evening patient' }), booking(), booking({ id: 'missing', time: 'bad', patientName: 'Time unknown' })]);
  await render(); expect(agenda().textContent).toContain('6:15 PM'); expect(agenda().textContent).toContain('9:45 AM'); expect(agenda().textContent).toContain('Time not recorded'); expect(host.textContent).not.toContain('Telehealth');
  expect([...agenda().querySelectorAll('li')].map(row => row.textContent)).toEqual([expect.stringContaining('Alex'), expect.stringContaining('Evening'), expect.stringContaining('Time unknown')]);
});
test('legacy aliases and names are safe and undated records remain discoverable', async () => {
  const row = scheduleAppointment(booking({ patientName: '<p>Alex &amp; Rivera</p>', status: ' Approved ' })); expect(row.statusKey).toBe('confirmed'); expect(row.patientLabel).toBe('Alex & Rivera');
  expect(orderedSchedule([scheduleAppointment(booking({ date: 'bad' })), row])[1].dateKey).toBe('');
  mocks.list.mockResolvedValue([booking({ date: null, patientName: 'Undated patient', status: 'pending approval' })]); await render(); await click('Date not recorded (1)'); expect(agenda().textContent).toContain('Undated patient'); expect(agenda().textContent).toContain('Pending');
});
test('weekly and monthly controls advance whole periods; selecting a day returns to the agenda', async () => {
  await render(); await click('Weekly'); await click('Next week'); expect(host.querySelector('[aria-label="Go to date"]').value).toBe('2026-10-22'); await click('Monthly'); await click('Next month'); expect(host.querySelector('[aria-label="Go to date"]').value).toBe('2026-11-22'); await click('Today'); await click('Oct 15, 2026, 1 appointments'); expect(button('Daily').getAttribute('aria-pressed')).toBe('true'); expect(agenda().textContent).toContain('Alex');
});
test('search, status filtering and pagination work together and allow navigation to another requested date', async () => {
  mocks.list.mockResolvedValue([...Array.from({ length: 9 }, (_, i) => booking({ id: 'a' + i, patientName: 'Person ' + i })), booking({ id: 'pending', patientName: 'Jamie Cruz', status: 'pending', date: '2026-10-20' })]); await render(); expect(agenda().querySelectorAll('li')).toHaveLength(6); await click('Next agenda page'); expect(agenda().querySelectorAll('li')).toHaveLength(3); await change('Search appointments', 'Person 1'); expect(agenda().querySelectorAll('li')).toHaveLength(1); await change('Appointment status', 'pending'); expect(host.textContent).toContain('No appointments match'); await click('Clear filters'); expect(agenda().querySelectorAll('li')).toHaveLength(6); await change('Go to date','2026-10-20'); expect(agenda().textContent).toContain('Jamie Cruz');
});
test('initial failures retry and failed refresh preserves usable records', async () => {
  mocks.list.mockRejectedValueOnce(new Error('Schedule unavailable')); await render(); expect(host.textContent).toContain('Schedule unavailable'); expect(host.textContent).not.toContain('No appointments scheduled'); await click('Retry'); mocks.list.mockRejectedValueOnce(new Error('Offline')); await click('Refresh appointments'); expect(host.textContent).toContain('Previously loaded appointments'); expect(agenda().textContent).toContain('Alex');
});
test('starting a confirmed visit preserves both patient and appointment identifiers', async () => {
  await render(); await click('Start consultation'); expect(host.querySelector('#path').textContent).toBe('/workspace/patient-a/consultation?appointmentId=appt-a');
});
test('pending requests and unassigned bookings require review before clinical notes', async () => {
  mocks.list.mockResolvedValue([booking({ status: 'pending', doctorId: 'unknown' })]); await render(); expect(button('Start consultation')).toBeUndefined(); await click('Appointment details for Alex Rivera'); await click('Review & approve'); expect(host.querySelector('[data-edit="approve"]').getAttribute('data-id')).toBe('appt-a');
});
test('the doctor declines a request with confirmation; confirmed visits are cancelled by the front desk', async () => {
  await render(); await click('Appointment details for Alex Rivera'); expect(button('Cancel appointment')).toBeUndefined(); expect(button('Decline request')).toBeUndefined();
  await act(async () => root.unmount()); root = createRoot(host);
  mocks.list.mockResolvedValue([booking({ status: 'pending' })]); await render(); await click('Appointment details for Alex Rivera'); await click('Decline request'); expect(mocks.update).not.toHaveBeenCalled();
  mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ status: 'declined', revision: 3 }) }); await click('Confirm decline'); expect(mocks.update).toHaveBeenCalledWith('appt-a', { status: 'declined', expectedRevision: 2 });
});
test('declining a malformed legacy request uses the same guarded status update', async () => {
  mocks.list.mockResolvedValue([booking({ status: 'pending', date: null, time: null, revision: null })]); await render(); await click('Date not recorded (1)'); await click('Appointment details for Alex Rivera'); await click('Decline request'); mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ status: 'declined', revision: 1 }) }); await click('Confirm decline'); expect(mocks.update).toHaveBeenCalledWith('appt-a', { status: 'declined', expectedRevision: 0 });
});
test('failed or conflicting changes stay visible and cannot be blindly repeated', async () => {
  mocks.list.mockResolvedValue([booking({ status: 'pending' })]); mocks.update.mockRejectedValue({ status: 409, message: 'Appointment was changed; reload before retrying' }); await render(); await click('Appointment details for Alex Rivera'); await click('Decline request'); await click('Confirm decline'); expect(document.querySelector('[role="alert"]').textContent).toContain('reload'); expect(button('Confirm decline').disabled).toBe(true); expect(mocks.toast).not.toHaveBeenCalled();
});
test('a successful-looking but mismatched mutation response never creates a local success', async () => {
  mocks.list.mockResolvedValue([booking({ status: 'pending' })]); mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ id: 'other', revision: 9 }) }); await render(); await click('Appointment details for Alex Rivera'); await click('Decline request'); await click('Confirm decline'); expect(document.querySelector('[role="alert"]').textContent).toContain('could not be confirmed'); expect(mocks.toast).not.toHaveBeenCalled();
});
test('full request notes expand safely and closed bookings expose no editing controls', async () => {
  mocks.list.mockResolvedValue([booking({ status: 'completed', notes: '<p>Full synthetic note</p><script>bad()</script>' })]); await render(); await click('Appointment details for Alex Rivera'); expect(document.querySelector('summary').textContent).toBe('Request notes'); expect(document.querySelector('[role="dialog"]').textContent).toContain('Full synthetic note'); expect(document.querySelector('[role="dialog"]').textContent).not.toContain('bad()'); expect(button('Reschedule')).toBeUndefined(); await click('Open patient record'); expect(host.querySelector('#path').textContent).toBe('/dashboard/patients');
});
test('account change ignores in-flight responses and StrictMode keeps refresh usable', async () => {
  let finish; mocks.list.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })); await render(); mocks.user = { uid: 'doctor-b' }; mocks.list.mockResolvedValue([booking({ patientName: 'Second account', doctorId: 'doctor-b' })]); await render(true); await act(async () => finish([booking({ patientName: 'Private old record' })])); expect(host.textContent).toContain('Second account'); expect(host.textContent).not.toContain('Private old record'); expect(button('Refresh appointments').disabled).toBe(false);
});
test('refresh on focus is throttled and does not interrupt an open booking form', async () => {
  await render(); await act(async () => window.dispatchEvent(new Event('focus'))); expect(mocks.list).toHaveBeenCalledTimes(1); vi.setSystemTime(new Date('2026-10-15T02:01:01Z')); await act(async () => window.dispatchEvent(new Event('focus'))); expect(mocks.list).toHaveBeenCalledTimes(2); await click('Book appointment'); vi.setSystemTime(new Date('2026-10-15T02:04:00Z')); await act(async () => window.dispatchEvent(new Event('focus'))); expect(mocks.list).toHaveBeenCalledTimes(2); expect(host.querySelector('[data-booking]')).not.toBeNull();
});

test('a doctor with no secretary cancels a confirmed visit personally', async () => {
  mocks.frontDesk.mockResolvedValueOnce({ any: false, clinics: [] });
  await render(); await click('Appointment details for Alex Rivera'); expect(button('Cancel appointment')).toBeDefined();
  mocks.update.mockResolvedValue({ status: 'success', appointment: booking({ status: 'cancelled', revision: 3 }) });
  await click('Cancel appointment'); await click('Confirm cancellation');
  expect(mocks.update).toHaveBeenCalledWith('appt-a', { status: 'cancelled', expectedRevision: 2 });
});

test('in the Android app the doctor cannot start a consultation; diagnosis is done on a computer', async () => {
  const agent = vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Mozilla/5.0 EHRNexusAndroidWeb/1.6.1');
  try { await render(); expect(button('Start consultation')).toBeUndefined(); }
  finally { agent.mockRestore(); }
});
