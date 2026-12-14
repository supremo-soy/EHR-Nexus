import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,useLocation} from 'react-router-dom';
const mocks=vi.hoisted(()=>({user:{uid:'doctor-a'},role:'Doctor',read:vi.fn(),update:vi.fn(),pdf:vi.fn(),view:vi.fn(),result:vi.fn(),toast:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user,userRole:mocks.role})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getOrders:mocks.read,updateOrder:mocks.update,generateOrderDocument:mocks.pdf,viewDocument:mocks.view,getLabResult:mocks.result}}));
vi.mock('../frontend-web/src/components/orders/NewOrderModal',()=>({default:({onOrderCreated})=>React.createElement('button',{onClick:()=>onOrderCreated({id:'new',patient:'New patient',type:'Imaging',status:'pending'})},'Save synthetic order')}));
vi.mock('../frontend-web/src/components/labs/UploadLabModal',()=>({default:({order,onSuccess,onClose})=>React.createElement('button',{onClick:()=>{onSuccess({...order,status:'submitted',resultId:'result-a'});onClose();}},'Submit synthetic result')}));
vi.mock('../frontend-web/src/components/labs/LabDetailsModal',()=>({default:({lab,onReviewed,documentFirst})=>React.createElement('div',{'data-review':lab.id},documentFirst?'Original first':'Results',React.createElement('button',{onClick:()=>onReviewed({...lab,state:'verified'})},'Verify synthetic result'))}));
import Orders from '../frontend-web/src/pages/Orders.jsx';
import {clinicalOrder,sortClinicalOrders} from '../frontend-web/src/utils/clinicalOrders';
const order=(extra={})=>({id:'lab-a',patient:'Alex Rivera',patientId:'patient-a',doctorId:'doctor-a',type:'Laboratory',details:'Synthetic CBC',status:'pending',date:'2026-10-14',priority:'Routine',...extra});
let host,root;
function Path(){const location=useLocation();return React.createElement('p',{id:'path','data-patient':location.state?.patientRecordId},location.pathname);}
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.user={uid:'doctor-a'};mocks.role='Doctor';mocks.read.mockResolvedValue([order()]);mocks.update.mockImplementation(async(id,data)=>({status:'success',order:order({id,status:data.status,revision:(data.expectedRevision??0)+1})}));mocks.pdf.mockResolvedValue({document:{url:'/synthetic.pdf'}});mocks.view.mockResolvedValue();mocks.result.mockResolvedValue({lab:{id:'result-a',orderId:'lab-a',state:'submitted'}});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=(strict=false)=>act(async()=>root.render(React.createElement(MemoryRouter,null,strict?React.createElement(React.StrictMode,null,React.createElement(Orders)):React.createElement(Orders),React.createElement(Path))));
const buttons=label=>[...document.querySelectorAll('button')].filter(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>buttons(label)[0].click());
const change=(label,value)=>act(async()=>{const node=document.querySelector(`[aria-label="${label}"]`),proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});

