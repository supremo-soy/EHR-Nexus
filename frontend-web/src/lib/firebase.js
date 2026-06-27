import { initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";
import { getFirestore } from "firebase/firestore";

const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY || "AIzaSyBNYSutOF5N7-Zg3lKI6jjkbbYkT1EKg8o",
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || "ehr-nexus.firebaseapp.com",
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID || "ehr-nexus",
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || "ehr-nexus.firebasestorage.app",
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || "1051774825412",
  appId: import.meta.env.VITE_FIREBASE_APP_ID || "1:1051774825412:web:a79f28dbddd997254baa91",
  measurementId: import.meta.env.VITE_FIREBASE_MEASUREMENT_ID || "G-9SVPQR0YSJ"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);

// Initialize Firebase Authentication and get a reference to the service
export const auth = getAuth(app);
export const db = getFirestore(app);
export default app;
