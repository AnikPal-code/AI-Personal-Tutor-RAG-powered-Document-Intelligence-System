@echo off
setlocal
cd /d "%~dp0frontend" || exit /b 1

set "TUTOR_PYTHON=python"
if exist "%~dp0backend\.venv\Scripts\python.exe" set "TUTOR_PYTHON=%~dp0backend\.venv\Scripts\python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "TUTOR_PYTHON=%~dp0.venv\Scripts\python.exe"

echo Open AI Tutor at http://127.0.0.1:3000
"%TUTOR_PYTHON%" -m http.server 3000 --bind 127.0.0.1
