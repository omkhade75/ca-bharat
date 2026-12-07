# CA Bharat AI — Local-Only Windows Startup Script
# Runs FastAPI backend on 127.0.0.1:8000 and Vite frontend on 127.0.0.1:5173
# All customer databases and documents remain strictly on this laptop inside D:/CA_Bharat_Local_Data/

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"

$env:CA_BHARAT_DATA_ROOT = "D:/CA_Bharat_Local_Data"
$env:DATABASE_URL = "sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db"
$env:LOCAL_ONLY_MODE = "true"
$env:DISABLE_EXTERNAL_AI = "true"
$env:VITE_API_URL = "http://127.0.0.1:8000"
$env:VITE_LOCAL_ONLY = "true"

Write-Host "Starting CA Bharat AI in strict Local-Only Mode..."
Write-Host "Data Root : $env:CA_BHARAT_DATA_ROOT"
Write-Host "Database  : $env:DATABASE_URL"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackendDir'; `$env:CA_BHARAT_DATA_ROOT='D:/CA_Bharat_Local_Data'; `$env:DATABASE_URL='sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db'; `$env:LOCAL_ONLY_MODE='true'; `$env:DISABLE_EXTERNAL_AI='true'; python run_server.py"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$RepoRoot'; `$env:VITE_API_URL='http://127.0.0.1:8000'; `$env:VITE_LOCAL_ONLY='true'; npm run dev -- --host 127.0.0.1 --port 5173"

Write-Host "Frontend URL: http://127.0.0.1:5173"
Write-Host "Backend URL : http://127.0.0.1:8000 (Docs: http://127.0.0.1:8000/docs)"
