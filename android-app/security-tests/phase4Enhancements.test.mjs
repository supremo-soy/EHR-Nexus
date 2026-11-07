import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act,useState} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {ToastProvider,useToast} from '../frontend-web/src/components/ui/ToastProvider';
import Modal from '../frontend-web/src/components/ui/Modal';
import {MemoryRouter,useLocation,useNavigate} from 'react-router-dom';
import Breadcrumbs from '../frontend-web/src/components/ui/Breadcrumbs';
import RouteAccessibility from '../frontend-web/src/components/ui/RouteAccessibility';
let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.useRealTimers();vi.restoreAllMocks();});
function Surface(){const {addToast}=useToast(),[open,setOpen]=useState(false);return React.createElement(React.Fragment,null,
 React.createElement('button',{onClick:()=>addToast('Change unconfirmed. Keep entered information and refresh status.','error')},'Failed save'),
 React.createElement('button',{onClick:()=>addToast('Saved source confirmed.','success')},'Saved'),
 React.createElement('button',{onClick:()=>setOpen(true)},'Open review'),
 React.createElement(Modal,{isOpen:open,onClose:()=>setOpen(false),title:'Review'},React.createElement('input',{'aria-label':'Review reason'})));
}
const render=()=>act(async()=>root.render(React.createElement(ToastProvider,null,React.createElement(Surface))));
const click=text=>act(async()=>[...host.querySelectorAll('button')].find(b=>b.textContent===text).click());
test('failed changes remain readable after the success-toast deadline and announce assertively',async()=>{
 vi.useFakeTimers();await render();await click('Failed save');await act(async()=>vi.advanceTimersByTime(15000));
 expect(document.querySelector('[data-live-region] [role="alert"]').textContent).toContain('Change unconfirmed');
 expect(host.textContent).toContain('Keep entered information');
 await act(async()=>host.querySelector('[aria-label="Dismiss notification"]').click());expect(document.querySelector('[data-live-region] [role="alert"]').textContent).toBe('');
});
test('global announcements stay accessible while the review dialog makes the page inert',async()=>{
 await render();await click('Failed save');await click('Open review');
 expect(host.getAttribute('aria-hidden')).toBe('true');
 expect(document.querySelector('[data-live-region]').closest('[aria-hidden="true"]')).toBeNull();
 expect(document.querySelector('[data-live-region]').inert).not.toBe(true);
 expect(document.activeElement.getAttribute('aria-label')).toBe('Review reason');
});
test('focused success notifications are not removed while the user reads or dismisses them',async()=>{
 vi.useFakeTimers();await render();await click('Saved');
 await act(async()=>host.querySelector('[aria-label="Dismiss notification"]').focus());
 await act(async()=>vi.advanceTimersByTime(15000));expect(host.textContent).toContain('Saved source confirmed.');
});

test('workspace breadcrumbs return to the current patient and preserve the encounter context',async()=>{
 function Screen(){const location=useLocation();return React.createElement(React.Fragment,null,React.createElement(Breadcrumbs),React.createElement('output',null,location.pathname+location.search));}
 await act(async()=>root.render(React.createElement(MemoryRouter,{initialEntries:['/workspace/synthetic-patient/summary?encounter=synthetic-visit']},React.createElement(Screen))));
 expect(host.querySelector('a[aria-label="Home"]')).not.toBeNull();
 expect(host.querySelector('[aria-current="page"]').textContent).toBe('Summary');
 const workspace=[...host.querySelectorAll('a')].find(a=>a.textContent==='Patient Workspace');
 await act(async()=>workspace.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,button:0})));
 expect(host.querySelector('output').textContent).toBe('/workspace/synthetic-patient/overview?encounter=synthetic-visit');
 expect(host.querySelector('nav').textContent).not.toContain('synthetic-patient');
});

test('route navigation announces and focuses the new heading without moving focus during form edits',async()=>{
 vi.spyOn(HTMLElement.prototype,'getClientRects').mockReturnValue([{}]);
 function Screen(){const location=useLocation(),navigate=useNavigate();return React.createElement(React.Fragment,null,React.createElement(RouteAccessibility),React.createElement('main',{id:'main-content',tabIndex:-1},React.createElement('h1',null,location.pathname==='/first'?'Patient overview':'Clinical notes'),React.createElement('button',{onClick:()=>navigate('/second')},'Next'),React.createElement('input',{'aria-label':'Notes'})));}
 await act(async()=>root.render(React.createElement(MemoryRouter,{initialEntries:['/first']},React.createElement(Screen))));
 await click('Next');expect(document.activeElement).toBe(host.querySelector('h1'));
 expect(document.title).toBe('Clinical notes · EHR Nexus');expect(host.querySelector('[role="status"]').textContent).toContain('Clinical notes');
 const input=host.querySelector('input');input.focus();await act(async()=>input.dispatchEvent(new Event('input',{bubbles:true})));
 expect(document.activeElement).toBe(input);
});
