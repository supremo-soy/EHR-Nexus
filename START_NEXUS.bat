@echo off
title EHR Nexus Master Launcher
echo ===================================================
echo             Starting EHR Nexus System
echo ===================================================

:: Ensure working directory is the script root
cd /d "%~dp0"

:: Check Node.js
where node >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Node.js was not found! Please install Node.js to run the frontend.
    pause
    exit /b 1
)

:: 1. Start the React Frontend
echo [1/3] Launching Frontend Web (http://localhost:5173)...
start "EHR Nexus Frontend" cmd /k "cd /d ""%~dp0frontend-web"" && npm run dev"

:: 2. Start the Flask Backend API
echo [2/3] Launching Backend API (http://localhost:5000)...
start "EHR Nexus Backend" cmd /k "cd /d ""%~dp0backend-api"" && if exist .\venv\Scripts\python.exe (.\venv\Scripts\python.exe app.py) else (python app.py)"

:: 3. Start the Dedicated AI Microservice
echo [3/3] Launching AI Microservice (http://localhost:5001)...
start "EHR Nexus AI Service" cmd /k "cd /d ""%~dp0Ai-System"" && if exist ""%~dp0backend-api\venv\Scripts\python.exe"" (""%~dp0backend-api\venv\Scripts\python.exe"" start_ai_service.py) else (python start_ai_service.py)"

echo.
echo ===================================================
echo   All 3 Services Initiated!
echo   - Frontend:      http://localhost:5173
echo   - Backend API:   http://localhost:5000
echo   - AI Service:    http://localhost:5001 (Docs: /docs)
echo ===================================================
timeout /t 5 >nul
