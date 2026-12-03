import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
const mocks=vi.hoisted(()=>({uid:'admin-current',users:vi.fn(),operations:vi.fn(),update:vi.fn(),create:vi.fn(),logs:vi.fn(),toast:vi.fn(),recovery:vi.fn(),reconcile:vi.fn(),inviteDoctor:vi.fn(),clinicInvitations:vi.fn(),registrations:vi.fn(),subscriptions:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:mocks.uid},userRole:'Administrator'})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getSecretaries:async()=>[],getSecretaryInvitations:async()=>({data:[],emailConfigured:false}),adminGetOperationalAlerts:async()=>({monitorFresh:false,alerts:[]}),adminGetUsers:mocks.users,adminGetOperations:mocks.operations,adminUpdateUser:mocks.update,adminCreateUser:mocks.create,adminGetAuditLogs:mocks.logs,adminGetAccountRecovery:mocks.recovery,adminReconcileAccount:mocks.reconcile,
  getRegisteredClinics:async()=>[{id:'registered',name:'Synthetic Clinic',clinicAdmin:{state:'active'}}],getClinicRegistrations:mocks.registrations,getSubscriptions:mocks.subscriptions,getDoctorInvitations:mocks.clinicInvitations,inviteDoctor:mocks.inviteDoctor}}));
import UserManagement from '../frontend-web/src/pages/admin/UserManagement';
import AdminDashboard from '../frontend-web/src/pages/admin/AdminDashboard';
import AuditLogs from '../frontend-web/src/pages/admin/AuditLogs';
import {accountCounts,adminAttention} from '../frontend-web/src/utils/adminOverview';
import {auditCsv,adminDate} from '../frontend-web/src/utils/adminPresentation';
const h=React.createElement;
const accounts=[{id:'admin-current',name:'Alex Administrator',email:'admin@example.test',role:'Administrator',isActive:true,accessRevision:2},{id:'sample-doctor',name:'Jamie Clinician',email:'doctor@example.test',role:'Doctor',isActive:true,accessRevision:4},{id:'sample-secretary',name:'Taylor Front Desk',role:'Secretary',isActive:false},{id:'legacy-user',name:'Retired Account',role:'Healthcare Worker',isActive:true}];
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.uid='admin-current';mocks.clinicInvitations.mockReset().mockResolvedValue([]);mocks.registrations.mockReset().mockResolvedValue([]);mocks.subscriptions.mockReset().mockResolvedValue({clinics:[],payments:[]});mocks.users.mockImplementation(async role => !role ? accounts : accounts.filter(row => role === 'retired' ? row.id === 'legacy-user' : row.role === role));mocks.operations.mockResolvedValue({readiness:{database:true,worker:false,uploadStorage:true,rateLimiter:true},queue:{pending:3,olderThan60Seconds:1,expiredLeases:0,failedLast15Minutes:0},checkedAt:'2026-10-16T05:00:00Z'});mocks.logs.mockResolvedValue([{id:'event',userId:'sample-doctor',timestamp:'2026-10-16T05:00:00Z',resource:'users/private',action:'PATCH:admin.update_user'}]);mocks.update.mockResolvedValue({data:{...accounts[1],isActive:false,accessRevision:5}});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=(Component, path='/')=>act(async()=>root.render(h(MemoryRouter,{initialEntries:[path]},h(Component))));
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
const visitRole=role=>act(async()=>host.querySelector(`a[href$="?role=${role}"]`).click());
async function change(selector,value){await act(async()=>{const node=document.querySelector(selector);Object.getOwnPropertyDescriptor(node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});}
test('dashboard uses readiness instead of claiming every service is healthy and links to users',async()=>{await act(async()=>root.render(h(MemoryRouter,{initialEntries:['/admin']},h(Routes,null,h(Route,{path:'/admin',element:h(AdminDashboard)}),h(Route,{path:'/admin/users',element:h(UserManagement)})))));expect(host.textContent).toContain('1 check needs attention');expect(host.textContent).not.toContain('Online & Stable');await act(async()=>host.querySelector('a[href="/admin/users"]').click());expect(host.querySelector('h1').textContent).toBe('User accounts');});
test('failed account and telemetry reads are unavailable, never empty success or healthy badges',async()=>{mocks.users.mockRejectedValue(new Error('offline'));mocks.operations.mockRejectedValue(new Error('offline'));await render(AdminDashboard);expect(host.querySelectorAll('[role="alert"]')).toHaveLength(2);expect(host.textContent).toContain('Not confirmed');expect(host.textContent).not.toContain('Reported checks passed');});
test('each account role loads its own directory and retired accounts are clearly marked',async()=>{
  await render(UserManagement);
  expect(mocks.users).toHaveBeenLastCalledWith('Patient');
  await visitRole('Doctor');
  await change('[aria-label="Filter account status"]','active');
  expect(mocks.users).toHaveBeenLastCalledWith('Doctor');
  expect(host.textContent).toContain('Jamie Clinician');
  expect(host.textContent).not.toContain('Retired Account');
  await visitRole('retired');
  expect(mocks.users).toHaveBeenLastCalledWith('retired');
  expect(host.textContent).toContain('Portal unavailable');
  expect(host.textContent).not.toContain('Jamie Clinician');
});
test('self deactivation is blocked and other access changes require confirmation with current revision',async()=>{await render(UserManagement,'/?role=Administrator');expect(button('Your account')).toBeUndefined();expect(host.textContent).toContain('Your account');await visitRole('Doctor');await click('Deactivate');expect(mocks.update).not.toHaveBeenCalled();await click('Confirm deactivation');expect(mocks.update).toHaveBeenCalledWith('sample-doctor',{isActive:false,expectedRevision:4});expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('deactivated'),'success');});
test('duplicate access clicks submit once and closing cannot interrupt the pending change',async()=>{let finish;mocks.update.mockImplementation(()=>new Promise(resolve=>finish=resolve));await render(UserManagement,'/?role=Doctor');await click('Deactivate');await act(async()=>{button('Confirm deactivation').click();button('Confirm deactivation').click();document.querySelector('[aria-label="Close dialog"]').click();});expect(mocks.update).toHaveBeenCalledOnce();expect(document.querySelector('[role="dialog"]')).not.toBeNull();await act(async()=>finish({data:{...accounts[1],isActive:false,accessRevision:5}}));});
test('user failures offer retry instead of pretending there are no accounts',async()=>{mocks.users.mockRejectedValueOnce(new Error('Unavailable'));await render(UserManagement,'/?role=Doctor');expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(host.textContent).not.toContain('No user accounts found');await click('Retry');expect(host.textContent).toContain('Jamie Clinician');});
test('administrators cannot create accounts or secretaries; clinics register their own people',async()=>{await render(UserManagement);expect(button('Create account')).toBeUndefined();expect(host.querySelector('select[name="role"]')).toBeNull();expect(host.textContent).not.toContain('Secretary invitations');expect(host.textContent).toContain('Each clinic registers its doctors and secretaries');expect(mocks.create).not.toHaveBeenCalled();});
test('late previous-account reads cannot overwrite the next account',async()=>{let finish;mocks.users.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));await render(UserManagement);mocks.uid='next-admin';mocks.users.mockResolvedValue([{id:'new-user',name:'Next account only',role:'Patient'}]);await render(UserManagement);await act(async()=>finish(accounts));expect(host.textContent).toContain('Next account only');expect(host.textContent).not.toContain('Jamie Clinician');});
test('legacy audit entry without action or timestamp renders and failures cannot export stale logs',async()=>{mocks.logs.mockResolvedValueOnce([{id:'legacy'}]);await render(AuditLogs);expect(host.textContent).toContain('Action not recorded');expect(host.textContent).toContain('Not recorded');mocks.logs.mockRejectedValueOnce(new Error('offline'));await click('Refresh logs');expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(button('Export CSV').disabled).toBe(true);});
test('audit action filter reaches the API and CSV keeps formula cells inert',async()=>{await render(AuditLogs);await change('[aria-label="Filter audit action"]','PATCH:admin.update_user');expect(mocks.logs).toHaveBeenLastCalledWith({limit:100,action:'PATCH:admin.update_user'});expect(auditCsv([['=SUM(A1)','normal','"quoted"']])).toContain("'=SUM(A1)");expect(adminDate('not a date')).toBe('Not recorded');});

