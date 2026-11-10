import {beforeEach,afterEach,test,expect,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({auth:{currentUser:null},confirm:vi.fn()}));
vi.mock('../frontend-web/src/lib/firebase',()=>({auth:mocks.auth}));
vi.mock('../frontend-web/src/services/sessionAuth',()=>({confirmPassword:mocks.confirm}));
import ReauthenticationDialog from '../frontend-web/src/components/ui/ReauthenticationDialog';
import {requestJson,checkedJson,getAuthHeaders} from '../frontend-web/src/services/transport';
let host,root,owner;
const refused=()=>new Response(JSON.stringify({code:'RECENT_AUTH_REQUIRED',message:'Confirm your password.'}),{status:428,headers:{'Content-Type':'application/json'}});
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();owner={uid:'synthetic-admin',getIdToken:vi.fn().mockResolvedValue('fresh-token')};mocks.auth.currentUser=owner;mocks.confirm.mockResolvedValue();vi.stubGlobal('fetch',vi.fn());host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.unstubAllGlobals();});
const render=()=>act(async()=>root.render(React.createElement(React.Fragment,null,React.createElement('input',{'aria-label':'Retained form data',defaultValue:'synthetic unsaved value'}),React.createElement(ReauthenticationDialog))));
const start=async()=>{let promise;await act(async()=>{promise=requestJson('/api/v1/admin/users',{method:'PATCH',headers:{Authorization:'Bearer old'},body:'{"isActive":false}'}).then(checkedJson);promise.catch(()=>{});await new Promise(r=>setTimeout(r,0));});return {promise};};
const confirm=()=>act(async()=>{document.getElementById('privileged-password').value='synthetic-password';document.querySelector('[role="dialog"] form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));});

test('explicit precondition refusal confirms identity and retries exactly once with a fresh token',async()=>{
 await render();fetch.mockResolvedValueOnce(refused()).mockResolvedValueOnce(new Response('{"status":"success"}'));
 const {promise}=await start();expect(document.querySelector('[role="dialog"]').textContent).toContain('Confirm your identity');await confirm();
 await expect(promise).resolves.toEqual({status:'success'});expect(fetch).toHaveBeenCalledTimes(2);expect(fetch.mock.lastCall[1].headers.Authorization).toBe('Bearer fresh-token');expect(fetch.mock.lastCall[1].body).toBe('{"isActive":false}');expect(host.querySelector('input').value).toBe('synthetic unsaved value');
});
test('cancelled confirmation preserves inputs and never submits the refused action again',async()=>{
 await render();fetch.mockResolvedValueOnce(refused());const {promise}=await start();
 await act(async()=>[...document.querySelectorAll('[role="dialog"] button')].find(b=>b.textContent==='Cancel').click());
 await expect(promise).rejects.toThrow('cancelled');expect(fetch).toHaveBeenCalledTimes(1);expect(host.querySelector('input').value).toBe('synthetic unsaved value');
});
test('a repeated precondition failure cannot become an infinite replay loop',async()=>{
 await render();fetch.mockImplementation(async()=>refused());const {promise}=await start();await confirm();await expect(promise).rejects.toMatchObject({status:428});expect(fetch).toHaveBeenCalledTimes(2);
});
test('an account change during confirmation cannot replay the first accounts action',async()=>{
 await render();fetch.mockResolvedValueOnce(refused());mocks.confirm.mockImplementation(async()=>{mocks.auth.currentUser={uid:'another-account'};});const {promise}=await start();await confirm();await expect(promise).rejects.toThrow('Account changed');expect(fetch).toHaveBeenCalledTimes(1);
});
test('an account change during the final token refresh cannot send the retained action',async()=>{
 await render();fetch.mockResolvedValueOnce(refused());owner.getIdToken.mockImplementation(async()=>{mocks.auth.currentUser={uid:'changed-during-refresh'};return 'old-owner-token';});
 const {promise}=await start();await confirm();await expect(promise).rejects.toThrow('Account changed');expect(fetch).toHaveBeenCalledTimes(1);
});

test.each([
 ['/api/v1/patients/synthetic','DELETE',''],
 ['/api/v1/patients/synthetic/identity-link','POST','{"accountId":"synthetic-account"}'],
 ['/api/v1/patients/source/merge/target','POST','{"reason":"Reviewed synthetic identities"}'],
 ['/api/v1/doctors/secretary-invitations/synthetic/actions','POST','{"action":"revoke","expectedRevision":4}'],
 ['/api/v1/doctors/secretary-invitations/synthetic/actions','POST','{"action":"resend","expectedRevision":4}'],
])('Phase 6 confirmation retains the exact command and retries once: %s',async(url,method,body)=>{
 await render();fetch.mockResolvedValueOnce(refused()).mockResolvedValueOnce(new Response('{"status":"success"}'));
 let promise;await act(async()=>{promise=requestJson(url,{method,body,headers:{Authorization:'Bearer old'}}).then(checkedJson);promise.catch(()=>{});await new Promise(r=>setTimeout(r,0));});
 await confirm();await expect(promise).resolves.toEqual({status:'success'});
 expect(fetch).toHaveBeenCalledTimes(2);expect(fetch.mock.lastCall[0]).toBe(url);
 expect(fetch.mock.lastCall[1]).toMatchObject({method,body,headers:{Authorization:'Bearer fresh-token'}});
 expect(host.querySelector('input').value).toBe('synthetic unsaved value');
});

test.each([false,true])('a delayed refusal cannot challenge a replacement account, same UID=%s',async(sameUid)=>{
 await render();let finish;fetch.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));
 const promise=requestJson('/api/v1/patients/synthetic',{method:'DELETE'}).then(checkedJson);promise.catch(()=>{});
 mocks.auth.currentUser={uid:sameUid?owner.uid:'other-account',getIdToken:vi.fn()};
 await act(async()=>finish(refused()));await expect(promise).rejects.toMatchObject({status:401});
 expect(mocks.confirm).not.toHaveBeenCalled();expect(document.querySelector('[role="dialog"]')).toBeNull();expect(fetch).toHaveBeenCalledOnce();
});

test('an account change after headers resolve cannot transmit or challenge with the old credentials',async()=>{
 const headers=await getAuthHeaders();mocks.auth.currentUser={uid:'replacement-account'};
 await expect(requestJson('/api/v1/patients/synthetic',{method:'DELETE',headers})).rejects.toMatchObject({status:401});
 expect(fetch).not.toHaveBeenCalled();expect(mocks.confirm).not.toHaveBeenCalled();
});

test('a role refusal after password confirmation is final and never replayed',async()=>{
 await render();fetch.mockResolvedValueOnce(refused()).mockResolvedValueOnce(new Response('{"message":"Access changed."}',{status:403}));
 const {promise}=await start();await confirm();await expect(promise).rejects.toMatchObject({status:403});expect(fetch).toHaveBeenCalledTimes(2);
});

test('confirmation timeout closes the challenge, preserves the form and sends nothing further',async()=>{
 await render();vi.useFakeTimers();
 try{
  fetch.mockResolvedValueOnce(refused());
  let promise;await act(async()=>{promise=requestJson('/api/v1/patients/synthetic',{method:'DELETE'}).then(checkedJson);promise.catch(()=>{});await vi.advanceTimersByTimeAsync(1);});
  await act(async()=>vi.advanceTimersByTimeAsync(120001));
  await expect(promise).rejects.toMatchObject({status:428,message:expect.stringContaining('timed out')});
  expect(document.querySelector('[role="dialog"]')).toBeNull();expect(host.querySelector('input').value).toBe('synthetic unsaved value');expect(fetch).toHaveBeenCalledOnce();
 }finally{vi.useRealTimers();}
});
