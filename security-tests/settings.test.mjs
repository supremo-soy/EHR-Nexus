import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act, useState } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
import PortalSettingsModal from '../frontend-web/src/components/settings/PortalSettingsModal.jsx';
import DashboardLayout from '../frontend-web/src/layouts/DashboardLayout.jsx';
import AdminLayout from '../frontend-web/src/layouts/AdminLayout.jsx';
import { useTheme } from '../frontend-web/src/hooks/useTheme.js';
const mocks = vi.hoisted(() => ({ role: 'Doctor', user: { uid: 'private-account-key', displayName: 'Sample User', email: 'sample@example.test' }, patients: vi.fn(), profile: vi.fn(), toast: vi.fn(), applyPolicy: vi.fn(), save: vi.fn(), account: { name: 'Sample User', phone: '', revision: 0, preferences: {theme:'system',textSize:'normal',density:'comfortable',documents:true,appointments:true,system:true,reminders:true} } }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ userRole: mocks.role, currentUser: mocks.user, userProfile: { name: 'Sample User' }, applySessionPolicy:mocks.applyPolicy, logout: async () => {} }) }));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
vi.mock('../frontend-web/src/components/notifications/NotificationCenter', () => ({ default: () => null }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getAccount: async () => mocks.account, getDoctorSettings:async()=>({specialty:'',license:'',extension:'',prcNumber:'',ptrNumber:'',signatureUrl:'',affiliations:[],version:'synthetic'}), saveAccount: mocks.save, getBrowserSessions: async () => ({sessions:[]}), getProblemReports: async () => ({issues:[]}), getPatients: mocks.patients, getProfile: async () => ({ name: 'Sample User' }), getClinicDetails: async () => [{ managedByClinic: mocks.managedByClinic === true, id: 'synthetic-clinic', name: 'Synthetic Clinic', address: 'Synthetic address', contact: '000', canEdit: false, revision: 0 }], saveClinicDetails: vi.fn() } }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: {} }));
let host, root;
function Path() { const location = useLocation(); return React.createElement('p', { id: 'path' }, location.pathname); }
function Harness() { const [open, setOpen] = useState(true); return React.createElement(React.Fragment, {}, React.createElement(PortalSettingsModal, { isOpen: open, onClose: () => setOpen(false), onProfile: mocks.profile }), React.createElement(Path)); }
beforeEach(() => { globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.role = 'Doctor'; mocks.patients.mockResolvedValue([]); localStorage.clear(); document.documentElement.classList.remove('dark'); vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} })); host = document.createElement('div'); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); localStorage.clear(); document.documentElement.classList.remove('dark'); vi.unstubAllGlobals(); });
const render = Component => act(async () => root.render(React.createElement(MemoryRouter, {}, React.createElement(Component))));
const button = label => [...document.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === label || node.textContent.trim() === label || node.textContent.startsWith(label));
const click = node => act(async () => node.click());

test('doctor shortcuts navigate to the existing review and staff pages and close settings', async () => {
  await render(Harness); expect(document.querySelector('[role="dialog"]').textContent).toContain('Workspace tools');
  await click(button('Workspace tools')); await click(button('AI Feedback Review')); expect(host.querySelector('#path').textContent).toBe('/dashboard/feedback'); expect(document.querySelector('[role="dialog"]')).toBeNull();
});
test.each([['Doctor','Staff Management','/dashboard/staff'], ['Administrator','User Management','/admin/users']])('%s opens %s from settings', async (role, label, path) => {
  mocks.role = role; await render(Harness); await click(button('Workspace tools')); await click(button(label)); expect(host.querySelector('#path').textContent).toBe(path);
});
test.each(['Patient','Secretary'])('%s does not receive staff or AI-review tools', async role => {
  mocks.role = role; await render(Harness);
  expect(button('AI Feedback Review')).toBeUndefined(); expect(button('Staff Management')).toBeUndefined(); expect(button('User Management')).toBeUndefined();
  expect(document.querySelector('[role="dialog"]').textContent).toContain('Asia/Manila');
  expect(document.querySelector('[role="dialog"]').textContent).not.toContain('private-account-key');
});
test('theme selections apply immediately, persist, and show the selected state', async () => {
  await render(Harness); await click(button('Dark theme'));
  expect(document.documentElement.classList.contains('dark')).toBe(true); expect(localStorage.getItem('theme')).toBe('dark');
  expect(button('Dark theme').getAttribute('aria-pressed')).toBe('true'); expect(button('Light theme').getAttribute('aria-pressed')).toBe('false');
  await click(button('Light theme')); expect(localStorage.getItem('theme')).toBe('light'); expect(document.documentElement.classList.contains('dark')).toBe(false);
});

test('settings opens with the quick-toggle theme and stays synchronized with subsequent toggles', async () => {
  function ThemeHarness() {
    const { toggleDarkMode } = useTheme();
    return React.createElement(React.Fragment, {}, React.createElement('button', { onClick: toggleDarkMode }, 'Quick theme'), React.createElement(Harness));
  }
  localStorage.setItem('theme', 'dark'); document.documentElement.classList.add('dark');
  await render(ThemeHarness);
  expect(button('Dark theme').getAttribute('aria-pressed')).toBe('true');
  await click(button('Quick theme'));
  expect(button('Light theme').getAttribute('aria-pressed')).toBe('true');
  expect(document.documentElement.classList.contains('dark')).toBe(false);
  await click(button('Dark theme'));
  expect(document.documentElement.classList.contains('dark')).toBe(true);
});

