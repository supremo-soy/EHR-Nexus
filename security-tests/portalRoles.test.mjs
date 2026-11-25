import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
const mocks=vi.hoisted(()=>({role:'Doctor',user:{uid:'synthetic-user'},loading:false,toast:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user,userRole:mocks.role,loading:mocks.loading})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:mocks.toast})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{adminGetUsers:async()=>[]}}));
import ProtectedRoute from '../frontend-web/src/components/ProtectedRoute';
import UserManagement from '../frontend-web/src/pages/admin/UserManagement';
import {portalForRole} from '../frontend-web/src/utils/portalRoles';
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;mocks.role='Doctor';mocks.user={uid:'synthetic-user'};mocks.loading=false;host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const h=React.createElement;
const enter=()=>act(async()=>root.render(h(MemoryRouter,{initialEntries:['/protected']},h(Routes,null,
 h(Route,{path:'/',element:h('p',null,'Sign in')}),
 h(Route,{path:'/protected',element:h(ProtectedRoute,{allowedRoles:['Doctor','Administrator']},h('p',null,'Clinical portal'))}),
 h(Route,{path:'/patient',element:h('p',null,'Patient portal')}),
 h(Route,{path:'/secretary',element:h('p',null,'Secretary portal')})
))));
test.each([['Doctor','/dashboard'],['Administrator','/admin'],['Secretary','/secretary'],['Patient','/patient'],['ClinicAdmin','/clinic']])('%s keeps its supported portal', (role,path)=>expect(portalForRole(role)).toBe(path));
test.each(['Healthcare Worker','Unknown','toString'])('retired or unsupported role %s cannot enter clinical routes',async role=>{mocks.role=role;await enter();expect(host.textContent).toBe('Sign in');});
test.each([['Patient','Patient portal'],['Secretary','Secretary portal']])('%s is redirected to its own portal',async(role,label)=>{mocks.role=role;await enter();expect(host.textContent).toBe(label);});
test('administrator user page offers no account or secretary creation and points to the clinic list', async () => {
  await act(async () => root.render(h(MemoryRouter, null, h(UserManagement))));
  expect([...host.querySelectorAll('button')].some(node => node.textContent.includes('Create account'))).toBe(false);
  expect(host.querySelector('select[name="role"]')).toBeNull();
  expect([...host.querySelectorAll('[role="tab"]')].map(node => node.textContent.replace(/\d+$/, ''))).toEqual(['Accounts', 'Account recovery']);
  expect(host.querySelector('a[href="/admin/clinics"]')).not.toBeNull();
});
