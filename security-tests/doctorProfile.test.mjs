import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter } from 'react-router-dom';
const mocks=vi.hoisted(()=>({auth:null,account:null,professional:null,read:vi.fn(),save:vi.fn(),accountSave:vi.fn(),uid:'private-doctor-a',role:'Doctor'}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>mocks.auth()}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:()=>{}})}));
vi.mock('../frontend-web/src/components/notifications/NotificationCenter',()=>({default:()=>null}));
vi.mock('../frontend-web/src/lib/firebase',()=>({auth:{}}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getPatients:async()=>[],getAccount:async()=>mocks.account,saveAccount:mocks.accountSave,getDoctorSettings:mocks.read,saveDoctorSettings:mocks.save,getClinicDetails:async()=>[],saveClinicDetails:async()=>[]}}));
vi.mock('../frontend-web/src/components/SignaturePad',()=>({default:({onSave,onCancel})=>React.createElement('div',null,
  React.createElement('button',{type:'button',onClick:()=>onSave('data:image/png;base64,AAAA')},'Use synthetic signature'),React.createElement('button',{type:'button',onClick:onCancel},'Cancel signature editor'))}));
import DashboardLayout from '../frontend-web/src/layouts/DashboardLayout.jsx';
const Context=React.createContext(null);
function Harness(){const [userProfile,setUserProfile]=useState({name:'Sample Doctor',specialty:'Recorded specialty'});return React.createElement(Context.Provider,{value:{currentUser:{uid:mocks.uid,email:'doctor@example.test'},userRole:mocks.role,userProfile,setUserProfile,logout:async()=>{}}},React.createElement(MemoryRouter,{initialEntries:['/dashboard']},React.createElement(DashboardLayout)));}
let host,root;
beforeEach(()=>{
  globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.uid='private-doctor-a';mocks.role='Doctor';mocks.auth=()=>React.useContext(Context);
  mocks.account={name:'Sample Doctor',phone:'',photoDataUrl:'',revision:0,preferences:{theme:'light',textSize:'normal',density:'comfortable',documents:true,appointments:true,system:true,reminders:true}};
  mocks.professional={specialty:'Recorded specialty',license:'',extension:'',prcNumber:'Recorded PRC',ptrNumber:'',signatureUrl:'',affiliations:[],version:'v1'};
  mocks.read.mockImplementation(async()=>mocks.professional);
  mocks.save.mockImplementation(async patch=>({details:mocks.professional={...mocks.professional,...patch,version:'v2'}}));
  mocks.accountSave.mockImplementation(async changes=>({account:mocks.account={...mocks.account,...changes,revision:mocks.account.revision+1}}));
  vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener:()=>{},removeEventListener:()=>{}}));
  host=document.createElement('div');document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();localStorage.clear();vi.unstubAllGlobals();});
