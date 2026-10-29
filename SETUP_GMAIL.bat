@echo off
setlocal
cd /d "%~dp0"
"%~dp0backend-api\venv\Scripts\python.exe" "%~dp0backend-api\scripts\setup_gmail_invitations.py"
pause
