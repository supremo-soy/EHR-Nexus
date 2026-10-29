import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
const mocks = vi.hoisted(() => ({ auth: { currentUser: null }, callback: null, signIn: vi.fn(), signOut: vi.fn(), profile: vi.fn(), register: vi.fn(), toast: vi.fn() }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: mocks.auth }));
vi.mock('firebase/auth', () => ({ onAuthStateChanged: (_auth, callback) => { mocks.callback = callback; return () => {}; }, signOut: mocks.signOut }));
vi.mock('../frontend-web/src/services/sessionAuth', () => ({ signIn: mocks.signIn, recoverPassword: vi.fn() }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getProfile: mocks.profile, registerBrowserSession: mocks.register, endCurrentBrowserSession: async () => ({}) } }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/components/ui/Modal', () => ({ default: () => null }));
import { AuthProvider, useAuth } from '../frontend-web/src/context/AuthContext.jsx';
import Login from '../frontend-web/src/pages/Login.jsx';
let host, root, router, session;
function SessionProbe() { session = useAuth(); return null; }
beforeEach(async () => {
  vi.resetAllMocks(); mocks.auth.currentUser = null;
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  mocks.signOut.mockImplementation(async () => { mocks.auth.currentUser = null; await mocks.callback(null); });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
  router = createMemoryRouter([{ path: '/', element: React.createElement(Login) },
    { path: '/dashboard', element: React.createElement('p', null, 'Doctor dashboard') },
    { path: '/admin', element: React.createElement('p', null, 'Admin dashboard') }], { initialEntries: ['/'] });
  await act(async () => root.render(React.createElement(AuthProvider, null,
    React.createElement(SessionProbe), React.createElement(RouterProvider, { router }))));
  await act(async () => mocks.callback(null));
});
afterEach(async () => { await act(async () => root.unmount()); router.dispose(); host.remove(); });
const fill = async (selector, value) => act(async () => {
  const input = host.querySelector(selector);
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value);
  input.dispatchEvent(new Event('input', { bubbles: true }));
});
const submit = async () => act(async () => host.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));

test('redesigned form submits credentials and navigates only after role verification', async () => {
  mocks.signIn.mockResolvedValue({}); mocks.profile.mockResolvedValue({ role: 'Doctor' });
  await fill('#login-email', 'demo@example.test'); await fill('#login-password', 'synthetic-password');
  await submit();
  expect(mocks.signIn).toHaveBeenCalledWith('demo@example.test', 'synthetic-password', false);
  expect(mocks.profile).not.toHaveBeenCalled(); expect(router.state.location.pathname).toBe('/');
  await act(async () => { mocks.auth.currentUser = { uid: 'doctor' }; await mocks.callback(mocks.auth.currentUser); });
  expect(mocks.profile).toHaveBeenCalledOnce(); expect(router.state.location.pathname).toBe('/dashboard');
});
test('credential rejection stays on the form and permits retry', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  mocks.signIn.mockRejectedValue({ code: 'auth/invalid-credential' });
  await fill('#login-email', 'demo@example.test'); await fill('#login-password', 'synthetic-password');
  await submit();
  expect(host.querySelector('[role="status"]').textContent).toContain('Invalid email or password');
  expect(host.querySelector('[type="submit"]').disabled).toBe(false);
  expect(mocks.profile).not.toHaveBeenCalled(); expect(router.state.location.pathname).toBe('/');
  vi.restoreAllMocks();
});
test('backend connection failure survives auth-driven form remount and signs out', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  mocks.profile.mockRejectedValue(Object.assign(new Error('Failed to fetch'), { status: 0 }));
  await act(async () => { mocks.auth.currentUser = { uid: 'synthetic-user' }; await mocks.callback(mocks.auth.currentUser); });
  expect(mocks.signOut).toHaveBeenCalledOnce(); expect(session.currentUser).toBeNull();
  expect(host.querySelector('[role="status"]').textContent).toContain('Start the system with START_NEXUS.bat');
  expect(router.state.location.pathname).toBe('/');
  await act(async () => session.login('demo@example.test', 'synthetic-password', false));
  expect(session.signInError).toBe('');
  vi.restoreAllMocks();
});

test('an old health worker profile is signed out before receiving a portal session', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  mocks.profile.mockResolvedValue({role:'Healthcare Worker'});
  await act(async () => {mocks.auth.currentUser={uid:'retired-role-user'}; await mocks.callback(mocks.auth.currentUser);});
  expect(mocks.signOut).toHaveBeenCalledOnce();
  expect(session.currentUser).toBeNull();
  expect(session.userRole).toBeNull();
  expect(router.state.location.pathname).toBe('/');
  vi.restoreAllMocks();
});


test('admin login waits for session registration before its only profile read', async () => {
  let finish;
  mocks.register.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  mocks.profile.mockResolvedValue({ role: 'Administrator' });
  mocks.signIn.mockResolvedValue({});
  await fill('#login-email', 'admin@example.test'); await fill('#login-password', 'synthetic-password');
  await submit();
  expect(mocks.profile).not.toHaveBeenCalled();
  let bootstrap;
  await act(async () => { mocks.auth.currentUser = { uid: 'admin' }; bootstrap = mocks.callback(mocks.auth.currentUser); });
  expect(mocks.profile).not.toHaveBeenCalled();
  expect(router.state.location.pathname).toBe('/');
  await act(async () => { finish({}); await bootstrap; });
  expect(mocks.profile).toHaveBeenCalledOnce();
  expect(router.state.location.pathname).toBe('/admin');
});
