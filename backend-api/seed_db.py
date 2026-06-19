import os
import firebase_admin
from firebase_admin import credentials, firestore

def seed_database():
    cred_path = "firebase-adminsdk.json"
    if not os.path.exists(cred_path):
        print(f"Error: {cred_path} not found.")
        return

    # Check if app is already initialized (for safety)
    if not firebase_admin._apps:
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
        
    db = firestore.client()

    print("Seeding dummy patients...")
    patients = [
        {
            "id": "4920-1A",
            "name": "Michael Johnson",
            "age": 45,
            "gender": "Male",
            "contactNumber": "555-0101",
            "status": "Active",
            "lastVisit": "2026-06-18",
            "vitals": {"bp": "120/80", "hr": "72", "temp": "36.8°C", "weight": "85 kg"},
            "allergies": ["Penicillin"]
        },
        {
            "id": "5819-2B",
            "name": "Sarah Williams",
            "age": 32,
            "gender": "Female",
            "contactNumber": "555-0102",
            "status": "Active",
            "lastVisit": "2026-06-15",
            "vitals": {"bp": "118/76", "hr": "68", "temp": "37.0°C", "weight": "62 kg"},
            "allergies": ["None Known"]
        }
    ]

    for p in patients:
        pid = p.pop('id')
        db.collection("patients").document(pid).set(p)
        print(f"Created patient {pid}: {p['name']}")

    print("Database seeding complete!")

if __name__ == "__main__":
    seed_database()
