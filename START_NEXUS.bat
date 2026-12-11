@echo off
setlocal
rem Use the same diagnostic engine as the live server (original). Change to codex to try the research engine.
set "NEXUS_LOCAL_LAUNCH=1"
set "EHR_DIAGNOSTIC_ENGINE=original"
cd /d "%~dp0"
rem Local startup follows this checkout's saved external-file pointer. Explorer
rem and older terminals can retain a stale NEXUS_ENV_FILE after configuration.
rem Operators can explicitly retain process selection with the opt-in below.
if /i not "%NEXUS_LAUNCHER_USE_PROCESS_ENV%"=="1" (
    if exist "%~dp0backend-api\.env" (
        for /f "usebackq tokens=1,* delims==" %%A in ("%~dp0backend-api\.env") do if "%%A"=="NEXUS_ENV_FILE" set "NEXUS_ENV_FILE=%%~B"
    )
)
set "NEXUS_PYTHON=%~dp0backend-api\venv\Scripts\python.exe"
if not exist "%NEXUS_PYTHON%" set "NEXUS_PYTHON=python"
set "NEXUS_AI_PYTHON=%~dp0Ai-System\venv\Scripts\python.exe"
if not exist "%NEXUS_AI_PYTHON%" set "NEXUS_AI_PYTHON=%NEXUS_PYTHON%"
if /i "%~1"=="--web" goto web_service
if /i "%~1"=="--api" goto api_service
if /i "%~1"=="--ai" goto ai_service
if /i "%~1"=="--worker" goto worker_service
if /i "%~1"=="--ai-check" goto ai_check
if /i "%~1"=="--ngrok" goto ngrok_service

title EHR Nexus Master Launcher
echo ===================================================
echo             Starting EHR Nexus System
echo ===================================================
where node >nul 2>nul
if errorlevel 1 goto missing_node
rem Check the installed tools, not just the folder: an emptied node_modules still "exists".
if not exist "frontend-web\node_modules\.bin\vite.cmd" goto missing_web
if not exist "frontend-web\node_modules\react\package.json" goto missing_web
"%NEXUS_PYTHON%" --version
if errorlevel 1 goto missing_python
"%NEXUS_AI_PYTHON%" "%~dp0Ai-System\start_ai_service.py" --check
if errorlevel 2 goto invalid_configuration
if errorlevel 1 goto missing_ai
if /i "%~1"=="--check" exit /b 0

echo [1/5] Launching Frontend Web...
start "EHR Nexus Frontend" cmd /d /k call "%~f0" --web
echo [2/5] Launching Backend API...
start "EHR Nexus Backend" cmd /d /k call "%~f0" --api
echo [3/5] Launching AI Service...
start "EHR Nexus AI Service" cmd /d /k call "%~f0" --ai
echo [4/5] Launching Durable Calculation Worker...
start "EHR Nexus Worker" cmd /d /k call "%~f0" --worker
echo [5/5] Starting ngrok for sandbox payment callbacks...
call :launch_ngrok

where adb >nul 2>nul
if not errorlevel 1 (
    adb reverse tcp:5000 tcp:5000 >nul 2>nul
)

echo.
echo Services launched. Verify readiness before use:
echo   Frontend: http://localhost:5173
echo   API:      http://127.0.0.1:5000/api/v1/ready
echo   AI:       http://127.0.0.1:5001/health
echo   ngrok:    http://127.0.0.1:4040 - check its terminal for the HTTPS forwarding URL
echo If the ngrok URL changes, update the PayMongo test webhook endpoint.
timeout /t 5 >nul
exit /b 0

:web_service
cd /d "%~dp0frontend-web"
call npm.cmd run dev
exit /b %errorlevel%

:api_service
cd /d "%~dp0backend-api"
"%NEXUS_PYTHON%" app.py
exit /b %errorlevel%

:ai_service
cd /d "%~dp0Ai-System"
"%NEXUS_AI_PYTHON%" start_ai_service.py
exit /b %errorlevel%

:worker_service
cd /d "%~dp0backend-api"
"%NEXUS_PYTHON%" worker.py
exit /b %errorlevel%

:ai_check
cd /d "%~dp0Ai-System"
"%NEXUS_AI_PYTHON%" start_ai_service.py --check
exit /b %errorlevel%

:launch_ngrok
where ngrok >nul 2>nul
if errorlevel 1 goto missing_ngrok
rem Always give ngrok its own visible window. A tunnel left running without a
rem window (for example after its window was closed) is stopped and restarted.
tasklist /fi "imagename eq ngrok.exe" 2>nul | find /i "ngrok.exe" >nul
if not errorlevel 1 (
    echo Restarting ngrok in its own window...
    taskkill /im ngrok.exe /f >nul 2>nul
    timeout /t 2 >nul
)
start "EHR Nexus ngrok" cmd /d /k call "%~f0" --ngrok
exit /b 0

:ngrok_status
powershell.exe -NoProfile -NonInteractive -Command "try { $t = Invoke-RestMethod -Uri 'http://127.0.0.1:4040/api/tunnels' -TimeoutSec 2; if (@($t.tunnels | Where-Object { $_.proto -eq 'https' -and $_.config.addr -in @('5000','localhost:5000','127.0.0.1:5000','http://localhost:5000','http://127.0.0.1:5000') }).Count -gt 0) { exit 0 }; exit 1 } catch { exit 1 }"
exit /b %errorlevel%

:ngrok_running
echo ngrok already forwards HTTPS traffic to port 5000. Keeping the existing tunnel.
exit /b 0

:ngrok_service
where ngrok >nul 2>nul
if errorlevel 1 goto missing_ngrok
echo Keep this window open: it connects the live site to this computer's backend.
echo Keep this window open for PayMongo sandbox callbacks.
echo Use the HTTPS forwarding URL with /api/v1/payments/webhook in PayMongo test mode.
ngrok http 5000
exit /b %errorlevel%

:missing_ngrok
echo [WARNING] ngrok was not found on PATH. The core services can still run.
echo Install ngrok and configure its authtoken, then run START_NEXUS.bat --ngrok.
exit /b 1

:missing_node
echo [ERROR] Node.js was not found. Install Node 24.22.0.
pause
exit /b 1
:missing_python
echo [ERROR] Python was not found. Set up the backend Python 3.12 environment.
pause
exit /b 1
:missing_web
echo [ERROR] Frontend dependencies are missing or incomplete.
echo         Fix: open a terminal in the frontend-web folder and run:  npm ci
echo         (takes about 10 minutes; needs internet). Then run START_NEXUS.bat again.
pause
exit /b 1
:missing_ai
echo [ERROR] AI startup check failed. Configure its secret and install Ai-System/requirements.lock.txt in the selected Python environment.
pause
exit /b 1

:invalid_configuration
echo [ERROR] The configured external environment or AI secret file could not be loaded.
echo Check the NEXUS_ENV_FILE pointer in backend-api\.env and access to its target.
echo If intentionally using a process override, correct it or unset NEXUS_LAUNCHER_USE_PROCESS_ENV.
echo The exact safe reason is recorded in .cache\startup\ai-last-failure.json.
if /i "%~1"=="--check" exit /b 2
pause
exit /b 2
