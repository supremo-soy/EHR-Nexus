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
test('failed verification blocks stale import',async()=>{
  await render();mocks.visitIntake.mockRejectedValue(new Error('Unavailable'));
  await act(async()=>button().click());expect(onUse).not.toHaveBeenCalled();expect(button()).toBeUndefined();
});
test('corrected measurements need review before import',async()=>{
  await render();mocks.visitIntake.mockResolvedValue({...initial,revision:2,values:{hr:'74'}});
  await act(async()=>button().click());expect(onUse).not.toHaveBeenCalled();expect(host.textContent).toContain('74');
  await act(async()=>button().click());expect(onUse).toHaveBeenCalledWith({hr:'74'});
});
