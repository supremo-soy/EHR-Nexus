import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter} from 'react-router-dom';
import PatientPortalInvitation from '../frontend-web/src/components/patients/PatientPortalInvitation';
import Activation from '../frontend-web/src/pages/SecretaryActivation';
const mocks=vi.hoisted(()=>({get:vi.fn(),send:vi.fn(),manage:vi.fn(),activate:vi.fn()}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getPatientInvitation:mocks.get,sendPatientInvitation:mocks.send,managePatientInvitation:mocks.manage}}));
vi.mock('../frontend-web/src/services/secretaryActivation',()=>({activateSecretary:mocks.activate}));
let root,host;
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent===label);
const click=label=>act(async()=>button(label).click());
beforeEach(()=>{
 globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();
 host=document.createElement('div');document.body.append(host);root=createRoot(host);
 mocks.get.mockResolvedValue({linked:false,emailConfigured:true,invitation:null});
 mocks.send.mockResolvedValue({invitation:{deliveryState:'sent'}});
 sessionStorage.clear();window.history.replaceState(null,'','/');
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.restoreAllMocks();});
const render=()=>act(async()=>root.render(React.createElement(PatientPortalInvitation,{patient:{id:'synthetic-record',email:'patient@example.test'}})));
test('staff sends an invitation for the exact registered record without supplying a password or identity',async()=>{
 await render();await click('Send patient invitation');
 expect(mocks.send).toHaveBeenCalledWith('synthetic-record');
 expect(host.textContent).toContain('Invitation sent.');
 expect(host.querySelector('input[type="password"]')).toBeNull();
});
test('linked patients cannot be invited again',async()=>{
 mocks.get.mockResolvedValue({linked:true,emailConfigured:true,invitation:null});
 await render();expect(button('Send patient invitation')).toBeUndefined();expect(host.textContent).toContain('Patient portal is linked.');
});
test('resend and cancel use the saved revision and preserve patient record identity',async()=>{
 mocks.get.mockResolvedValue({linked:false,emailConfigured:true,invitation:{state:'pending',revision:7,canResend:true,canRevoke:true}});
 mocks.manage.mockResolvedValue({invitation:{deliveryState:'sent'}});vi.spyOn(window,'confirm').mockReturnValue(true);
 await render();await click('Resend invitation');await click('Cancel invitation');
 expect(mocks.manage).toHaveBeenCalledWith('synthetic-record',{action:'resend',expectedRevision:7});
 expect(mocks.manage).toHaveBeenCalledWith('synthetic-record',{action:'revoke',expectedRevision:7});
});
test('patient activation removes URL proof and selects only the patient endpoint',async()=>{
 const invitationId='a'.repeat(64),token='b'.repeat(43);
 window.history.replaceState(null,'',`/patient/activate#invitation=${invitationId}&token=${token}`);
 mocks.activate.mockResolvedValue({});
 await act(async()=>root.render(React.createElement(MemoryRouter,{},React.createElement(Activation,{accountKind:'patient'}))));
 expect(window.location.hash).toBe('');expect(host.textContent).toContain('Activate your patient account');
 await act(async()=>{
  for(const [selector,value] of [['input[type="email"]','patient@example.test'],['input[type="password"]','SyntheticPassword123!'],['input[type="date"]','1990-05-01']]){
   const node=host.querySelector(selector);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event('input',{bubbles:true}));
  }
 });
 await act(async()=>host.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
 expect(mocks.activate).toHaveBeenCalledWith({email:'patient@example.test',password:'SyntheticPassword123!',invitationId,token,birthDate:'1990-05-01',passwordSetupCode:'',onPasswordConfigured:expect.any(Function)},'patient');
 expect(host.textContent).toContain('Your account is ready.');
});

test('activation survives a refresh in the same tab and clears proof after success',async()=>{
 const invitationId='c'.repeat(64),token='d'.repeat(43);
 window.history.replaceState(null,'',`/patient/activate#invitation=${invitationId}&token=${token}`);
 const {readActivationProof,clearActivationProof}=await import('../frontend-web/src/services/activationProof.js');
 expect(readActivationProof('patient')).toMatchObject({invitationId,token});
 window.history.replaceState(null,'','/patient/activate');
 expect(readActivationProof('patient')).toMatchObject({invitationId,token});
 expect(readActivationProof('secretary')).toEqual({});
 clearActivationProof('patient');expect(readActivationProof('patient')).toEqual({});
});
test('saved invitation proof expires and never stores a password',async()=>{
 const {readActivationProof}=await import('../frontend-web/src/services/activationProof.js');
 sessionStorage.setItem('ehr-invitation-proof:patient',JSON.stringify({invitationId:'c'.repeat(64),token:'d'.repeat(43),expiresAt:Date.now()-1}));
 expect(readActivationProof('patient')).toEqual({});expect(sessionStorage.getItem('ehr-invitation-proof:patient')).toBeNull();
});
