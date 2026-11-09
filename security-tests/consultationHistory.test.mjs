import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import Consultation from '../frontend-web/src/pages/Consultation.jsx';
import {FrontendAPI} from '../frontend-web/src/services/api';
import HistoryEntry from '../frontend-web/src/components/consultations/HistoryEntry.jsx';
const mocks = vi.hoisted(() => ({ queue: vi.fn(), history: vi.fn(), record: vi.fn(), orders: vi.fn() }));
vi.mock('react-router-dom', () => ({ useNavigate: () => vi.fn() }));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:{uid:'doctor-a'},userRole:'Doctor'})}));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: {
  getConsultationQueue: mocks.queue, getDoctorConsultations: mocks.history,
  getConsultationRecord: mocks.record, getOrders: mocks.orders
} }));
vi.mock('../frontend-web/src/components/consultations/ConsultationCard', () => ({ default: props => React.createElement('p', { 'data-note': true },
  `${props.consultation.soap.subjective}; Addenda: ${props.consultation.addenda.length}; Orders: ${props.orders.length}; Scoped: ${props.ordersAreScoped}`) }));
let host, root;
const summary = { id: 'synthetic', patient: { name: 'Synthetic Patient' }, date: '2026-10-12T09:00:00+08:00', status: 'Finalized' };
const envelope = { consultations: [summary], total: 12, page: 1, hasMore: true };
const detail = { consultation: { ...summary, soap: { subjective: 'Synthetic full note' }, addenda: [{ text: 'Synthetic correction' }] }, orders: [{ id: 'synthetic-order' }] };
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  vi.clearAllMocks(); mocks.queue.mockResolvedValue({clinicDate:'2026-10-15',appointments:[],drafts:[],completedToday:0}); mocks.history.mockResolvedValue(envelope); mocks.record.mockResolvedValue(detail);
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { delete FrontendAPI.getDoctorConsultationsPage; await act(async () => root.unmount()); host.remove(); });
const render = component => act(async () => root.render(React.createElement(component)));
const button = text => [...host.querySelectorAll('button')].find(b => b.textContent.trim() === text);
const click = element => act(async () => element.click());
const fill = (id, value) => act(async () => {
  const element = host.querySelector('#' + id);
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(element, value);
  element.dispatchEvent(new Event('input', { bubbles: true }));
});

test('queue outage retains the history tab and list does not wait for global orders', async () => {
  mocks.queue.mockRejectedValueOnce(new Error('Synthetic queue outage'));
  await render(Consultation); expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic queue outage');
  await click(button('History'));
  expect(host.textContent).toContain('Synthetic Patient'); expect(host.textContent).toContain('Page 1 of 2');
  expect(mocks.orders).not.toHaveBeenCalled(); expect(mocks.record).not.toHaveBeenCalled();
  await click(host.querySelector('[aria-expanded="false"]'));
  expect(host.querySelector('[data-note]').textContent).toContain('Synthetic full note; Addenda: 1; Orders: 1; Scoped: true');
});

test('date inputs apply together and paging requests the next history page', async () => {
  await render(Consultation); await click(button('History'));
  await fill('history-start', '2026-10-01'); await fill('history-end', '2026-10-12');
  expect(mocks.history).toHaveBeenCalledTimes(1);
  await click(button('Filter')); expect(mocks.history).toHaveBeenLastCalledWith('2026-10-01', '2026-10-12', 1,{search:'',status:'all'});
  mocks.history.mockResolvedValueOnce({ ...envelope, page: 2, hasMore: false });
  await click(button('Next')); expect(mocks.history).toHaveBeenLastCalledWith('2026-10-01', '2026-10-12', 2,{search:'',status:'all'});
  expect(button('Next').disabled).toBe(true); expect(button('Previous').disabled).toBe(false);
});

