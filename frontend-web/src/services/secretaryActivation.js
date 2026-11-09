import {initializeApp,deleteApp} from 'firebase/app';
import {initializeAuth,inMemoryPersistence,signInWithEmailAndPassword,signOut,connectAuthEmulator} from 'firebase/auth';
import app,{auth} from '../lib/firebase';
import {BASE_URL,requestJson,checkedJson} from './transport';
export async function activateSecretary({email,password,invitationId,token,specialty,prcNumber,newClinic}, accountKind='secretary'){
 if(!['secretary','patient','doctor'].includes(accountKind))throw new Error('Unsupported invitation type');
 const temporary=initializeApp(app.options,'secretary-invitation-'+crypto.randomUUID());
 const isolated=initializeAuth(temporary,{persistence:inMemoryPersistence});
 try{
  if(auth.emulatorConfig)connectAuthEmulator(isolated,`http://${auth.emulatorConfig.host}:${auth.emulatorConfig.port}`,{disableWarnings:true});
  const credential=await signInWithEmailAndPassword(isolated,email.trim(),password);
  const idToken=await credential.user.getIdToken(true);
  const endpoint={patient:'/patients/portal-invitations/activate',secretary:'/doctors/secretary-invitations/activate',doctor:'/doctors/doctor-invitations/activate'}[accountKind];
  const profile=accountKind==='doctor'?{specialty,prcNumber,newClinic}:{};
  return await checkedJson(await requestJson(BASE_URL+endpoint,{
   method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${idToken}`},body:JSON.stringify({invitationId,token,...profile})
  }));
 }finally{await signOut(isolated).catch(()=>{});await deleteApp(temporary);}
}
