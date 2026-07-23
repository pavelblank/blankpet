@echo off
cd /d "%~dp0"

REM === BLANKPET - Double click to start your pet ===

if not exist "storage\" mkdir storage

REM === First time? Install everything ===
if not exist "venv\" (
    echo.
    echo   Setting up BLANKPET for the first time...
    echo   Please wait, this only happens once...
    echo.
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt >nul 2>&1
    echo installed > "storage\.installed"
    if not exist "storage\memory.db" python seed_demo.py >nul 2>&1
    echo   Setup complete!
    echo.
)

REM === Kill any existing BLANKPET processes ===
taskkill /F /IM python.exe /FI "WINDOWTITLE eq BLANKPET*" >nul 2>&1
timeout /t 1 /nobreak >nul

REM === Kill BLANKPET server on port 8010 ===
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8010 ^| findstr LISTENING') do taskkill /F /PID %%a >nul 2>&1
timeout /t 2 /nobreak >nul

REM === Start pet in background and open admin in browser ===
call venv\Scripts\activate.bat

REM === Launch floating pet (this IS the pet on your screen) ===
REM === Server starts in background from pet.py ===
REM === Browser opens automatically after 5 seconds ===
python pet.py
