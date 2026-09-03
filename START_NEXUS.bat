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

:: Start the React Frontend in a new window
echo [1/2] Launching Frontend Web (http://localhost:5173)...
start "EHR Nexus Frontend" cmd /k "cd /d ""%~dp0frontend-web"" && npm run dev"

:: Start the Flask Backend API in a new window
echo [2/2] Launching Backend API (http://localhost:5000)...
start "EHR Nexus Backend" cmd /k "cd /d ""%~dp0backend-api"" && .\venv\Scripts\activate && python app.py"

echo.
echo ===================================================
echo   Both services initiated!
echo   Frontend: http://localhost:5173
echo   Backend:  http://localhost:5000
echo ===================================================
timeout /t 5 >nul