const render=()=>act(async()=>root.render(React.createElement(Harness)));
const button=name=>[...document.querySelectorAll('button')].find(node=>node.getAttribute('aria-label')===name||node.textContent.trim()===name);
const click=name=>act(async()=>button(name).click());
async function change(label,value){await act(async()=>{const node=document.querySelector('[aria-label="'+label+'"]');const proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});}
test('doctor Settings Profile has account, registration and signature; affiliations live in the Clinic tab',async()=>{
  await render();await click('Open my profile');const dialog=document.querySelector('[role="dialog"]');
  expect(document.querySelector('[role="tab"][aria-selected="true"]').textContent).toBe('Profile');
  for(const text of ['Your profile','Professional profile','Document signature'])expect(dialog.textContent).toContain(text);
  expect(dialog.textContent).not.toContain('Clinic & hospital affiliations');
  await click('Clinic');for(const text of ['Clinic details','Practice locations','Clinic & hospital affiliations'])expect(dialog.textContent).toContain(text);
  for(const text of ['Doctor Profile','Profile & signature','private-doctor-a','MD-49281','x102'])expect(dialog.textContent).not.toContain(text);
  expect(document.querySelector('[aria-label="License / registration"]').value).toBe('');expect(button('Save professional details').disabled).toBe(true);
});
test('professional changes save only changed fields, preserve common profile data and update the header specialty',async()=>{
  await render();await click('Open my profile');await change('Specialty','Updated specialty');await click('Save professional details');
  expect(mocks.save).toHaveBeenCalledWith({specialty:'Updated specialty',expectedVersion:'v1'});
  expect(host.querySelector('header').textContent).toContain('Updated specialty');expect(mocks.accountSave).not.toHaveBeenCalled();
});
test('account name edits and professional details use the same Settings view without fake email editing',async()=>{
  await render();await click('Open my profile');await change('Display name','Updated Doctor');await click('Save profile');
  expect(host.querySelector('header').textContent).toContain('Updated Doctor');expect(mocks.accountSave).toHaveBeenCalledWith({name:'Updated Doctor',phone:'',expectedRevision:0});
  expect(document.querySelector('input[type="email"]')).toBeNull();await click('Done');await click('Settings');await click('Profile');
  expect(document.querySelector('[aria-label="Display name"]').value).toBe('Updated Doctor');expect(document.querySelector('[aria-label="Specialty"]').value).toBe('Recorded specialty');
});
test('professional drafts persist while browsing other settings tabs',async()=>{
  await render();await click('Open my profile');await change('Clinic extension','x305');await click('Appearance');await click('Profile');
  expect(document.querySelector('[aria-label="Clinic extension"]').value).toBe('x305');expect(mocks.read).toHaveBeenCalledTimes(1);
});
test('signature edits are staged until professional save and cancel does not change the signature',async()=>{
  await render();await click('Open my profile');await click('Add signature');await click('Cancel signature editor');expect(mocks.save).not.toHaveBeenCalled();
  await click('Add signature');await click('Use synthetic signature');expect(mocks.save).not.toHaveBeenCalled();expect(document.querySelector('img[alt="Your document signature"]')).not.toBeNull();
  await click('Save professional details');expect(mocks.save).toHaveBeenCalledWith({signatureUrl:'data:image/png;base64,AAAA',expectedVersion:'v1'});
});
test('affiliations start with no invented hours, validate times, and can be removed',async()=>{
  await render();await click('Open my profile');await click('Clinic');await click('Add affiliation');expect(document.querySelector('[aria-label="Affiliation start 1"]').value).toBe('');
  await change('Affiliation name 1','Sample Clinic');await change('Affiliation start 1','17:00');await change('Affiliation end 1','09:00');await click('Save practice locations');
  expect(document.querySelector('[role="alert"]').textContent).toContain('start time before');expect(mocks.save).not.toHaveBeenCalled();
  await change('Affiliation start 1','09:00');await change('Affiliation end 1','17:00');await click('Save practice locations');expect(mocks.save.mock.calls[0][0].affiliations[0]).toMatchObject({name:'Sample Clinic',startTime:'09:00',endTime:'17:00'});
  await click('Remove affiliation 1');await click('Save practice locations');expect(mocks.save.mock.calls[1][0].affiliations).toEqual([]);
});
test('professional save errors preserve drafts and require reload before overwriting a conflict',async()=>{
  await render();await click('Open my profile');await change('PRC number','Unsaved value');mocks.save.mockRejectedValueOnce(new Error('Professional details changed. Reload before saving.'));await click('Save professional details');
  expect(document.querySelector('[role="alert"]').textContent).toContain('Reload before saving');expect(document.querySelector('[aria-label="PRC number"]').value).toBe('Unsaved value');
});
test('non-doctor profiles never load or show doctor-specific controls',async()=>{
  mocks.role='Secretary';await render();await click('Open my profile');expect(document.querySelector('[role="dialog"]').textContent).not.toContain('Professional profile');expect(mocks.read).not.toHaveBeenCalled();
});
