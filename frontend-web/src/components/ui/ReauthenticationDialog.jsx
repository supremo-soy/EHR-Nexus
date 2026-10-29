import {useEffect,useRef,useState} from 'react';
import {auth} from '../../lib/firebase';
import {confirmPassword} from '../../services/sessionAuth';
import Modal from './Modal';

export default function ReauthenticationDialog(){
 const [challenge,setChallenge]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const active=useRef(null),password=useRef(null);
 useEffect(()=>{
  const receive=event=>{const next=event.detail;if(!next||next.uid!==auth.currentUser?.uid){next?.reject(new Error('Account changed. Sign in again.'));return;}active.current=next;setError('');setChallenge(next);};
  const ended=event=>{if(active.current!==event.detail)return;if(password.current)password.current.value='';active.current=null;setChallenge(null);setBusy(false);setError('');};
  window.addEventListener('ehr-reauthentication-required',receive);
  window.addEventListener('ehr-reauthentication-ended',ended);
  return()=>{window.removeEventListener('ehr-reauthentication-required',receive);window.removeEventListener('ehr-reauthentication-ended',ended);active.current?.reject(new Error('Account changed. Sign in again.'));active.current=null;};
 },[]);
 const cancel=()=>{if(busy)return;active.current?.reject(new Error('Password confirmation cancelled. Your action was not submitted.'));active.current=null;setChallenge(null);setError('');};
 const submit=async event=>{event.preventDefault();if(busy)return;const current=active.current;setBusy(true);setError('');
  try{await confirmPassword(password.current.value);if(active.current!==current)return;current.resolve();active.current=null;setChallenge(null);}
  catch(cause){if(active.current===current)setError(cause.message||'Password confirmation failed.');}
  finally{if(password.current){password.current.value='';password.current.focus();}setBusy(false);}
 };
 return <Modal isOpen={Boolean(challenge)} onClose={cancel} title="Confirm your identity" width="max-w-md"><form onSubmit={submit} className="space-y-4 p-5">
  <p className="text-sm text-slate-600 dark:text-slate-300">This action changes account access or sensitive records. Confirm your current password to continue. Your entered form data will be kept.</p>
  <label className="block text-sm font-semibold" htmlFor="privileged-password">Current password</label>
  <input ref={password} id="privileged-password" type="password" autoComplete="current-password" required disabled={busy} className="min-h-11 w-full rounded-xl border border-slate-300 px-3 dark:border-slate-600"/>
  {error&&<p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
  <div className="flex justify-end gap-2"><button type="button" onClick={cancel} disabled={busy} className="min-h-11 rounded-xl border border-slate-300 px-4 dark:border-slate-600">Cancel</button><button type="submit" disabled={busy} className="min-h-11 rounded-xl bg-blue-700 px-4 font-semibold text-white disabled:opacity-60">{busy?'Confirming…':'Confirm and continue'}</button></div>
 </form></Modal>;
}
