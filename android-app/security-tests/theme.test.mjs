import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { readFileSync } from 'node:fs';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { initializeTheme, useTheme } from '../frontend-web/src/hooks/useTheme.js';
let host, root, media;
function Control({ label }) { const { isDarkMode, toggleDarkMode } = useTheme(); return React.createElement('button', { onClick: toggleDarkMode }, `${label}: ${isDarkMode ? 'dark' : 'light'}`); }
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; localStorage.clear(); document.documentElement.classList.remove('dark');
  media = { matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }; vi.stubGlobal('matchMedia', () => media);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); localStorage.clear(); document.documentElement.classList.remove('dark'); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
test('theme preference initializes before rendering and explicit light overrides system dark', () => {
  media.matches = true; initializeTheme(); expect(document.documentElement.classList.contains('dark')).toBe(true);
  localStorage.setItem('theme', 'light'); initializeTheme(); expect(document.documentElement.classList.contains('dark')).toBe(false);
  localStorage.setItem('theme', 'dark'); initializeTheme(); expect(document.documentElement.classList.contains('dark')).toBe(true);
});
test('portal and workspace theme controls stay synchronized and persist across remounts', async () => {
  initializeTheme();
  await act(async () => root.render(React.createElement(React.Fragment, {}, React.createElement(Control, { label: 'Portal' }), React.createElement(Control, { label: 'Workspace' }))));
  await act(async () => host.querySelector('button').click());
  expect(host.textContent).toContain('Portal: dark'); expect(host.textContent).toContain('Workspace: dark'); expect(localStorage.getItem('theme')).toBe('dark');
  await act(async () => root.render(React.createElement(Control, { label: 'Another portal' })));
  expect(host.textContent).toBe('Another portal: dark');
  await act(async () => host.querySelector('button').click()); expect(localStorage.getItem('theme')).toBe('light');
});
test('another tab changing theme updates visible controls', async () => {
  initializeTheme(); await act(async () => root.render(React.createElement(Control, { label: 'Portal' })));
  await act(async () => { localStorage.setItem('theme', 'dark'); window.dispatchEvent(new StorageEvent('storage', { key: 'theme', newValue: 'dark' })); });
  expect(host.textContent).toBe('Portal: dark');
});
test('theme still works when browser storage is unavailable', async () => {
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Storage blocked'); });
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Storage blocked'); });
  expect(() => initializeTheme()).not.toThrow(); await act(async () => root.render(React.createElement(Control, { label: 'Portal' })));
  await act(async () => host.querySelector('button').click()); expect(host.textContent).toBe('Portal: dark');
});
test('shared dark text palette meets normal-text contrast on card and raised surfaces', () => {
  const css = readFileSync('../frontend-web/src/styles/dark-theme.css', 'utf8');
  const color = key => css.match(new RegExp(`--night-${key}:\\s*(#[0-9a-f]{6})`))[1];
  const luminance = hex => {
    const channels = hex.slice(1).match(/../g).map(value => parseInt(value, 16) / 255).map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
    return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
  };
  for (const background of ['canvas', 'surface', 'raised', 'input']) for (const foreground of ['heading', 'text', 'muted', 'subtle']) {
    const ratio = (luminance(color(foreground)) + 0.05) / (luminance(color(background)) + 0.05);
    expect(ratio, `${foreground} on ${background}`).toBeGreaterThanOrEqual(4.5);
  }
});
