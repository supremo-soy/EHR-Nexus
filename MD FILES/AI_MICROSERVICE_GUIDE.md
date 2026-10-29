# EHR NEXUS - Clinical AI Microservice & Merging Guide

This guide provides instructions for developers, clinicians, and team members on how to run, test, and merge the **Dedicated Clinical AI Microservice (FastAPI on Port 5001)** and its resilient gateway.

---

## 🏛️ Architecture Overview

EHR NEXUS employs a decoupled microservice architecture:

```
[ Frontend: React Web (Port 5173) / Android Mobile App ]
                       │
                       ▼  (REST / Auth / Session Tokens)
          [ Backend API: Flask Gateway (Port 5000) ]
                       │
       Internal HTTP Call (AI_SERVICE_URL: http://127.0.0.1:5001)
         (With automatic, transparent local in-process fallback)
                       ▼
╔═════════════════════════════════════════════════════════════════════════╗
║               DEDICATED AI MICROSERVICE (Port 5001)                     ║
║                       Hosted inside: Ai-System/                         ║
║                                                                         ║
║  • Framework: FastAPI (Asynchronous ASGI + Uvicorn)                     ║
║  • Interactive Swagger Docs: http://localhost:5001/docs                 ║
║  • Random Forest ML Inference (Multi-class disease probabilities)       ║
║  • Clinical NLP & Context Negation ("denies fever", "no cough")         ║
║  • Hospital Emergency Risk Calculators (NEWS2, qSOFA, ACC/AHA ASCVD)    ║
║  • Real-Time Drug-Drug Interaction (DDI) & Allergy Screening            ║
║  • Smart OCR Document Parser for Lab Reports                            ║
║  • Explainable AI (XAI) Attribution Breakdown (Symptoms/Labs/History/ML)║
╚═════════════════════════════════════════════════════════════════════════╝
```

---

## 🚀 How to Run the Services

### Option A: The 1-Click Master Launcher (Windows)
Double-click **`START_NEXUS.bat`** in the repository root.
It will automatically launch all 3 services in separate windows:
1. `[1/3]` Frontend Web (`http://localhost:5173`)
2. `[2/3]` Backend Flask API (`http://localhost:5000`)
3. `[3/3]` Dedicated AI Microservice (`http://localhost:5001`)

---

### Option B: Running Manually (Terminal Commands)

#### 1. Start the AI Microservice (Port 5001)
```cmd
cd /d "d:\EHR NEXUS\Ai-System"
pip install -r requirements.txt
python start_ai_service.py
```
*Verify:* Open `http://localhost:5001/health` in your browser. You will see:
```json
{
  "status": "healthy",
  "uptime_seconds": 12.4,
  "models_loaded": true,
  "rf_model_active": true
}
```

#### 2. Start the Backend API (Port 5000)
```cmd
cd /d "d:\EHR NEXUS\backend-api"
venv\Scripts\activate
python app.py
```

#### 3. Start the Frontend (Port 5173)
```cmd
cd /d "d:\EHR NEXUS\frontend-web"
npm install
npm run dev
```

---

## 🛡️ Built-in Zero-Downtime Fallback

The backend uses a **Resilient Gateway Client Adapter** (`backend-api/services/ai/ai_client.py`):
* **When Port 5001 is Online:** All diagnostic and safety requests are routed asynchronously over HTTP to the FastAPI microservice.
* **When Port 5001 is Offline:** The backend **automatically and seamlessly executes the AI logic locally in-process**.
* **Result:** The web app and mobile app will **never crash** or show errors, even if developers forget to turn on the AI microservice!

---

## 🧪 Interactive API Documentation (Swagger UI)

With the AI service running, open:
👉 **`http://localhost:5001/docs`**

You will find live, interactive documentation for every endpoint:
* `POST /api/v1/ai/correlate`: Runs multi-modal disease prediction and returns Explainable AI (XAI) feature attribution percentages.
* `POST /api/v1/ai/medication-check`: Screens new prescriptions against current medications and allergies.
* `POST /api/v1/ai/alerts`: Evaluates patient vitals against clinical crisis thresholds.
* `POST /api/v1/ai/suggest`: Generates smart clinical SOAP suggestions.
* `POST /api/v1/ai/parse-lab-document`: Parses raw document OCR text into structured biomarker tables.
* `POST /api/v1/ai/calculate/news2`: National Early Warning Score 2 deterioration risk.
* `POST /api/v1/ai/calculate/qsofa`: Sepsis screening outside the ICU.
* `POST /api/v1/ai/calculate/ascvd`: 10-year cardiovascular risk calculator.

---

## 🔀 Step-by-Step: How to Merge to the `main` Codebase

When your team is ready to merge these enhancements into the primary production branch (`main`), follow these steps:

### Method 1: Via GitHub Pull Request (Recommended for Teams)
1. Go to the GitHub repository: [PaulBrad-Leigh/EHR-Nexus](https://github.com/PaulBrad-Leigh/EHR-Nexus).
2. Click on the **Pull requests** tab.
3. Click the green **New pull request** button.
4. Set:
   * **Base repository:** `PaulBrad-Leigh/EHR-Nexus` | **Base branch:** `main`
   * **Head repository:** `PaulBrad-Leigh/EHR-Nexus` | **Compare branch:** `enhanced-clinical-ai`
5. Title the PR:
   `feat: Dedicated FastAPI AI Microservice & Clinical Enhancements`
6. In the description, highlight:
   - Dedicated FastAPI microservice on port 5001 (`Ai-System/`)
   - Resilient gateway client with automatic local fallback (`backend-api/services/ai/ai_client.py`)
   - Explainable AI (XAI) feature attribution breakdown
   - Clinical dot-phrases (`.normal`, `.exam`, `.htn`, `.dm`), draft auto-save & crash recovery
   - Longitudinal biomarker SVG sparklines & dual-pane OCR inspection
   - Cursor-based pagination & optimistic UI updates
7. Click **Create pull request** and have Paul or Eugene review and click **Merge pull request**.

---

### Method 2: Via Git Command Line (Direct Merge)
If you have merge privileges and want to merge locally via git:

```bash
# 1. Ensure working directory is clean
git status

# 2. Switch to main and pull latest updates from remote
git checkout main
git pull origin main

# 3. Merge the enhanced-clinical-ai branch
git merge enhanced-clinical-ai -m "Merge branch 'enhanced-clinical-ai' into main: FastAPI AI microservice and clinical enhancements"

# 4. Run tests to verify clean integration
cd "backend-api"
python test_ai_modular.py
cd "../frontend-web"
npm run build

# 5. Push the merged main branch to GitHub
git push origin main
```
