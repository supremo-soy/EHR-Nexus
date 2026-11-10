import {beforeEach,afterEach,expect,test,vi} from 'vitest';
vi.mock('../frontend-web/src/lib/firebase',()=>({auth:{currentUser:{uid:'doctor-a',getIdToken:async()=>'synthetic'},authStateReady:async()=>{}}}));
import {checkedJson,FrontendAPI} from '../frontend-web/src/services/api.js';
import {reportClientFailure} from '../frontend-web/src/services/clientDiagnostics.js';
const marker='PRIVATE_CLINICAL_SENTINEL sk_test_fixture_only C:\\private\\record.txt';
beforeEach(()=>vi.stubGlobal('fetch',vi.fn()));
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();});
test('unexpected provider errors retain status/reference without exposing body',async()=>{
 for(const status of [500,502,503]){
  const response=new Response(JSON.stringify({message:marker,details:marker,requestId:'a'.repeat(32)}),{status,headers:{'X-Request-ID':'a'.repeat(32)}});
  const error=await checkedJson(response).catch(e=>e);
  expect(error.status).toBe(status);expect(error.requestId).toBe('a'.repeat(32));expect(error.message).not.toContain('PRIVATE_CLINICAL_SENTINEL');
 }
});
test('HTML failure keeps reference; reviewed validation remains actionable',async()=>{
 await expect(checkedJson(new Response(marker,{status:503,headers:{'X-Request-ID':'b'.repeat(32)}}))).rejects.toMatchObject({status:503,requestId:'b'.repeat(32)});
 await expect(checkedJson(new Response(JSON.stringify({message:'Select a patient.'}),{status:422}))).rejects.toMatchObject({status:422,message:'Select a patient.'});
});
test('failed reads reject rather than invent empty success or retry',async()=>{
 fetch.mockRejectedValue(new Error(marker));
 await expect(FrontendAPI.getPatients()).rejects.toMatchObject({status:0,message:expect.not.stringContaining('PRIVATE_CLINICAL_SENTINEL')});
 expect(fetch).toHaveBeenCalledOnce();
});
test('console diagnostics retain operation status and reference only',()=>{
 const warn=vi.spyOn(console,'warn').mockImplementation(()=>{});
 reportClientFailure('load_records',{status:503,requestId:'c'.repeat(32),message:marker,stack:marker,payload:marker});
 expect(warn).toHaveBeenCalledWith('EHR operation failed',{operation:'load_records',status:503,requestId:'c'.repeat(32)});
 reportClientFailure(marker,{requestId:marker,message:marker});
 expect(JSON.stringify(warn.mock.calls)).not.toContain('PRIVATE_CLINICAL_SENTINEL');
});
