@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Run setup.bat first.
    exit /b 1
)

echo ============================================================
echo   BranchLab - Control Hazard and Branch Prediction Simulator
echo   Listening on http://127.0.0.1:5050
echo   Press Ctrl+C to stop the server.
echo ============================================================

".venv\Scripts\python.exe" app.py
endlocal
