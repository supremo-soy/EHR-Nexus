import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({
  user: { uid: 'patient-a', displayName: 'Synthetic A', email: 'synthetic@example.test' },
  profile: { patientId: 'record-a', patientIds: ['record-a'], clinicRecords: [{ id: 'record-a', clinic: 'General Clinic' }] },
  addToast: vi.fn(), createAppointment: vi.fn(), updateAppointment: vi.fn(),
  doctors: [{ id: 'doctor-a', name: 'Demo clinician', clinic: 'General Clinic' }],
  appointments: [], snapshotError: false, snapshotCallback: null, getAppointments: vi.fn(),
}));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userProfile: mocks.profile }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.addToast }) }));
vi.mock('../frontend-web/src/lib/firebaseStore', () => ({ db: {} }));
vi.mock('firebase/firestore', () => ({ collection: vi.fn(), query: vi.fn(), where: vi.fn(),
  onSnapshot: (q, callback, onError) => { mocks.snapshotCallback=callback; if(mocks.snapshotError) onError(new Error('offline')); else callback({docs:mocks.appointments.map(row=>({id:row.id,data:()=>row})),docChanges:()=>[]}); return () => {}; } }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: {
  getDoctors: async () => mocks.doctors, getAppointments: mocks.getAppointments,
  getDoctorAvailability: async () => ['9:00 AM', '10:00 AM'],
  getAppointmentPaymentPreview: async ({doctorId,clinicName}) => ({mode:'sandbox',demo:true,estimateOnly:true,checkoutAvailable:false,doctorId,clinicName,currency:'PHP',policyVersion:'demo-v1',paymentDue:'after_clinic_approval',service:{id:'consultation',appointmentType:'Consultation',amountMinor:50000},methods:[{id:'gcash',label:'GCash',kind:'ewallet'},{id:'paymaya',label:'Maya',kind:'ewallet'},{id:'card',label:'Cards',kind:'card'}],paymentDeadlineHours:24,cancellationNoticeDays:3,refundPercent:50,noShowRefundPercent:0}),
  createAppointmentQuote: async ({doctorId,clinicName}) => ({id:'synthetic-quote',estimateOnly:false,amountMinor:50000,expiresAt:new Date(Date.now()+900000).toISOString(),mode:'sandbox',demo:true,checkoutAvailable:false,doctorId,clinicName,currency:'PHP',policyVersion:'demo-v1',paymentDue:'after_clinic_approval',service:{id:'consultation',appointmentType:'Consultation',amountMinor:50000},methods:[{id:'gcash',label:'GCash',kind:'ewallet'},{id:'paymaya',label:'Maya',kind:'ewallet'},{id:'card',label:'Cards',kind:'card'}],paymentDeadlineHours:24,cancellationNoticeDays:3,refundPercent:50,noShowRefundPercent:0}),
  createAppointment: mocks.createAppointment, updateAppointment: mocks.updateAppointment,
} }));
import PatientAppointments from '../frontend-web/src/pages/patient/PatientAppointments.jsx';
import { appointmentDaysAway } from '../frontend-web/src/utils/patientAppointments';
let host, root;
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  mocks.appointments = []; mocks.snapshotError=false; mocks.user={uid:'patient-a',displayName:'Synthetic A',email:'synthetic@example.test'}; mocks.profile={patientId:'record-a',patientIds:['record-a'],clinicRecords:[{id:'record-a',clinic:'General Clinic'}]};
  vi.clearAllMocks(); mocks.createAppointment.mockResolvedValue({appointment:{id:'synthetic-new',status:'pending'}}); mocks.updateAppointment.mockResolvedValue({}); mocks.getAppointments.mockImplementation(async()=>mocks.appointments);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = () => act(async () => root.render(React.createElement(PatientAppointments)));
