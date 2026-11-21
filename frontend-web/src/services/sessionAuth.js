import { browserLocalPersistence, browserSessionPersistence, setPersistence, signInWithEmailAndPassword, EmailAuthProvider, reauthenticateWithCredential, updatePassword } from 'firebase/auth';
import { auth } from '../lib/firebase';
import { BASE_URL, requestJson, checkedJson } from './transport';
import { passwordProblem } from '../utils/passwordRules';

export async function signIn(email, password, remember = false) {
  await setPersistence(auth, remember ? browserLocalPersistence : browserSessionPersistence);
  return signInWithEmailAndPassword(auth, email.trim(), password);
}
export async function recoverPassword(email) {
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) throw new Error('Enter your account email address first.');
  const result = await checkedJson(await requestJson(BASE_URL+'/auth/password-reset', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({email:email.trim()}), timeoutMs:30000
  }));
  return result.message;
}
export async function changePassword(currentPassword, newPassword) {
  const owner = auth.currentUser;
  if (!owner?.email) throw new Error('Sign in again before changing your password.');
  if (!currentPassword) throw new Error('Enter your current password.');
  const weak = passwordProblem(newPassword, owner.email);
  if (weak) throw new Error(weak);
  try {
    await reauthenticateWithCredential(owner, EmailAuthProvider.credential(owner.email, currentPassword));
    if (auth.currentUser !== owner) throw new Error('Account changed. Sign in again.');
    await updatePassword(owner, newPassword);
    await owner.getIdToken(true);
  } catch (error) {
    if (['auth/wrong-password', 'auth/invalid-credential'].includes(error.code)) throw new Error('Your current password could not be verified.', { cause: error });
    if (error.code === 'auth/weak-password') throw new Error('Choose a stronger password that meets the account policy.', { cause: error });
    if (error.code === 'auth/too-many-requests') throw new Error('Too many attempts. Please try again later.', { cause: error });
    throw error;
  }
}

export async function confirmPassword(password){
 const owner=auth.currentUser;
 if(!owner?.email||!password)throw new Error('Enter your current password.');
 try{
  await reauthenticateWithCredential(owner,EmailAuthProvider.credential(owner.email,password));
  if(auth.currentUser!==owner)throw new Error('Account changed. Sign in again.');
  await owner.getIdToken(true);
 }catch(error){
  if(['auth/wrong-password','auth/invalid-credential'].includes(error.code))throw new Error('Your password could not be verified. Try again.',{cause:error});
  if(error.code==='auth/too-many-requests')throw new Error('Too many attempts. Please try again later.',{cause:error});
  if(error.code==='auth/network-request-failed')throw new Error('Cannot connect to the sign-in service. Check your connection and try again.',{cause:error});
  throw error;
 }
}
