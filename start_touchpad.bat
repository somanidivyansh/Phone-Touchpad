@echo off
setlocal
cd /d "%~dp0"

set "PY_CMD="
if exist ".venv\Scripts\python.exe" (
    set "PY_CMD=.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [Error] Python 3.11+ was not found on PATH.
        echo Install Python from https://www.python.org/downloads/ and check "Add python.exe to PATH".
        pause
        exit /b 1
    )
    python -c "import fastapi, uvicorn, PIL" >nul 2>&1
    if errorlevel 1 (
        echo Setting up isolated .venv and installing dependencies for first run...
        python -m venv .venv
        if errorlevel 1 (
            echo [Error] Failed to create virtual environment.
            pause
            exit /b 1
        )
        ".venv\Scripts\python.exe" -m pip install --upgrade pip
        ".venv\Scripts\python.exe" -m pip install -r requirements.txt
        if errorlevel 1 (
            echo [Error] Failed to install dependencies from requirements.txt.
            pause
            exit /b 1
        )
    )
    if exist ".venv\Scripts\python.exe" (
        set "PY_CMD=.venv\Scripts\python.exe"
    ) else (
        set "PY_CMD=python"
    )
)

"%PY_CMD%" app.py %*
if errorlevel 1 (
    echo.
    echo Phone Touchpad exited with an error. Press any key to close...
    pause >nul
)
