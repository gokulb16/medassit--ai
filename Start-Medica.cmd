@echo off
cd /d "%~dp0"
where python >nul 2>nul || (echo Install Python 3.11 or 3.12 and add it to PATH, then retry.& pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || (pause & exit /b 1)
)
if not exist ".venv\booking-ready" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (pause & exit /b 1)
    echo ready>".venv\booking-ready"
)
".venv\Scripts\python.exe" server.py
pause
