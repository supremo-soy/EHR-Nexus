import { beforeEach, afterEach, test, expect, vi } from 'vitest';
import { FrontendAPI } from '../frontend-web/src/services/api.js';

const fixture = vi.hoisted(() => ({ auth: { currentUser: null } }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: fixture.auth }));
let send;
beforeEach(() => {
  fixture.auth.currentUser = { uid: 'doctor-a', getIdToken: vi.fn().mockResolvedValue('synthetic-token-a') };
  send = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ savedAt: 'synthetic', draft: null }) });
  vi.stubGlobal('fetch', send);
});
afterEach(() => vi.unstubAllGlobals());

test('draft request captures the expected account token', async () => {
  await FrontendAPI.saveClinicalDraft('patient-a', { subjective: 'synthetic note' }, 'doctor-a');
  expect(send.mock.calls[0][1].headers.Authorization).toBe('Bearer synthetic-token-a');
});
test('old workspace cannot read, save or delete under the next account', async () => {
  fixture.auth.currentUser = { uid: 'doctor-b', getIdToken: vi.fn().mockResolvedValue('synthetic-token-b') };
  await expect(FrontendAPI.getClinicalDraft('patient-a', 'doctor-a')).rejects.toThrow('account changed');
  await expect(FrontendAPI.saveClinicalDraft('patient-a', { subjective: 'synthetic previous account content' }, 'doctor-a')).rejects.toThrow('account changed');
  await expect(FrontendAPI.deleteClinicalDraft('patient-a', 'doctor-a')).rejects.toThrow('account changed');
  expect(send).not.toHaveBeenCalled();
});
test('account switch while token is resolving cancels transmission', async () => {
  let finishToken;
  fixture.auth.currentUser.getIdToken.mockImplementation(() => new Promise(resolve => { finishToken = resolve; }));
  const write = FrontendAPI.saveClinicalDraft('patient-a', { subjective: 'synthetic' }, 'doctor-a');
  fixture.auth.currentUser = { uid: 'doctor-b' };
  const rejected = expect(write).rejects.toThrow('account changed');
  finishToken('synthetic-token-a');
  await rejected;
  expect(send).not.toHaveBeenCalled();
});
