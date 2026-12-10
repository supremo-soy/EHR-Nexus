import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,useLocation} from 'react-router-dom';
const mocks=vi.hoisted(()=>({user:{uid:'doctor-a'},role:'Doctor',queue:vi.fn(),history:vi.fn(),record:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user,userRole:mocks.role})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getConsultationQueue:mocks.queue,getDoctorConsultations:mocks.history,getConsultationRecord:mocks.record}}));
vi.mock('../frontend-web/src/components/consultations/ConsultationCard',()=>({default:({consultation})=>React.createElement('p',{'data-note':true},consultation.soap?.subjective)}));
import Consultation from '../frontend-web/src/pages/Consultation.jsx';
import HistoryEntry from '../frontend-web/src/components/consultations/HistoryEntry.jsx';
import {queueAppointment,sortedQueue} from '../frontend-web/src/utils/consultationQueue';
const booking=(extra={})=>({id:'appt-a',patientId:'patient-a',patientName:'Alex Rivera',date:'2026-10-15',time:'09:00',type:'General consultation',status:'confirmed',canStart:true,needsAssignment:false,...extra});
const draft=(extra={})=>({patientId:'patient-a',patientName:'Alex Rivera',appointmentId:'appt-a',savedAt:'2026-10-15T09:30:00+08:00',canResume:true,...extra});
const envelope=(extra={})=>({clinicDate:'2026-10-15',appointments:[booking()],drafts:[],completedToday:1,...extra});
const summary=(extra={})=>({id:'note-a',patientId:'patient-a',patient:{name:'Alex Rivera'},status:'Finalized',date:'2026-10-15',finalDiagnosis:'Synthetic recorded finding',...extra});
let host,root;
function Location(){const location=useLocation();return React.createElement('p',{id:'path'},location.pathname+location.search);}
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.role='Doctor';mocks.user={uid:'doctor-a'};mocks.queue.mockResolvedValue(envelope());mocks.history.mockResolvedValue({consultations:[summary()],total:1,page:1,pageSize:10,hasMore:false});mocks.record.mockResolvedValue({consultation:{...summary(),soap:{subjective:'Full synthetic note'}},orders:[]});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=(strict=false)=>act(async()=>root.render(React.createElement(MemoryRouter,null,strict?React.createElement(React.StrictMode,null,React.createElement(Consultation)):React.createElement(Consultation),React.createElement(Location))));
const button=label=>[...host.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
const fill=(label,value)=>act(async()=>{const node=host.querySelector(`[aria-label="${label}"]`)||host.querySelector('#'+label);const proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});
const queueText=()=>host.querySelector(`[aria-label="Today's consultation queue"]`).textContent;

test('the scheduled queue uses readable time order without claiming patient arrival',()=>{
 const rows=[booking({id:'late',time:'1:30 PM'}),booking({id:'early',time:'09:00'}),booking({id:'unknown',time:'bad'})].map(queueAppointment);
 expect(sortedQueue(rows).map(row=>row.id)).toEqual(['early','late','unknown']);expect(rows[0].clock.label).toBe('1:30 PM');
});
test('confirmed booking opens the exact patient and appointment in clinical notes',async()=>{
 await render();expect(queueText()).toContain('Confirmed');expect(queueText()).not.toContain('patient-a');expect(queueText()).toContain('Times shown are scheduled booking times');await click('Start consultation');expect(host.querySelector('#path').textContent).toBe('/workspace/patient-a/consultation?appointmentId=appt-a');
});
test('pending and unassigned bookings have visible states and route to scheduling',async()=>{
 mocks.queue.mockResolvedValue(envelope({appointments:[booking({status:'pending',canStart:false}),booking({id:'unassigned',patientName:'Jamie Cruz',needsAssignment:true,canStart:false})]}));await render();expect(queueText()).toContain('Needs confirmation');expect(queueText()).toContain('Doctor assignment required');expect(button('Start consultation')).toBeUndefined();await click('Review booking');expect(host.querySelector('#path').textContent).toBe('/dashboard/appointments');
});
test('patient search, status filtering, sorting and clearing work together',async()=>{
 mocks.queue.mockResolvedValue(envelope({appointments:[booking(),booking({id:'b',patientName:'Jamie Cruz',status:'pending',canStart:false})]}));await render();await fill('Search consultation queue','Jamie');expect(queueText()).toContain('Jamie');expect(queueText()).not.toContain('Alex');await fill('Queue booking status','confirmed');expect(queueText()).toContain('No bookings match');await click('Clear queue filters');expect(queueText()).toContain('Alex');await click('Show need confirmation');expect(queueText()).toContain('Jamie');expect(queueText()).not.toContain('Alex');
});
test('queue pages remain bounded and filters return to the first page',async()=>{
 mocks.queue.mockResolvedValue(envelope({appointments:Array.from({length:23},(_,i)=>booking({id:'appt-'+i,patientName:'Patient '+i,time:String(i%24).padStart(2,'0')+':00'}))}));await render();expect(host.querySelectorAll(`[aria-label="Today's consultation queue"] li`)).toHaveLength(10);await click('Next queue page');expect(queueText()).toContain('11–20');await fill('Sort consultation queue','patient');expect(queueText()).toContain('1–10');
});
test('a matching draft offers resume; other-visit drafts retain their original appointment',async()=>{
 mocks.queue.mockResolvedValue(envelope({drafts:[draft({appointmentId:'original-appt'})]}));await render();expect(queueText()).toContain('Separate saved draft');expect(button('Start consultation')).toBeUndefined();await click('Open saved draft');expect(host.querySelector('#path').textContent).toBe('/workspace/patient-a/overview?appointmentId=original-appt');
});
test('drafts include unscheduled notes and blocked links open only the chart',async()=>{
 mocks.queue.mockResolvedValue(envelope({drafts:[draft({appointmentId:null}),draft({patientId:'patient-b',patientName:'Jamie Cruz',appointmentId:'closed',canResume:false,blockedReason:'The linked booking is closed.'})]}));await render();await click('Saved drafts');expect(host.textContent).toContain('Unscheduled visit draft');expect(host.textContent).toContain('linked booking is closed');await click('Review in chart');expect(host.querySelector('#path').textContent).toBe('/workspace/patient-b/overview?appointmentId=closed');
});
test('initial failure retries and refresh failure preserves the previous queue',async()=>{
 mocks.queue.mockRejectedValueOnce(new Error('Queue unavailable'));await render();expect(host.querySelector('[role="alert"]').textContent).toContain('Queue unavailable');expect(host.textContent).not.toContain('No open appointments on this page');await click('Retry');mocks.queue.mockRejectedValueOnce(new Error('Refresh offline'));await click('Refresh queue');expect(host.textContent).toContain('Previously loaded records');expect(queueText()).toContain('Alex');
});
test('an empty schedule offers valid navigation and saved drafts still remain available',async()=>{
 mocks.queue.mockResolvedValue(envelope({appointments:[],drafts:[draft()],completedToday:0}));await render();expect(host.textContent).toContain('No open appointments on this page');expect(host.textContent).not.toContain('Appointments tab');await click('Saved drafts');expect(host.textContent).toContain('Alex Rivera');await click('Resume draft');expect(host.querySelector('#path').textContent).toContain('appointmentId=appt-a');
});
test('account changes ignore old queue responses and reset selected views',async()=>{
 let finish;mocks.queue.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();await click('History');mocks.user={uid:'doctor-b'};mocks.queue.mockResolvedValue(envelope({appointments:[booking({patientName:'Second account patient'})]}));await render();await act(async()=>finish(envelope({appointments:[booking({patientName:'Old private patient'})]})));expect(host.textContent).toContain('Second account patient');expect(host.textContent).not.toContain('Old private patient');expect(button('Active Queue').getAttribute('aria-pressed')).toBe('true');
});
test('StrictMode read completion leaves the refresh control usable',async()=>{
 await render(true);expect(queueText()).toContain('Alex');expect(button('Refresh queue').disabled).toBe(false);
});
test('visible queue refreshes on focus after the throttle; history focus leaves saved work alone',async()=>{
 const clock=vi.spyOn(Date,'now').mockReturnValue(1000),visibility=vi.spyOn(document,'visibilityState','get').mockReturnValue('visible');
 try{
   await render();await act(async()=>window.dispatchEvent(new Event('focus')));expect(mocks.queue).toHaveBeenCalledTimes(1);
   clock.mockReturnValue(62000);mocks.queue.mockResolvedValue(envelope({appointments:[booking({patientName:'Refreshed patient'})]}));await act(async()=>window.dispatchEvent(new Event('focus')));expect(mocks.queue).toHaveBeenCalledTimes(2);expect(queueText()).toContain('Refreshed patient');
   await click('History');clock.mockReturnValue(130000);await act(async()=>window.dispatchEvent(new Event('focus')));expect(mocks.queue).toHaveBeenCalledTimes(2);
 }finally{clock.mockRestore();visibility.mockRestore();}
});
test('history searches and statuses are applied on the server and survive pagination',async()=>{
 mocks.history.mockResolvedValue({consultations:[summary()],total:15,page:1,hasMore:true});await render();await click('History');await fill('Search consultation history','Alex');await fill('History note status','finalized');await fill('history-start','2026-10-01');expect(mocks.history).toHaveBeenCalledTimes(1);await click('Filter');expect(mocks.history).toHaveBeenLastCalledWith('2026-10-01','',1,{search:'Alex',status:'finalized'});await click('Next');expect(mocks.history).toHaveBeenLastCalledWith('2026-10-01','',2,{search:'Alex',status:'finalized'});await click('Clear history filters');expect(mocks.history).toHaveBeenLastCalledWith('','',1,{search:'',status:'all'});
});
test('invalid date filters retain existing results without fetching',async()=>{
 await render();await click('History');await fill('history-start','2026-10-20');await fill('history-end','2026-10-01');await click('Filter');expect(mocks.history).toHaveBeenCalledTimes(1);expect(host.textContent).toContain('Start date must be on or before');expect(host.textContent).toContain('Alex');
});
test('malformed history and wrong detail IDs fail visibly instead of rendering another note',async()=>{
 mocks.history.mockResolvedValueOnce({consultations:[]});await render();await click('History');expect(host.textContent).toContain('history could not be confirmed');expect(host.textContent).not.toContain('No consultations found');await click('Retry');mocks.record.mockResolvedValueOnce({consultation:{id:'another-note',soap:{subjective:'Wrong patient note'}},orders:[]});await act(async()=>host.querySelector('[aria-expanded]').click());expect(host.textContent).toContain('record could not be confirmed');expect(host.textContent).not.toContain('Wrong patient note');
});
test('history summary sanitizes diagnosis text, preserves unknown dates, and hides provisional snippets',async()=>{
 await act(async()=>root.render(React.createElement(HistoryEntry,{summary:summary({status:'Draft',date:'bad',finalDiagnosis:'Provisional hidden snippet'})})));expect(host.textContent).toContain('Date not recorded');expect(host.textContent).not.toContain('Provisional hidden snippet');await act(async()=>root.render(React.createElement(HistoryEntry,{summary:summary({finalDiagnosis:'<p>Recorded finding</p><script>bad()</script>'})})));expect(host.textContent).toContain('Recorded finding');expect(host.textContent).not.toContain('bad()');expect(host.querySelector('script')).toBeNull();
});

test('administrator gets read-only history without clinical queue or draft actions',async()=>{mocks.role='Administrator';await render();expect(mocks.queue).not.toHaveBeenCalled();expect(mocks.history).toHaveBeenCalled();expect(host.textContent).toContain('Read-only consultation oversight');expect(host.textContent).not.toContain('Active Queue');expect(host.textContent).not.toContain('Saved drafts');expect(host.textContent).not.toContain('Start consultation');});


test('queue continuation remains available on empty pages and refresh resets the cursor',async()=>{
 mocks.queue.mockResolvedValueOnce(envelope({appointments:[],hasMore:true,nextCursor:'cursor-a',countScope:'current-page'}));
 await render();
 expect(host.textContent).toContain('Counts and filters describe this page');
 await click('Next queue batch');
 expect(mocks.queue).toHaveBeenLastCalledWith({cursor:'cursor-a',pageSize:50});
 await click('Refresh queue');
 expect(mocks.queue).toHaveBeenLastCalledWith({cursor:null,pageSize:50});
});

test('queue filter changes reset server continuation and old accounts cannot retain it',async()=>{
 mocks.queue.mockResolvedValue(envelope({hasMore:true,nextCursor:'cursor-a',countScope:'current-page'}));
 await render();await click('Next queue batch');
 expect(mocks.queue).toHaveBeenLastCalledWith({cursor:'cursor-a',pageSize:50});
 const field=host.querySelector('input[type="search"]');
 await act(async()=>{const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;setter.call(field,'Alex');field.dispatchEvent(new Event('input',{bubbles:true}));});
 expect(mocks.queue).toHaveBeenLastCalledWith({cursor:null,pageSize:50});
 mocks.user={uid:'doctor-b'};await act(async()=>root.render(React.createElement(MemoryRouter,null,React.createElement(Consultation))));
 expect(mocks.queue).toHaveBeenLastCalledWith({cursor:null,pageSize:50});
});
