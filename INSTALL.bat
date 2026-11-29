@echo off
rem Double-click, or drag your A320 folder onto this file.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\install.ps1" -Aircraft "%~1"
echo.
pause
