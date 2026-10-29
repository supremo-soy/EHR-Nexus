import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act, useEffect, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router-dom';
import PageRecovery from '../frontend-web/src/components/ui/PageRecovery.jsx';
import RouteErrorBoundary from '../frontend-web/src/components/ui/RouteErrorBoundary.jsx';
import AppErrorBoundary from '../frontend-web/src/components/ui/AppErrorBoundary.jsx';
import { isModuleLoadError } from '../frontend-web/src/utils/pageRecovery.js';
let host, root;
const moduleError = new TypeError('Failed to fetch dynamically imported module: http://localhost:5173/src/pages/workspace/WorkspaceOverview.jsx');
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });
const render = (component, props = {}) => act(async () => root.render(React.createElement(component, props)));
const button = text => [...host.querySelectorAll('button')].find(b => b.textContent.trim() === text);
const click = element => act(async () => element.click());

test('recognizes browser module errors and keeps private errors out of recovery text', async () => {
  for (const message of [moduleError.message, 'error loading dynamically imported module', 'Importing a module script failed.', 'Loading chunk 25 failed.', 'Unable to preload CSS']) expect(isModuleLoadError(new Error(message))).toBe(true);
  expect(isModuleLoadError(new Error('Synthetic rendering failure'))).toBe(false);
  await render(PageRecovery, { error: new Error('Synthetic private chart text') });
  expect(host.textContent).not.toContain('Synthetic private chart text');
  await render(PageRecovery, { error: moduleError });
  expect(host.textContent).not.toContain('WorkspaceOverview.jsx'); expect(host.textContent).not.toContain('localhost:5173');
});

test('module recovery never reloads automatically and reload is explicitly requested', async () => {
  const reload = vi.fn(); await render(PageRecovery, { error: moduleError, onReload: reload });
  expect(reload).not.toHaveBeenCalled(); expect(host.textContent).toContain("This page couldn't load");
  await click(button('Reload page')); expect(reload).toHaveBeenCalledOnce();
});

test('unsaved draft failures or stale saves prevent reload and allow a safe retry', async () => {
  const reload = vi.fn(), save = vi.fn().mockRejectedValueOnce(new Error('Synthetic save outage')).mockResolvedValueOnce({ isCurrent: false }).mockResolvedValueOnce({ isCurrent: true });
  await render(PageRecovery, { error: moduleError, hasUnsavedEdits: true, canSave: true, saveDraft: save, onReload: reload, onReturn: vi.fn() });
  expect(button('Reload page')).toBeUndefined(); expect(save).not.toHaveBeenCalled();
  await click(button('Save draft and reload')); expect(host.textContent).toContain('Synthetic save outage'); expect(reload).not.toHaveBeenCalled();
  await click(button('Save draft and reload')); expect(host.textContent).toContain('New edits arrived'); expect(reload).not.toHaveBeenCalled();
  await click(button('Save draft and reload')); expect(reload).toHaveBeenCalledOnce();
});

test('blocked drafts cannot be overwritten while return stays available', async () => {
  const save = vi.fn(), back = vi.fn();
  await render(PageRecovery, { error: moduleError, hasUnsavedEdits: true, canSave: false, saveDraft: save, onReturn: back, returnLabel: 'Return to clinical notes' });
  expect(button('Save draft and reload').disabled).toBe(true); await click(button('Return to clinical notes')); expect(back).toHaveBeenCalledOnce(); expect(save).not.toHaveBeenCalled();
});

test('a workspace leaf failure retains the parent draft and returns within the same encounter', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  const unmount = vi.fn(), reload = vi.fn();
  function Parent() {
    const [text] = useState('Synthetic private draft'); useEffect(() => () => unmount(), []);
    return React.createElement('div', {}, React.createElement('input', { 'aria-label': 'Draft retained', value: text, readOnly: true }),
      React.createElement(Outlet, { context: { patient: { id: 'p' }, draft: { dirty: true, ready: true, saveDraft: vi.fn() } } }));
  }
  function Broken() { throw moduleError; }
  const router = createMemoryRouter([{ path: '/workspace/:patientId', element: React.createElement(Parent), children: [
    { path: 'overview', element: React.createElement(Broken), errorElement: React.createElement(RouteErrorBoundary, { onReload: reload }) },
    { path: 'consultation', element: React.createElement('p', {}, 'Clinical notes ready') }
  ] }], { initialEntries: ['/workspace/p/overview?appointmentId=a'] });
  await act(async () => root.render(React.createElement(RouterProvider, { router })));
  expect(host.querySelector('[aria-label="Draft retained"]').value).toBe('Synthetic private draft');
  expect(unmount).not.toHaveBeenCalled(); expect(button('Save draft and reload')).not.toBeUndefined(); expect(reload).not.toHaveBeenCalled();
  await click(button('Return to clinical notes')); expect(router.state.location.pathname).toBe('/workspace/p/consultation'); expect(router.state.location.search).toBe('?appointmentId=a');
  expect(host.textContent).toContain('Clinical notes ready'); expect(unmount).not.toHaveBeenCalled();
});

test('root React failures use friendly recovery instead of developer exception text', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  function Broken() { throw new Error('Synthetic private exception'); }
  const reload = vi.fn();
  await act(async () => root.render(React.createElement(AppErrorBoundary, { onReload: reload }, React.createElement(Broken))));
  expect(host.textContent).toContain('This page is temporarily unavailable'); expect(host.textContent).not.toContain('Synthetic private exception'); expect(reload).not.toHaveBeenCalled();
});

test('unknown addresses have a readable not-found state', async () => {
  await render(PageRecovery, { error: { status: 404, message: 'Synthetic internal route detail' } });
  expect(host.textContent).toContain('Page not found'); expect(host.textContent).not.toContain('Synthetic internal route detail'); expect(host.querySelector('a').getAttribute('href')).toBe('/');
});
