import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
const mocks = vi.hoisted(() => ({
  user: { uid: 'patient-a', displayName: 'Synthetic A', email: 'synthetic@example.test' },
  profile: { patientId: 'record-a', patientIds: ['record-a'] },
  addToast: vi.fn(), createAppointment: vi.fn(), updateAppointment: vi.fn(),
  doctors: [{ id: 'doctor-a', name: 'Demo clinician', clinic: 'General Clinic' }],
  appointments: [],
}));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userProfile: mocks.profile }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.addToast }) }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ db: {} }));
vi.mock('firebase/firestore', () => ({ collection: vi.fn(), query: vi.fn(), where: vi.fn(),
  onSnapshot: (q, callback) => { callback({docs:mocks.appointments.map(row=>({id:row.id,data:()=>row})),docChanges:()=>[]}); return () => {}; } }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: {
  getDoctors: async () => mocks.doctors, getAppointments: async () => mocks.appointments,
  getDoctorAvailability: async () => ['9:00 AM', '10:00 AM'],
  createAppointment: mocks.createAppointment, updateAppointment: mocks.updateAppointment,
} }));
import PatientAppointments from '../frontend-web/src/pages/patient/PatientAppointments.jsx';
let host, root;
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  mocks.appointments = []; vi.clearAllMocks(); mocks.createAppointment.mockResolvedValue({}); mocks.updateAppointment.mockResolvedValue({});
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
  await change('#request-clinic','General Clinic'); await change('#request-doctor','doctor-a');
  await change('#request-date','2099-11-03'); await change('#request-time','9:00 AM');
  await change('#request-reason','Synthetic follow-up reason');
  await act(async()=>document.querySelector('input[type="checkbox"]').click());
}
test('patient form submits supported booking fields, linked ID and reason', async () => {
  await fillRequest(); await clickText('Request Appointment');
  expect(mocks.createAppointment).toHaveBeenCalledOnce();
  const payload=mocks.createAppointment.mock.calls[0][0];
  expect(payload).toMatchObject({patientId:'record-a',doctorId:'doctor-a',date:'2099-11-03',time:'9:00 AM',reason:'Synthetic follow-up reason',status:'pending'});
  expect(payload).not.toHaveProperty('clinic'); expect(payload).not.toHaveProperty('specialty');
  expect(document.querySelector('[role="dialog"]')).toBeNull();
});
test('booking conflict stays in form with server message and entered reason intact', async () => {
  mocks.createAppointment.mockRejectedValue({status:409,message:'This interval is already reserved'});
  await fillRequest(); await clickText('Request Appointment');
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
