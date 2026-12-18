@echo off
setlocal
cd /d "%~dp0" || exit /b 1

start "AI Tutor Backend" cmd /k call start_backend.bat
start "AI Tutor Frontend" cmd /k call start_frontend.bat