test('StrictMode settings initialization preserves a dark quick-toggle preference', async () => {
  localStorage.setItem('theme', 'dark'); document.documentElement.classList.add('dark');
  await act(async () => root.render(React.createElement(React.StrictMode, {}, React.createElement(MemoryRouter, {}, React.createElement(Harness)))));
  expect(document.documentElement.classList.contains('dark')).toBe(true);
  expect(localStorage.getItem('theme')).toBe('dark');
  expect(button('Dark theme').getAttribute('aria-pressed')).toBe('true');
  await click(button('Done'));
  expect(document.documentElement.classList.contains('dark')).toBe(true);
});
test('doctor professional profile stays inside the shared Settings Profile', async () => {
  await render(Harness); await click(button('Profile')); expect(button('Profile & signature')).toBeUndefined(); expect(mocks.profile).not.toHaveBeenCalled(); expect(document.querySelector('[role="dialog"]')).not.toBeNull(); expect(document.querySelector('[role="dialog"]').textContent).toContain('Professional profile');
});

test('removing a profile photo persists the revision and restores initials without saving contact drafts', async () => {
  const previous = mocks.account;
  mocks.account = { ...previous, photoDataUrl: 'data:image/jpeg;base64,YQ==' };
  mocks.save.mockResolvedValue({ account: { ...mocks.account, photoDataUrl: '', revision: 1 } });
  try {
    await render(Harness); await click(button('Profile'));
    expect(document.querySelector('img[alt="Your profile photo"]')).not.toBeNull();
    await click(button('Remove photo'));
    expect(mocks.save).toHaveBeenCalledWith({ removePhoto: true, expectedRevision: 0 });
    expect(document.querySelector('img[alt="Your profile photo"]')).toBeNull();
    expect(button('Remove photo')).toBeUndefined();
    expect(document.querySelector('[role="dialog"]').textContent).toContain('Changes saved.');
  } finally { mocks.account = previous; }
});
test('a doctor whose clinic has its own administrator has no clinic settings or staff tool', async () => {
  mocks.managedByClinic = true;
  try {
    await render(Harness); expect(button('Clinic')).toBeUndefined();
    await click(button('Workspace tools')); expect(button('AI Feedback Review')).toBeTruthy(); expect(button('Staff Management')).toBeUndefined();
  } finally { mocks.managedByClinic = false; }
});
test('doctor main navigation is simplified while settings still contains both moved tools', async () => {
  await render(DashboardLayout); const sidebar = host.querySelector('aside');
  expect(sidebar.textContent).not.toContain('AI Feedback Review'); expect(sidebar.textContent).not.toContain('Staff Management');
  await click([...sidebar.querySelectorAll('button')].find(node => node.textContent.trim() === 'Settings'));
  await click(button('Workspace tools')); expect(button('AI Feedback Review')).toBeTruthy(); expect(button('Staff Management')).toBeTruthy();
  expect(document.querySelector('[aria-label="Portal page"]').textContent).not.toContain('AI Feedback Review');
});
test('administrator has direct navigation while settings retains workspace shortcuts', async () => {
  mocks.role = 'Administrator'; await render(AdminLayout); const sidebar = host.querySelector('aside');
  // Clinics, subscriptions and users are one Clinics menu; all accounts open from there and from settings.
  expect(sidebar.querySelector('a[href="/admin/clinics"]')).not.toBeNull();
  for (const path of ['users', 'subscriptions', 'feedback', 'requests', 'payments']) {
    expect(sidebar.querySelector(`a[href="/admin/${path}"]`)).toBeNull();
  }
  await click([...sidebar.querySelectorAll('button')].find(node => node.textContent.trim() === 'Settings'));
  await click(button('Workspace tools')); expect(button('User Management')).toBeTruthy(); expect(button('AI Feedback Review')).toBeUndefined();
});

test.each(['Doctor','Administrator','Secretary','Patient'])('%s has all common settings and no two-factor option', async role => {
 mocks.role=role; await render(Harness);
 for(const label of ['Appearance','Profile','Notifications','Security']) expect(button(label)).toBeTruthy();
 expect(button('Help')).toBeUndefined(); // Help was removed from the web portal by request.
 await click(button('Security')); expect(document.querySelector('[role="dialog"]').textContent).toContain('Change password');
 expect(document.querySelector('[role="dialog"]').textContent).not.toMatch(/2FA|two.factor/i);
});
test('StrictMode loads settings and unsaved appearance rolls back', async () => {
 await act(async()=>root.render(React.createElement(React.StrictMode,{},React.createElement(MemoryRouter,{},React.createElement(Harness)))));
 await click(button('Dark theme')); expect(document.documentElement.classList.contains('dark')).toBe(true);
 await click(button('Done')); expect(document.documentElement.classList.contains('dark')).toBe(false);
});
test('preferences save with revision and persist after closing', async()=>{
 mocks.save.mockImplementation(async data=>({account:{...mocks.account,preferences:data.preferences,revision:1}}));
 await render(Harness); await click(button('Dark theme')); await click(button('Save preferences'));
 expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({expectedRevision:0,preferences:expect.objectContaining({theme:'dark'})}));
 await click(button('Done')); expect(document.documentElement.classList.contains('dark')).toBe(true);
});

