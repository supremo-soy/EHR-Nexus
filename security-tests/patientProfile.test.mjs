import {beforeEach,afterEach,expect,test,vi} from 'vitest';
import React,{act,useState} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter} from 'react-router-dom';
const mocks=vi.hoisted(()=>({readAuth:null,account:null,save:vi.fn(),upload:vi.fn(),details:null,loadDetails:vi.fn(),saveDetails:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>mocks.readAuth()}));
vi.mock('../frontend-web/src/components/ui/ToastProvider',()=>({useToast:()=>({addToast:()=>{}})}));
vi.mock('../frontend-web/src/components/notifications/NotificationCenter',()=>({default:()=>null}));
vi.mock('../frontend-web/src/lib/firebase',()=>({auth:{}}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getAccount:async()=>mocks.account,saveAccount:mocks.save,uploadAccountPhoto:mocks.upload,getPatientSettings:mocks.loadDetails,savePatientSettings:mocks.saveDetails}}));
import PatientLayout from '../frontend-web/src/layouts/PatientLayout.jsx';
const Context=React.createContext(null);
const user={uid:'private-patient-key',email:'patient@example.test',displayName:'Sample Patient'};
function Harness(){const [userProfile,setUserProfile]=useState({name:'Sample Patient',phone:'0917 000 0000'});return React.createElement(Context.Provider,{value:{currentUser:user,userRole:'Patient',userProfile,setUserProfile,logout:async()=>{}}},React.createElement(MemoryRouter,{initialEntries:['/patient']},React.createElement(PatientLayout)));}
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.readAuth=()=>React.useContext(Context);mocks.account={name:'Sample Patient',phone:'0917 000 0000',photoDataUrl:'',revision:0,preferences:{theme:'light',textSize:'normal',density:'comfortable',documents:true,appointments:true,system:true,reminders:true}};mocks.save.mockImplementation(async changes=>({account:mocks.account={...mocks.account,...changes,revision:mocks.account.revision+1}}));mocks.upload.mockImplementation(async()=>({account:mocks.account={...mocks.account,photoDataUrl:'data:image/jpeg;base64,/9j/AA==',revision:mocks.account.revision+1}}));vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener:()=>{},removeEventListener:()=>{}}));mocks.details={registeredName:'Registered Patient',dob:'1990-04-12',sexAtBirth:'unknown',address:'',emergencyContact:null,guardianName:'',health:{allergies:['Penicillin'],allergyStatus:'known',chronicConditions:['Recorded condition']},version:'version-one'};mocks.loadDetails.mockImplementation(async()=>mocks.details);mocks.saveDetails.mockImplementation(async changes=>({details:mocks.details={...mocks.details,...changes,version:'version-two'}}));host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();localStorage.clear();vi.unstubAllGlobals();});
const render=()=>act(async()=>root.render(React.createElement(Harness)));
const button=label=>[...document.querySelectorAll('button')].find(node=>node.getAttribute('aria-label')===label||node.textContent.trim()===label);
const click=label=>act(async()=>button(label).click());
async function change(label,value){await act(async()=>{const node=document.querySelector(`[aria-label="${label}"]`);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(node,value);node.dispatchEvent(new Event('input',{bubbles:true}));});}
test('header profile opens the real Settings profile and removes placeholder fields',async()=>{await render();await click('Open my profile');expect(document.querySelector('[role="tab"][aria-selected="true"]').textContent).toBe('Profile');expect(document.querySelector('[role="dialog"]').textContent).toContain('Patient');expect(document.querySelector('[role="dialog"]').textContent).not.toContain('x492');expect(document.querySelector('[role="dialog"]').textContent).not.toContain('private-patient-key');expect(document.querySelector('input[type="email"]')).toBeNull();expect(button('Save profile').disabled).toBe(true);expect([...document.querySelectorAll('[role="tab"]')].map(n=>n.textContent)).not.toContain('Patient details');expect(document.querySelector('[aria-label="Date of birth"]')).toBeTruthy();expect(document.querySelector('[aria-label="Contact name"]')).toBeTruthy();});
test('saving from the header updates the header and persists in the Settings entry',async()=>{await render();await click('Open my profile');await change('Display name','Updated Patient');await change('Contact number','0917 111 2222');await click('Save profile');expect(mocks.save).toHaveBeenCalledWith({name:'Updated Patient',phone:'0917 111 2222',expectedRevision:0});expect(host.querySelector('header').textContent).toContain('Updated Patient');await click('Done');await click('Settings');expect(document.querySelector('[role="tab"][aria-selected="true"]').textContent).toBe('Appearance');await click('Profile');expect(document.querySelector('[aria-label="Display name"]').value).toBe('Updated Patient');expect(document.querySelector('[aria-label="Contact number"]').value).toBe('0917 111 2222');});
test('uploaded photo uses the same shared account state in the header and profile',async()=>{await render();await click('Open my profile');const file=new File(['synthetic image'],'profile.jpg',{type:'image/jpeg'});await act(async()=>{const input=document.querySelector('[aria-label="Profile photo"]');Object.defineProperty(input,'files',{configurable:true,value:[file]});input.dispatchEvent(new Event('change',{bubbles:true}));});expect(mocks.upload).toHaveBeenCalledWith(file,0);expect(host.querySelector('header img[alt="Profile photo"]').getAttribute('src')).toBe(mocks.account.photoDataUrl);expect(document.querySelector('img[alt="Your profile photo"]').getAttribute('src')).toBe(mocks.account.photoDataUrl);});
test('failed save preserves the draft without showing a false success or changing the header',async()=>{await render();await click('Open my profile');await change('Display name','Unsaved Patient');mocks.save.mockRejectedValueOnce(new Error('Account changed. Reload settings.'));await click('Save profile');expect(document.querySelector('[role="alert"]').textContent).toContain('Reload settings');expect(document.querySelector('[aria-label="Display name"]').value).toBe('Unsaved Patient');expect(host.querySelector('header').textContent).toContain('Sample Patient');});