test('history failure stays on history; retry keeps selected filters', async () => {
  await render(Consultation); await click(button('History')); await fill('history-start', '2026-10-01');
  mocks.history.mockRejectedValueOnce(new Error('Synthetic history timeout'));
  await click(button('Filter')); expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic history timeout');
  await click(button('Retry')); expect(mocks.history).toHaveBeenLastCalledWith('2026-10-01', '', 1,{search:'',status:'all'});
  expect(host.textContent).toContain('Synthetic Patient'); expect(host.querySelector('#history-start').value).toBe('2026-10-01');
});

test('late queue failure cannot replace loaded history', async () => {
  let failQueue; mocks.queue.mockImplementationOnce(() => new Promise((resolve, reject) => { failQueue = reject; }));
  await render(Consultation); await click(button('History'));
  await act(async () => failQueue(new Error('Old queue timeout')));
  expect(host.textContent).toContain('Synthetic Patient'); expect(host.querySelector('[role="alert"]')).toBeNull();
});

test('detail failure is local and retry reopens the full consultation', async () => {
  mocks.record.mockRejectedValueOnce(new Error('Synthetic detail timeout'));
  await act(async () => root.render(React.createElement(HistoryEntry, { summary })));
  await click(host.querySelector('[aria-expanded]'));
  expect(host.textContent).toContain('Synthetic Patient'); expect(host.querySelector('[role="alert"]').textContent).toContain('Synthetic detail timeout');
  await click(button('Retry')); expect(mocks.record).toHaveBeenCalledTimes(2); expect(host.querySelector('[data-note]')).not.toBeNull();
});

test('closing before a detail response resolves keeps it hidden; reopening reloads it', async () => {
  let resolveOld; mocks.record.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }));
  await act(async () => root.render(React.createElement(HistoryEntry, { summary })));
  await click(host.querySelector('[aria-expanded]')); await click(host.querySelector('[aria-expanded]'));
  await act(async () => resolveOld(detail)); expect(host.querySelector('[data-note]')).toBeNull();
  await click(host.querySelector('[aria-expanded]')); expect(mocks.record).toHaveBeenCalledTimes(2);
  expect(host.querySelector('[data-note]')).not.toBeNull();
});

test('history shows the actual completion time in Manila beneath the visit date', async () => {
  await act(async () => root.render(React.createElement(HistoryEntry, {summary:{...summary,finalizedAt:'2026-11-06T13:35:00Z'}})));
  expect(host.textContent).toContain('Completed and saved: Nov 6, 2026, 9:35 PM (Asia/Manila)');
  expect(mocks.record).not.toHaveBeenCalled();
});

test('history does not invent a completion time from the visit date', async () => {
  await act(async () => root.render(React.createElement(HistoryEntry, {summary:{...summary,finalizedAt:'2026-11-06'}})));
  expect(host.textContent).toContain('Completion time not recorded');
  expect(host.textContent).not.toContain('Completed and saved:');
});

test('drafts label their save timestamp without claiming completion', async () => {
  await act(async () => root.render(React.createElement(HistoryEntry, {summary:{...summary,status:'Draft',savedAt:'2026-11-06T13:35:00Z'}})));
  expect(host.textContent).toContain('Saved: Nov 6, 2026, 9:35 PM (Asia/Manila)');
  expect(host.textContent).not.toContain('Completed and saved:');
});


test('history uses chronological pagination even when the record-ID cursor API is available', async () => {
  FrontendAPI.getDoctorConsultationsPage = vi.fn();
  await render(Consultation);
  await click(button('History'));
  expect(FrontendAPI.getDoctorConsultationsPage).not.toHaveBeenCalled();
  expect(host.textContent).toContain('Newest consultations first');
  mocks.history.mockResolvedValueOnce({...envelope,page:2,hasMore:false});
  await click(button('Next'));
  expect(mocks.history).toHaveBeenLastCalledWith('','',2,{search:'',status:'all'});
  await fill('history-start','2026-10-01');
  await click(button('Filter'));
  expect(mocks.history).toHaveBeenLastCalledWith('2026-10-01','',1,{search:'',status:'all'});
});
