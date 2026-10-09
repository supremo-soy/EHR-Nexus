import { beforeEach, expect, test, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ auth: { currentUser: { uid: 'doctor-a', getIdToken: async () => 'synthetic' }, authStateReady: async () => {} } }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: mocks.auth }));
import { FrontendAPI, checkedJson } from '../frontend-web/src/services/api.js';
beforeEach(() => { vi.stubGlobal('fetch', vi.fn()); });
test('HTTP errors retain status and message; reads never turn into empty arrays', async () => {
  fetch.mockResolvedValue({ ok: false, status: 403, text: async () => JSON.stringify({ message: 'Synthetic access denial' }) });
  await expect(FrontendAPI.getPatients()).rejects.toMatchObject({ status: 403, message: 'Synthetic access denial' });
  await expect(FrontendAPI.getOrders()).rejects.toMatchObject({ status: 403 });
});
test('HTML outage and malformed successful response have recoverable errors', async () => {
  await expect(checkedJson({ ok: false, status: 503, text: async () => '<html>outage</html>' })).rejects.toMatchObject({ status: 503 });
  await expect(checkedJson({ ok: true, status: 200, text: async () => 'bad-json' })).rejects.toThrow('unreadable');
});
test('dashboard network failure rejects instead of returning invented zeros', async () => {
  fetch.mockRejectedValue(new TypeError('Synthetic offline'));
  await expect(FrontendAPI.getDashboardData()).rejects.toMatchObject({ status: 0 });
});

test('diagnostic network failure explains the connection problem without repeating submission', async () => {
  fetch.mockRejectedValue(new TypeError('Failed to fetch'));
  await expect(FrontendAPI.correlateDiagnostics({ id: 'synthetic-patient' }, [], { subjective: 'Synthetic fever' }))
    .rejects.toMatchObject({ status: 0, message: expect.stringContaining('Cannot connect to the backend API') });
  expect(fetch).toHaveBeenCalledOnce();
});
test('draft envelope and revisions survive client save and clear', async () => {
  fetch.mockResolvedValue({ ok: true, status: 200, json: async () => ({ draft: null, revision: 3 }) });
  expect(await FrontendAPI.getClinicalDraft('p', 'doctor-a')).toEqual({ draft: null, revision: 3 });
  await FrontendAPI.saveClinicalDraft('p', { subjective: 'Synthetic' }, 'doctor-a', 3);
  expect(JSON.parse(fetch.mock.lastCall[1].body).expectedRevision).toBe(3);
  await FrontendAPI.deleteClinicalDraft('p', 'doctor-a', 4);
  expect(fetch.mock.lastCall[0]).toContain('expectedRevision=4');
});

test('read timeout is visible and never returns successful empty data', async () => {
  vi.useFakeTimers();
  try {
    fetch.mockImplementation((url, options) => new Promise((resolve, reject) => options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))));
    const result = FrontendAPI.getPatients().catch(error => error);
    await vi.advanceTimersByTimeAsync(20001);
    expect(await result).toMatchObject({ status: 408 });
  } finally { vi.useRealTimers(); }
});

test('an older failed read cannot replace a newer successful dataset with an error', async () => {
  let failOld;
  const failed = vi.fn(); window.addEventListener('api-failed', failed);
  try {
    fetch.mockImplementationOnce(() => new Promise((resolve, reject) => { failOld = reject; }))
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => [] });
    const old = FrontendAPI.getPatients().catch(error => error);
    await Promise.resolve(); await Promise.resolve();
    expect(await FrontendAPI.getPatients()).toEqual([]);
    failOld(new Error('Old request failed')); await old;
    expect(failed).not.toHaveBeenCalled();
  } finally { window.removeEventListener('api-failed', failed); }
});

test('a response body stalled after headers still times out', async () => {
  vi.useFakeTimers();
  try {
    fetch.mockImplementation(async (url, options) => ({
      ok: true, status: 200,
      text: () => new Promise((resolve, reject) => options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError'))))
    }));
    const result = FrontendAPI.getPatients().catch(error => error);
    await vi.advanceTimersByTimeAsync(20001);
    expect(await result).toMatchObject({ status: 408 });
  } finally { vi.useRealTimers(); }
});
