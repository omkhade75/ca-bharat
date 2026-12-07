@echo off
title CA Bharat AI - Local Desktop Launcher
setlocal enabledelayedexpansion
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "REPO_ROOT=%%~fI"

echo ============================================================
echo   CA Bharat AI - Strictly Local Tax Preparation Suite
echo   All taxpayer documents stay 100%% on this laptop.
echo ============================================================

if not exist "%REPO_ROOT%\backend\.env" (
    echo [INFO] First-time run detected. Running setup wizard...
    powershell -ExecutionPolicy Bypass -File "%SCRIPT_DIR%Setup_CA_Bharat_AI.ps1"
)

echo [1/3] Starting local Python backend on http://127.0.0.1:8000 ...
start "CA Bharat Backend" /min cmd /c "cd /d "%REPO_ROOT%\backend" && set PYTHONPATH=%REPO_ROOT%\backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

timeout /t 3 /nobreak >nul

echo [2/3] Starting local frontend interface on http://127.0.0.1:5173 ...
if exist "%REPO_ROOT%\dist\index.html" (
    start "CA Bharat Frontend" /min cmd /c "cd /d "%REPO_ROOT%" && npx vite preview --host 127.0.0.1 --port 5173"
) else (
    start "CA Bharat Frontend" /min cmd /c "cd /d "%REPO_ROOT%" && npm run dev -- --host 127.0.0.1 --port 5173"
)

timeout /t 2 /nobreak >nul
echo [3/3] Opening CA Bharat AI in your default browser...
start "" "http://127.0.0.1:5173"

echo.
echo CA Bharat AI is running locally. Close the minimized Backend/Frontend windows to exit.
endlocal
