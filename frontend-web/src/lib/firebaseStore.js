// Loaded only by the patient appointment subscription route.
import {getFirestore} from 'firebase/firestore';
import app from './firebase';
export const db=getFirestore(app);
