@echo off
title EHR Nexus Master Launcher
echo ===================================================
echo             Starting EHR Nexus System
echo ===================================================

:: Check Node.js for Frontend
where node >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Node.js was not found! Please install Node.js to run the frontend.
    pause
    exit /b 1
)

:: Start the React Frontend in a new window
echo [1/2] Launching Frontend Web (Vite on http://localhost:5173)...
start "EHR Nexus Frontend" cmd /k "cd frontend-web && npm run dev"

:: Start the Flask Backend API
echo [2/2] Launching Backend API (Flask on http://localhost:5000)...
cd backend-api

:: Case A: Virtual environment exists
if exist "venv\Scripts\activate.bat" (
    start "EHR Nexus Backend" cmd /k "cd backend-api && .\venv\Scripts\activate && python app.py"
    goto success
)

:: Case B: System Python exists
where python >nul 2>nul
if %errorlevel% equ 0 (
    start "EHR Nexus Backend" cmd /k "cd backend-api && python app.py"
    goto success
)

:: Case C: Python Launcher (py) exists
where py >nul 2>nul
if %errorlevel% equ 0 (
    start "EHR Nexus Backend" cmd /k "cd backend-api && py app.py"
    goto success
)

:: If Python is not installed
echo.
echo [WARNING] Python is not installed or not added to your system PATH!
echo The Frontend will run, but the Backend API requires Python 3.10 or 3.11.
echo Download Python at: https://www.python.org/downloads/
echo (Make sure to check the box "Add python.exe to PATH" during installation)
echo.
pause
exit /b 1

:success
echo.
echo ===================================================
echo   Both services initiated successfully!
echo   Frontend: http://localhost:5173
echo   Backend:  http://localhost:5000
echo ===================================================
timeout /t 5 >nul
