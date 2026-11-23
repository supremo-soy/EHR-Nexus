import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({ quote: vi.fn(), preview: vi.fn(), slots: vi.fn(), create: vi.fn(), close: vi.fn(), created: vi.fn() }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: {
  createAppointmentQuote: mocks.quote, getAppointmentPaymentPreview: mocks.preview, getDoctorAvailability: mocks.slots, createAppointment: mocks.create,
} }));
import RequestAppointmentModal from '../frontend-web/src/components/appointments/RequestAppointmentModal.jsx';
import { patientAppointment, isUpcomingAppointment } from '../frontend-web/src/utils/patientAppointments';
import { validPaymentPreview } from '../frontend-web/src/utils/appointmentPayments';
const setup = (doctorId = 'doctor-a', clinicName = 'Synthetic Clinic') => ({
  mode: 'sandbox', demo: true, estimateOnly: true, checkoutAvailable: false, doctorId, clinicName,
  currency: 'PHP', policyVersion: 'synthetic-policy-v1', paymentDue: 'after_clinic_approval',
  service: { id: 'consultation', appointmentType: 'Consultation', amountMinor: 65000 },
  methods: [{ id: 'gcash', label: 'GCash', kind: 'ewallet' }, { id: 'paymaya', label: 'Maya', kind: 'ewallet' }, { id: 'card', label: 'Card', kind: 'card' }],
  paymentDeadlineHours: 24, cancellationNoticeDays: 3, refundPercent: 50, noShowRefundPercent: 0,
});
let host, root;
const doctors = [{ id: 'doctor-a', name: 'Synthetic Doctor A', clinic: 'Synthetic Clinic' }, { id: 'doctor-b', name: 'Synthetic Doctor B', clinic: 'Synthetic Clinic' }];
const render = (extra = {}) => act(async () => root.render(React.createElement(RequestAppointmentModal, { doctors, patientId: 'synthetic-patient', clinicRecords: [{ id: 'synthetic-patient', clinic: 'Synthetic Clinic' }], onClose: mocks.close, onCreated: mocks.created, ...extra })));
const text = () => document.body.textContent;
const button = name => [...document.querySelectorAll('button')].find(node => node.textContent.trim() === name);
const click = name => act(async () => button(name).click());
async function change(selector, value) {
  await act(async () => {
    const node = document.querySelector(selector);
    const prototype = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : node.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, value);
    node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  });
}
async function selectDoctor() { await change('#request-doctor', 'doctor-a'); }
async function fill() {
  await render(); await selectDoctor(); await change('#request-date', '2099-11-03');
  await act(async () => document.querySelector('input[type="radio"][value="09:00"]').click());
  await change('#request-reason', 'Synthetic follow-up');
}
async function review() { await fill(); await click('Review request'); await act(async () => document.querySelector('input[type="checkbox"]').click()); }
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.clearAllMocks();
  mocks.preview.mockImplementation(async ({ doctorId, clinicName }) => setup(doctorId, clinicName));
  mocks.quote.mockImplementation(async ({doctorId,clinicName}) => ({...setup(doctorId,clinicName),id:'synthetic-quote',estimateOnly:false,amountMinor:65000,expiresAt:new Date(Date.now()+900000).toISOString()}));
  mocks.slots.mockResolvedValue(['10:00', '09:00']); mocks.create.mockResolvedValue({ appointment: { id: 'synthetic-booking', status: 'pending' } });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.useRealTimers(); });

