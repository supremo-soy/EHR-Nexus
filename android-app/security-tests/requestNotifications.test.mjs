import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { useNotifications } from '../frontend-web/src/hooks/useNotifications.js';
const mocks = vi.hoisted(() => ({ load: vi.fn(), read: vi.fn(), all: vi.fn(), user: { uid: 'patient-a' }, role: 'Patient' }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({ useAuth: () => ({ currentUser: mocks.user, userRole: mocks.role }) }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getNotifications: mocks.load, markNotificationRead: mocks.read, markAllNotificationsRead: mocks.all } }));
const notification = { id: 'notification-key', title: 'Document update', read: false, kind: 'record-request', href: '/patient/records' };
let host, root;
function Harness() {
  const state = useNotifications(); const location = useLocation();
  return React.createElement('div', {}, React.createElement('span', { id: 'count' }, state.unreadCount), React.createElement('span', { id: 'path' }, location.pathname), React.createElement('span', {id:'location-state'},JSON.stringify(location.state)), React.createElement('span', { id: 'titles' }, state.notifications.map(item => item.title).join(' ')), React.createElement('button', { onClick: () => state.markAsRead('notification-key') }, 'Open'), React.createElement('button', { onClick: state.markAllRead }, 'Read all'));
}
const render = () => act(async () => root.render(React.createElement(MemoryRouter, {}, React.createElement(Harness))));
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks(); mocks.user = { uid: 'patient-a' }; mocks.role = 'Patient';
  mocks.load.mockResolvedValue([notification]); mocks.read.mockResolvedValue({ status: 'success' }); mocks.all.mockResolvedValue({ status: 'success' });
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
test('request notification opens the correct portal and repeated reads do not corrupt unread counts', async () => {
  await render(); expect(host.querySelector('#count').textContent).toBe('1');
  await act(async () => host.querySelector('button').click()); expect(host.querySelector('#path').textContent).toBe('/patient/records');
  expect(host.querySelector('#count').textContent).toBe('0');
  await act(async () => host.querySelector('button').click()); expect(host.querySelector('#count').textContent).toBe('0');
});
test('notification content cannot navigate to an external or wrong-role address', async () => {
  mocks.load.mockResolvedValue([{ ...notification, href: 'https://external.invalid' }]); await render();
  await act(async () => host.querySelector('button').click()); expect(host.querySelector('#path').textContent).toBe('/');
});
test('late reads from the previous account are discarded', async () => {
  let resolve; mocks.load.mockReturnValueOnce(new Promise(done => { resolve = done; })); await render();
  mocks.user = { uid: 'patient-b' }; mocks.load.mockResolvedValue([]); await render();
  await act(async () => resolve([{ ...notification, title: 'Previous account message' }]));
  expect(host.querySelector('#titles').textContent).not.toContain('Previous account'); expect(host.querySelector('#count').textContent).toBe('0');
});
test('mark all read refreshes authoritative notification state', async () => {
  await render(); mocks.load.mockResolvedValue([{ ...notification, read: true }]);
  await act(async () => host.querySelectorAll('button')[1].click());
  expect(mocks.all).toHaveBeenCalledTimes(1); expect(host.querySelector('#count').textContent).toBe('0');
});

test.each([['Patient','/patient/records'],['Secretary','/secretary/documents'],['Doctor','/dashboard/laboratories'],['Administrator','/dashboard/laboratories']])('uploaded document update navigates to the permitted %s portal with private route state',async(role,path)=>{
  mocks.role=role;mocks.load.mockResolvedValue([{...notification,kind:'uploaded-document',href:path,documentId:'synthetic-report'}]);
  await render();await act(async()=>host.querySelector('button').click());
  expect(host.querySelector('#path').textContent).toBe(path);
  expect(JSON.parse(host.querySelector('#location-state').textContent)).toEqual({uploadedDocument:{id:'synthetic-report',notificationId:notification.id,ownerId:'patient-a'}});
  expect(host.querySelector('#count').textContent).toBe('0');
});

test.each([{href:'https://external.invalid'}, {href:'/secretary/documents'}, {documentId:'../other'}, {documentId:'report?patient=other'}])('invalid uploaded-document destinations never navigate: %j',async(extra)=>{
  mocks.load.mockResolvedValue([{...notification,kind:'uploaded-document',href:'/patient/records',documentId:'synthetic-report',...extra}]);
  await render();await act(async()=>host.querySelector('button').click());expect(host.querySelector('#path').textContent).toBe('/');
});

test('mark-read failure retains unread state and does not open a document',async()=>{
  mocks.load.mockResolvedValue([{...notification,kind:'uploaded-document',href:'/patient/records',documentId:'synthetic-report'}]);mocks.read.mockRejectedValue(new Error('Synthetic unavailable'));
  await render();await act(async()=>host.querySelector('button').click());expect(host.querySelector('#path').textContent).toBe('/');expect(host.querySelector('#count').textContent).toBe('1');
});