test('legacy types, explicit states and valid chronological dates remain honest',()=>{
 expect(clinicalOrder(order()).kind).toBe('laboratory');expect(clinicalOrder(order({type:'Lab'})).canUpload).toBe(true);
 expect(clinicalOrder(order({status:'mystery'})).canUpload).toBe(false);expect(clinicalOrder(order({status:'mystery'})).label).toBe('mystery');
 expect(clinicalOrder(order({status:'cancelled',resultId:'old'})).bucket).toBe('cancelled');expect(clinicalOrder(order({resultId:'result-a'})).bucket).toBe('submitted');
 const rows=[order({id:'invalid',date:'not a date'}),order({id:'old',date:'Jun 29, 2026'}),order({id:'new',date:'2026-10-14'})].map(clinicalOrder);
 expect(sortClinicalOrders(rows,'newest').map(row=>row.id)).toEqual(['new','old','invalid']);expect(sortClinicalOrders(rows,'oldest').map(row=>row.id)).toEqual(['old','new','invalid']);
});
test('working filters find canonical laboratory types and preserve unknown records in All',async()=>{
 mocks.read.mockResolvedValue([order(),order({id:'other',patient:'Jamie Cruz',type:'Imaging',priority:'STAT'}),order({id:'unknown',status:'mystery',details:'Historic entry'})]);await render();
 await change('Order type','laboratory');expect(document.querySelector('tbody').textContent).toContain('Synthetic CBC');expect(document.querySelector('tbody').textContent).not.toContain('Jamie');
 await click('Clear order filters');await click('Show urgent / stat');expect(document.querySelector('tbody').textContent).toContain('Jamie');expect(document.querySelector('tbody').textContent).not.toContain('Alex');
 await click('All orders');await change('Search clinical orders','Historic');expect(document.querySelector('tbody').textContent).toContain('mystery');
 expect(host.textContent).not.toContain('lab-a');expect(host.textContent).not.toContain('patient-a');
});
test('pagination limits the queue and sorting resets its page',async()=>{
 mocks.read.mockResolvedValue(Array.from({length:23},(_,index)=>order({id:'order-'+index,patient:'Patient '+index,date:'2026-10-'+String(1+index).padStart(2,'0')})));await render();
 expect(document.querySelectorAll('tbody tr')).toHaveLength(10);await click('Next order page');expect(host.textContent).toContain('Showing 11');await change('Sort orders','oldest');expect(host.textContent).toContain('Showing 1');expect(document.querySelector('tbody').textContent).toContain('Oct 1, 2026');
 await change('Orders per page','50');expect(document.querySelectorAll('tbody tr')).toHaveLength(23);expect(buttons('Next order page')[0].disabled).toBe(true);
});
test('long notes are readable in details without rendering source HTML',async()=>{
 mocks.read.mockResolvedValue([order({details:'<p>'+('Long recorded instructions. '.repeat(70))+'</p><script>unsafe()</script>'})]);await render();await click('Open order details for Alex Rivera: Laboratory request');
 const dialog=document.querySelector('[role="dialog"]');expect(dialog.textContent).toContain('Long recorded instructions. '.repeat(20));expect(dialog.querySelector('script')).toBeNull();expect(dialog.textContent).not.toContain('unsafe()');
 await click('Open patient chart');expect(host.querySelector('#path').textContent).toBe('/dashboard/patients');
 expect(host.querySelector('#path').dataset.patient).toBe('patient-a');
});
test('initial errors retry and failed refresh retains loaded orders',async()=>{
 mocks.read.mockRejectedValueOnce(new Error('Synthetic offline'));await render();expect(host.textContent).toContain('Orders could not be loaded');expect(host.textContent).not.toContain('No clinical orders yet');await click('Retry orders');
 mocks.read.mockRejectedValueOnce(new Error('Refresh failed'));await click('Refresh orders');expect(host.textContent).toContain('Previously loaded records');expect(document.querySelector('tbody').textContent).toContain('Alex');
});
test('StrictMode loading settles and account changes ignore stale reads',async()=>{
 let finish;mocks.read.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render(true);await act(async()=>finish([order()]));expect(buttons('Refresh orders')[0].disabled).toBe(false);
 let old;mocks.read.mockImplementationOnce(()=>new Promise(resolve=>{old=resolve;}));await click('Refresh orders');mocks.user={uid:'doctor-b'};mocks.read.mockResolvedValue([order({patient:'Second account'})]);await render(true);await act(async()=>old([order({patient:'Stale patient'})]));expect(host.textContent).toContain('Second account');expect(host.textContent).not.toContain('Stale patient');
});
test('signed PDF retries lock duplicates, retain failures, and use the authenticated viewer',async()=>{
 mocks.read.mockResolvedValue([order({type:'Prescription',documentStatus:'failed'})]);await render();let finish;mocks.pdf.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await click('Retry PDF');await click('Preparing PDF...');expect(mocks.pdf).toHaveBeenCalledTimes(1);await act(async()=>finish({document:{url:'/signed.pdf'}}));await click('View PDF');expect(mocks.view).toHaveBeenCalledWith('/orders/lab-a/prescription-preview.pdf');
});

test('a missing signed PDF offers explicit recovery and then opens the replacement',async()=>{
 mocks.read.mockResolvedValue([order({type:'Prescription',documentStatus:'ready',pdfUrl:'/old.pdf'})]);await render();
 await click('Open order details for Alex Rivera: Prescription');
 mocks.view.mockRejectedValueOnce(Object.assign(new Error('Cleared file is unavailable'),{status:423}));
 await click('Original issued PDF');
 expect(host.textContent).toContain('Use Retry PDF');expect(buttons('Retry PDF').length).toBeGreaterThan(0);
 expect(mocks.pdf).not.toHaveBeenCalled();
 mocks.pdf.mockResolvedValueOnce({document:{url:'/recovered.pdf'}});await click('Retry PDF');
 expect(mocks.pdf).toHaveBeenCalledTimes(1);await click('Original issued PDF');
 expect(mocks.view).toHaveBeenLastCalledWith('/recovered.pdf');
});

test.each([401,403,500])('viewer failure %s does not offer prescription regeneration',async status=>{
 mocks.read.mockResolvedValue([order({type:'Prescription',documentStatus:'ready',pdfUrl:'/old.pdf'})]);await render();
 mocks.view.mockRejectedValueOnce(Object.assign(new Error('Synthetic view failure'),{status}));await click('View PDF');
 expect(buttons('Retry PDF')).toHaveLength(0);expect(mocks.pdf).not.toHaveBeenCalled();
});