const clickText = async text => { const button = [...document.querySelectorAll('button')].find(b=>b.textContent.trim()===text); expect(button).toBeTruthy(); await act(async()=>button.click()); };
async function change(selector, value) {
  await act(async () => {
    const node = document.querySelector(selector);
    const prototype = node.tagName === 'SELECT' ? HTMLSelectElement.prototype : node.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, 'value').set.call(node, value);
    node.dispatchEvent(new Event(node.tagName === 'SELECT' ? 'change' : 'input', { bubbles:true }));
  });
}
async function fillRequest() {
  await render(); await clickText('Request New Appointment');
  await change('#request-doctor','doctor-a');
  await change('#request-date','2099-11-03'); await act(async()=>document.querySelector('input[type="radio"][value="9:00 AM"]').click());
  await change('#request-reason','Synthetic follow-up reason');
  await clickText('Review request');
  await act(async()=>document.querySelector('input[type="checkbox"]').click());
}
test('patient form submits supported booking fields, linked ID and reason', async () => {
  await fillRequest(); await clickText('Continue to payment');
  expect(mocks.createAppointment).toHaveBeenCalledOnce();
  const payload=mocks.createAppointment.mock.calls[0][0];
  expect(payload).toMatchObject({patientId:'record-a',doctorId:'doctor-a',date:'2099-11-03',time:'9:00 AM',reason:'Synthetic follow-up reason',status:'pending'});
  expect(payload).not.toHaveProperty('clinic'); expect(payload).not.toHaveProperty('specialty');
  expect(document.querySelector('[role="dialog"]')).toBeNull();
});
test('booking conflict stays in form with server message and entered reason intact', async () => {
  mocks.createAppointment.mockRejectedValue({status:409,message:'This interval is already reserved'});
  await fillRequest(); await clickText('Continue to payment');
  expect(document.querySelector('[role="alert"]').textContent).toContain('This interval is already reserved');
  expect(document.querySelector('#request-reason').value).toBe('Synthetic follow-up reason');
  expect(mocks.addToast).not.toHaveBeenCalledWith(expect.stringContaining('successfully'), 'success');
});
test('patient reschedule sends revision without attempting to set approval status', async () => {
  mocks.appointments=[{id:'appt-a',doctorId:'doctor-a',doctor:'Demo clinician',date:'2099-11-01',time:'09:00',status:'confirmed',revision:7}];
  await render(); await clickText('Reschedule');
  await change('[role="dialog"] input[type="date"]','2099-11-03');
  await change('[role="dialog"] select','10:00 AM'); await clickText('Submit Request');
  expect(mocks.updateAppointment).toHaveBeenCalledWith('appt-a',{date:'2099-11-03',time:'10:00 AM',expectedRevision:7});
});

const visit = (id, changes={}) => ({id,doctorId:'doctor-a',doctor:'Demo clinician',date:'2099-11-01',time:'13:30',status:'confirmed',revision:7,...changes});
const list = () => document.querySelector('section[aria-label="Appointment list"]');
const listed = () => [...list().querySelectorAll('li')].map(node=>node.textContent).join(' ');
async function view(name) {
  const button=[...document.querySelectorAll('nav[aria-label="Appointment views"] button')].find(node=>node.textContent.startsWith(name));
  expect(button).toBeTruthy(); await act(async()=>button.click());
}

test('upcoming excludes past and terminal bookings; history retains the recorded statuses', async()=>{
  mocks.appointments=[visit('next',{doctor:'Upcoming Clinician',status:'Approved',date:'November 1, 2099'}),
    visit('pending',{doctor:'Pending Clinician',status:'Pending Approval'}),
    visit('past',{doctor:'Past Clinician',date:'July 13, 2000'}),
    visit('closed',{doctor:'Closed Clinician',status:'completed'}),
    visit('cancelled',{doctor:'Cancelled Clinician',status:'canceled'})];
  await render();
  expect(listed()).toContain('Upcoming Clinician'); expect(listed()).toContain('1:30 PM');
  expect(listed()).toContain('Under review'); expect(listed()).not.toContain('Past Clinician');
  expect(listed()).not.toContain('Closed Clinician'); expect(listed()).not.toContain('Cancelled Clinician');
  await view('History');
  expect(listed()).toContain('Past Clinician'); expect(listed()).toContain('Confirmed');
  expect(listed()).toContain('Completed'); expect(listed()).toContain('Cancelled');
  expect(listed()).not.toContain('Contact the clinic for changes');
  expect(list().querySelectorAll('button[title]')).toHaveLength(0);
});

