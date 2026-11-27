import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({rows:[],get:vi.fn(),update:vi.fn(),toast:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:'synthetic-owner'}})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getAppointments:mocks.get,updateAppointment:mocks.update}}));
vi.mock('../frontend-web/src/components/appointments/NewAppointmentModal',()=>({default:({isOpen})=>isOpen?React.createElement('p',null,'Booking form'):null}));
import SecretaryAppointments from '../frontend-web/src/pages/secretary/SecretaryAppointments.jsx';
import {clinicToday,presentAppointment,appointmentDate,appointmentTime} from '../frontend-web/src/utils/appointmentPresentation.js';
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.rows=[{id:'private-a',patientName:'Alex Rivera',doctorName:'Dr. Sample',date:clinicToday(),time:'09:00',status:'confirmed',type:'Follow-up',revision:3},{id:'private-b',patient:'Jamie Cruz',date:'June 14, 2026',time:'01:00 PM',status:'confirmed',type:'Lab Review'},{id:'private-c',patientName:'Morgan Lee',date:'2099-01-06',time:'10:30 AM',status:'Pending Approval',revision:7}];mocks.get.mockImplementation(async()=>mocks.rows);mocks.update.mockImplementation(async(id,changes)=>({appointment:{...mocks.rows.find(row=>row.id===id),status:changes.status,revision:8}}));host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=()=>act(async()=>root.render(React.createElement(SecretaryAppointments)));
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
async function change(selector,value){await act(async()=>{const node=document.querySelector(selector);Object.getOwnPropertyDescriptor(node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});}

test('dates and times normalize without shifting clinic days or exposing internal IDs',()=>{
 expect(clinicToday(new Date('2026-10-13T17:00:00Z'))).toBe('2026-10-14');
 expect(appointmentDate('July 12, 2026')).toBe('2026-07-12');expect(appointmentDate('2026-02-30')).toBe('');
 expect(appointmentTime('13:00').label).toBe('1:00 PM');expect(appointmentTime('00:30').label).toBe('12:30 AM');expect(appointmentTime('9:99 AM').label).toBe('Time not recorded');
 expect(presentAppointment({patient:'QhuYJ4AY2XRdzNy9cVU2w36REuw2',doctor:'firebase-private-doctor',doctorId:'firebase-private-doctor'})).toMatchObject({patientLabel:'Patient name unavailable',doctorLabel:'Clinician not recorded'});
});
test('upcoming view omits old bookings; all dates reveals formatted history',async()=>{
 await render();expect(host.textContent).toContain('Alex Rivera');expect(host.textContent).not.toContain('Jamie Cruz');expect(host.textContent).not.toContain('private-a');
 await change('[aria-label="Appointment date range"]','all');expect(host.textContent).toContain('Jamie Cruz');expect(host.textContent).toContain('Jun 14, 2026');expect(host.textContent).toContain('1:00 PM');
 await change('[aria-label="Search appointments"]','Lab Review');expect(host.textContent).not.toContain('Alex Rivera');expect(host.textContent).toContain('Jamie Cruz');
});
test('approval sends current revision and moves the returned booking into the schedule',async()=>{
 await render();await click('Approve & schedule');expect(mocks.update).toHaveBeenCalledWith('private-c',{status:'confirmed',expectedRevision:7});
 expect(document.querySelector('[aria-label="Pending requests"]').textContent).toContain('All requests reviewed');expect(document.querySelector('[aria-label="Scheduled appointments"]').textContent).toContain('Morgan Lee');
});
test('decline requires a review step; failed change keeps the request',async()=>{
 await render();await click('Decline');expect(mocks.update).not.toHaveBeenCalled();expect(document.querySelector('[role="dialog"]').textContent).toContain('Morgan Lee');
 mocks.update.mockRejectedValueOnce(new Error('Appointment was changed; reload before retrying'));await click('Decline request');expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('reload'),'error');expect(host.textContent).toContain('Morgan Lee');
});
test('network errors show retry instead of a false empty schedule',async()=>{
 mocks.get.mockRejectedValueOnce(new Error('Service unavailable'));await render();expect(host.querySelector('[role="alert"]').textContent).toContain('Service unavailable');expect(host.textContent).not.toContain('All requests reviewed');await click('Retry');expect(host.textContent).toContain('Alex Rivera');
});
test('calendar day opens a filtered list and week navigation advances seven days',async()=>{
 await render();await click('Calendar');await click('Week');
 const calendar=host.querySelector('[aria-label="Appointment calendar"]');const before=[...calendar.querySelectorAll('button')].find(node=>node.getAttribute('aria-label')?.endsWith('appointments')).getAttribute('aria-label');
 await click('Next week');const after=[...calendar.querySelectorAll('button')].find(node=>node.getAttribute('aria-label')?.endsWith('appointments')).getAttribute('aria-label');expect(after).not.toBe(before);
 await click('Today');const dayButton=[...calendar.querySelectorAll('button')].find(node=>node.getAttribute('aria-label')?.includes('1 appointments'));expect(dayButton).toBeTruthy();await act(async()=>dayButton.click());expect(host.querySelector('[aria-label="Scheduled appointments"]').textContent).toContain('Alex Rivera');
});
test('book appointment opens the existing booking flow',async()=>{await render();await click('Book appointment');expect(host.textContent).toContain('Booking form');});


test('quoted approval opens awaiting-payment filter and explains verification is required', async () => {
  mocks.rows.find(row=>row.id==='private-c').paymentVersion=1;
  mocks.update.mockImplementation(async(id)=>({appointment:{...mocks.rows.find(row=>row.id===id),status:'awaiting_payment',revision:8}}));
  await render(); await click('Approve for payment');
  expect(document.querySelector('[aria-label="Appointment status"]').value).toBe('awaiting_payment');
  expect(document.querySelector('[aria-label="Scheduled appointments"]').textContent).toContain('Awaiting payment');
  expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('Awaiting verified payment'),'success');
});
test('declining a paid pay-first request invokes the refund transition',async()=>{
  Object.assign(mocks.rows[2],{payFirst:true,paymentStatus:'paid'});
  await render();
  await click('Decline');
  await click('Decline request');
  expect(mocks.update).toHaveBeenCalledWith('private-c',{status:'declined',expectedRevision:7});
});
