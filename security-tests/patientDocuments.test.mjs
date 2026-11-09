import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({user:{uid:'private-a'},list:vi.fn(),orders:vi.fn(),upload:vi.fn(),submit:vi.fn(),view:vi.fn(),preview:vi.fn(),scan:vi.fn(),success:vi.fn(),close:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getUploadSecurity:async()=>({data:[]}),getLaboratoryResults:mocks.list,getOrders:mocks.orders,uploadFile:mocks.upload,submitPatientDocument:mocks.submit,viewDocument:mocks.view,getUploadPreview:mocks.preview,getUploadScan:mocks.scan}}));
import PatientDocuments from '../frontend-web/src/components/labs/PatientDocuments.jsx';
import PatientDocumentUpload from '../frontend-web/src/components/labs/PatientDocumentUpload.jsx';
import UploadLabModal from '../frontend-web/src/components/labs/UploadLabModal.jsx';
const row=(extra={})=>({id:'private-report',filename:'report.pdf',fileUrl:'/api/v1/upload/report.pdf',documentCategory:'laboratory',revision:1,date:'2026-10-14',processingState:'not-started',documentReviewState:'awaiting-review',...extra});
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.user={uid:'private-a'};mocks.list.mockResolvedValue([row()]);mocks.orders.mockResolvedValue([{id:'private-order',type:'Laboratory Request',details:'Synthetic CBC',status:'pending'}]);mocks.upload.mockResolvedValue({url:'/api/v1/upload/new.pdf',filename:'new.pdf'});mocks.submit.mockResolvedValue({lab:row({id:'private-new',filename:'new.pdf',fileUrl:'/api/v1/upload/new.pdf'})});mocks.view.mockResolvedValue();URL.createObjectURL=vi.fn(()=> 'blob:preview');URL.revokeObjectURL=vi.fn();host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.useRealTimers();});
const render=(component=React.createElement(PatientDocuments))=>act(async()=>root.render(component));
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
const fill=async(label,value)=>act(async()=>{const node=document.querySelector(`[aria-label="${label}"]`);const proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:node.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});
const file=async(name='synthetic.pdf',content='synthetic')=>act(async()=>{const node=document.querySelector('[aria-label="Choose patient document"]');Object.defineProperty(node,'files',{configurable:true,value:[new File([content],name,{type:'application/pdf'})]});node.dispatchEvent(new Event('change',{bubbles:true}));});
const submit=()=>act(async()=>document.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));

