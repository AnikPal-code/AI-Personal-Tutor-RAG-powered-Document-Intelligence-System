@echo off
setlocal
cd /d "%~dp0backend" || exit /b 1

if exist "%~dp0.venv\Scripts\python.exe" (
    set "TUTOR_PYTHON=%~dp0.venv\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "TUTOR_PYTHON=%CD%\.venv\Scripts\python.exe"
) else (
    echo Create a virtual environment and install the dependencies listed in README.md.
    exit /b 1
)

echo Starting AI Tutor API at http://127.0.0.1:8000
"%TUTOR_PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
