import { afterEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import PdfPreview from '../frontend-web/src/components/ui/PdfPreview.jsx';
import { inAndroidApp } from '../frontend-web/src/utils/appShell.js';

globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const APP_UA = 'Mozilla/5.0 (Linux; Android 16; Pixel) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36 EHRNexusAndroidWeb/1.5.0';
const BROWSER_UA = 'Mozilla/5.0 (Linux; Android 16; Pixel) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36';
let root, host;

function render(element) {
  host = document.createElement('div');
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root.render(element));
}

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  vi.restoreAllMocks();
});

test('only the EHR Nexus Web Android app is detected as the app', () => {
  expect(inAndroidApp(APP_UA)).toBe(true);
  expect(inAndroidApp(BROWSER_UA)).toBe(false);
  expect(inAndroidApp('EHRNexusAndroidWeb')).toBe(false);
  expect(inAndroidApp('')).toBe(false);
  expect(inAndroidApp(undefined)).toBe(false);
});

test('browsers keep the in-page PDF preview', () => {
  render(React.createElement(PdfPreview, { title: 'Original PDF lab report', src: 'blob:https://ehr-nexus.vercel.app/1', className: 'h-48', userAgent: BROWSER_UA }));
  const frame = host.querySelector('iframe');
  expect(frame?.getAttribute('title')).toBe('Original PDF lab report');
  expect(frame?.getAttribute('src')).toBe('blob:https://ehr-nexus.vercel.app/1');
  expect(host.textContent).not.toContain('Open PDF');
});

test('inside the Android app the preview is an Open PDF button that opens the same file', () => {
  const open = vi.spyOn(window, 'open').mockImplementation(() => null);
  render(React.createElement(PdfPreview, { title: 'Selected PDF preview', src: 'blob:https://ehr-nexus.vercel.app/2', userAgent: APP_UA }));
  expect(host.querySelector('iframe')).toBeNull();
  expect(host.querySelector('[role="group"]')?.getAttribute('aria-label')).toBe('Selected PDF preview');
  const button = [...host.querySelectorAll('button')].find(item => item.textContent.includes('Open PDF'));
  expect(button).toBeTruthy();
  act(() => button.click());
  expect(open).toHaveBeenCalledWith('blob:https://ehr-nexus.vercel.app/2', '_blank');
});