test('own document status and original available without identifiers or draft values',async()=>{
 mocks.list.mockResolvedValue([row({biomarkers:[{name:'Hidden draft',value:999}],ocrProvenance:{text:'Unconfirmed data'}})]);await render();
 expect(host.textContent).toContain('Awaiting doctor review');expect(host.textContent).toContain('extraction not started');
 expect(host.textContent).not.toContain('private-report');expect(host.textContent).not.toContain('Hidden draft');await click('View original');expect(mocks.view).toHaveBeenCalledWith('/api/v1/upload/report.pdf');
});
test('standalone submission has no patient selector or clinical fields',async()=>{
 await render();await click('Upload document');await file();await fill('Document category','imaging');await fill('Report date','2026-10-10');await fill('Document note','Outside report');await submit();
 expect(mocks.submit).toHaveBeenCalledWith({filename:'new.pdf',fileUrl:'/api/v1/upload/new.pdf',documentCategory:'imaging',reportedAt:'2026-10-10',notes:'Outside report'});
 expect(document.querySelector('[role="dialog"]')).toBeNull();expect(host.textContent).toContain('new.pdf');
});
test('optional order submission uses the same contract and filters closed choices',async()=>{
 mocks.orders.mockResolvedValue([{id:'private-order',type:'Laboratory Request',details:'Synthetic CBC',status:'pending'},{id:'closed',type:'Laboratory Request',details:'Closed order',status:'completed'}]);
 await render();await click('Upload document');await file();await fill('Link to lab order','private-order');await submit();
 expect(mocks.submit.mock.calls[0][0]).toMatchObject({orderId:'private-order',documentCategory:'laboratory'});expect(document.body.textContent).not.toContain('Closed order');
});
test('replacement preserves original and carries its version and order',async()=>{
 mocks.list.mockResolvedValue([row({documentReviewState:'replacement-requested',replacementReason:'Photo is unclear',orderId:'private-order',revision:3})]);
 mocks.submit.mockResolvedValue({lab:row({id:'private-new',filename:'replacement.pdf',replacesId:'private-report',orderId:'private-order'})});
 await render();await click('Upload replacement');expect(document.body.textContent).toContain('Photo is unclear');await file();await submit();
 expect(mocks.submit.mock.calls[0][0]).toMatchObject({replacesId:'private-report',expectedReplacementRevision:3,orderId:'private-order'});
 expect(host.textContent).toContain('Replaced');expect(host.textContent).toContain('replacement.pdf');expect(host.textContent).toContain('report.pdf');
});
test('failed submission retains details and reuses upload; duplicate clicks do not submit twice',async()=>{
 let finish;mocks.submit.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();await click('Upload document');await file();await submit();await submit();
 expect(mocks.submit).toHaveBeenCalledTimes(1);expect(mocks.upload).toHaveBeenCalledTimes(1);await act(async()=>finish({lab:row({id:'new'})}));
 await click('Upload document');await file();mocks.submit.mockRejectedValueOnce(new Error('Synthetic connection failure'));await submit();expect(document.body.textContent).toContain('Synthetic connection failure');await submit();expect(mocks.upload).toHaveBeenCalledTimes(2);
});
test('unsupported and empty files are rejected before upload',async()=>{
 await render();await click('Upload document');await file('unsafe.docx');expect(document.body.textContent).toContain('Choose a PDF');await file('empty.pdf','');expect(document.body.textContent).toContain('This file is empty');expect(mocks.upload).not.toHaveBeenCalled();
});
test('order lookup failure does not block standalone report',async()=>{
 mocks.orders.mockRejectedValue(new Error('Choices unavailable'));await render();await click('Upload document');expect(document.body.textContent).toContain('still submit without an order');await file();await submit();expect(mocks.submit.mock.calls[0][0]).not.toHaveProperty('orderId');
});
test('loading failure and refresh failure retain distinct states and recover',async()=>{
 mocks.list.mockRejectedValueOnce(new Error('List unavailable'));await render();expect(host.textContent).toContain('List unavailable');expect(host.textContent).not.toContain('No documents uploaded yet');await click('Retry documents');
 mocks.list.mockRejectedValueOnce(new Error('Refresh unavailable'));await click('Refresh my documents');expect(host.textContent).toContain('Previously loaded documents');expect(host.textContent).toContain('report.pdf');
});
test('account switch prevents stale reads and submission after a pending upload',async()=>{
 let finish;mocks.upload.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();await click('Upload document');await file();await submit();
 mocks.user={uid:'private-b'};mocks.list.mockResolvedValue([row({filename:'second-patient.pdf'})]);await render();await act(async()=>finish({url:'/api/v1/upload/first.pdf',filename:'first.pdf'}));
 expect(mocks.submit).not.toHaveBeenCalled();expect(host.textContent).toContain('second-patient.pdf');expect(host.textContent).not.toContain('synthetic.pdf');
});
test('StrictMode initial document read settles instead of leaving loading active',async()=>{
 let finish;mocks.list.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render(React.createElement(React.StrictMode,null,React.createElement(PatientDocuments)));await act(async()=>finish([row()]));expect(host.textContent).toContain('report.pdf');expect(button('Refresh my documents').disabled).toBe(false);
});

