import { beforeEach, expect, test, vi } from 'vitest';
const mocks = vi.hoisted(() => ({ persist: vi.fn(), login: vi.fn(), reset: vi.fn(), reauth: vi.fn(), password: vi.fn(), auth: {} }));
vi.mock('../frontend-web/src/services/transport',()=>({BASE_URL:'/api/v1',requestJson:mocks.reset,checkedJson:async value=>value}));
vi.mock('../frontend-web/src/lib/firebase', () => ({ auth: mocks.auth }));
vi.mock('firebase/auth', () => ({ browserLocalPersistence: 'local', browserSessionPersistence: 'session',
  EmailAuthProvider: {credential: (email,password)=>({email,password})}, reauthenticateWithCredential: mocks.reauth, updatePassword: mocks.password, setPersistence: mocks.persist, signInWithEmailAndPassword: mocks.login, sendPasswordResetEmail: mocks.reset }));
import { signIn, recoverPassword, changePassword, confirmPassword } from '../frontend-web/src/services/sessionAuth.js';
beforeEach(() => { vi.resetAllMocks(); });

test('privileged confirmation refreshes credentials without updating a password and fences account changes',async()=>{
 const owner={email:'sample@example.test',getIdToken:vi.fn().mockResolvedValue('fresh')};mocks.auth.currentUser=owner;
 await confirmPassword('synthetic-password');expect(mocks.reauth).toHaveBeenCalledWith(owner,{email:owner.email,password:'synthetic-password'});expect(mocks.password).not.toHaveBeenCalled();expect(owner.getIdToken).toHaveBeenCalledWith(true);
 mocks.reauth.mockImplementation(async()=>{mocks.auth.currentUser={uid:'changed'};});await expect(confirmPassword('synthetic')).rejects.toThrow('Account changed');
});
test('shared-device default uses session persistence before signing in; remember uses local', async () => {
  await signIn(' test@example.test ', 'synthetic'); expect(mocks.persist).toHaveBeenLastCalledWith(mocks.auth, 'session');
  expect(mocks.login).toHaveBeenLastCalledWith(mocks.auth, 'test@example.test', 'synthetic');
  expect(mocks.persist.mock.invocationCallOrder[0]).toBeLessThan(mocks.login.mock.invocationCallOrder[0]);
  await signIn('test@example.test', 'synthetic', true); expect(mocks.persist).toHaveBeenLastCalledWith(mocks.auth, 'local');
});
test('password recovery validates email and avoids account enumeration', async () => {
  await expect(recoverPassword('invalid')).rejects.toThrow('email'); expect(mocks.reset).not.toHaveBeenCalled();
  mocks.reset.mockResolvedValue({message:'If this email has an account, a password reset link has been requested.'});
  const unknown = await recoverPassword('test@example.test');
  const known = await recoverPassword('test@example.test'); expect(known).toBe(unknown);
  expect(mocks.reset).toHaveBeenCalledWith('/api/v1/auth/password-reset',expect.objectContaining({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:'test@example.test'})}));
  mocks.reset.mockRejectedValueOnce({ status:429 });
  await expect(recoverPassword('test@example.test')).rejects.toMatchObject({ status:429 });
});

test('password change reauthenticates the current owner and rejects account switches',async()=>{
 const owner={email:'sample@example.test',getIdToken:vi.fn().mockResolvedValue('token')};mocks.auth.currentUser=owner;
 await changePassword('synthetic-old','synthetic-new-9');
 expect(mocks.reauth).toHaveBeenCalledWith(owner,{email:owner.email,password:'synthetic-old'});
 expect(mocks.password).toHaveBeenCalledWith(owner,'synthetic-new-9');
 expect(owner.getIdToken).toHaveBeenCalledWith(true);
 mocks.password.mockClear(); mocks.reauth.mockImplementation(async()=>{mocks.auth.currentUser={email:'different@example.test'};});
 await expect(changePassword('synthetic-old','synthetic-new-9')).rejects.toThrow('Account changed');expect(mocks.password).not.toHaveBeenCalled();
});
