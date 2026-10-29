import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({auth:{currentUser:null},callback:null,register:vi.fn(),profile:vi.fn(),signOut:vi.fn(),confirm:vi.fn(),end:vi.fn()}));
vi.mock('../frontend-web/src/lib/firebase',()=>({auth:mocks.auth}));
vi.mock('firebase/auth',()=>({onAuthStateChanged:(_,callback)=>{mocks.callback=callback;return()=>{};},signOut:mocks.signOut}));
vi.mock('../frontend-web/src/services/sessionAuth',()=>({signIn:vi.fn(),confirmPassword:mocks.confirm}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{registerBrowserSession:mocks.register,getProfile:mocks.profile,endCurrentBrowserSession:mocks.end}}));
import {AuthProvider,useAuth} from '../frontend-web/src/context/AuthContext';
import ReauthenticationDialog from '../frontend-web/src/components/ui/ReauthenticationDialog';
import {beginBrowserSession,activateBrowserSession,browserSessionHeader,resetBrowserSession} from '../frontend-web/src/services/browserSessions';
import {requestJson,checkedJson} from '../frontend-web/src/services/transport';
let host,root,owner,session;
function Probe(){session=useAuth();return null;}
beforeEach(()=>{
 globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();resetBrowserSession();
 owner={uid:'doctor-a',getIdToken:vi.fn().mockResolvedValue('synthetic-token')};mocks.auth.currentUser=owner;
 mocks.register.mockResolvedValue({});mocks.profile.mockResolvedValue({role:'Doctor'});mocks.confirm.mockResolvedValue();mocks.end.mockResolvedValue({});
 mocks.signOut.mockImplementation(async()=>{mocks.auth.currentUser=null;await mocks.callback(null);});
 vi.stubGlobal('fetch',vi.fn());host=document.createElement('div');document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();resetBrowserSession();vi.unstubAllGlobals();});
async function mount(){await act(async()=>root.render(React.createElement(AuthProvider,null,React.createElement(Probe),React.createElement(ReauthenticationDialog),React.createElement('input',{'aria-label':'Unsaved notes',defaultValue:'Retained synthetic note'}))));await act(async()=>mocks.callback(owner));}
const button=label=>[...document.querySelectorAll('button')].find(b=>b.textContent===label);
async function expire(){fetch.mockResolvedValueOnce(new Response('{"message":"Confirm sign-in","code":"SESSION_EXPIRED"}',{status:401,headers:{'X-Application-Session':'SESSION_EXPIRED'}}));await act(async()=>{await requestJson('/api/v1/patients/synthetic',{method:'DELETE',headers:{'X-Web-Session':browserSessionHeader(owner.uid)}}).then(checkedJson).catch(()=>{});});}

