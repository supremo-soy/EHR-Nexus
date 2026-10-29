import { beforeEach,afterEach,expect,test,vi } from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import SignaturePad from '../frontend-web/src/components/SignaturePad.jsx';
let host,root,save;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;save=vi.fn();vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue({getImageData:()=>({data:new Uint8ClampedArray(4)}),clearRect:()=>{}});host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.restoreAllMocks();});
const render=()=>act(async()=>root.render(React.createElement(SignaturePad,{onSave:save,existingUrl:'data:image/png;base64,AAAA',onCancel:()=>{},saveLabel:'Use signature'})));
const click=name=>act(async()=>[...host.querySelectorAll('button')].find(n=>n.textContent.trim()===name).click());
test('blank drawing shows an inline error and never stages a signature',async()=>{await render();await click('Use signature');expect(host.querySelector('[role="alert"]').textContent).toContain('draw your signature');expect(save).not.toHaveBeenCalled();});
test('existing signature is preserved when no new upload is chosen, and oversized images are rejected',async()=>{
  await render();await click('Upload Image');await click('Use signature');expect(save).not.toHaveBeenCalled();
  expect(host.querySelector('[role="alert"]').textContent).toContain('select a new signature image');
  const file=new File(['test'],'sample.png',{type:'image/png'});Object.defineProperty(file,'size',{value:3*1024*1024});
  await act(async()=>{const input=host.querySelector('[aria-label="Signature image"]');Object.defineProperty(input,'files',{value:[file]});input.dispatchEvent(new Event('change',{bubbles:true}));});
  expect(host.querySelector('[role="alert"]').textContent).toContain('2 MB or smaller');expect(save).not.toHaveBeenCalled();
});
