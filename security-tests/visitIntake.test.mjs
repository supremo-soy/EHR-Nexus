import {afterEach, beforeEach, expect, test, vi} from 'vitest';
import React, {act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
const mocks=vi.hoisted(()=>({visitIntake:vi.fn()}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:mocks}));
import VisitIntake from '../frontend-web/src/components/appointments/VisitIntake';
const initial={appointmentId:'a',patientId:'p',revision:1,values:{hr:'72'}};
let root,host,onUse;
beforeEach(()=>{
  globalThis.React=React; globalThis.IS_REACT_ACT_ENVIRONMENT=true;
  host=document.createElement('div');root=createRoot(host);onUse=vi.fn();
  mocks.visitIntake.mockReset().mockResolvedValue(initial);
});
afterEach(async()=>{await act(async()=>root.unmount());});
const render=()=>act(async()=>root.render(React.createElement(VisitIntake,{id:'a',patientId:'p',onUse})));
const button=()=>[...host.querySelectorAll('button')].find(b=>b.textContent.startsWith('Use intake'));
test('another patient cannot supply readings',async()=>{
  mocks.visitIntake.mockResolvedValue({...initial,patientId:'other'});
  await render();expect(button()).toBeUndefined();expect(host.textContent).toContain('does not match');
});
test('verified intake automatically populates the chart',async()=>{
  await render();expect(onUse).toHaveBeenCalledWith({hr:'72'});expect(button()).toBeUndefined();
});
test('front desk intake uses a decimal temperature field and caps the background length', async () => {
  mocks.visitIntake.mockResolvedValue({...initial, background: {}, values: {temp:'36.7'}});
  await act(async()=>root.render(React.createElement(VisitIntake,{id:'a',edit:true,onClose:vi.fn()})));
  expect(host.querySelector('input[inputmode="decimal"]').value).toBe('36.7');
  expect(host.querySelector('textarea').maxLength).toBe(500);
});

test('unavailable intake leaves the chart alone',async()=>{
  mocks.visitIntake.mockRejectedValue(new Error('Unavailable'));
  await render();expect(onUse).not.toHaveBeenCalled();
});

test('a typing error shows its message without a reload button; a failed load offers one', async () => {
  mocks.visitIntake.mockResolvedValue({...initial, background: {}, values: {temp:'99'}});
  await act(async()=>root.render(React.createElement(VisitIntake,{id:'a',edit:true,onClose:vi.fn()})));
  await act(async()=>host.querySelector('form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})));
  expect(host.querySelector('[role="alert"]').textContent).toContain('Temperature');
  expect(host.textContent).not.toContain('Reload saved intake');
  await act(async()=>root.unmount()); root=createRoot(host);
  mocks.visitIntake.mockRejectedValue(new Error('Unavailable'));
  await render(); expect(host.textContent).toContain('Reload saved intake');
});
