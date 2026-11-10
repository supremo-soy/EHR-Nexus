import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({user:{uid:'private-secretary'},list:vi.fn(),patients:vi.fn(),orders:vi.fn(),upload:vi.fn(),submit:vi.fn(),check:vi.fn(),review:vi.fn(),retry:vi.fn(),load:vi.fn(),view:vi.fn(),toast:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user,userRole:'Secretary'})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getLaboratoryResults:mocks.list,getPatients:mocks.patients,getOrders:mocks.orders,uploadFile:mocks.upload,submitPatientDocument:mocks.submit,checkDocumentIntake:mocks.check,reviewLabDocument:mocks.review,retryDocumentReading:mocks.retry,getLabResult:mocks.load,viewDocument:mocks.view}}));
import SecretaryDocuments from '../frontend-web/src/pages/secretary/SecretaryDocuments.jsx';
const row=(extra={})=>({id:'private-report',patientId:'private-patient',patient:'Synthetic Patient',filename:'report.pdf',fileUrl:'/api/v1/upload/report.pdf',revision:1,state:'submitted',documentCategory:'laboratory',intakeState:'pending',processingState:'extracted',documentReviewState:'awaiting-review',date:'2026-10-14',...extra});
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();vi.useFakeTimers();mocks.user={uid:'private-secretary'};mocks.list.mockResolvedValue([row()]);mocks.patients.mockResolvedValue({patients:[{id:'private-patient',name:'Synthetic Patient'}],hasMore:false});mocks.orders.mockResolvedValue([]);mocks.view.mockResolvedValue();mocks.check.mockResolvedValue({lab:row({revision:2,intakeState:'checked'})});mocks.review.mockResolvedValue({lab:row({revision:2,documentReviewState:'replacement-requested',replacementReason:'Unreadable photo'})});mocks.retry.mockResolvedValue({lab:row({revision:2,processingState:'queued'})});mocks.load.mockResolvedValue({lab:row({revision:2})});mocks.upload.mockResolvedValue({url:'/api/v1/upload/new.pdf',filename:'new.pdf'});mocks.submit.mockResolvedValue({lab:row({id:'new-private-report',filename:'new.pdf',processingState:'queued'})});URL.createObjectURL=vi.fn(()=> 'blob:preview');URL.revokeObjectURL=vi.fn();host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.useRealTimers();});
const render=(strict=false)=>act(async()=>root.render(strict?React.createElement(React.StrictMode,null,React.createElement(SecretaryDocuments)):React.createElement(SecretaryDocuments)));
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label);
const click=label=>act(async()=>button(label).click());
const checkbox=label=>act(async()=>document.querySelector(`[aria-label="${label}"]`).click());
const fill=async(label,value)=>act(async()=>{const node=document.querySelector(`[aria-label="${label}"]`);const proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:node.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});
const tick=ms=>act(async()=>vi.advanceTimersByTimeAsync(ms));
const chooseFile=()=>act(async()=>{const node=document.querySelector('[aria-label="Choose patient document"]');Object.defineProperty(node,'files',{configurable:true,value:[new File(['synthetic'],'report.pdf',{type:'application/pdf'})]});node.dispatchEvent(new Event('change',{bubbles:true}));});
const submit=()=>act(async()=>document.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));

