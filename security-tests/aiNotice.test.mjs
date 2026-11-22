import { afterEach, beforeEach, expect, test } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import AiNotice from '../frontend-web/src/components/ui/AiNotice.jsx';
let host, root;
beforeEach(() => { globalThis.IS_REACT_ACT_ENVIRONMENT = true; host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const show = kind => act(async () => root.render(React.createElement(AiNotice, { kind })));

test('each AI feature shows a short line saying it can make mistakes', async () => {
  for (const [kind, words] of [['ocr', 'Automatic reading can make mistakes'], ['diagnosis', 'AI suggestions can make mistakes'],
    ['interactions', 'Safety checks can miss things'], ['patientUpload', 'Automatic reading can make mistakes']]) {
    await show(kind);
    expect(host.querySelector('[role="note"]').textContent).toContain(words);
  }
});
test('an unknown kind renders nothing', async () => { await show('nope'); expect(host.textContent).toBe(''); });
