import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
import NotificationCenter from '../frontend-web/src/components/notifications/NotificationCenter.jsx';
const mocks = vi.hoisted(() => ({ load: vi.fn(), newer: vi.fn(), read: vi.fn(), all: vi.fn(), user: { uid: 'sample-account' }, role: 'Patient' }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: mocks.role }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getNotifications: query => (query?.newerThan ? mocks.newer(query) : mocks.load(query)), markNotificationRead: mocks.read, markAllNotificationsRead: mocks.all } }));
const notification = { id: 'private-notification-key', title: 'Document request update', message: 'Medical Records: Your document is ready.', timestamp: '2026-10-13T03:00:00Z', read: false, kind: 'record-request', href: '/patient/records' };
let host, root;
function Harness() { const location = useLocation(); return React.createElement(React.Fragment, {}, React.createElement(NotificationCenter), React.createElement('p', { id: 'route' }, location.pathname), React.createElement('button', {}, 'Outside control')); }
const render = () => act(async () => root.render(React.createElement(MemoryRouter, {}, React.createElement(Harness))));
const click = node => act(async () => node.click());
const button = name => [...document.querySelectorAll('button')].find(node => node.getAttribute('aria-label') === name || node.textContent.trim() === name);
const trigger = () => host.querySelector('[aria-haspopup="dialog"]');
const open = () => click(trigger());
// The latest notifications load with the page (10) and again, fully (50), when the panel opens.
const firstPage = page => mocks.load.mockResolvedValueOnce(page).mockResolvedValueOnce(page);

test('older notification pages append without duplicates and remain retryable',async()=>{
  firstPage({notifications:[notification],nextCursor:'older-cursor'});
  await render();await open();
  expect(mocks.load).toHaveBeenNthCalledWith(1,{pageSize:10});
  expect(mocks.load).toHaveBeenNthCalledWith(2,{pageSize:50});
  expect(button('Load older notifications')).toBeTruthy();
  mocks.load.mockResolvedValueOnce({notifications:[notification,{...notification,id:'older',title:'Older booking update',read:true}],nextCursor:null});
  await click(button('Load older notifications'));
  expect(mocks.load).toHaveBeenLastCalledWith({pageSize:50,cursor:'older-cursor'});
  expect(document.querySelector('[role="dialog"]').textContent).toContain('Older booking update');
  expect(document.querySelectorAll('[aria-label="Mark Document request update as read"]').length).toBe(1);
  expect(button('Load older notifications')).toBeUndefined();
});

test('a failed older page reports an error and refresh recovers',async()=>{
  firstPage({notifications:[notification],nextCursor:'older-cursor'});
  await render();await open();
  mocks.load.mockRejectedValueOnce(new Error('Synthetic page failure'));
  await click(button('Load older notifications'));
  expect(document.querySelector('[role="alert"]')).toBeTruthy();
  mocks.load.mockResolvedValueOnce({notifications:[notification],nextCursor:null});
  await click(button('Retry'));
  expect(document.querySelector('[role="alert"]')).toBeNull();
});

test('a partially loaded read inbox does not claim all older updates are read',async()=>{
  firstPage({notifications:[{...notification,read:true}],nextCursor:'older-cursor'});
  await render();await open();
  expect(document.querySelector('[role="dialog"]').textContent).toContain('No unread in loaded updates');
  expect(button('Load older notifications')).toBeTruthy();
});

test('an older page finishing after account change cannot leak notifications',async()=>{
  firstPage({notifications:[notification],nextCursor:'older-cursor'});
  await render();await open();
  let finish;mocks.load.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
  await click(button('Load older notifications'));
  mocks.user={uid:'other-account'};mocks.load.mockResolvedValue([]);await render();
  await act(async()=>finish({notifications:[{...notification,id:'private-old',title:'Private old notice'}],nextCursor:null}));
  expect(document.querySelector('[role="dialog"]').textContent).not.toContain('Private old notice');
});
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.role = 'Patient'; mocks.user = { uid: 'sample-account' };
  vi.spyOn(Date, 'now').mockReturnValue(Date.parse('2026-10-13T03:05:00Z'));
  mocks.load.mockResolvedValue([notification, { ...notification, id: 'read-key', title: 'Earlier system update', message: 'An earlier update remains readable.', timestamp: '2026-10-12T02:00:00Z', read: true, kind: 'system', href: undefined }]);
  mocks.read.mockResolvedValue({ status: 'success' }); mocks.all.mockResolvedValue({ status: 'success' });
  // Opening the panel asks only for notifications newer than the latest loaded one.
  mocks.newer.mockResolvedValue({ notifications: [], nextCursor: null });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });

test('panel shows timestamps, date groups, readable history, and an unread filter without exposing record keys', async () => {
  await render(); await open();
  const dialog = document.querySelector('[role="dialog"]');
  expect(trigger().getAttribute('aria-label')).toBe('Notifications, 1 unread');
  expect(dialog.textContent).toContain('5m ago'); expect(dialog.textContent).toContain('Today'); expect(dialog.textContent).toContain('Yesterday');
  expect(dialog.textContent).toContain('Earlier system update'); expect(dialog.textContent).not.toContain('private-notification-key');
  await click([...dialog.querySelectorAll('[aria-pressed]')].find(node => node.textContent.startsWith('Unread')));
  expect(dialog.textContent).not.toContain('Earlier system update'); expect(dialog.textContent).toContain('Medical Records: Your document is ready.');
});

test('marking one notification read keeps the panel open without navigation', async () => {
  await render(); await open(); await click(button('Mark Document request update as read'));
  expect(mocks.read).toHaveBeenCalledWith('private-notification-key');
  expect(document.querySelector('[role="dialog"]')).toBeTruthy(); expect(host.querySelector('#route').textContent).toBe('/');
  expect(trigger().getAttribute('aria-label')).toBe('Notifications');
});

test.each([['Patient','/patient/records'], ['Secretary','/secretary/requests'], ['Doctor','/dashboard/requests']])('%s opens its own document update and closes the shared panel', async (role, href) => {
  mocks.role = role; mocks.load.mockResolvedValue([{ ...notification, href }]);
  await render(); await open();
  await click([...document.querySelectorAll('[role="dialog"] button')].find(node => node.textContent.includes('Medical Records: Your document is ready.')));
  expect(host.querySelector('#route').textContent).toBe(href); expect(document.querySelector('[role="dialog"]')).toBeNull();
});

test.each([['Unknown', '/patient/records'], ['Administrator', '/admin/requests']])('%s can read a record request notification without opening its link', async (role, href) => {
  mocks.role = role; mocks.load.mockResolvedValue([{ ...notification, href }]); await render(); await open();
  await click([...document.querySelectorAll('[role="dialog"] button')].find(node => node.textContent.includes('Medical Records: Your document is ready.')));
  expect(host.querySelector('#route').textContent).toBe('/');
});

test('failed read stays open with a recoverable error rather than pretending the notification was read', async () => {
  mocks.read.mockRejectedValue(new Error('Synthetic failure')); await render(); await open();
  await click(button('Mark Document request update as read'));
  expect(document.querySelector('[role="dialog"] [role="alert"]').textContent).toContain('Couldn’t load notifications');
  expect(trigger().getAttribute('aria-label')).toBe('Notifications, 1 unread');
  await click(button('Retry')); expect(document.querySelector('[role="alert"]')).toBeNull();
});

test('Escape restores bell focus and clicking outside dismisses the panel', async () => {
  await render(); await open();
  await act(async () => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })));
  expect(document.querySelector('[role="dialog"]')).toBeNull(); expect(document.activeElement).toBe(trigger());
  await open(); await act(async () => button('Outside control').dispatchEvent(new Event('pointerdown', { bubbles: true })));
  expect(document.querySelector('[role="dialog"]')).toBeNull();
});

test('empty and loading states are distinct and mark-all-read uses the authoritative result', async () => {
  let resolve; const pending = new Promise(done => { resolve = done; }); mocks.load.mockReturnValueOnce(pending).mockReturnValueOnce(pending);
  await render(); await open(); expect(document.querySelector('[role="status"]').textContent).toContain('Loading notifications');
  await act(async () => resolve([])); expect(document.querySelector('[role="dialog"]').textContent).toContain('No notifications yet');
  expect(button('Mark all as read').disabled).toBe(true);
  mocks.load.mockResolvedValue([notification]); await click(button('Refresh notifications'));
  mocks.load.mockResolvedValue([{ ...notification, read: true }]); await click(button('Mark all as read'));
  expect(mocks.all).toHaveBeenCalledTimes(1); expect(trigger().getAttribute('aria-label')).toBe('Notifications');
  expect(document.querySelector('[role="dialog"]').textContent).toContain('You’re all caught up');
});

test.each([['Patient','/patient/appointments'],['Doctor','/dashboard/appointments'],['Secretary','/secretary/appointments']])('%s can open a booking notification in its own portal',async(role,href)=>{
 mocks.role=role;mocks.load.mockResolvedValue([{...notification,kind:'appointment-update',category:'appointments',href}]);
 await render();await open();await click([...document.querySelectorAll('[role="dialog"] button')].find(node=>node.textContent.includes(notification.message)));
 expect(host.querySelector('#route').textContent).toBe(href);
});
