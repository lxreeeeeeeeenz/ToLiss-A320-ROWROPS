@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\install.ps1" -Uninstall -Aircraft "%~1"
echo.
pause
