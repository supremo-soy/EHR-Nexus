@echo off
setlocal
cd /d "%~dp0"
set "NEXUS_PYTHON=%~dp0backend-api\venv\Scripts\python.exe"
if not exist "%NEXUS_PYTHON%" set "NEXUS_PYTHON=python"
set "NEXUS_AI_PYTHON=%~dp0Ai-System\venv\Scripts\python.exe"
if not exist "%NEXUS_AI_PYTHON%" set "NEXUS_AI_PYTHON=%NEXUS_PYTHON%"
if /i "%~1"=="--web" goto web_service
if /i "%~1"=="--api" goto api_service
if /i "%~1"=="--ai" goto ai_service
if /i "%~1"=="--worker" goto worker_service
if /i "%~1"=="--ai-check" goto ai_check

title EHR Nexus Master Launcher
echo ===================================================
echo             Starting EHR Nexus System
echo ===================================================
where node >nul 2>nul
if errorlevel 1 goto missing_node
if not exist "frontend-web\node_modules" goto missing_web
"%NEXUS_PYTHON%" --version
if errorlevel 1 goto missing_python
"%NEXUS_AI_PYTHON%" "%~dp0Ai-System\start_ai_service.py" --check
if errorlevel 1 goto missing_ai

echo [1/4] Launching Frontend Web...
start "EHR Nexus Frontend" cmd /d /k call "%~f0" --web
echo [2/4] Launching Backend API...
start "EHR Nexus Backend" cmd /d /k call "%~f0" --api
echo [3/4] Launching AI Service...
start "EHR Nexus AI Service" cmd /d /k call "%~f0" --ai
echo [4/4] Launching Durable Calculation Worker...
start "EHR Nexus Worker" cmd /d /k call "%~f0" --worker

echo.
echo Services launched. Verify readiness before use:
echo   Frontend: http://localhost:5173
echo   API:      http://127.0.0.1:5000/api/v1/ready
echo   AI:       http://127.0.0.1:5001/health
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

:missing_node
echo [ERROR] Node.js was not found. Install Node 24.15.
pause
exit /b 1
:missing_python
echo [ERROR] Python was not found. Set up the backend Python 3.12 environment.
pause
exit /b 1
:missing_web
echo [ERROR] Frontend dependencies are missing. Run npm ci in frontend-web.
pause
exit /b 1
:missing_ai
echo [ERROR] AI startup check failed. Configure its secret and install Ai-System/requirements.lock.txt in the selected Python environment.
pause
exit /b 1
