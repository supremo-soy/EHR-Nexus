import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter} from 'react-router-dom';
const mocks=vi.hoisted(()=>({uid:'doctor-a',list:vi.fn(),people:vi.fn(),create:vi.fn(),manage:vi.fn(),activate:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:mocks.uid},userRole:'Doctor',userProfile:{clinic:'General Clinic'}})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getSecretaries:mocks.people,getSecretaryInvitations:mocks.list,createSecretary:mocks.create,manageSecretaryInvitation:mocks.manage}}));
vi.mock('../frontend-web/src/services/secretaryActivation',()=>({activateSecretary:mocks.activate}));
import Invitations from '../frontend-web/src/components/settings/SecretaryInvitations';
import Activation from '../frontend-web/src/pages/SecretaryActivation';
let host,root;
const h=React.createElement;
const render=component=>act(async()=>root.render(h(MemoryRouter,null,h(component))));
const button=text=>[...host.querySelectorAll('button')].find(b=>b.textContent===text);
const submit=()=>act(async()=>host.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
async function input(node,value){await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event('input',{bubbles:true}));});}
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.uid='doctor-a';mocks.people.mockResolvedValue([]);mocks.list.mockResolvedValue({data:[],emailConfigured:true});host=document.createElement('div');document.body.append(host);root=createRoot(host);sessionStorage.clear();window.history.replaceState(null,'','/');});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
test('doctor sends a private invitation without a password and keeps the request key on ambiguous retry',async()=>{
 mocks.create.mockRejectedValue(new Error('Delivery not confirmed'));
 await render(Invitations);expect(host.querySelector('input[type="password"]')).toBeNull();
 const fields=host.querySelectorAll('form input');await input(fields[0],'Sample');await input(fields[2],'Secretary');await input(fields[3],'staff@example.test');
 await submit();await submit();expect(mocks.create).toHaveBeenCalledTimes(2);
 const first=mocks.create.mock.calls[0][0];expect(first).toMatchObject({f_name:'Sample',l_name:'Secretary',clinic:'General Clinic'});expect(first).not.toHaveProperty('password');expect(first).not.toHaveProperty('role');expect(mocks.create.mock.calls[1][0].idempotencyKey).toBe(first.idempotencyKey);expect(fields[0].value).toBe('Sample');
});
test('unconfigured mail blocks invitation submission and explains setup',async()=>{
 mocks.list.mockResolvedValue({data:[],emailConfigured:false});await render(Invitations);
 expect(host.textContent).toContain('needs administrator configuration');expect(button('Send invitation').closest('fieldset').disabled).toBe(true);expect(mocks.create).not.toHaveBeenCalled();
});
test('resend and cancellation carry the displayed revision',async()=>{
 mocks.list.mockResolvedValue({emailConfigured:true,data:[{id:'sample',name:'Sample Secretary',state:'expired',revision:4,canResend:true,canRevoke:true}]});mocks.manage.mockResolvedValue({data:{deliveryState:'sent'}});vi.spyOn(window,'confirm').mockReturnValue(true);
 await render(Invitations);await act(async()=>button('Resend invitation').click());expect(mocks.manage).toHaveBeenCalledWith('sample',{action:'resend',expectedRevision:4});await act(async()=>button('Cancel invitation').click());expect(mocks.manage).toHaveBeenCalledWith('sample',{action:'revoke',expectedRevision:4});vi.restoreAllMocks();
});
test('late invitations from a previous doctor cannot appear in the current account',async()=>{
 let finish;mocks.list.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));await render(Invitations);mocks.uid='doctor-b';await render(Invitations);await act(async()=>finish({emailConfigured:true,data:[{id:'old',name:'Previous account private staff'}]}));expect(host.textContent).not.toContain('Previous account private staff');
});
test('activation removes proof from the URL, blocks duplicate submission and clears password after failure',async()=>{
 const invitationId='a'.repeat(64),token='b'.repeat(43);window.history.replaceState(null,'','/staff/activate#invitation='+invitationId+'&token='+token);let finish;mocks.activate.mockImplementation(()=>new Promise((_,reject)=>finish=reject));await render(Activation);expect(window.location.hash).toBe('');expect(localStorage.length).toBe(0);
 await input(host.querySelector('input[type="email"]'),'staff@example.test');await input(host.querySelector('input[type="password"]'),'synthetic-password');await input(host.querySelector('input[type="tel"]'),'0917 555 0101');await submit();await submit();expect(mocks.activate).toHaveBeenCalledOnce();expect(mocks.activate).toHaveBeenCalledWith({email:'staff@example.test',password:'synthetic-password',invitationId,token,phone:'0917 555 0101',passwordSetupCode:'',onPasswordConfigured:expect.any(Function)},'secretary');await act(async()=>finish(new Error('synthetic provider detail')));expect(host.querySelector('input[type="password"]').value).toBe('');expect(host.textContent).not.toContain('synthetic provider detail');
});
test('activation requires a private email link',async()=>{await render(Activation);expect(host.querySelector('form')).toBeNull();expect(host.querySelector('[role="alert"]').textContent).toContain('private link');});

