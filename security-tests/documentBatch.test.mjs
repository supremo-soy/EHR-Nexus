// Several lab files at once: separate reports, or the pages of one report.
import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({upload:vi.fn(),join:vi.fn(),submit:vi.fn(),scan:vi.fn(),orders:vi.fn(),quality:vi.fn(),success:vi.fn(),close:vi.fn(),create:vi.fn(),get:vi.fn(),review:vi.fn(),preview:vi.fn(),saved:vi.fn()}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{uploadFile:mocks.upload,joinUploadedPages:mocks.join,submitPatientDocument:mocks.submit,getUploadScan:mocks.scan,getOrders:mocks.orders,
  uploadLabResult:mocks.create,getLabResult:mocks.get,reviewLabResult:mocks.review,getUploadPreview:mocks.preview}}));
vi.mock('../frontend-web/src/utils/photoQuality',async original=>({...await original(),checkPhotoQuality:mocks.quality}));
import PatientDocumentUpload from '../frontend-web/src/components/labs/PatientDocumentUpload.jsx';
import SmartLabParserModal from '../frontend-web/src/components/labs/SmartLabParserModal.jsx';
import {MAX_BATCH_FILES,batchItems,moveItem} from '../frontend-web/src/utils/documentBatch.js';

let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.resetAllMocks();
  URL.createObjectURL=vi.fn(()=>'blob:synthetic');URL.revokeObjectURL=vi.fn();
  mocks.orders.mockResolvedValue([]);mocks.quality.mockResolvedValue({problems:[]});
  mocks.upload.mockImplementation(async file=>({url:`/api/v1/upload/up-${file.name}`,filename:`up-${file.name}`,scanState:'clean'}));
  mocks.join.mockResolvedValue({url:'/api/v1/upload/joined.pdf',filename:'joined.pdf',scanState:'clean'});
  mocks.submit.mockImplementation(async data=>({lab:{id:`lab-${data.filename}`}}));
  mocks.preview.mockResolvedValue(new Blob(['x'],{type:'application/pdf'}));
  host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.useRealTimers();});
