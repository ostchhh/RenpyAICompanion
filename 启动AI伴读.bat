@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    "%~dp0.venv\Scripts\python.exe" -c "import PySide6, httpx, markdown" >nul 2>&1
    if not errorlevel 1 (
        start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app\main.py"
        exit /b 0
    )
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_and_run.ps1"
exit /b %errorlevel%
