import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,useNavigate} from 'react-router-dom';
const mocks=vi.hoisted(()=>({user:{uid:'synthetic-user'},role:'Patient',load:vi.fn(),list:vi.fn(),patients:vi.fn(),opened:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user,userRole:mocks.role})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:vi.fn()})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getLabResult:mocks.load,getLaboratoryResults:mocks.list,getPatients:mocks.patients}}));
vi.mock('../frontend-web/src/components/labs/PatientDocumentUpload',()=>({default:()=>null}));
vi.mock('../frontend-web/src/components/labs/SmartLabParserModal',()=>({default:()=>null}));
vi.mock('../frontend-web/src/components/labs/LabDetailsModal',()=>({default:({isOpen,lab})=>isOpen?React.createElement('p',{'aria-label':'Opened doctor report'},lab.filename):null}));
import DocumentNotification from '../frontend-web/src/components/labs/DocumentNotification.jsx';
import PatientDocuments from '../frontend-web/src/components/labs/PatientDocuments.jsx';
import SecretaryDocuments from '../frontend-web/src/pages/secretary/SecretaryDocuments.jsx';
import Laboratory from '../frontend-web/src/pages/Laboratory.jsx';
import {notificationVisible} from '../frontend-web/src/utils/accountPreferences.js';
let host,root;
const documentRow={id:'synthetic-report',patientId:'synthetic-patient',patient:'Synthetic Patient',filename:'Latest-source.pdf',fileUrl:'/synthetic-only.pdf',documentCategory:'laboratory',state:'submitted',revision:3,documentReviewState:'replacement-requested',replacementReason:'Synthetic replacement instructions'};
const notice=(id='synthetic-report')=>({uploadedDocument:{id,ownerId:'synthetic-user',notificationId:'notification-'+id}});
function NextNotice(){const navigate=useNavigate();return React.createElement('button',{onClick:()=>navigate('/patient/records',{state:notice('newer-report')})},'Open newer update');}
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.user={uid:'synthetic-user'};mocks.role='Patient';mocks.load.mockResolvedValue({lab:documentRow});mocks.list.mockResolvedValue([]);mocks.patients.mockResolvedValue({patients:[],hasMore:false});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=async(Component=DocumentNotification,state=notice(),strict=false)=>act(async()=>root.render(React.createElement(MemoryRouter,{initialEntries:[{pathname:'/patient/records',state}]},React.createElement(strict?React.StrictMode:React.Fragment,null,React.createElement(Component,{onOpen:mocks.opened}),React.createElement(NextNotice)))));
const click=text=>act(async()=>[...host.querySelectorAll('button')].find(node=>node.textContent===text).click());

test('notification opens an authoritative fresh report rather than trusting message data',async()=>{
  await render();expect(mocks.load).toHaveBeenCalledWith('synthetic-report');expect(mocks.opened).toHaveBeenCalledWith(documentRow);expect(host.textContent).toContain('Loaded the latest document update');
});
test('a notification without this account ownership cannot select a report',async()=>{
  await render(DocumentNotification,{uploadedDocument:{...notice().uploadedDocument,ownerId:'another-account'}});expect(mocks.load).not.toHaveBeenCalled();expect(mocks.opened).not.toHaveBeenCalled();
});
test('failed access is recoverable and mismatched report responses cannot open',async()=>{
  mocks.load.mockRejectedValueOnce(Object.assign(new Error('Synthetic access error'),{status:403}));await render();expect(host.querySelector('[role="alert"]').textContent).toContain('unavailable to this account');expect(mocks.opened).not.toHaveBeenCalled();await click('Retry document update');expect(mocks.opened).toHaveBeenCalledWith(documentRow);
});
test('a server response for a different report is rejected',async()=>{
  mocks.load.mockResolvedValue({lab:{...documentRow,id:'different-report'}});await render();expect(mocks.opened).not.toHaveBeenCalled();expect(host.querySelector('[role="alert"]')).not.toBeNull();
});
test('a late previous-account response is discarded',async()=>{
  let finish;mocks.load.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();mocks.user={uid:'another-account'};await render();await act(async()=>finish({lab:documentRow}));expect(mocks.opened).not.toHaveBeenCalled();
});
test('a newer notification supersedes an older pending read',async()=>{
  let finish;mocks.load.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();mocks.load.mockResolvedValue({lab:{...documentRow,id:'newer-report'}});await click('Open newer update');await act(async()=>finish({lab:documentRow}));expect(mocks.opened).toHaveBeenCalledTimes(1);expect(mocks.opened).toHaveBeenCalledWith(expect.objectContaining({id:'newer-report'}));
});
test('StrictMode replay opens a document once',async()=>{await render(DocumentNotification,notice(),true);expect(mocks.opened).toHaveBeenCalledTimes(1);});
test('patient notification selects an authorized document outside the loaded page and shows replacement instructions',async()=>{
  await render(PatientDocuments);const selected=host.querySelector('[aria-label="Selected document update"]');expect(selected.textContent).toContain('Latest-source.pdf');expect(selected.textContent).toContain('Synthetic replacement instructions');expect(document.activeElement).toBe(selected);expect(host.querySelector('button').textContent).not.toContain('Verify');
});
test('secretary notification opens intake using the fresh report',async()=>{
  mocks.role='Secretary';await render(SecretaryDocuments);expect(document.body.textContent).toContain('Document intake');expect(document.body.textContent).toContain('Latest-source.pdf');expect(document.body.textContent).not.toContain('Verify report');
});
test('doctor notification opens the exact report even when it is no longer pending',async()=>{
  mocks.role='Doctor';mocks.load.mockResolvedValue({lab:{...documentRow,documentReviewState:'reviewed'}});await render(Laboratory);expect(host.querySelector('[aria-label="Opened doctor report"]').textContent).toBe('Latest-source.pdf');
});
test('uploaded-document notifications respect document preferences',()=>{
  expect(notificationVisible({kind:'uploaded-document'},{documents:false,system:true})).toBe(false);expect(notificationVisible({kind:'uploaded-document'},{documents:true,system:false})).toBe(true);
});