const files=names=>names.map((name,i)=>new File(['synthetic'+i],name,{type:'image/jpeg',lastModified:i}));
const pick=(label,names)=>act(async()=>{const node=document.querySelector(`[aria-label="${label}"]`);Object.defineProperty(node,'files',{configurable:true,value:files(names)});node.dispatchEvent(new Event('change',{bubbles:true}));});
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
const submit=()=>act(async()=>document.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
const open=props=>act(async()=>root.render(React.createElement(PatientDocumentUpload,{onClose:mocks.close,onSuccess:mocks.success,...props})));

test('batch list keeps order, rejects unusable and repeated files, and stops at the limit',()=>{
  const first=batchItems(files(['a.jpg','notes.docx','b.pdf']));
  expect(first.items.map(row=>row.file.name)).toEqual(['a.jpg','b.pdf']);expect(first.problem).toContain('notes.docx');
  const again=batchItems(files(['a.jpg']),first.items);
  expect(again.items).toHaveLength(2);expect(again.problem).toContain('already in the list');
  const many=batchItems(files(Array.from({length:MAX_BATCH_FILES+2},(_,i)=>`p${i}.jpg`)));
  expect(many.items).toHaveLength(MAX_BATCH_FILES);expect(many.problem).toContain(`Up to ${MAX_BATCH_FILES} files`);
  expect(moveItem(['a','b','c'],2,-1)).toEqual(['a','c','b']);expect(moveItem(['a','b'],0,-1)).toEqual(['a','b']);
});
test('separate files become separate reports, each with its own submission',async()=>{
  await open();await pick('Choose patient document',['one.jpg','two.jpg','three.jpg']);
  expect(document.body.textContent).toContain('3 of 10 files');expect(button('Submit 3 reports')).toBeDefined();
  await submit();
  expect(mocks.submit.mock.calls.map(call=>call[0].filename)).toEqual(['up-one.jpg','up-two.jpg','up-three.jpg']);
  expect(mocks.join).not.toHaveBeenCalled();
  expect(mocks.success.mock.calls.map(call=>call[1])).toEqual([{index:0,total:3},{index:1,total:3},{index:2,total:3}]);
});
test('pages of one report are joined in the shown order and submitted once',async()=>{
  await open();await pick('Choose patient document',['one.jpg','two.jpg']);
  await act(async()=>document.querySelector('input[value="pages"]').click());
  await click('Move two.jpg up');await submit();
  expect(mocks.join).toHaveBeenCalledWith(['up-two.jpg','up-one.jpg']);
  expect(mocks.submit).toHaveBeenCalledTimes(1);expect(mocks.submit.mock.calls[0][0]).toMatchObject({filename:'joined.pdf',fileUrl:'/api/v1/upload/joined.pdf'});
  expect(mocks.success).toHaveBeenCalledTimes(1);
});
test('an order takes one report, so several files are always its pages',async()=>{
  await open({order:{id:'order-a',details:'Synthetic CBC'}});await pick('Choose patient document',['one.jpg','two.jpg']);
  expect(document.querySelector('input[value="separate"]')).toBeNull();await submit();
  expect(mocks.submit).toHaveBeenCalledTimes(1);expect(mocks.submit.mock.calls[0][0]).toMatchObject({orderId:'order-a',filename:'joined.pdf'});
});
test('one failed file does not lose the others, and only it is retried',async()=>{
  mocks.upload.mockImplementationOnce(async file=>({url:`/api/v1/upload/up-${file.name}`,filename:`up-${file.name}`})).mockRejectedValueOnce(new Error('Synthetic scan problem'));
  await open();await pick('Choose patient document',['one.jpg','two.jpg']);await submit();
  expect(document.body.textContent).toContain('1 of 2 files could not be submitted');expect(document.body.textContent).toContain('Synthetic scan problem');
  expect(mocks.success).not.toHaveBeenCalled();
  await submit();
  expect(mocks.submit.mock.calls.map(call=>call[0].filename)).toEqual(['up-one.jpg','up-two.jpg']);expect(mocks.success).toHaveBeenCalledTimes(2);
});
test('closing after a partial batch still reports what was saved',async()=>{
  mocks.upload.mockImplementationOnce(async file=>({url:`/api/v1/upload/up-${file.name}`,filename:`up-${file.name}`})).mockRejectedValue(new Error('Synthetic scan problem'));
  await open();await pick('Choose patient document',['one.jpg','two.jpg']);await submit();await click('Done');
  expect(mocks.success).toHaveBeenCalledTimes(1);expect(mocks.close).not.toHaveBeenCalled();
});
test('a joined report that could not be submitted is not joined or uploaded again',async()=>{
  mocks.submit.mockRejectedValueOnce(new Error('Synthetic connection failure'));
  await open();await pick('Choose patient document',['one.jpg','two.jpg']);await act(async()=>document.querySelector('input[value="pages"]').click());
  await submit();expect(document.body.textContent).toContain('Synthetic connection failure');await submit();
  expect(mocks.upload).toHaveBeenCalledTimes(2);expect(mocks.join).toHaveBeenCalledTimes(1);expect(mocks.success).toHaveBeenCalledTimes(1);
});
test('changing the pages after a failed submission uploads them again, because joining used them up',async()=>{
  mocks.submit.mockRejectedValueOnce(new Error('Synthetic connection failure'));
  await open();await pick('Choose patient document',['one.jpg','two.jpg']);await act(async()=>document.querySelector('input[value="pages"]').click());
  await submit();await click('Move two.jpg up');await submit();
  expect(mocks.upload).toHaveBeenCalledTimes(4);expect(mocks.join.mock.calls[1][0]).toEqual(['up-two.jpg','up-one.jpg']);
});
test('a poor photo waits for the person to accept it',async()=>{
  mocks.quality.mockImplementation(async file=>({problems:file.name==='two.jpg'?[{code:'blurry',message:'The photo looks blurry.'}]:[]}));
  await open();await pick('Choose patient document',['one.jpg','two.jpg']);
  expect(button('Submit 2 reports').disabled).toBe(true);expect(document.body.textContent).toContain('The photo looks blurry.');
  await act(async()=>[...document.querySelectorAll('label')].find(node=>node.textContent.includes('Use this photo anyway')).querySelector('input').click());
  expect(button('Submit 2 reports').disabled).toBe(false);
});
test('a second file added to a single choice continues as a batch',async()=>{
  await open();await pick('Choose patient document',['one.jpg']);expect(button('Submit for doctor review')).toBeDefined();
  await pick('Add another file',['two.jpg']);expect(button('Submit 2 reports')).toBeDefined();
});

// --- The doctor's lab reader -------------------------------------------------------------------------------------
const read=id=>({id,state:'extracted',processingState:'extracted',revision:2,biomarkers:[{name:'Synthetic WBC',value:8.2,unit:'K/uL',referenceRange:'4-11',status:'uninterpreted',method:'two-reading-agreement'}],automaticVerification:{status:'ready',heldBack:[]}});
const reader=()=>act(async()=>root.render(React.createElement(SmartLabParserModal,{isOpen:true,patients:[{id:'p',name:'Synthetic Patient'}],patientId:'p',onPatientChange:()=>{},onSaved:mocks.saved,onClose:mocks.close})));
const settle=ms=>act(async()=>{await vi.advanceTimersByTimeAsync(ms);});
const verify=async()=>{await act(async()=>document.querySelector('input[type="checkbox"][class="mt-0.5"]').click());await act(async()=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim().startsWith('Verify')).click());};
test('the reader takes several reports and opens them one after another',async()=>{
  vi.useFakeTimers({shouldAdvanceTime:true});
  mocks.create.mockImplementation(async data=>({lab:{id:data.filename,state:'submitted',processingState:'queued',revision:1}}));
  mocks.get.mockImplementation(async id=>({lab:read(id)}));mocks.review.mockImplementation(async id=>({lab:{...read(id),state:'verified'}}));
  await reader();await pick('Choose lab document',['one.jpg','two.jpg']);
  expect(document.body.textContent).toContain('2 files chosen');expect(mocks.upload).not.toHaveBeenCalled();
  await click('2 separate reports');await settle(3000);
  expect(mocks.create.mock.calls.map(call=>call[0].filename)).toEqual(['up-one.jpg','up-two.jpg']);
  expect(document.body.textContent).toContain('Report 1 of 2');
  await verify();await settle(3000);
  expect(document.body.textContent).toContain('Report 2 of 2');expect(mocks.close).not.toHaveBeenCalled();
  await verify();
  expect(mocks.review.mock.calls.map(call=>call[0])).toEqual(['up-one.jpg','up-two.jpg']);expect(mocks.close).toHaveBeenCalledTimes(1);
});
test('a report can be skipped and stays in the queue unverified',async()=>{
  vi.useFakeTimers({shouldAdvanceTime:true});
  mocks.create.mockImplementation(async data=>({lab:{id:data.filename,state:'submitted',processingState:'queued',revision:1}}));mocks.get.mockImplementation(async id=>({lab:read(id)}));
  await reader();await pick('Choose lab document',['one.jpg','two.jpg']);await click('2 separate reports');await settle(3000);
  await click('Skip for now, next report');await settle(3000);
  expect(document.body.textContent).toContain('Report 2 of 2');expect(mocks.review).not.toHaveBeenCalled();
});
test('the reader joins pages of one report',async()=>{
  vi.useFakeTimers({shouldAdvanceTime:true});
  mocks.create.mockResolvedValue({lab:{id:'joined',state:'submitted',processingState:'queued',revision:1}});mocks.get.mockResolvedValue({lab:read('joined')});
  await reader();await pick('Choose lab document',['one.jpg','two.jpg']);await click('Move two.jpg up');await click('Pages of one report, in this order');await settle(3000);
  expect(mocks.join).toHaveBeenCalledWith(['up-two.jpg','up-one.jpg']);expect(mocks.create).toHaveBeenCalledTimes(1);
  expect(mocks.create.mock.calls[0][0]).toMatchObject({filename:'joined.pdf',type:'pdf'});expect(document.body.textContent).not.toContain('Report 1 of');
});