test('server amount, wallet priority and sandbox limitation are explicit', async () => {
  await render(); expect(text()).not.toContain('500.00'); await selectDoctor();
  expect(text()).toContain('650.00'); expect(text()).toContain('Test mode: no real charges');
  expect(text().indexOf('GCash')).toBeLessThan(text().indexOf('Maya'));
  expect(text().indexOf('Maya')).toBeLessThan(text().indexOf('Debit and credit cards'));
  expect(text()).toContain('there is nothing to pay now');
  expect(document.querySelector('input[autocomplete="cc-number"]')).toBeNull();
});
test('review validates doctor, date and available time inline', async () => {
  await render(); await click('Review request');
  expect(document.querySelector('[aria-current="step"]').textContent).toContain('Visit details');
  expect(text()).toContain('Choose your doctor.'); expect(text()).toContain('Select an available time.'); expect(mocks.create).not.toHaveBeenCalled();
});
test('the patient cannot choose a clinic: the registered clinic is fixed', async () => {
  const others = [...doctors, { id: 'doctor-c', name: 'Synthetic Doctor C', clinic: 'Other Clinic' }];
  await render({ doctors: others });
  expect(document.querySelector('select#request-clinic')).toBeNull();
  expect(document.querySelector('#request-clinic').textContent).toBe('Synthetic Clinic');
  const offered = [...document.querySelectorAll('#request-doctor option')].map(node => node.value).filter(Boolean);
  expect(offered).toEqual(['doctor-a', 'doctor-b']);
  await selectDoctor();
  expect(mocks.preview).toHaveBeenLastCalledWith({ doctorId: 'doctor-a', clinicName: 'Synthetic Clinic' });
});
test('without a registered clinic the patient cannot pick a doctor', async () => {
  await render({ clinicRecords: [] });
  expect(text()).toContain('Your registered clinic could not be found');
  expect(document.querySelector('#request-doctor').disabled).toBe(true);
});
test('time choices are sorted and review preserves details until submitted', async () => {
  await fill(); expect([...document.querySelectorAll('input[type="radio"]')].map(node => node.value)).toEqual(['09:00', '10:00']);
  await click('Review request'); expect(button('Request Appointment').disabled).toBe(true);
  expect(text()).toContain('Synthetic follow-up'); await click('Edit details');
  expect(document.querySelector('#request-reason').value).toBe('Synthetic follow-up');
  expect(document.querySelector('input[value="09:00"]').checked).toBe(true);
});
test('request contains supported fields and never client fee or paid status', async () => {
  await review(); await click('Request Appointment');
  expect(mocks.create).toHaveBeenCalledWith({ patientId: 'synthetic-patient', doctorId: 'doctor-a', date: '2099-11-03', time: '09:00', type: 'Consultation', reason: 'Synthetic follow-up', status: 'pending', quoteId:'synthetic-quote',acceptedPolicyVersion:'synthetic-policy-v1' });
  expect(mocks.created).toHaveBeenCalledWith({ id: 'synthetic-booking', status: 'pending' });
});

test('fee failure is retryable and has no hardcoded fallback', async () => {
  mocks.preview.mockRejectedValueOnce(new Error('offline')); await render(); await selectDoctor();
  expect(text()).toContain('fee could not be loaded'); expect(text()).not.toContain('500.00');
  await click('Retry fee'); expect(text()).toContain('650.00');
});
test('availability failure is distinct from genuinely empty days', async () => {
  await render(); await selectDoctor(); mocks.slots.mockRejectedValueOnce(new Error('offline')); await change('#request-date', '2099-11-03');
  expect(text()).toContain('times could not be loaded'); expect(text()).not.toContain('No available times on this date');
  mocks.slots.mockResolvedValueOnce([]); await click('Retry times'); expect(text()).toContain('No available times on this date');
});
test('late fee responses cannot overwrite the new doctor selection', async () => {
  let resolve; mocks.preview.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  await render(); await selectDoctor(); await change('#request-doctor', 'doctor-b');
  await act(async () => resolve({ ...setup(), service: { ...setup().service, amountMinor: 99000 } }));
  expect(text()).toContain('650.00'); expect(text()).not.toContain('990.00');
});
test('double submit and dismissal are locked during mutation', async () => {
  let resolve; mocks.create.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  await review(); await act(async () => { button('Request Appointment').click(); document.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); });
  await act(async () => document.querySelector('button[aria-label="Close dialog"]').click());
  expect(mocks.create).toHaveBeenCalledOnce(); expect(mocks.close).not.toHaveBeenCalled();
  await act(async () => resolve({ appointment: { id: 'synthetic-booking', status: 'pending' } })); expect(mocks.created).toHaveBeenCalledOnce();
});
test('conflict returns to details with reason retained and fresh available times', async () => {
  mocks.create.mockRejectedValueOnce({ status: 409, message: 'Time reserved' });
  await review(); await click('Request Appointment');
  expect(text()).toContain('Time reserved'); expect(document.querySelector('#request-reason').value).toBe('Synthetic follow-up');
  expect(document.querySelector('input[type="radio"]:checked')).toBeNull(); expect(mocks.slots.mock.calls.filter(call=>call[1]==='2099-11-03')).toHaveLength(2);
});
test('unconfirmed responses block blind retries and do not claim success', async () => {
  mocks.create.mockResolvedValue({}); await review(); await click('Request Appointment');
  expect(text()).toContain('result is unconfirmed'); expect(button('Request Appointment').disabled).toBe(true);
  expect(mocks.created).not.toHaveBeenCalled();
});
test('awaiting payment is explicit server data and legacy confirmed visits stay confirmed', () => {
  expect(patientAppointment({ status: 'confirmed' }).statusKey).toBe('confirmed');
  const row = patientAppointment({ status: 'awaiting_payment', date: '2099-11-03' });
  expect(isUpcomingAppointment(row, '2099-11-01')).toBe(true);
});
test('invalid or cross-selection price contracts are rejected', () => {
  expect(validPaymentPreview(setup(), 'doctor-a', 'Synthetic Clinic')).toBe(true);
  for (const extra of [{ mode: 'live' }, { currency: 'USD' }, { doctorId: 'doctor-b' }, { service: { ...setup().service, amountMinor: 0.5 } }]) {
    expect(validPaymentPreview({ ...setup(), ...extra }, 'doctor-a', 'Synthetic Clinic')).toBe(false);
  }
});

