import { beforeEach, expect, test, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ persist: vi.fn(), login: vi.fn(), reset: vi.fn(), auth: {} }));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: mocks.auth }));
vi.mock('firebase/auth', () => ({ browserLocalPersistence: 'local', browserSessionPersistence: 'session',
  setPersistence: mocks.persist, signInWithEmailAndPassword: mocks.login, sendPasswordResetEmail: mocks.reset }));
import { signIn, recoverPassword } from '../frontend-web/src/services/sessionAuth.js';
beforeEach(() => { vi.resetAllMocks(); });
test('shared-device default uses session persistence before signing in; remember uses local', async () => {
  await signIn(' test@example.test ', 'synthetic'); expect(mocks.persist).toHaveBeenLastCalledWith(mocks.auth, 'session');
  expect(mocks.login).toHaveBeenLastCalledWith(mocks.auth, 'test@example.test', 'synthetic');
  expect(mocks.persist.mock.invocationCallOrder[0]).toBeLessThan(mocks.login.mock.invocationCallOrder[0]);
  await signIn('test@example.test', 'synthetic', true); expect(mocks.persist).toHaveBeenLastCalledWith(mocks.auth, 'local');
});
test('password recovery validates email and avoids account enumeration', async () => {
  await expect(recoverPassword('invalid')).rejects.toThrow('email'); expect(mocks.reset).not.toHaveBeenCalled();
  mocks.reset.mockRejectedValueOnce({ code: 'auth/user-not-found' });
  const unknown = await recoverPassword('test@example.test');
  const known = await recoverPassword('test@example.test'); expect(known).toBe(unknown);
  mocks.reset.mockRejectedValueOnce({ code: 'auth/too-many-requests' });
  await expect(recoverPassword('test@example.test')).rejects.toMatchObject({ code: 'auth/too-many-requests' });
});