test('incomplete operational responses cannot produce a healthy status',async()=>{mocks.operations.mockResolvedValue({readiness:{},queue:{}});await render(AdminDashboard);expect(host.textContent).not.toContain('Reported checks passed');expect(host.textContent).toContain('Operational checks are unavailable');});

test('changing administrator clears an open access confirmation',async()=>{await render(UserManagement,'/?role=Doctor');await click('Deactivate');expect(document.querySelector('[role="dialog"]')).not.toBeNull();mocks.uid='next-admin';await render(UserManagement);expect(document.querySelector('[role="dialog"]')).toBeNull();expect(mocks.update).not.toHaveBeenCalled();});

test('account recovery requires an explicit reviewed command and refreshes saved accounts',async()=>{
 mocks.recovery.mockResolvedValueOnce({items:[{id:'synthetic-op',uid:'sample-doctor',kind:'update',state:'needs-review',revision:3}],hasMore:false}).mockResolvedValue({items:[],hasMore:false});
 mocks.reconcile.mockResolvedValue({id:'synthetic-op',state:'complete'});
 await render(UserManagement);await click('Account recovery');expect(mocks.recovery).not.toHaveBeenCalled();await click('Review account recovery');await click('Review operation');
 expect(mocks.reconcile).not.toHaveBeenCalled();expect(button('Confirm reconciliation').disabled).toBe(true);
 await act(async()=>{const el=document.querySelector('[aria-label="Reconcile account operation"] textarea');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(el,'Reviewed synthetic access operation');el.dispatchEvent(new Event('input',{bubbles:true}));});
 await act(async()=>document.querySelector('[aria-label="Reconcile account operation"]').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
 expect(mocks.reconcile).toHaveBeenCalledWith('synthetic-op',{expectedRevision:3,reason:'Reviewed synthetic access operation'});
 expect(host.textContent).toContain('No unfinished account operations.');expect(mocks.users).toHaveBeenCalledTimes(2);
});

test('recovery read failures remain unavailable and do not claim all operations are resolved',async()=>{
 mocks.recovery.mockRejectedValue(new Error('Synthetic recovery unavailable'));await render(UserManagement);await click('Account recovery');await click('Review account recovery');
 expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic recovery unavailable');expect(host.textContent).not.toContain('No unfinished account operations.');
});

test('payment maintenance is not part of the service checks',async()=>{
 mocks.operations.mockResolvedValue({readiness:{database:true,worker:true,uploadStorage:true,rateLimiter:true,payments:false},queue:{pending:0,olderThan60Seconds:0,expiredLeases:0,failedLast15Minutes:0}});
 await render(AdminDashboard);expect(host.textContent).not.toContain('Payment maintenance');expect(host.textContent).toContain('Reported checks passed');
});

test('partial queue failures preserve confirmed service checks without claiming all checks passed',async()=>{mocks.operations.mockResolvedValue({readiness:{database:true,worker:true,uploadStorage:true,rateLimiter:true},queue:{pending:0,olderThan60Seconds:null,expiredLeases:0,failedLast15Minutes:null},queueErrors:{olderThan60Seconds:'missing_index',failedLast15Minutes:'missing_index'}});await render(AdminDashboard);expect(host.textContent).toContain('Partial results');expect(host.textContent).toContain('Required Firestore indexes');expect(host.textContent).not.toContain('Reported checks passed');expect(host.textContent).not.toContain('Not confirmed');});

test('the overview lists what needs attention and shows clinics, plans and waiting registrations',async()=>{
 const waiting=Array.from({length:6},(_,n)=>({id:'r'+n,state:'pending-review',reference:'REF'+n,clinic:{name:'Waiting '+n},submittedAt:'2026-11-25T01:00:00Z'}));
 mocks.registrations.mockResolvedValue([...waiting,{id:'done',state:'approved',clinic:{name:'Done Clinic'}}]);
 mocks.subscriptions.mockResolvedValue({clinics:[{status:'read-only'},{status:'active',periodEnd:'2099-01-01T00:00:00Z'},{status:'active',periodEnd:'2099-01-01T00:00:00Z'}]});
 await render(AdminDashboard);const attention=host.querySelector('[aria-label="Needs your attention"]');
 expect(attention.textContent).toContain('6 clinic registrations are waiting to be verified');expect(attention.textContent).toContain('1 service check needs attention');expect(attention.textContent).toContain('1 clinic is read-only');
 expect(host.textContent).toContain('1 with an active administrator');expect(host.textContent).toContain('And 3 more');expect(host.textContent).not.toContain('Done Clinic');
 expect([...host.querySelectorAll('[aria-label="Clinic plans"] li')].map(node=>node.textContent)).toEqual(['No subscription0','Free trial0','Active2','Payment due0','Read-only1']);
});

test('a list that fails to load is not shown as empty or clear',async()=>{
 mocks.registrations.mockRejectedValue(new Error('offline'));mocks.subscriptions.mockResolvedValue({});await render(AdminDashboard);
 expect(host.querySelectorAll('[role="alert"]')).toHaveLength(2);expect(host.textContent).not.toContain('No clinic is waiting.');expect(host.textContent).not.toContain('No clinics yet.');expect(host.textContent).toContain('Could not be loaded');
});

test('attention and account counts follow each status',()=>{
 const at=Date.parse('2026-11-25T02:00:00Z'),plan=(status,periodEnd)=>({status,periodEnd});
 expect(adminAttention({registrations:[{state:'approved'}],clinics:[{clinicAdmin:{state:'inactive'}},{clinicAdmin:{state:'none'}}],subscriptions:{clinics:[plan('trial','2026-12-01T02:00:00Z'),plan('active','2026-12-25T02:00:00Z'),plan('grace','2026-11-20T02:00:00Z'),plan('not-started')]},problems:0},at).map(item=>item.key)).toEqual(['grace','ending','inactive']);
 expect(adminAttention({problems:0},at)).toEqual([]);
 expect(accountCounts([{role:'Doctor'},{role:'Doctor',isActive:false,invitationPending:true},{role:'Doctor',isActive:false},{role:'Secretary'}],'Doctor')).toEqual({active:1,pending:1,inactive:1});
});
