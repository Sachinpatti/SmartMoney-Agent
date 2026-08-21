@echo off
title NSE Daily Institutional F^&O Dashboard
echo ===================================================
echo   DAILY INSTITUTIONAL F^&O DATA DASHBOARD
echo ===================================================
echo.

echo [1/4] Fetching latest changes from GitHub...
echo ---------------------------------------------------
git pull
if errorlevel 1 (
    echo [NOTE] Git pull skipped or not in a git repo. Continuing...
)

echo.
echo [2/4] Setting up Python virtual environment...
echo ---------------------------------------------------
IF NOT EXIST "movement_env\Scripts\activate.bat" (
    echo Creating virtual environment "movement_env"...
    python -m venv movement_env
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        echo Please ensure Python is installed and added to PATH.
        pause
        exit /b 1
    )
)

echo Activating environment...
call movement_env\Scripts\activate.bat

echo.
echo [3/4] Checking dependencies...
echo ---------------------------------------------------
IF EXIST "requirements.txt" (
    pip install -r requirements.txt --quiet --disable-pip-version-check
) ELSE (
    echo requirements.txt not found, skipping installation...
)

echo.
echo [4/4] Generating Daily F^&O Dashboard...
echo ---------------------------------------------------
python run_daily.py

echo.
echo ===================================================
echo Execution finished. Press any key to close this window.
echo ===================================================
pause >nul
