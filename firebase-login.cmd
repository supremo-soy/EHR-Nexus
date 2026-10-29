@echo off
setlocal
cd /d "%~dp0"
set "XDG_CONFIG_HOME=%~dp0.cache\firebase-auth"
set "NO_UPDATE_NOTIFIER=true"
if not exist "%XDG_CONFIG_HOME%" mkdir "%XDG_CONFIG_HOME%"
if errorlevel 1 exit /b 1
node "%~dp0security-tests\node_modules\firebase-tools\lib\bin\firebase.js" login
exit /b %errorlevel%
