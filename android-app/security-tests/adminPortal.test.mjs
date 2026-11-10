import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
const mocks=vi.hoisted(()=>({uid:'admin-current',users:vi.fn(),operations:vi.fn(),update:vi.fn(),create:vi.fn(),logs:vi.fn(),toast:vi.fn(),recovery:vi.fn(),reconcile:vi.fn(),inviteDoctor:vi.fn(),clinicInvitations:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:mocks.uid},userRole:'Administrator'})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getSecretaries:async()=>[],getSecretaryInvitations:async()=>({data:[],emailConfigured:false}),adminGetOperationalAlerts:async()=>({monitorFresh:false,alerts:[]}),adminGetUsers:mocks.users,adminGetOperations:mocks.operations,adminUpdateUser:mocks.update,adminCreateUser:mocks.create,adminGetAuditLogs:mocks.logs,adminGetAccountRecovery:mocks.recovery,adminReconcileAccount:mocks.reconcile,
  getRegisteredClinics:async()=>[{id:'registered',name:'Synthetic Clinic'}],getDoctorInvitations:mocks.clinicInvitations,inviteDoctor:mocks.inviteDoctor}}));
import UserManagement from '../frontend-web/src/pages/admin/UserManagement';
import AdminDashboard from '../frontend-web/src/pages/admin/AdminDashboard';
import AuditLogs from '../frontend-web/src/pages/admin/AuditLogs';
import {auditCsv,adminDate} from '../frontend-web/src/utils/adminPresentation';
const h=React.createElement;
const accounts=[{id:'admin-current',name:'Alex Administrator',email:'admin@example.test',role:'Administrator',isActive:true,accessRevision:2},{id:'sample-doctor',name:'Jamie Clinician',email:'doctor@example.test',role:'Doctor',isActive:true,accessRevision:4},{id:'sample-secretary',name:'Taylor Front Desk',role:'Secretary',isActive:false},{id:'legacy-user',name:'Retired Account',role:'Healthcare Worker',isActive:true}];
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.uid='admin-current';mocks.clinicInvitations.mockReset().mockResolvedValue([]);mocks.users.mockResolvedValue(accounts);mocks.operations.mockResolvedValue({readiness:{database:true,worker:false,uploadStorage:true,rateLimiter:true},queue:{pending:3,olderThan60Seconds:1,expiredLeases:0,failedLast15Minutes:0},checkedAt:'2026-10-16T05:00:00Z'});mocks.logs.mockResolvedValue([{id:'event',userId:'sample-doctor',timestamp:'2026-10-16T05:00:00Z',resource:'users/private',action:'PATCH:admin.update_user'}]);mocks.update.mockResolvedValue({data:{...accounts[1],isActive:false,accessRevision:5}});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const render=Component=>act(async()=>root.render(h(MemoryRouter,null,h(Component))));
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label||node.getAttribute('aria-label')===label);
const click=label=>act(async()=>button(label).click());
test('administrator registration shows the clinic and password-free doctor invitation form',async()=>{
  await render(UserManagement);
  await click('Create account');
  await click('Register a clinic or invite a doctor');
  expect(host.querySelector('[role="dialog"]')).toBeNull();
  const panel=host.querySelector('section[aria-label="Clinic and doctor registration"]');
  expect(panel.textContent).toContain('Synthetic Clinic');
  expect(panel.querySelector('input[type="password"]')).toBeNull();
  expect(button('Send doctor invitation')).toBeDefined();
});
async function change(selector,value){await act(async()=>{const node=document.querySelector(selector);Object.getOwnPropertyDescriptor(node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});}
test('a cancelled doctor invitation is never shown as sent and can be submitted with a fresh key',async()=>{
  mocks.inviteDoctor.mockResolvedValueOnce({state:'revoked',deliveryState:'sent'}).mockResolvedValueOnce({state:'pending',deliveryState:'sent'});
  await render(UserManagement);
  await click('Clinic and doctor registration');
  const panel=host.querySelector('section[aria-label="Clinic and doctor registration"]');
  mocks.clinicInvitations.mockRejectedValueOnce(new Error('Status unavailable'));
  await change('select[name="clinicId"]','registered');
  for (const [field, value] of [['f_name','Alex'],['l_name','Rivera'],['email','synthetic@example.test']]) {
    await change('[aria-label="Clinic and doctor registration"] input[name="'+field+'"]',value);
  }
  await act(async()=>panel.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
  expect(panel.textContent).toContain('That invitation was cancelled');
  expect(panel.textContent).not.toContain('Doctor invitation sent.');
  expect(panel.textContent).toContain('Invitation status could not be refreshed');
  mocks.clinicInvitations.mockRejectedValueOnce(new Error('Status unavailable'));
  await act(async()=>panel.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
  expect(panel.textContent).toContain('Doctor invitation sent.');
  expect(panel.textContent).toContain('Invitation status could not be refreshed');
  expect(mocks.inviteDoctor.mock.calls[0][0].idempotencyKey).not.toBe(mocks.inviteDoctor.mock.calls[1][0].idempotencyKey);
});
test('dashboard uses readiness instead of claiming every service is healthy and links to users',async()=>{await act(async()=>root.render(h(MemoryRouter,{initialEntries:['/admin']},h(Routes,null,h(Route,{path:'/admin',element:h(AdminDashboard)}),h(Route,{path:'/admin/users',element:h(UserManagement)})))));expect(host.textContent).toContain('1 checks need attention');expect(host.textContent).not.toContain('Online & Stable');await act(async()=>host.querySelector('a[href="/admin/users"]').click());expect(host.querySelector('h1').textContent).toBe('User management');});
test('failed account and telemetry reads are unavailable, never empty success or healthy badges',async()=>{mocks.users.mockRejectedValue(new Error('offline'));mocks.operations.mockRejectedValue(new Error('offline'));await render(AdminDashboard);expect(host.querySelectorAll('[role="alert"]')).toHaveLength(2);expect(host.textContent).toContain('Not confirmed');expect(host.textContent).not.toContain('Reported checks passed');});
test('filters work and retired accounts are not treated as active portal users',async()=>{await render(UserManagement);await change('[aria-label="Filter account status"]','active');expect(host.textContent).toContain('Jamie Clinician');expect(host.textContent).not.toContain('Retired Account');await change('[aria-label="Filter account status"]','');await change('[aria-label="Filter user role"]','retired');expect(host.textContent).toContain('Portal unavailable');expect(host.textContent).not.toContain('Jamie Clinician');});
test('self deactivation is blocked and other access changes require confirmation with current revision',async()=>{await render(UserManagement);expect(button('Your account').disabled).toBe(true);await click('Deactivate');expect(mocks.update).not.toHaveBeenCalled();await click('Confirm deactivation');expect(mocks.update).toHaveBeenCalledWith('sample-doctor',{isActive:false,expectedRevision:4});expect(mocks.toast).toHaveBeenCalledWith(expect.stringContaining('deactivated'),'success');});
test('duplicate access clicks submit once and closing cannot interrupt the pending change',async()=>{let finish;mocks.update.mockImplementation(()=>new Promise(resolve=>finish=resolve));await render(UserManagement);await click('Deactivate');await act(async()=>{button('Confirm deactivation').click();button('Confirm deactivation').click();document.querySelector('[aria-label="Close dialog"]').click();});expect(mocks.update).toHaveBeenCalledOnce();expect(document.querySelector('[role="dialog"]')).not.toBeNull();await act(async()=>finish({data:{...accounts[1],isActive:false,accessRevision:5}}));});
test('user failures offer retry instead of pretending there are no accounts',async()=>{mocks.users.mockRejectedValueOnce(new Error('Unavailable'));await render(UserManagement);expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(host.textContent).not.toContain('No user accounts found');await click('Retry users');expect(host.textContent).toContain('Jamie Clinician');});
test('user creation keeps entered fields on failure and password is masked',async()=>{mocks.create.mockRejectedValue(new Error('Email already registered'));await render(UserManagement);await click('Create account');await change('[role="dialog"] select[name="role"]','Administrator');const inputs=document.querySelectorAll('[role="dialog"] input');for(const [index,value] of [[0,'Alex'],[1,'Rivera'],[3,'sample@example.test'],[4,'synthetic-password']]){await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(inputs[index],value);inputs[index].dispatchEvent(new Event('input',{bubbles:true}));});}expect(inputs[4].type).toBe('password');await act(async()=>document.querySelector('[role="dialog"] form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));expect(document.querySelector('[role="dialog"]').textContent).toContain('Email already registered');expect(inputs[0].value).toBe('Alex');expect(mocks.create).toHaveBeenCalledWith(expect.objectContaining({f_name:'Alex',l_name:'Rivera',role:'Administrator'}));});
test('late previous-account reads cannot overwrite the next account',async()=>{let finish;mocks.users.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));await render(UserManagement);mocks.uid='next-admin';mocks.users.mockResolvedValue([{id:'new-user',name:'Next account only',role:'Patient'}]);await render(UserManagement);await act(async()=>finish(accounts));expect(host.textContent).toContain('Next account only');expect(host.textContent).not.toContain('Jamie Clinician');});
test('legacy audit entry without action or timestamp renders and failures cannot export stale logs',async()=>{mocks.logs.mockResolvedValueOnce([{id:'legacy'}]);await render(AuditLogs);expect(host.textContent).toContain('Action not recorded');expect(host.textContent).toContain('Not recorded');mocks.logs.mockRejectedValueOnce(new Error('offline'));await click('Refresh logs');expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(button('Export CSV').disabled).toBe(true);});
test('audit action filter reaches the API and CSV keeps formula cells inert',async()=>{await render(AuditLogs);await change('[aria-label="Filter audit action"]','PATCH:admin.update_user');expect(mocks.logs).toHaveBeenLastCalledWith({limit:100,action:'PATCH:admin.update_user'});expect(auditCsv([['=SUM(A1)','normal','"quoted"']])).toContain("'=SUM(A1)");expect(adminDate('not a date')).toBe('Not recorded');});

test('incomplete operational responses cannot produce a healthy status',async()=>{mocks.operations.mockResolvedValue({readiness:{},queue:{}});await render(AdminDashboard);expect(host.textContent).not.toContain('Reported checks passed');expect(host.textContent).toContain('Operational checks are unavailable');});

test('changing administrator clears an open account creation form',async()=>{await render(UserManagement);await click('Create account');expect(document.querySelector('[role="dialog"]')).not.toBeNull();mocks.uid='next-admin';await render(UserManagement);expect(document.querySelector('[role="dialog"]')).toBeNull();});

test('account recovery requires an explicit reviewed command and refreshes saved accounts',async()=>{
 mocks.recovery.mockResolvedValueOnce({items:[{id:'synthetic-op',uid:'sample-doctor',kind:'update',state:'needs-review',revision:3}],hasMore:false}).mockResolvedValue({items:[],hasMore:false});
 mocks.reconcile.mockResolvedValue({id:'synthetic-op',state:'complete'});
 await render(UserManagement);expect(mocks.recovery).not.toHaveBeenCalled();await click('Review account recovery');await click('Review operation');
 expect(mocks.reconcile).not.toHaveBeenCalled();expect(button('Confirm reconciliation').disabled).toBe(true);
 await act(async()=>{const el=document.querySelector('[aria-label="Reconcile account operation"] textarea');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(el,'Reviewed synthetic access operation');el.dispatchEvent(new Event('input',{bubbles:true}));});
 await act(async()=>document.querySelector('[aria-label="Reconcile account operation"]').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
 expect(mocks.reconcile).toHaveBeenCalledWith('synthetic-op',{expectedRevision:3,reason:'Reviewed synthetic access operation'});
 expect(host.textContent).toContain('No unfinished account operations.');expect(mocks.users).toHaveBeenCalledTimes(2);
});

test('recovery read failures remain unavailable and do not claim all operations are resolved',async()=>{
 mocks.recovery.mockRejectedValue(new Error('Synthetic recovery unavailable'));await render(UserManagement);await click('Review account recovery');
 expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic recovery unavailable');expect(host.textContent).not.toContain('No unfinished account operations.');
});

test('payment maintenance readiness is visible independently from the document worker',async()=>{
 mocks.operations.mockResolvedValue({readiness:{database:true,worker:true,uploadStorage:true,rateLimiter:true,payments:false},queue:{pending:0,olderThan60Seconds:0,expiredLeases:0,failedLast15Minutes:0}});
 await render(AdminDashboard);expect(host.textContent).toContain('Payment maintenance');expect(host.textContent).toContain('1 checks need attention');
});

test('partial queue failures preserve confirmed service checks without claiming all checks passed',async()=>{mocks.operations.mockResolvedValue({readiness:{database:true,worker:true,uploadStorage:true,rateLimiter:true},queue:{pending:0,olderThan60Seconds:null,expiredLeases:0,failedLast15Minutes:null},queueErrors:{olderThan60Seconds:'missing_index',failedLast15Minutes:'missing_index'}});await render(AdminDashboard);expect(host.textContent).toContain('Partial results');expect(host.textContent).toContain('Required Firestore indexes');expect(host.textContent).not.toContain('Reported checks passed');expect(host.textContent).not.toContain('Not confirmed');});
