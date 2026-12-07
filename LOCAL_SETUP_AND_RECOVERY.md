# CA Bharat AI — Local-Only Windows Operation, Backup & Recovery Guide

## 1. Local Data Residency Architecture

All customer databases, documents, extracted artifacts, and backups stay strictly on this laptop outside the Git repository:

```text
D:/CA_Bharat_Local_Data/
  database/
    ca_bharat.db                  # Local SQLite WAL database
  firms/
    <firm_id>/
      <customer_id>_<sanitized_name>/
        AY_<YYYY_YY>/
          01_original_documents/  # Immutable uploaded PDFs/XLSX/CSV
          02_extracted_json/      # Deterministic extracted field JSON artifacts
          03_extracted_excel/     # Excel workpapers
          04_validation/          # Schema & cross-verification findings
          05_reconciliation/      # 3-way reconciliation findings
          06_tax_computation/     # Old vs New Regime computations
          07_itr_preparation/     # ITR packages & ITR-V acknowledgements
          08_financial_insights/  # Advisory insight reports
  backups/                        # Local backup snapshots
```

---

## 2. Windows Startup Procedure (100% Offline / Localhost)

### Option A — One-Command Launcher
From PowerShell inside `D:\projects\ca Bharat`:
```powershell
.\start_local.ps1
```
Opens:
- **Frontend UI:** `http://127.0.0.1:5173`
- **Backend API:** `http://127.0.0.1:8000` (Swagger Docs: `http://127.0.0.1:8000/docs`)

### Option B — Manual Two-Terminal Start
**Terminal 1 (Backend):**
```powershell
cd "D:\projects\ca Bharat\backend"
$env:CA_BHARAT_DATA_ROOT = "D:/CA_Bharat_Local_Data"
$env:DATABASE_URL = "sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db"
$env:LOCAL_ONLY_MODE = "true"
$env:DISABLE_EXTERNAL_AI = "true"
python run_server.py
```

**Terminal 2 (Frontend):**
```powershell
cd "D:\projects\ca Bharat"
$env:VITE_API_URL = "http://127.0.0.1:8000"
$env:VITE_LOCAL_ONLY = "true"
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 3. Local Backup & Recovery Procedure

### Creating a Local Backup Snapshot
1. **Automated API Recovery Bundle (CA Partner):**
   - Call `POST /api/storage/backup` while signed in as `CA_PARTNER` to export a firm-scoped `.zip` archive with SHA-256 verification.
2. **Direct Laptop Folder Backup:**
   - Stop the backend server cleanly (or use SQLite online backup), then copy:
     - `D:\CA_Bharat_Local_Data\database\ca_bharat.db`
     - `D:\CA_Bharat_Local_Data\firms\`
   - Store timestamped copies in `D:\CA_Bharat_Local_Data\backups\` or an encrypted external drive:
   ```powershell
   $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
   $dest = "D:\CA_Bharat_Local_Data\backups\full_snapshot_$stamp"
   New-Item -ItemType Directory -Force -Path $dest | Out-Null
   Copy-Item "D:\CA_Bharat_Local_Data\database\ca_bharat.db" "$dest\ca_bharat.db"
   Copy-Item -Recurse "D:\CA_Bharat_Local_Data\firms" "$dest\firms"
   ```

### Restoring From Local Backup
1. Stop the running FastAPI backend server.
2. Preserve current corrupted files if any (`Rename-Item ca_bharat.db ca_bharat.corrupt.bak`).
3. Restore `ca_bharat.db` into `D:\CA_Bharat_Local_Data\database\ca_bharat.db` and `firms\` into `D:\CA_Bharat_Local_Data\firms\`.
4. Verify database & vault integrity cleanly after restart:
   - Call `GET http://127.0.0.1:8000/health/db`
   - As `CA_PARTNER`, call `GET http://127.0.0.1:8000/api/storage/integrity-check`
