# EHR Nexus

A Smart Electronic Health Record with a Diagnostic Correlation Engine. This project features a modern, responsive React frontend (Vite + Tailwind CSS) and a robust Python/Flask backend API with machine learning capabilities.

---

## 🛠️ Prerequisites

Before running the project, ensure that you have the following installed on your machine:

1. **Node.js** (v18+) - Required for the frontend. [Download Node.js](https://nodejs.org/)
2. **Python** (v3.9+) - Required for the backend API and AI models. [Download Python](https://www.python.org/downloads/)
3. **Redis Server** - Required for backend API rate limiting. [Download Redis](https://redis.io/download) or run via Docker.
4. **Git** - For cloning the repository.
5. **Firebase Account** - You must create your own free Firebase project to handle the database and authentication.

---

## 🚀 Setup & Installation

Because this is a secure medical application, sensitive keys and massive training datasets are **not** included in this repository. Follow these steps to configure your local environment.

### 1. Clone the Repository
Open your terminal and run:
```bash
git clone https://github.com/PaulBrad-Leigh/EHR-Nexus.git
cd EHR-Nexus
```

### 2. Firebase Configuration (Required)
You cannot run this application without setting up your own database.
1. Go to the [Firebase Console](https://console.firebase.google.com/) and create a new project.
2. Enable **Firestore Database** and **Firebase Authentication** (Email/Password provider).
3. **Backend Keys**: Go to Project Settings -> Service Accounts -> Generate new private key. Download the JSON file, rename it exactly to `serviceAccountKey.json`, and place it inside the `backend-api` folder.
4. **Frontend Keys**: Go to Project Settings -> General -> Your Apps. Create a Web App to get your Firebase config. In the `frontend-web` folder, rename `.env.example` to `.env` and fill in your API keys.

### 3. Frontend Setup (React/Vite)
Open a new terminal window, navigate to the `frontend-web` folder, install dependencies, and start the development server:

```bash
cd frontend-web
npm install
npm run dev
```
The frontend will run at `http://localhost:5173`.

### 4. Backend Setup (Python/Flask)
Ensure your local **Redis** server is running on default port `6379`. Then, open *another* terminal window, navigate to the `backend-api` folder, and start the Flask server:

```bash
cd backend-api

# Create a Python virtual environment
python -m venv venv

# Activate the virtual environment (Windows)
venv\Scripts\activate
# For Mac/Linux use: source venv/bin/activate

# Install all required Python packages
pip install -r requirements.txt

# Run the Flask backend
python app.py
```
The backend API will run at `http://127.0.0.1:5000`.

### 5. Dedicated AI Microservice (FastAPI - Port 5001)
To run the high-speed independent AI and Clinical Decision Support (CDSS) microservice:

```bash
cd Ai-System
pip install -r requirements.txt
python start_ai_service.py
```
* The AI microservice will run at `http://127.0.0.1:5001` with interactive Swagger API docs at `http://127.0.0.1:5001/docs`.
* **Zero-Downtime Fallback:** If the AI microservice is not started, the Flask backend automatically falls back to in-process execution.
* For complete details and merging instructions, see [AI_MICROSERVICE_GUIDE.md](AI_MICROSERVICE_GUIDE.md).

### ⚡ 1-Click Master Launcher (Windows)
Alternatively, double-click **`START_NEXUS.bat`** in the project root to automatically launch Frontend, Backend, and AI Microservice together in 1 click!

---

## 🐳 Docker Deployment (Alternative)
If you prefer not to install Redis and Python locally, you can run the entire backend stack using Docker Compose:

```bash
docker-compose up --build
```
This will automatically spin up the Flask Gunicorn server and the Redis rate-limiter in isolated containers.

---

## 🧠 Machine Learning & AI
The core predictive engine uses a Random Forest model trained on 50,000 synthetic patient records mapping 49 clinical symptoms. 
* The optimized `disease_rf_model.pkl` (24MB) is included in the repository so the engine works out-of-the-box.
* The massive 150MB+ raw `.csv` datasets and 200MB+ test models have been intentionally excluded via `.gitignore` to keep the repository lightweight and comply with GitHub's file limits.

---

## 🏗️ Architectural Boundaries: Firestore vs. REST

EHR Nexus uses a hybrid data-sync architecture:
1. **Real-time Read Boundary (Firestore Snapshots)**: Dashboard views and scheduling lists establish real-time Firestore `onSnapshot` connections to show instant state updates without manual polling.
2. **Transactional Write Boundary (Flask REST API)**: All updates, creations, bookings, and deletions MUST be sent as HTTP requests to the Python/Flask backend. Clients are forbidden from writing directly to Firestore.
3. **Data Flow**: Client `POST/PUT` -> Flask Backend (validates data, triggers audit logs & AI scoring, writes to Firestore) -> Firestore triggers updates -> Frontend `onSnapshot` renders UI changes.