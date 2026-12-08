<#
.SYNOPSIS
  CA Bharat AI — Local Windows Setup & Initialization Script (Non-Technical CA Friendly)
.DESCRIPTION
  Configures a strictly local-only installation:
  - Lets the CA choose a private local data folder (default: D:\CA_Bharat_Local_Data)
  - Generates a strong cryptographic local SESSION_SECRET_KEY & writes backend\.env
  - Disables demo authentication by default for Real CA mode
  - Initializes isolated SQLite database & required directory tree
  - Validates local OCR engine availability (Tesseract or Windows Media OCR)
#>
param(
    [string]$DataRoot = "D:\CA_Bharat_Local_Data",
    [switch]$NonInteractive,
    [switch]$SkipPipInstall,
    [switch]$AllowDemoAuth
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"

Write-Host "=== CA Bharat AI — Local Setup & Configuration ===" -ForegroundColor Cyan

if (-not $NonInteractive) {
    $promptPath = Read-Host "Enter private local data directory [Default: $DataRoot]"
    if ($promptPath -and $promptPath.Trim().Length -gt 0) {
        $DataRoot = $promptPath.Trim()
    }
}

$DataRoot = $DataRoot.Replace("\", "/")
foreach ($sub in @("database", "backups", "exports", "firms", "logs")) {
    $target = Join-Path ($DataRoot.Replace("/", "\")) $sub
    New-Item -ItemType Directory -Force -Path $target | Out-Null
}

# Generate 64-char random cryptographic secret + two independent Fernet keys locally
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = New-Object byte[] 32
$rng.GetBytes($bytes)
$sessionSecret = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""

$docBytes = New-Object byte[] 32
$rng.GetBytes($docBytes)
$docEncKey = [Convert]::ToBase64String($docBytes).Replace("+", "-").Replace("/", "_")

$bkpBytes = New-Object byte[] 32
$rng.GetBytes($bkpBytes)
$bkpEncKey = [Convert]::ToBase64String($bkpBytes).Replace("+", "-").Replace("/", "_")

$dbFile = "$DataRoot/database/ca_bharat.db"
$strictFlag = if ($AllowDemoAuth) { "false" } else { "true" }
$protoFlag = if ($AllowDemoAuth) { "true" } else { "false" }

$envContent = @"
LOCAL_ONLY_MODE=true
DISABLE_EXTERNAL_AI=true
ENVIRONMENT=production
STRICT_PRODUCTION_SECURITY=$strictFlag
ALLOW_PROTOTYPE_AUTH=$protoFlag
CA_BHARAT_DATA_ROOT=$DataRoot
DATABASE_URL=sqlite:///$dbFile
SESSION_SECRET_KEY=$sessionSecret
DOCUMENT_ENCRYPTION_KEY=$docEncKey
BACKUP_ENCRYPTION_KEY=$bkpEncKey
BACKUP_RETENTION_COUNT=10
BACKUP_RETENTION_DAYS=90
"@

$envPath = Join-Path $BackendDir ".env"
if (Test-Path $envPath) {
    Copy-Item $envPath "$envPath.pre_setup.bak" -Force
}
Set-Content -Path $envPath -Value $envContent -Encoding UTF8

# Save portable launcher configuration
$cfgPath = Join-Path $PSScriptRoot "ca_bharat_config.json"
@{
    data_root = $DataRoot
    database_path = $dbFile
    configured_at = (Get-Date).ToString("o")
    real_ca_mode = (-not $AllowDemoAuth)
} | ConvertTo-Json | Set-Content -Path $cfgPath -Encoding UTF8

if (-not $SkipPipInstall) {
    $reqPath = Join-Path $BackendDir "requirements.txt"
    if (Test-Path $reqPath) {
        Write-Host "Installing Python backend dependencies..."
        python -m pip install -r $reqPath --quiet
    }
}

Write-Host "Initializing local SQLite database schema at $dbFile..."
Push-Location $BackendDir
$env:PYTHONPATH = $BackendDir
python -c "from app.db.session import init_db; init_db(); print('SQLite schema initialized cleanly.')"
python -c "import json; from app.parsers.local_ocr import get_ocr_status; print('Local OCR status:', json.dumps(get_ocr_status()))"
Pop-Location

Write-Host "Setup complete! Launch the app anytime via installer\Start_CA_Bharat_AI.bat" -ForegroundColor Green