test('bootstrap registers before profile reads and activates the session header',async()=>{
 await mount();expect(mocks.register.mock.invocationCallOrder[0]).toBeLessThan(mocks.profile.mock.invocationCallOrder[0]);
 expect(browserSessionHeader(owner.uid)).toMatch(/^[a-f0-9-]{36}$/);
});
test('failed bootstrap cannot enter protected profile loading',async()=>{
 mocks.register.mockRejectedValue(Object.assign(new Error('Sign in again'),{status:401}));await mount();
 expect(mocks.profile).not.toHaveBeenCalled();expect(mocks.signOut).toHaveBeenCalledOnce();
});
test('expired session preserves the form and never automatically repeats a mutation',async()=>{
 await mount();await expire();expect(fetch).toHaveBeenCalledOnce();expect(document.querySelector('[aria-label="Unsaved notes"]').value).toBe('Retained synthetic note');
 expect(button('Confirm sign-in and keep working')).toBeTruthy();expect(mocks.signOut).not.toHaveBeenCalled();
});
test('explicit recovery establishes a fresh key, keeps inputs and never replays the failed command',async()=>{
 await mount();const previous=browserSessionHeader(owner.uid);await expire();
 await act(async()=>button('Confirm sign-in and keep working').click());
 await act(async()=>{document.getElementById('privileged-password').value='synthetic-password';document.getElementById('privileged-password').closest('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));});
 expect(mocks.register).toHaveBeenCalledTimes(2);expect(browserSessionHeader(owner.uid)).not.toBe(previous);expect(fetch).toHaveBeenCalledOnce();
 expect(document.querySelector('[aria-label="Unsaved notes"]').value).toBe('Retained synthetic note');
});
test('a cancelled recovery retains unsaved work and does not register or replay',async()=>{
 await mount();await expire();await act(async()=>button('Confirm sign-in and keep working').click());await act(async()=>button('Cancel').click());
 expect(mocks.register).toHaveBeenCalledOnce();expect(fetch).toHaveBeenCalledOnce();expect(button('Confirm sign-in and keep working')).toBeTruthy();
});
test('browser session keys remain tab-scoped and are fenced on account change',()=>{
 const key=beginBrowserSession('doctor-a');activateBrowserSession('doctor-a',key);
 expect(browserSessionHeader('doctor-b')).toBeUndefined();expect(localStorage.getItem('ehr-web-session')).toBeNull();
 expect(beginBrowserSession('doctor-a')).toBe(key);expect(browserSessionHeader('doctor-a')).toBeUndefined();
 expect(beginBrowserSession('doctor-b')).not.toBe(key);
});
test('a late failure from an old session cannot block the recovered session',async()=>{
 await mount();const old=browserSessionHeader(owner.uid);let finish;fetch.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));
 const pending=requestJson('/api/v1/patients',{headers:{'X-Web-Session':old}}).then(checkedJson).catch(()=>{});
 const key=beginBrowserSession(owner.uid,true);activateBrowserSession(owner.uid,key);
 await act(async()=>{finish(new Response('{"message":"Expired"}',{status:401}));await pending;});
 expect(button('Confirm sign-in and keep working')).toBeUndefined();expect(browserSessionHeader(owner.uid)).toBe(key);
});
test('sensitive confirmation renews the bound session before its one permitted retry',async()=>{
 const key=beginBrowserSession(owner.uid,true);activateBrowserSession(owner.uid,key);
 const confirmed=event=>event.detail.resolve();window.addEventListener('ehr-reauthentication-required',confirmed);
 fetch.mockResolvedValueOnce(new Response('{"code":"RECENT_AUTH_REQUIRED"}',{status:428}))
  .mockResolvedValueOnce(new Response('{"status":"success"}')).mockResolvedValueOnce(new Response('{"status":"success"}'));
 try{
  await expect(requestJson('/api/v1/patients/synthetic',{method:'DELETE',headers:{Authorization:'Bearer old','X-Web-Session':key}}).then(checkedJson)).resolves.toEqual({status:'success'});
  expect(fetch).toHaveBeenCalledTimes(3);expect(fetch.mock.calls[1][0]).toBe('/api/v1/account/sessions');
  expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({sessionKey:key});
  expect(fetch.mock.lastCall[1]).toMatchObject({method:'DELETE',headers:{Authorization:'Bearer synthetic-token','X-Web-Session':key}});
 }finally{window.removeEventListener('ehr-reauthentication-required',confirmed);}
});
test('unconfirmed remote sign-out is identified while local credentials are cleared',async()=>{
 await mount();mocks.end.mockRejectedValue(new Error('Offline'));
 await act(async()=>session.logout());expect(mocks.signOut).toHaveBeenCalledOnce();expect(session.signInError).toContain('revocation was not confirmed');expect(browserSessionHeader(owner.uid)).toBeUndefined();
});
test('a delayed logout cannot clear a replacement account or its session',async()=>{
 await mount();let finish;mocks.end.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));
 const old=session.logout();mocks.auth.currentUser={uid:'replacement'};
 const key=beginBrowserSession('replacement',true);activateBrowserSession('replacement',key);
 await act(async()=>{finish({});await old;});
 expect(mocks.signOut).not.toHaveBeenCalled();expect(browserSessionHeader('replacement')).toBe(key);
});