test('header search loads patients only when used, reloads after a change and ignores an older response',async()=>{
 let finish;
 mocks.patients.mockImplementationOnce(()=>new Promise(resolve=>finish=resolve));
 await render(DashboardLayout);
 // Opening a page or switching windows no longer reads the whole patient list (Firestore read quota).
 expect(mocks.patients).not.toHaveBeenCalled();
 await act(async()=>window.dispatchEvent(new Event('focus')));expect(mocks.patients).not.toHaveBeenCalled();
 const search=host.querySelector('[aria-label="Search patient directory"]');
 await act(async()=>search.focus());expect(mocks.patients).toHaveBeenCalledTimes(1);
 mocks.patients.mockResolvedValue([{id:'new-record',name:'New Synthetic Patient'}]);
 await act(async()=>window.dispatchEvent(new Event('ehr-patients-changed')));
 await act(async()=>finish([{id:'old-record',name:'Old Synthetic Patient'}]));
 await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(search,'Synthetic');search.dispatchEvent(new Event('input',{bubbles:true}));});
 expect(host.textContent).toContain('New Synthetic Patient');expect(host.textContent).not.toContain('Old Synthetic Patient');
 // A second use within two minutes reuses the list.
 await act(async()=>{search.blur();await new Promise(resolve=>setTimeout(resolve,250));});await act(async()=>search.focus());expect(mocks.patients).toHaveBeenCalledTimes(2);
});


test.each(['Doctor', 'Secretary', 'Patient', 'Administrator'])('%s can save a screen timeout from Security', async role => {
  mocks.role = role;
  mocks.save.mockResolvedValue({ account: { ...mocks.account, revision: 1, preferences: { ...mocks.account.preferences, screenTimeoutMinutes: 5 } } });
  await render(Harness); await click(button('Security'));
  const label = [...document.querySelectorAll('label')].find(node => node.textContent === 'Screen timeout');
  const select = document.getElementById(label.htmlFor);
  expect(select.value).toBe('15');
  expect([...select.options].filter(option => option.disabled).map(option => option.value)).toEqual(['30', '60']);
  await act(async () => { select.value = '5'; select.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ expectedRevision: 0, preferences: expect.objectContaining({ screenTimeoutMinutes: 5 }) }));
  expect(select.value).toBe('5'); expect(document.querySelector('[role="dialog"]').textContent).toContain('Changes saved.');
  expect(JSON.parse(localStorage.getItem('ehr-screen-preference:private-account-key'))).toMatchObject({ minutes: 5, revision: 1 });
});

test('failed screen-timeout save keeps the confirmed preference and does not broadcast a change', async () => {
  mocks.save.mockRejectedValueOnce(new Error('Offline: change not saved.'));
  await render(Harness); await click(button('Security'));
  const select = document.querySelector('select');
  await act(async () => { select.value = '0'; select.dispatchEvent(new Event('change', { bubbles: true })); });
  expect(select.value).toBe('15'); expect(localStorage.getItem('ehr-screen-preference:private-account-key')).toBeNull();
  expect(document.querySelector('[role="alert"]').textContent).toContain('Offline');
});


test('an open settings panel reflects a newer timeout saved in another tab', async () => {
 await render(Harness); await click(button('Security'));
 await act(async()=>window.dispatchEvent(new StorageEvent('storage',{key:'ehr-screen-preference:private-account-key',newValue:JSON.stringify({type:'preference',minutes:10,revision:2,at:Date.now()})})));
 expect(document.querySelector('select').value).toBe('10');
 await act(async()=>window.dispatchEvent(new StorageEvent('storage',{key:'ehr-screen-preference:private-account-key',newValue:JSON.stringify({type:'preference',minutes:5,revision:1,at:Date.now()})})));
 expect(document.querySelector('select').value).toBe('10');
});


test('saving Disabled immediately applies the authenticated server policy',async()=>{
 const policy={timeoutsDisabled:true,expiresAt:null,absoluteExpiresAt:null,authTime:123};
 mocks.save.mockResolvedValueOnce({account:{...mocks.account,revision:1,preferences:{...mocks.account.preferences,screenTimeoutMinutes:0}},sessionPolicy:policy});
 await render(Harness);await click(button('Security'));
 const select=document.querySelector('select');
 await act(async()=>{select.value='0';select.dispatchEvent(new Event('change',{bubbles:true}));});
 expect(mocks.applyPolicy).toHaveBeenCalledWith(policy,'private-account-key');
 expect(document.querySelector('[role="dialog"]').textContent).toContain('Automatic session timeouts disabled');
});