test('a late document list from the previous account cannot replace the current list',async()=>{
 let finish;mocks.list.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();
 mocks.user={uid:'private-b'};mocks.list.mockResolvedValue([row({filename:'second-patient.pdf'})]);await render();
 await act(async()=>finish([row({filename:'first-patient.pdf'})]));expect(host.textContent).toContain('second-patient.pdf');expect(host.textContent).not.toContain('first-patient.pdf');
});
test('existing order modal uses common upload and returns updated order',async()=>{
 await render(React.createElement(UploadLabModal,{isOpen:true,order:{id:'private-order',details:'Synthetic CBC'},onClose:mocks.close,onSuccess:mocks.success}));
 await file();await submit();expect(mocks.submit.mock.calls[0][0]).toMatchObject({orderId:'private-order'});expect(mocks.success).toHaveBeenCalledWith(expect.objectContaining({id:'private-order',status:'submitted',resultId:'private-new'}));
});


test('preview scans and reads the authorized upload before rendering, then reuses it for submission',async()=>{
 mocks.upload.mockResolvedValue({url:'/api/v1/upload/clean.pdf',filename:'clean.pdf',scanState:'clean'});
 mocks.preview.mockResolvedValue(new Blob(['synthetic pdf'],{type:'application/pdf'}));
 await render();await click('Upload document');await file();await click('Scan & preview');
 expect(mocks.preview).toHaveBeenCalledWith('clean.pdf');expect(document.querySelector('iframe[title="Selected PDF preview"]')).not.toBeNull();expect(mocks.submit).not.toHaveBeenCalled();
 await submit();expect(mocks.upload).toHaveBeenCalledTimes(1);expect(mocks.submit).toHaveBeenCalledTimes(1);
});
test('quarantined uploads cannot become previews',async()=>{
 mocks.upload.mockResolvedValue({url:'/api/v1/upload/quarantine.pdf',filename:'quarantine.pdf',scanState:'pending'});
 mocks.scan.mockResolvedValue({scanState:'rejected'});
 await render();await click('Upload document');await file();await click('Scan & preview');
 expect(mocks.preview).not.toHaveBeenCalled();expect(document.querySelector('iframe')).toBeNull();expect(document.body.textContent).toContain('Security scanning must complete');
});


test('new upload defaults to the Manila calendar day and manual report date survives validation and retry', async()=>{
 vi.useFakeTimers({toFake:['Date']});vi.setSystemTime(new Date('2026-10-30T16:30:00Z'));
 await render();await click('Upload document');
 expect(document.querySelector('[aria-label="Report date"]').value).toBe('2026-10-31');
 await fill('Report date','2026-10-20');await file('unsafe.docx');
 expect(document.querySelector('[aria-label="Report date"]').value).toBe('2026-10-20');
 await file();mocks.submit.mockRejectedValueOnce(new Error('Synthetic retry needed'));await submit();
 expect(document.querySelector('[aria-label="Report date"]').value).toBe('2026-10-20');
 vi.setSystemTime(new Date('2026-10-31T16:30:00Z'));await submit();
 expect(mocks.submit.mock.lastCall[0].reportedAt).toBe('2026-10-20');expect(mocks.upload).toHaveBeenCalledOnce();
 await click('Upload document');expect(document.querySelector('[aria-label="Report date"]').value).toBe('2026-11-01');
});

test('replacement and resumed documents retain their recorded report date',async()=>{
 await render(React.createElement(PatientDocumentUpload,{onClose:mocks.close,onSuccess:mocks.success,replacement:row({reportedAt:'2026-10-10',documentReviewState:'replacement-requested'})}));
 expect(document.querySelector('[aria-label="Report date"]').value).toBe('2026-10-10');
 await act(async()=>root.render(null));
 await render(React.createElement(PatientDocumentUpload,{onClose:mocks.close,onSuccess:mocks.success,resumeUpload:{originalFilename:'retained.pdf',reportedAt:'2026-09-15',filename:'retained.pdf',url:'/api/v1/upload/retained.pdf'}}));
 expect(document.querySelector('[aria-label="Report date"]').value).toBe('2026-09-15');
});
