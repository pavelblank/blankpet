@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat
echo Seeding demo data...
python seed_demo.py
echo Done!
pause
