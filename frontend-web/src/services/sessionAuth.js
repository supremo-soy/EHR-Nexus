import { browserLocalPersistence, browserSessionPersistence, setPersistence, signInWithEmailAndPassword, sendPasswordResetEmail } from 'firebase/auth';
import { auth } from '../lib/firebase';

export async function signIn(email, password, remember = false) {
  await setPersistence(auth, remember ? browserLocalPersistence : browserSessionPersistence);
  return signInWithEmailAndPassword(auth, email.trim(), password);
}
export async function recoverPassword(email) {
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) throw new Error('Enter your account email address first.');
  try { await sendPasswordResetEmail(auth, email.trim()); }
  catch (error) { if (error.code !== 'auth/user-not-found') throw error; }
  return 'If this email has an account, a password reset link has been requested. Check your inbox and spam folder.';
}
