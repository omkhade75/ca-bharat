@echo off
title CA Bharat AI - Update & Schema Migration
setlocal
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "REPO_ROOT=%%~fI"

echo [1/3] Creating pre-update backup...
call "%SCRIPT_DIR%Backup_CA_Bharat_Data.bat" < nul

echo [2/3] Updating backend dependencies & running safe database schema init/migrations...
cd /d "%REPO_ROOT%\backend"
set "PYTHONPATH=%REPO_ROOT%\backend"
python -m pip install -r requirements.txt --quiet
python -c "from app.db.session import init_db; init_db(); print('Schema upgrade verified.')"

echo [3/3] Rebuilding frontend bundle...
cd /d "%REPO_ROOT%"
call npm run build

echo Update & migration finished cleanly.
endlocal
