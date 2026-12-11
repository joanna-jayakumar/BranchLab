@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   BranchLab - Environment Setup (Windows 11 / Python 3.13)
echo ============================================================

set "PYTHON_EXE="
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
) else (
    for /f "delims=" %%I in ('where python 2^>nul') do (
        echo %%I | findstr /i "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PYTHON_EXE set "PYTHON_EXE=%%I"
        )
    )
)

if not defined PYTHON_EXE (
    echo [ERROR] Python 3.13 was not found. Please install Python 3.13 and re-run setup.bat.
    exit /b 1
)

echo [INFO] Using Python: "%PYTHON_EXE%"
"%PYTHON_EXE%" --version

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Creating virtual environment in .venv ...
    "%PYTHON_EXE%" -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        exit /b 1
    )
) else (
    echo [INFO] Virtual environment already exists.
)

echo [INFO] Installing dependencies from requirements.txt ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\pip.exe" install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    exit /b 1
)

if not exist "data" mkdir data
if not exist "exports" mkdir exports

echo.
echo [SUCCESS] BranchLab setup complete.
echo Run "run.bat" to launch BranchLab at http://127.0.0.1:5050
endlocal