test('a secretary must give a mobile number before activation is sent',async()=>{
 const invitationId='c'.repeat(64),token='d'.repeat(43);window.history.replaceState(null,'','/staff/activate#invitation='+invitationId+'&token='+token);await render(Activation);
 await input(host.querySelector('input[type="email"]'),'staff@example.test');await input(host.querySelector('input[type="password"]'),'synthetic-password');
 await submit();expect(mocks.activate).not.toHaveBeenCalled();expect(host.querySelector('[role="alert"]').textContent).toContain('mobile number');
 await input(host.querySelector('input[type="tel"]'),'123');await submit();expect(mocks.activate).not.toHaveBeenCalled();
});

const labelled=text=>[...host.querySelectorAll('label')].find(node=>node.textContent.startsWith(text))?.querySelector('input');
test('doctor activation lists what to have ready and requires PTR, mobile number and a drawn signature',async()=>{
 const invitationId='e'.repeat(64),token='f'.repeat(43);window.history.replaceState(null,'','/doctor/activate#invitation='+invitationId+'&token='+token);
 mocks.activate.mockResolvedValue({data:{state:'awaiting-approval'}});
 await act(async()=>root.render(h(MemoryRouter,null,h(Activation,{accountKind:'doctor'}))));
 expect(button('Draw signature')).toBeTruthy();
 await input(host.querySelector('input[type="email"]'),'doctor@example.test');await input(host.querySelector('input[type="password"]'),'synthetic-password');
 await input(labelled('Specialty'),'Internal Medicine');await input(labelled('PRC number'),'0012345');
 await submit();expect(mocks.activate).not.toHaveBeenCalled();
 await input(host.querySelector('input[type="tel"]'),'0917 555 0101');await submit();expect(mocks.activate).not.toHaveBeenCalled();
 expect(host.querySelector('[role="alert"]').textContent).toContain('PTR number');
 await input(labelled('PTR number'),'7654321');await submit();expect(mocks.activate).not.toHaveBeenCalled();
 expect(host.querySelector('[role="alert"]').textContent).toContain('Draw your signature');
 const ready=host.querySelector('[aria-label="Before you start"]').textContent;
 for(const item of ['Your PRC number','Your PTR number','Your mobile number','A way to sign on screen'])expect(ready).toContain(item);
});
test('patient activation asks for the date of birth on the clinic record',async()=>{
 const invitationId='1'.repeat(64),token='2'.repeat(43);window.history.replaceState(null,'','/patient/activate#invitation='+invitationId+'&token='+token);
 mocks.activate.mockResolvedValue({});
 await act(async()=>root.render(h(MemoryRouter,null,h(Activation,{accountKind:'patient'}))));
 await input(host.querySelector('input[type="email"]'),'patient@example.test');await input(host.querySelector('input[type="password"]'),'synthetic-password');
 await submit();expect(mocks.activate).not.toHaveBeenCalled();expect(host.querySelector('[role="alert"]').textContent).toContain('date of birth');
 expect(host.querySelector('input[type="tel"]')).toBeNull();
 await input(host.querySelector('input[type="date"]'),'1990-05-01');await submit();
 expect(mocks.activate).toHaveBeenCalledWith(expect.objectContaining({birthDate:'1990-05-01'}),'patient');
});
test('a mistyped birth date can be corrected without reopening the email',async()=>{
 const invitationId='3'.repeat(64),token='4'.repeat(43);window.history.replaceState(null,'','/patient/activate#invitation='+invitationId+'&token='+token);
 mocks.activate.mockRejectedValueOnce({status:400,message:'The date of birth does not match the clinic record. Check it and try again.'}).mockResolvedValueOnce({});
 await act(async()=>root.render(h(MemoryRouter,null,h(Activation,{accountKind:'patient'}))));
 await input(host.querySelector('input[type="email"]'),'patient@example.test');await input(host.querySelector('input[type="password"]'),'synthetic-password');
 await input(host.querySelector('input[type="date"]'),'1990-01-01');await submit();
 expect(host.querySelector('[role="alert"]').textContent).toContain('does not match');
 await input(host.querySelector('input[type="password"]'),'synthetic-password');await input(host.querySelector('input[type="date"]'),'1990-05-01');await submit();
 expect(mocks.activate).toHaveBeenCalledTimes(2);expect(mocks.activate.mock.calls[1][0]).toMatchObject({invitationId,token,birthDate:'1990-05-01'});
});
