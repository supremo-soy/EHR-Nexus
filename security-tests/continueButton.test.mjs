// @vitest-environment jsdom
import { afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import ContinueButton from '../frontend-web/src/components/workspace/ContinueButton';

let host, root;
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const render = async props => { globalThis.IS_REACT_ACT_ENVIRONMENT = true; host = document.createElement('div'); document.body.append(host); root = createRoot(host);
  await act(async () => root.render(React.createElement(ContinueButton, { label: 'Continue to AI Support', busyLabel: 'Saving, then opening AI…', ...props }))); };

test('the continue button says what is happening while it saves and moves on', async () => {
  const onClick = vi.fn();
  await render({ busy: false, disabled: false, onClick });
  const button = host.querySelector('button');
  expect(button.textContent).toBe('Continue to AI Support'); expect(button.getAttribute('aria-busy')).toBeNull();
  await act(async () => button.click()); expect(onClick).toHaveBeenCalledTimes(1);
  await act(async () => root.render(React.createElement(ContinueButton, { label: 'Continue to AI Support', busyLabel: 'Saving, then opening AI…', busy: true, disabled: true, onClick })));
  expect(button.textContent).toBe('Saving, then opening AI…'); expect(button.getAttribute('aria-busy')).toBe('true');
  expect(host.querySelector('.animate-spin')).not.toBeNull(); expect(button.disabled).toBe(true);
});