test('review uses the saved quote price even when the earlier estimate changed', async () => {
  mocks.quote.mockImplementationOnce(async ({doctorId,clinicName}) => ({...setup(doctorId,clinicName),service:{...setup().service,amountMinor:72000},id:'updated-quote',amountMinor:72000,estimateOnly:false,expiresAt:new Date(Date.now()+900000).toISOString()}));
  await fill(); await click('Review request');
  expect(document.body.textContent).toContain('720.00');
  expect(document.body.textContent).not.toContain('650.00');
  expect(button('Request Appointment').disabled).toBe(true);
});

test('quote creation failure keeps details and can be retried safely before booking', async () => {
  mocks.quote.mockRejectedValueOnce(new Error('Synthetic outage'));
  await fill(); await click('Review request');
  expect(document.body.textContent).toContain('fee quote could not be prepared');
  expect(document.querySelector('#request-reason').value).toBe('Synthetic follow-up');
  expect(mocks.create).not.toHaveBeenCalled();
  await click('Review request'); expect(document.body.textContent).toContain('Check your visit details');
});


test('appointment defaults to today in Manila and loads its availability without selecting another day',async()=>{
 vi.useFakeTimers({toFake:['Date']});vi.setSystemTime(new Date('2026-10-30T16:30:00Z'));
 await render();expect(document.querySelector('#request-date').value).toBe('2026-10-31');
 mocks.slots.mockResolvedValueOnce([]);await selectDoctor();
 expect(mocks.slots).toHaveBeenLastCalledWith('doctor-a','2026-10-31',{clinicName:'Synthetic Clinic'});
 expect(text()).toContain('No available times on this date');expect(document.querySelector('#request-date').value).toBe('2026-10-31');
 await change('#request-date','2026-11-02');
 expect(mocks.slots).toHaveBeenLastCalledWith('doctor-a','2026-11-02',{clinicName:'Synthetic Clinic'});
 expect(document.querySelector('input[type="radio"][value="09:00"]')).not.toBeNull();
});

test('changing a selected date clears the slot and ignores late availability from the previous date',async()=>{
 await fill();let finish;
 mocks.slots.mockReturnValueOnce(new Promise(resolve=>{finish=resolve;}));
 await change('#request-date','2099-11-04');expect(document.querySelector('input[type="radio"]:checked')).toBeNull();
 mocks.slots.mockResolvedValueOnce(['11:00']);await change('#request-date','2099-11-05');
 await act(async()=>finish(['15:00']));
 expect(document.querySelector('input[type="radio"][value="11:00"]')).not.toBeNull();
 expect(document.querySelector('input[type="radio"][value="15:00"]')).toBeNull();
 expect(document.querySelector('#request-date').value).toBe('2099-11-05');
});
