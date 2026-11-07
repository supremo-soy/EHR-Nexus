import {test,expect,vi} from 'vitest';
const state=vi.hoisted(()=>({fail:false}));
vi.mock('dompurify',()=>({default:{sanitize:input=>{if(state.fail)throw new Error('synthetic failure');return input.replace(/<script.*?<\/script>/g,'');}}}));
import {sanitizeHtml} from '../frontend-web/src/utils/sanitize';
test('sanitizer failure renders text rather than trusting a partial regex cleanup',()=>{
 state.fail=true;const dirty='<iframe srcdoc="&lt;script&gt;attack()&lt;/script&gt;"></iframe><img src=x onerror=attack()>';
 const safe=sanitizeHtml(dirty),host=document.createElement('div');host.innerHTML=safe;
 expect(host.querySelector('iframe,img,script')).toBeNull();expect(host.textContent).toBe(dirty);
});
test('available sanitizer output remains authoritative',()=>{state.fail=false;expect(sanitizeHtml('<p>safe</p><script>attack()</script>')).toBe('<p>safe</p>');});
