@echo off
echo ========================================
echo Connecting phone via USB port forwarding
echo ========================================
echo.
"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe" devices
echo.
"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe" reverse tcp:5000 tcp:5000
if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo [SUCCESS] Port 5000 forwarded!
    echo You can now log in on your phone with:
    echo http://127.0.0.1:5000/api/v1/
    echo ========================================
) else (
    echo.
    echo [ERROR] Failed to reverse port.
    echo Make sure your phone is connected and USB debugging is enabled.
)
echo.
pause

