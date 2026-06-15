@echo off
echo Starting EHR NEXUS...

echo Starting Backend API...
start "EHR NEXUS Backend" cmd /k "cd backend-api && python app.py"

echo Starting Frontend Web...
start "EHR NEXUS Frontend" cmd /k "cd frontend-web && npm run dev"

echo Both servers are starting in separate windows.
