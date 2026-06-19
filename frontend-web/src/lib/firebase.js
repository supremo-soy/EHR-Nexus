import { initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";
import { getFirestore } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyBNYSutOF5N7-Zg3lKI6jjkbbYkT1EKg8o",
  authDomain: "ehr-nexus.firebaseapp.com",
  projectId: "ehr-nexus",
  storageBucket: "ehr-nexus.firebasestorage.app",
  messagingSenderId: "1051774825412",
  appId: "1:1051774825412:web:a79f28dbddd997254baa91",
  measurementId: "G-9SVPQR0YSJ"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);

// Initialize Firebase Authentication and get a reference to the service
export const auth = getAuth(app);
export const db = getFirestore(app);
export default app;
