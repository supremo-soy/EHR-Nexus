import {initializeApp,deleteApp} from 'firebase/app';
import {initializeAuth,inMemoryPersistence,signInWithEmailAndPassword,signOut,connectAuthEmulator,verifyPasswordResetCode,confirmPasswordReset} from 'firebase/auth';
import app,{auth} from '../lib/firebase';
import {BASE_URL,requestJson,checkedJson} from './transport';
export async function activateSecretary({email,password,invitationId,token,specialty,prcNumber,ptrNumber,signatureUrl,newClinic,phone,birthDate,passwordSetupCode,onPasswordConfigured}, accountKind='secretary'){
 if(!['secretary','patient','doctor','clinic'].includes(accountKind))throw new Error('Unsupported invitation type');
 const temporary=initializeApp(app.options,'secretary-invitation-'+crypto.randomUUID());
 const isolated=initializeAuth(temporary,{persistence:inMemoryPersistence});
 try{
  if(auth.emulatorConfig)connectAuthEmulator(isolated,`http://${auth.emulatorConfig.host}:${auth.emulatorConfig.port}`,{disableWarnings:true});
  if(passwordSetupCode){
   const checkEndpoint={doctor:'/doctors/doctor-invitations/check-setup',secretary:'/doctors/secretary-invitations/check-setup',patient:'/patients/portal-invitations/check-setup',clinic:'/clinic/administrator/check-setup'}[accountKind];
   await checkedJson(await requestJson(BASE_URL+checkEndpoint,{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({invitationId,token,...(accountKind==='patient'&&birthDate?{birthDate}:{})})
   }));
   const invitedEmail=await verifyPasswordResetCode(isolated,passwordSetupCode);
   if(invitedEmail.toLowerCase()!==email.trim().toLowerCase())throw new Error('Email does not match the invitation');
   await confirmPasswordReset(isolated,passwordSetupCode,password);
   onPasswordConfigured?.();
  }
  const credential=await signInWithEmailAndPassword(isolated,email.trim(),password);
  const idToken=await credential.user.getIdToken(true);
  const endpoint={patient:'/patients/portal-invitations/activate',secretary:'/doctors/secretary-invitations/activate',doctor:'/doctors/doctor-invitations/activate',clinic:'/clinic/administrator/activate'}[accountKind];
  const profile=accountKind==='doctor'?{specialty,prcNumber,ptrNumber,phone,newClinic,...(signatureUrl?{signatureUrl}:{})}:accountKind==='secretary'||accountKind==='clinic'?{phone}:birthDate?{birthDate}:{};
  return await checkedJson(await requestJson(BASE_URL+endpoint,{
   method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${idToken}`},body:JSON.stringify({invitationId,token,...profile})
  }));
 }finally{await signOut(isolated).catch(()=>{});await deleteApp(temporary);}
}
