@echo off
echo Starting EHR Nexus...

:: Start the Flask Backend API in a new window
echo Starting Backend API...
start "EHR Nexus Backend" cmd /k "cd backend-api && .\venv\Scripts\activate && python app.py"

:: Start the React Frontend in a new window
echo Starting Frontend Web...
start "EHR Nexus Frontend" cmd /k "cd frontend-web && npm run dev"

echo Both services are starting up! You can safely close this small window.
