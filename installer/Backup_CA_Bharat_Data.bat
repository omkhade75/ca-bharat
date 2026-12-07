@echo off
title CA Bharat AI - Verified Local Backup
setlocal
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "REPO_ROOT=%%~fI"

cd /d "%REPO_ROOT%\backend"
set "PYTHONPATH=%REPO_ROOT%\backend"
python -c "import os, sqlite3, zipfile, datetime; from pathlib import Path; from app.db.session import get_local_data_root, DATABASE_URL; root = get_local_data_root(); ts = datetime.datetime.now().strftime('%%Y%%m%%d_%%H%%M%%S'); bak_dir = root / 'backups'; bak_dir.mkdir(parents=True, exist_ok=True); db_src = DATABASE_URL.replace('sqlite:///', '', 1); db_bak = bak_dir / f'ca_bharat_backup_{ts}.db'; src_conn = sqlite3.connect(db_src); dst_conn = sqlite3.connect(str(db_bak)); src_conn.backup(dst_conn); dst_conn.close(); src_conn.close(); zip_bak = bak_dir / f'ca_bharat_full_vault_{ts}.zip'; zf = zipfile.ZipFile(zip_bak, 'w', zipfile.ZIP_DEFLATED); zf.write(db_bak, arcname='database/ca_bharat.db'); [zf.write(p, arcname=str(p.relative_to(root))) for p in (root / 'firms').rglob('*') if p.is_file()] if (root / 'firms').exists() else None; zf.close(); print('SAFE BACKUP CREATED:', zip_bak)"
if errorlevel 1 (
    echo [ERROR] Backup failed. Check permissions and disk space.
    exit /b 1
)
echo Backup completed cleanly.
pause
