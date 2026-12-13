// @vitest-environment jsdom
import { afterEach, expect, test, vi } from 'vitest';
import { clearViews, markSignedIn, readView, rememberViews, saveView, wasSignedIn } from '../frontend-web/src/utils/viewCache';

afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); sessionStorage.clear(); });

test('a remembered device keeps the last screen for its own account only', () => {
  rememberViews(true);
  saveView('getAppointments', [{ id: 'a1' }], 'doctor-a');
  expect(readView('getAppointments', 'doctor-a')).toEqual([{ id: 'a1' }]);
  expect(readView('getAppointments', 'doctor-b')).toBeNull();
  expect(readView('getAppointments', undefined)).toBeNull();
  expect(Object.keys(localStorage).some(key => key.startsWith('ehr-view:doctor-a:'))).toBe(true);
});

test('a shared computer keeps screens only for this browser session', () => {
  rememberViews(false);
  saveView('getOrders', [{ id: 'o1' }], 'patient-a');
  expect(Object.keys(localStorage).some(key => key.startsWith('ehr-view:'))).toBe(false);
  expect(Object.keys(sessionStorage).some(key => key.startsWith('ehr-view:patient-a:'))).toBe(true);
});

test('screens expire after a day and sign-out removes them all', () => {
  rememberViews(true);
  const start = Date.now(); const clock = vi.spyOn(Date, 'now').mockReturnValue(start);
  saveView('getDashboardData', { stats: {} }, 'doctor-a');
  clock.mockReturnValue(start + 25 * 3600 * 1000); expect(readView('getDashboardData', 'doctor-a')).toBeNull();
  clock.mockReturnValue(start);
  saveView('getAppointments', [], 'doctor-a'); saveView('getAppointments', [], 'doctor-b');
  clearViews('doctor-b'); // another account signs in: doctor-a's copies go
  expect(readView('getAppointments', 'doctor-a')).toBeNull(); expect(readView('getAppointments', 'doctor-b')).toEqual([]);
  clearViews(); expect(readView('getAppointments', 'doctor-b')).toBeNull();
});

test('unreadable or oversized data is ignored, and the signed-in mark follows sign-in', () => {
  rememberViews(true);
  localStorage.setItem('ehr-view:doctor-a:getAppointments', '{broken');
  expect(readView('getAppointments', 'doctor-a')).toBeNull();
  saveView('getPatients', 'x'.repeat(500_000), 'doctor-a');
  expect(readView('getPatients', 'doctor-a')).toBeNull();
  markSignedIn(true); expect(wasSignedIn()).toBe(true); markSignedIn(false); expect(wasSignedIn()).toBe(false);
});