test('patient details remove irrelevant inputs and preserve a read-only health summary',async()=>{
  await render(); await click('Open my profile');
  const dialog=document.querySelector('[role="dialog"]');
  expect(dialog.textContent).toContain('Registered Patient');
  expect(dialog.textContent).toContain('Emergency contact');
  expect(document.querySelector('[aria-label="Date of birth"]').value).toBe('1990-04-12');
  for(const label of ['First Name','Middle Name','Last Name','Suffix Name']) expect(dialog.textContent).not.toContain(label);
  for(const label of ['Civil status','Occupation']) expect(dialog.querySelector(`[aria-label="${label}"]`)).not.toBeNull();
  expect(dialog.querySelector('input[name="allergies"]')).toBeNull();
  expect(dialog.querySelector('details').textContent).toContain('Penicillin');
  expect(dialog.querySelector('details').textContent).toContain('Recorded condition');
  expect(dialog.textContent).not.toContain('private-patient-key');
});

test('patient details save only changed fields with a version and keep the account name separate',async()=>{
  await render();await click('Open my profile');
  expect(button('Save patient details').disabled).toBe(true);
  await change('Contact name','Sample Contact');await change('Contact phone','0900 000 0000');await change('Relationship','Sibling');
  await click('Save patient details');
  expect(mocks.saveDetails).toHaveBeenCalledWith({emergencyContact:{name:'Sample Contact',phone:'0900 000 0000',relationship:'Sibling'},expectedVersion:'version-one'});
  expect(mocks.save).not.toHaveBeenCalled();
  expect(host.querySelector('header').textContent).toContain('Sample Patient');
  expect(button('Save patient details').disabled).toBe(true);
});

test('stale patient details remain in the form on failure and reload fetches the current record',async()=>{
  await render();await click('Open my profile');
  await change('Date of birth','1991-05-06');
  mocks.saveDetails.mockRejectedValueOnce(new Error('Patient details changed. Reload before saving.'));
  await click('Save patient details');
  expect(document.querySelector('[role="alert"]').textContent).toContain('Patient details changed');
  expect(document.querySelector('[aria-label="Date of birth"]').value).toBe('1991-05-06');
  expect(mocks.details.dob).toBe('1990-04-12');
  await click('Reload patient details');
  expect(document.querySelector('[role="alert"]')).toBeNull();
  expect(document.querySelector('[aria-label="Date of birth"]').value).toBe('1990-04-12');
});

test('patient record load failures are actionable and do not show fabricated medical data',async()=>{
  mocks.loadDetails.mockRejectedValueOnce(new Error('Patient record unavailable.'));
  await render();await click('Open my profile');
  expect(document.querySelector('[role="alert"]').textContent).toContain('unavailable');
  expect(document.querySelector('[aria-label="Date of birth"]')).toBeNull();
  await click('Reload patient details');
  expect(document.querySelector('[aria-label="Date of birth"]').value).toBe('1990-04-12');
});

test('unsaved patient details survive switching settings sections',async()=>{
  await render();await click('Open my profile');
  await change('Date of birth','1992-05-06');
  await click('Appearance');await click('Profile');
  expect(document.querySelector('[aria-label="Date of birth"]').value).toBe('1992-05-06');
  expect(mocks.loadDetails).toHaveBeenCalledOnce();
});
