// Test-build alias only. Production lib/firebase.js never imports this module.
import { initializeApp } from 'firebase/app';
import { getAuth, connectAuthEmulator } from 'firebase/auth';
import { getFirestore, connectFirestoreEmulator } from 'firebase/firestore';
if (!['localhost', '127.0.0.1'].includes(location.hostname)) throw new Error('Quality fixture requires loopback');
const app = initializeApp({apiKey:'synthetic-client-key',projectId:'demo-ehr-nexus',authDomain:'demo-ehr-nexus.firebaseapp.com',appId:'1:123:web:quality'});
export const auth = getAuth(app);
connectAuthEmulator(auth,'http://127.0.0.1:19098',{disableWarnings:true});
export const db = getFirestore(app);
connectFirestoreEmulator(db,'127.0.0.1',48089);
export default app;
