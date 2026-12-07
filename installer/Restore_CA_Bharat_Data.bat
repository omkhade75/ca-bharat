@echo off
title CA Bharat AI - Safe Database & Vault Restore
setlocal
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "REPO_ROOT=%%~fI"

if "%~1"=="" (
    echo Usage: Restore_CA_Bharat_Data.bat ^<path-to-ca_bharat_full_vault_TIMESTAMP.zip^>
    echo Backups are typically located in D:\CA_Bharat_Local_Data\backups\
    exit /b 1
)
set "BACKUP_ZIP=%~1"
if not exist "%BACKUP_ZIP%" (
    echo [ERROR] Backup file not found: %BACKUP_ZIP%
    exit /b 1
)

echo [1/2] Stopping any active app processes is recommended before restore.
echo [2/2] Restoring backup after taking a pre-restore safety snapshot...
cd /d "%REPO_ROOT%\backend"
set "PYTHONPATH=%REPO_ROOT%\backend"
python -c "import shutil, datetime, zipfile; from pathlib import Path; from app.db.session import get_local_data_root, DATABASE_URL; root = get_local_data_root(); ts = datetime.datetime.now().strftime('%%Y%%m%%d_%%H%%M%%S'); db_dst = Path(DATABASE_URL.replace('sqlite:///', '', 1)); pre_bak = root / 'backups' / f'pre_restore_{ts}.db'; db_dst.exists() and shutil.copy2(db_dst, pre_bak); zf = zipfile.ZipFile(r'%BACKUP_ZIP%', 'r'); [zf.extract(m, path=root) for m in zf.namelist() if not '..' in m]; print('RESTORE COMPLETE FROM:', r'%BACKUP_ZIP%')"
endlocal
