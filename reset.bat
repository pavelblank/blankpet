@echo off
cd /d "%~dp0"
echo.
echo   WARNING: This will delete all data and virtual environment.
echo.
set /p confirm="  Type YES to confirm: "
if "%confirm%"=="YES" (
    echo Resetting...
    if exist "venv\" rmdir /s /q venv
    if exist "storage\" rmdir /s /q storage
    echo Done! Run start.bat to set up fresh.
) else (
    echo Cancelled.
)
pause
