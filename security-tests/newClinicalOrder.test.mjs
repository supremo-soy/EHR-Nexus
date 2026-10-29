import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({role:'Doctor',patients:vi.fn(),create:vi.fn(),toast:vi.fn(),close:vi.fn(),created:vi.fn(),upload:vi.fn(),submit:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:'synthetic-owner'},userRole:mocks.role})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getPatients:mocks.patients,createOrder:mocks.create,uploadFile:mocks.upload,submitPatientDocument:mocks.submit}}));
import NewOrderModal from '../frontend-web/src/components/orders/NewOrderModal.jsx';
import UploadLabModal from '../frontend-web/src/components/labs/UploadLabModal.jsx';
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.role='Doctor';mocks.patients.mockResolvedValue({patients:[{id:'patient-a',name:'Alex Rivera'}],hasMore:false,nextCursor:null});mocks.create.mockResolvedValue({status:'success',order:{id:'new-order',patient:'Alex Rivera',type:'Laboratory Request',status:'pending'}});mocks.upload.mockResolvedValue({url:'/api/v1/upload/synthetic.pdf',filename:'synthetic.pdf'});mocks.submit.mockResolvedValue({lab:{id:'new-result',fileUrl:'/api/v1/upload/synthetic.pdf'}});URL.createObjectURL=vi.fn(()=>'blob:synthetic');URL.revokeObjectURL=vi.fn();host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const tick=async(ms=35)=>act(async()=>{await new Promise(resolve=>setTimeout(resolve,ms));});
const render=async(open=true)=>{await act(async()=>root.render(React.createElement(NewOrderModal,{isOpen:open,onClose:mocks.close,onOrderCreated:mocks.created})));await tick();};
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
const fill=(label,value)=>act(async()=>{const node=document.querySelector(`[aria-label="${label}"]`),proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:node.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});
const submit=()=>act(async()=>document.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
const prepare=async()=>{await render();await fill('Order patient','patient-a');await fill('Order instructions','  Recorded test instructions  ');};

test('patient selection is explicit, paginated, and contains no displayed internal IDs',async()=>{
 mocks.patients.mockResolvedValueOnce({patients:[{id:'patient-a',name:'Alex Rivera'}],hasMore:true,nextCursor:'cursor-a'}).mockResolvedValueOnce({patients:[{id:'patient-b',name:'Jamie Cruz'}],hasMore:false});await render();
 expect(mocks.patients).toHaveBeenCalledWith(expect.objectContaining({paginate:true,pageSize:20,status:'Active'}));expect(document.querySelector('[aria-label="Order patient"]').value).toBe('');expect(button('Create order').disabled).toBe(true);expect(document.body.textContent).not.toContain('patient-a');await click('Load more patients');await tick();expect(mocks.patients.mock.calls[1][0].startAfter).toBe('cursor-a');expect(document.querySelector('[aria-label="Order patient"]').options).toHaveLength(3);
});
test('creation sends trimmed instructions and an idempotency key; no patient name or status spoof',async()=>{
 await prepare();await fill('New order type','Imaging');await fill('New order priority','Urgent');await submit();expect(mocks.create).toHaveBeenCalledWith({patientId:'patient-a',type:'Imaging',priority:'Urgent',details:'Recorded test instructions',idempotencyKey:expect.any(String)});expect(mocks.created).toHaveBeenCalledWith(expect.objectContaining({id:'new-order'}));expect(mocks.close).toHaveBeenCalledOnce();
});
test('failed and unconfirmed retries retain fields and reuse the same request key',async()=>{
 await prepare();mocks.create.mockRejectedValueOnce(new Error('Synthetic connection lost')).mockResolvedValueOnce({status:'success'});await submit();expect(document.body.textContent).toContain('Synthetic connection lost');expect(mocks.toast).not.toHaveBeenCalled();await submit();expect(document.body.textContent).toContain('response could not be confirmed');await submit();expect(new Set(mocks.create.mock.calls.map(([payload])=>payload.idempotencyKey)).size).toBe(1);expect(mocks.created).toHaveBeenCalledOnce();
});
test('changing an unsuccessful request gets a new key and reopening clears the form',async()=>{
 await prepare();mocks.create.mockRejectedValueOnce(new Error('Unconfirmed'));await submit();await fill('Order instructions','A different test');await submit();expect(mocks.create.mock.calls[0][0].idempotencyKey).not.toBe(mocks.create.mock.calls[1][0].idempotencyKey);await render(false);await render();expect(document.querySelector('[aria-label="Order instructions"]').value).toBe('');expect(document.querySelector('[aria-label="Order patient"]').value).toBe('');
});
test('double submits are locked and closing is blocked during creation',async()=>{
 await prepare();let finish;mocks.create.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await submit();await submit();await click('Close dialog');expect(mocks.create).toHaveBeenCalledOnce();expect(mocks.close).not.toHaveBeenCalled();await act(async()=>finish({status:'success',order:{id:'new'}}));expect(mocks.close).toHaveBeenCalledOnce();
});
test('directory failures and malformed pages offer retry, without automatic patient selection',async()=>{
 mocks.patients.mockRejectedValueOnce(new Error('Directory offline'));await render();expect(document.body.textContent).toContain('Directory offline');await click('Retry patient choices');await tick();expect(document.querySelector('[aria-label="Order patient"]').options).toHaveLength(2);expect(button('Create order').disabled).toBe(true);
});
test('prefix search clears the old selection and ignores late directory responses',async()=>{
 await prepare();let finish;mocks.patients.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await fill('Find order patient by name','Alex');expect(document.querySelector('[aria-label="Order patient"]').value).toBe('');expect(button('Create order').disabled).toBe(true);await tick(280);await fill('Find order patient by name','Jamie');mocks.patients.mockResolvedValueOnce({patients:[{id:'patient-b',name:'Jamie Cruz'}],hasMore:false});await tick(280);await act(async()=>finish({patients:[{id:'patient-a',name:'Stale Alex'}],hasMore:false}));expect(document.body.textContent).toContain('Jamie Cruz');expect(document.body.textContent).not.toContain('Stale Alex');
});
test('whitespace instructions and late unmounted creation never announce success',async()=>{
 await prepare();await fill('Order instructions','   ');await submit();expect(mocks.create).not.toHaveBeenCalled();await fill('Order instructions','Request');let finish;mocks.create.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await submit();await render(false);await act(async()=>finish({status:'success',order:{id:'new'}}));expect(mocks.created).not.toHaveBeenCalled();expect(mocks.toast).not.toHaveBeenCalled();
});
test.each(['Doctor','Patient'])('linked result upload supplies the correct identity for %s',async role=>{
 mocks.role=role;await act(async()=>root.render(React.createElement(UploadLabModal,{isOpen:true,order:{id:'order-a',patientId:'patient-a',patient:'Alex Rivera',details:'Synthetic CBC'},onClose:mocks.close,onSuccess:mocks.created})));
 await act(async()=>{const node=document.querySelector('[aria-label="Choose patient document"]');Object.defineProperty(node,'files',{configurable:true,value:[new File(['synthetic'],'report.pdf',{type:'application/pdf'})]});node.dispatchEvent(new Event('change',{bubbles:true}));});await submit();const payload=mocks.submit.mock.calls[0][0];expect(payload.orderId).toBe('order-a');if(role==='Doctor')expect(payload.patientId).toBe('patient-a');else expect(payload).not.toHaveProperty('patientId');expect(mocks.created).toHaveBeenCalledWith(expect.objectContaining({status:'submitted',resultId:'new-result'}));
});