test('search, status filters and pagination limit visible rows and reset the page', async()=>{
  mocks.appointments=Array.from({length:8},(_,i)=>visit('row-'+i,{doctor:i===7?'Target Clinician':'Demo Clinician '+i,date:'2099-11-'+String(i+1).padStart(2,'0'),status:i===7?'pending':'confirmed'}));
  await render();
  expect(list().querySelectorAll('li')).toHaveLength(6);
  await act(async()=>document.querySelector('[aria-label="Next appointment page"]').click());
  expect(list().querySelectorAll('li')).toHaveLength(2);
  expect(list().textContent).toContain('Showing 7-8 of 8');
  await change('input[type="search"]','Target');
  expect(list().querySelectorAll('li')).toHaveLength(1);
  expect(listed()).toContain('Target Clinician');
  await change('section select','confirmed');
  expect(list().textContent).toContain('No matching appointments');
  await clickText('Clear filters'); expect(list().querySelectorAll('li')).toHaveLength(6);
});

test('missing clinician and date do not expose keys or fabricate an upcoming booking', async()=>{
  mocks.appointments=[visit('internal-booking',{doctorId:'sAJteNsRp0ZHRWcagdBqw0TRJri2',doctor:'sAJteNsRp0ZHRWcagdBqw0TRJri2',date:'unclear',time:'unknown'})];
  await render(); expect(listed()).toBe('');
  expect(host.textContent).toContain('no usable date');
  await view('All appointments');
  expect(listed()).toContain('Clinician not recorded'); expect(listed()).toContain('Date not recorded');
  expect(listed()).toContain('Time not recorded'); expect(host.textContent).not.toContain('sAJteNsRp0ZHRWcagdBqw0TRJri2');
});

test('cancellation requires confirmation and preserves revision', async()=>{
  mocks.appointments=[visit('cancel-me')]; await render(); await clickText('Cancel');
  expect(mocks.updateAppointment).not.toHaveBeenCalled();
  expect(document.querySelector('[role="dialog"]').textContent).toContain('Cancel appointment?');
  await clickText('Keep appointment'); expect(mocks.updateAppointment).not.toHaveBeenCalled();
  await clickText('Cancel'); await clickText('Yes, cancel appointment');
  expect(mocks.updateAppointment).toHaveBeenCalledWith('cancel-me',{status:'cancelled',expectedRevision:7});
});

test('failed fallback read shows retry instead of a false empty state', async()=>{
  mocks.snapshotError=true; mocks.getAppointments.mockRejectedValueOnce(new Error('offline'));
  await render(); expect(document.querySelector('[role="alert"]').textContent).toContain('could not be loaded');
  expect(list().textContent).not.toContain('No upcoming appointments');
  mocks.appointments=[visit('retry',{doctor:'Recovered Clinician'})];
  await clickText('Retry appointments'); expect(listed()).toContain('Recovered Clinician');
});

test('a delayed API refresh cannot repopulate the next patient account', async()=>{
  mocks.appointments=[visit('old',{doctor:'Previous Clinician'})]; await render();
  let resolveRead; mocks.getAppointments.mockImplementationOnce(()=>new Promise(resolve=>{resolveRead=resolve;}));
  await clickText('Refresh');
  mocks.user={uid:'patient-b',displayName:'Synthetic B',email:'b@example.test'}; mocks.profile={patientId:'record-b',patientIds:['record-b'],clinicRecords:[{id:'record-b',clinic:'General Clinic'}]};
  mocks.appointments=[visit('new',{doctor:'Current Clinician'})]; await render();
  await act(async()=>{resolveRead([visit('late',{doctor:'Late Previous Clinician'})]);});
  expect(listed()).toContain('Current Clinician'); expect(host.textContent).not.toContain('Previous Clinician');
});

test('calendar-day modification boundary handles legacy dates without browser timezone shifts',()=>{
  expect(appointmentDaysAway('October 17, 2026','2026-10-14')).toBe(3);
  expect(appointmentDaysAway('2026-10-16','2026-10-14')).toBe(2);
  expect(appointmentDaysAway('not a date','2026-10-14')).toBe(-1);
});
