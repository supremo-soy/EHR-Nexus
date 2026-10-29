import {auth} from '../lib/firebase';
let pending;
export function requestRecentAuthentication(){
 const owner=auth.currentUser;
 if(!owner) return Promise.reject(new Error('Sign in again before continuing.'));
 if(pending?.owner===owner)return pending.promise;
 pending?.cancel();
 const uid=owner.uid;
 let cancel;
 const promise=new Promise((resolve,reject)=>{
  let settled=false;
  const timer=setTimeout(()=>finish(false,new Error('Password confirmation timed out. Retry the action.')),120000);
  const finish=(ok,error)=>{if(settled)return;settled=true;clearTimeout(timer);window.dispatchEvent(new CustomEvent('ehr-reauthentication-ended',{detail}));if(ok&&auth.currentUser===owner)resolve();else reject(error||new Error('Account changed. Sign in again.'));};
  const detail={uid,resolve:()=>finish(true),reject:error=>finish(false,error)};
  cancel=()=>finish(false,new Error('Account changed. Sign in again.'));
  queueMicrotask(()=>window.dispatchEvent(new CustomEvent('ehr-reauthentication-required',{detail})));
 });
 pending={owner,promise,cancel};
 promise.finally(()=>{if(pending?.promise===promise)pending=null;}).catch(()=>{});
 return promise;
}
