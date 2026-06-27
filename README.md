# EHR Nexus

A Smart Electronic Health Record with a Diagnostic Correlation Engine. This project features a modern, responsive React frontend (Vite + Tailwind CSS) and a Python/Flask backend API.

## Prerequisites

Before running the project, ensure that you have the following installed on their machines:

1. **Node.js** (v18 or higher) - Required for the frontend. [Download Node.js](https://nodejs.org/)
2. **Python** (v3.9 or higher) - Required for the backend API. [Download Python](https://www.python.org/downloads/)
3. **Git** - For cloning the repository. [Download Git](https://git-scm.com/)

---

## 🚀 Setup & Installation

Follow these steps to set up the project locally.

### 1. Clone the Repository
Open your terminal or command prompt and run:
```bash
git clone https://github.com/PaulBrad-Leigh/EHR-Nexus.git
cd EHR-Nexus
```

### 2. Frontend Setup (React/Vite)
Open a new terminal window, navigate to the `frontend-web` folder, install dependencies, and start the development server:

```bash
# Navigate to the frontend directory
cd frontend-web

# Install all required npm packages
npm install

# Start the Vite development server
npm run dev
```
The frontend will typically run at `http://localhost:5173`. You can open this link in your browser to view the application.

### 3. Backend Setup (Python/Flask)
Open *another* terminal window, navigate to the `backend-api` folder, set up a virtual environment, install dependencies, and start the Flask server:

```bash
# Navigate to the backend directory
cd backend-api

# Create a Python virtual environment
python -m venv venv

# Activate the virtual environment
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
# source venv/bin/activate

# Install all required Python packages
pip install -r requirements.txt

# Configure Firebase
# 1. Download your Firebase Service Account JSON key from the Firebase Console (Project Settings -> Service Accounts -> Generate new private key)
# 2. Rename it to `firebase-adminsdk.json` and place it in the `backend-api` folder.
# 3. Rename `.env.example` to `.env`.

# Run the Flask backend
python app.py
```
The backend API will run at `http://127.0.0.1:5000`.

---

## 📁 Project Structure

- **/frontend-web**: Contains the React application. Built with Vite, Tailwind CSS, and Lucide Icons. Key UI components, interactive modals, and routing live here.
- **/backend-api**: Contains the Python Flask backend. The AI Diagnostic Engine (`ai_engine.py`) and API routes live here.

## 🏗️ Architectural Boundaries: Firestore vs. REST

EHR Nexus uses a hybrid data-sync architecture:
1. **Real-time Read Boundary (Firestore Snapshots)**: Dashboard views and scheduling lists establish real-time Firestore `onSnapshot` connections to show instant state updates without manual polling.
2. **Transactional Write Boundary (Flask REST API)**: All updates, creations, bookings, and deletions MUST be sent as HTTP requests to the Python/Flask backend. Clients are forbidden from writing directly to Firestore.
3. **Data Flow**: Client `POST/PUT` -> Flask Backend (validates data, triggers audit logs & AI scoring, writes to Firestore) -> Firestore triggers updates -> Frontend `onSnapshot` renders UI changes.

## 🌟 Key Features
- **Global Patient Directory**: Search, filter, and add new patients via interactive modals.
- **Complete Medical Record**: Slide-out drawer to view patient vitals, active problems, and timeline encounters without leaving the page.
- **Clinical Orders Dashboard**: Review and sign off on pending orders.
- **Laboratory Management**: Upload lab results, view mock OCR data, and AI-driven clinical impressions.
- **Appointments Management**: Approve/Reschedule pending requests and book slots.