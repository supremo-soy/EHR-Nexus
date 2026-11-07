import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({uid:'patient-a',list:vi.fn(),retry:vi.fn(),resume:vi.fn(),request:vi.fn(),auth:{currentUser:{uid:'patient-a'}}}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:mocks.uid}})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getUploadSecurity:mocks.list,retryUploadScan:mocks.retry}}));
vi.mock('../frontend-web/src/services/transport',()=>({BASE_URL:'/api/v1',getAuthHeaders:async()=>({'Content-Type':'application/json',Authorization:'Bearer synthetic','X-Web-Session':'synthetic-session'}),requestJson:mocks.request,checkedJson:async v=>v,consumeResponse:vi.fn(),pendingRequestQueues:new Map(),auth:mocks.auth,ApiError:class ApiError extends Error{constructor(message,status){super(message);this.status=status;}}}));
import Queue from '../frontend-web/src/components/labs/UploadSecurityQueue';
import {documentsAPI} from '../frontend-web/src/services/domains/documents';
let host,root;
const render=()=>act(async()=>root.render(React.createElement(Queue,{onResume:mocks.resume})));
const button=label=>[...host.querySelectorAll('button')].find(b=>b.textContent===label);
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.uid='patient-a';mocks.auth.currentUser={uid:'patient-a'};mocks.list.mockResolvedValue({data:[]});mocks.retry.mockResolvedValue({scanState:'quarantined'});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{vi.useRealTimers();await act(async()=>root.unmount());host.remove();});
test('uncleared uploads show warning states and only cleared owner uploads can resume',async()=>{
 mocks.list.mockResolvedValue({data:[{filename:'pending.pdf',originalFilename:'Pending report',scanState:'scan-failed',canRetry:true},{filename:'clean.pdf',originalFilename:'Cleared report',scanState:'clean',canAttach:true}]});await render();expect(host.textContent).toContain('Scan needs retry');expect(host.textContent).toContain('Cleared');await act(async()=>button('Retry security scan').click());expect(mocks.retry).toHaveBeenCalledWith('pending.pdf');await act(async()=>button('Continue submission').click());expect(mocks.resume).toHaveBeenCalledWith(expect.objectContaining({filename:'clean.pdf'}));
});
test('failed security reads do not become an empty success',async()=>{mocks.list.mockRejectedValue(new Error('Unavailable'));await render();expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(host.textContent).not.toContain('No uploads in this account.');});
test('previous-account scan responses cannot appear after switching users',async()=>{let finish;mocks.list.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));await render();mocks.uid='patient-b';await render();await act(async()=>finish({data:[{filename:'private',originalFilename:'Previous account private report'}]}));expect(host.textContent).not.toContain('Previous account private report');});
test('upload polls until explicit clean clearance before returning an attachment',async()=>{
 vi.useFakeTimers();mocks.request.mockResolvedValueOnce({filename:'doc.pdf',url:'/api/v1/upload/doc.pdf',scanState:'quarantined'}).mockResolvedValueOnce({scanState:'clean'});
 const result=documentsAPI.uploadFile(new File(['synthetic'],'doc.pdf'));await vi.advanceTimersByTimeAsync(2000);expect(await result).toMatchObject({filename:'doc.pdf',scanState:'clean'});expect(mocks.request).toHaveBeenCalledTimes(2);
});
test('scanner failure retains the exact upload reference without making it usable',async()=>{mocks.request.mockResolvedValue({filename:'doc.pdf',url:'/api/v1/upload/doc.pdf',scanState:'scan-failed',message:'Security scan unavailable'});await expect(documentsAPI.uploadFile(new File(['synthetic'],'doc.pdf'))).rejects.toMatchObject({status:423,upload:{filename:'doc.pdf',scanState:'scan-failed'}});});
test('missing scanner state never becomes implicit clearance',async()=>{mocks.request.mockResolvedValue({filename:'doc.pdf',url:'/api/v1/upload/doc.pdf'});await expect(documentsAPI.uploadFile(new File(['synthetic'],'doc.pdf'))).rejects.toMatchObject({status:423});});
test('multipart uploads retain the required session header and let the browser choose the boundary',async()=>{
 mocks.request.mockResolvedValueOnce({filename:'doc.pdf',scanState:'clean'});
 await documentsAPI.uploadFile(new File(['synthetic'],'doc.pdf'));
 const [,options]=mocks.request.mock.calls[0];
 expect(options.headers).toEqual({Authorization:'Bearer synthetic','X-Web-Session':'synthetic-session'});
 expect(options.body).toBeInstanceOf(FormData);
});
test('poll transport failure preserves the pending file for recovery',async()=>{vi.useFakeTimers();mocks.request.mockResolvedValueOnce({filename:'doc.pdf',scanState:'quarantined'}).mockRejectedValueOnce(new Error('network unavailable'));const result=expect(documentsAPI.uploadFile(new File(['synthetic'],'doc.pdf'))).rejects.toMatchObject({upload:{filename:'doc.pdf'}});await vi.advanceTimersByTimeAsync(2000);await result;});