test('another prescriber cannot regenerate a missing PDF',async()=>{
 mocks.read.mockResolvedValue([order({type:'Prescription',doctorId:'doctor-b',documentStatus:'ready',pdfUrl:'/old.pdf'})]);await render();
 mocks.view.mockRejectedValueOnce(Object.assign(new Error('Synthetic missing PDF'),{status:404}));await click('View PDF');
 expect(buttons('Retry PDF')).toHaveLength(0);expect(mocks.pdf).not.toHaveBeenCalled();
});
test('legacy unsigned PDFs and other prescribers never show a generation action',async()=>{
 mocks.read.mockResolvedValue([order({type:'Prescription'}),order({id:'other-rx',type:'Prescription',doctorId:'doctor-b',documentStatus:'pending'})]);await render();expect(buttons('Generate PDF')).toHaveLength(0);expect(host.textContent).toContain('PDF not available');
});
test('upload waits for review and only verification marks the linked order completed',async()=>{
 await render();await click('Attach result');await click('Submit synthetic result');expect(document.querySelector('tbody')).toBeNull();await click('Awaiting review');expect(host.textContent).toContain('Submitted for review');await click('Review result');expect(document.querySelector('[data-review]').textContent).toContain('Original first');mocks.read.mockResolvedValue([order({status:'completed',resultId:'result-a'})]);await click('Verify synthetic result');await click('Completed');expect(host.textContent).toContain('Completed');
});
test('result links require the authoritative order match',async()=>{
 mocks.read.mockResolvedValue([order({status:'submitted',resultId:'result-a'})]);mocks.result.mockResolvedValue({lab:{id:'result-a',orderId:'some-other-order'}});await render();await click('Awaiting review');await click('Review result');expect(host.textContent).toContain('linked result could not be confirmed');expect(document.querySelector('[data-review]')).toBeNull();
});
test('status changes include the loaded revision; conflict keeps details and reloads latest',async()=>{
 mocks.read.mockResolvedValue([order({revision:4})]);mocks.update.mockRejectedValueOnce(new Error('This order changed. Reload orders.'));await render();await click('Open order details for Alex Rivera: Laboratory request');await click('Mark in progress');expect(mocks.update).toHaveBeenCalledWith('lab-a',{status:'processing',expectedRevision:4});expect(document.querySelector('[role="dialog"]').textContent).toContain('This order changed');
 mocks.read.mockResolvedValue([order({status:'submitted',resultId:'result-a',revision:5})]);await click('Reload latest orders');expect(buttons('Cancel order')).toHaveLength(0);expect(document.querySelector('[role="dialog"]').textContent).toContain('Submitted for review');
});
test('cancellation requires explicit confirmation and cannot directly complete a request',async()=>{
 await render();await click('Open order details for Alex Rivera: Laboratory request');await click('Cancel order');expect(mocks.update).not.toHaveBeenCalled();await click('Keep order');expect(buttons('Confirm cancellation')).toHaveLength(0);await click('Cancel order');await click('Confirm cancellation');expect(mocks.update).toHaveBeenCalledWith('lab-a',{status:'cancelled',expectedRevision:0});expect(document.querySelector('[role="dialog"]').textContent).toContain('Cancelled');expect(buttons('Mark completed')).toHaveLength(0);
});
test('unconfirmed status responses and failed PDFs retain the original request',async()=>{
 await render();await click('Open order details for Alex Rivera: Laboratory request');mocks.update.mockResolvedValueOnce({status:'success'});await click('Mark in progress');expect(document.querySelector('[role="dialog"]').textContent).toContain('status could not be confirmed');expect(buttons('Mark in progress')).toHaveLength(1);
 await click('Close dialog');mocks.read.mockResolvedValue([order({type:'Prescription',documentStatus:'failed'})]);await click('Refresh orders');mocks.pdf.mockRejectedValueOnce(new Error('PDF service unavailable'));await click('Retry PDF');expect(host.textContent).toContain('PDF service unavailable');expect(buttons('Retry PDF')).toHaveLength(2);expect(buttons('View PDF')).toHaveLength(0);
});
test('creating while the first read is pending refreshes authoritative orders and ignores the old read',async()=>{
 let finish;mocks.read.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();await click('New order');mocks.read.mockResolvedValue([order(),order({id:'new',patient:'New patient',type:'Imaging'})]);await click('Save synthetic order');await act(async()=>finish([]));expect(document.querySelector('tbody').textContent).toContain('Alex Rivera');expect(document.querySelector('tbody').textContent).toContain('New patient');expect(buttons('Refresh orders')[0].disabled).toBe(false);
});

test('in the Android app doctors view orders but make new ones on a computer', async () => {
  const agent = vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Mozilla/5.0 EHRNexusAndroidWeb/1.6.1');
  try { await render(); expect([...document.querySelectorAll('button')].some(node => node.textContent.trim() === 'New order')).toBe(false); }
  finally { agent.mockRestore(); }
});