test('intake exposes metadata without clinical values or verification controls',async()=>{
 mocks.list.mockResolvedValue([row({biomarkers:[{name:'Private OCR value',value:999}],ocrProvenance:{text:'Private draft'}})]);await render();await click('Open intake');
 expect(document.body.textContent).not.toContain('Private OCR value');expect(document.body.textContent).not.toContain('private-report');expect(button('Verify report')).toBeUndefined();
 mocks.view.mockRejectedValueOnce(Object.assign(new Error('The original file could not be read from storage.'),{status:423}));
 await click('Open original document');expect(mocks.view).toHaveBeenCalledWith('/api/v1/upload/report.pdf',{inlineError:true});
 expect(document.querySelector('[role="alert"]').textContent).toContain('The original file could not be read from storage.');
});
test('intake requires both confirmations and submits only administrative fields',async()=>{
 await render();await click('Open intake');expect(button('Mark intake checked').disabled).toBe(true);await checkbox('Confirm intake patient');expect(button('Mark intake checked').disabled).toBe(true);await checkbox('Confirm intake readability');await click('Mark intake checked');
 expect(mocks.check).toHaveBeenCalledWith('private-report',{expectedRevision:1,confirmedPatient:true,confirmedReadable:true});expect(document.body.textContent).toContain('Intake checked');expect(mocks.review).not.toHaveBeenCalled();
});
test('replacement request requires a reason and retains original',async()=>{
 await render();await click('Open intake');expect(button('Request replacement').disabled).toBe(true);await fill('Intake replacement reason','Unreadable photo');await click('Request replacement');expect(mocks.review).toHaveBeenCalledWith('private-report',{expectedRevision:1,action:'replacement-requested',reason:'Unreadable photo'});expect(document.body.textContent).toContain('Replacement requested');expect(document.body.textContent).toContain('report.pdf');
});
test('revision conflict requires reload and reconfirmation',async()=>{
 mocks.check.mockRejectedValueOnce(Object.assign(new Error('Report changed'),{status:409}));await render();await click('Open intake');await checkbox('Confirm intake patient');await checkbox('Confirm intake readability');await click('Mark intake checked');expect(button('Mark intake checked').disabled).toBe(true);await click('Reload document');expect(document.querySelector('[aria-label="Confirm intake patient"]').checked).toBe(false);await checkbox('Confirm intake patient');await checkbox('Confirm intake readability');await click('Mark intake checked');expect(mocks.check.mock.calls[1][1].expectedRevision).toBe(2);
});
test('failed reading retries without any clinical editor',async()=>{
 mocks.list.mockResolvedValue([row({processingState:'failed'})]);await render();await click('Open intake');await click('Retry document reading');expect(mocks.retry).toHaveBeenCalledWith('private-report',{expectedRevision:1});expect(document.body.textContent).toContain('Waiting for document reading');expect(button('Retry document reading')).toBeUndefined();
});
test('server patient search and staff upload capture the selected patient',async()=>{
 await render();await click('Upload for patient');await tick(300);await fill('Find intake patient','Syn');await tick(300);expect(mocks.patients).toHaveBeenLastCalledWith(expect.objectContaining({paginate:true,pageSize:20,search:'Syn'}));await fill('Intake upload patient','private-patient');await click('Continue to upload');await chooseFile();await submit();expect(mocks.submit.mock.calls[0][0]).toMatchObject({patientId:'private-patient',documentCategory:'laboratory',filename:'new.pdf'});expect(document.querySelector('[role="dialog"]')).toBeNull();
});
test('patient lookup has independent retry and does not erase queue',async()=>{
 mocks.patients.mockRejectedValueOnce(new Error('Patient choices unavailable'));await render();await click('Upload for patient');await tick(300);expect(document.body.textContent).toContain('Patient choices unavailable');expect(button('Continue to upload').disabled).toBe(true);await click('Retry patient choices');await tick(300);expect(document.querySelector('[aria-label="Intake upload patient"]').disabled).toBe(false);
});
test('refresh failure retains loaded rows',async()=>{
 await render();mocks.list.mockRejectedValueOnce(new Error('Refresh failed'));await click('Refresh documents');expect(host.textContent).toContain('Previously loaded documents');expect(host.textContent).toContain('Synthetic Patient');
});
test('reading polls while visible and pauses during intake',async()=>{
 mocks.list.mockResolvedValue([row({processingState:'reading'})]);await render();await tick(15000);expect(mocks.list).toHaveBeenCalledTimes(2);await click('Open intake');await tick(30000);expect(mocks.list).toHaveBeenCalledTimes(2);
});
test('account changes discard late responses',async()=>{
 let finish;mocks.list.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();mocks.user={uid:'second-secretary'};mocks.list.mockResolvedValue([row({patient:'Second account sample'})]);await render();await act(async()=>finish([row({patient:'Old account sample'})]));expect(host.textContent).toContain('Second account sample');expect(host.textContent).not.toContain('Old account sample');
});
test('StrictMode initial read completes',async()=>{
 let finish;mocks.list.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render(true);await act(async()=>finish([row()]));expect(host.textContent).toContain('Synthetic Patient');expect(button('Refresh documents').disabled).toBe(false);
});
