import { afterEach, beforeEach, expect, test } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import AiNotice from '../frontend-web/src/components/ui/AiNotice.jsx';
import { AI_NOTICES, AI_PRINCIPLES } from '../frontend-web/src/utils/aiNotices.js';
let host, root;
beforeEach(() => { globalThis.IS_REACT_ACT_ENVIRONMENT = true; host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const show = kind => act(async () => root.render(React.createElement(AiNotice, { kind })));

test('each AI feature states how it can be wrong and what the user must do', async () => {
  for (const kind of ['ocr', 'diagnosis', 'interactions']) {
    await show(kind);
    expect(host.querySelector('aside').getAttribute('aria-label')).toBe(AI_NOTICES[kind].title);
    expect(host.textContent).toContain('How EHR Nexus uses AI');
  }
  await show('ocr'); expect(host.textContent).toMatch(/misread/);
  await show('diagnosis'); expect(host.textContent).toContain('not a diagnosis'); expect(host.textContent).toContain('The diagnosis is your decision');
  await show('interactions'); expect(host.textContent).toContain('no alert does not mean safe');
});
test('the patient notice is plain language and discloses automatic verification honestly', async () => {
  await show('patientUpload');
  expect(host.textContent).toContain('automatic reading (OCR)');
  expect(host.textContent).toContain('two separate readings agree');
  expect(host.textContent).not.toContain('How EHR Nexus uses AI');
});
test('the AI statement names the automatic-verification exception and keeps data on the clinic server', () => {
  const text = AI_PRINCIPLES.map(([title, body]) => `${title}: ${body}`).join(' ');
  expect(text).toContain('Verified automatically');
  expect(text).toContain('No patient data is sent to outside AI companies');
  expect(AI_PRINCIPLES).toHaveLength(7);
});
test('an unknown kind renders nothing', async () => { await show('nope'); expect(host.textContent).toBe(''); });
