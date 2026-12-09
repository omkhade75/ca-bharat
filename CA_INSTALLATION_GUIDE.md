# CA BHARAT AI — WINDOWS INSTALLATION & BACKUP GUIDE

## 1. System Requirements
- **OS:** Windows 10 / Windows 11 (64-bit) with built-in **Windows Media OCR** (`en-US`/`en-GB`) or optional Tesseract OCR.
- **Runtime:** Python 3.11+ (`python --version`) and Node.js 20+ (`node --version`).
- **Storage:** Private local NTFS drive directory (default: `D:\CA_Bharat_Local_Data`).

---

## 2. Clean First-Time Setup (One-Click PowerShell Wizard)
1. Extract the clean CA Bharat AI application package to a local folder (e.g., `D:\CA_Bharat_AI`).
   - Verify **no pre-existing `.db`, `.key`, `.pem`, or `backend\.env` files** are present before running setup.
2. Right-click Windows PowerShell (or double-click `installer\Start_CA_Bharat_AI.bat`) and run:
   ```powershell
   cd D:\CA_Bharat_AI
   powershell -ExecutionPolicy Bypass -File .\installer\Setup_CA_Bharat_AI.ps1
   ```
3. Enter your chosen local data directory (default `D:\CA_Bharat_Local_Data`) when prompted. The setup script automatically:
   - Creates `database`, `backups`, `exports`, `firms`, and `logs` subdirectories.
   - Generates unique local random cryptographic secrets (`SESSION_SECRET_KEY`, `DOCUMENT_ENCRYPTION_KEY`, `BACKUP_ENCRYPTION_KEY`) in `backend\.env`.
   - Sets `LOCAL_ONLY_MODE=true`, `DISABLE_EXTERNAL_AI=true`, `STRICT_PRODUCTION_SECURITY=true`, `ALLOW_PROTOTYPE_AUTH=false`.
   - Installs Python backend requirements and initializes SQLite (`ca_bharat.db`).
   - Verifies local OCR availability (`WINDOWS_MEDIA_OCR`).

---

## 3. Daily Startup & Shutdown
- **Start:** Double-click `installer\Start_CA_Bharat_AI.bat`.
  - Backend starts locally at `http://127.0.0.1:8000`
  - Frontend launches at `http://127.0.0.1:5173` and opens in your browser.
- **Shutdown:** Close the two minimized `CA Bharat Backend` and `CA Bharat Frontend` command windows. Data flushes cleanly to SQLite.

---

## 4. Backup, Restore & Key Recovery
- **Encrypted Backup:** Run `installer\Backup_CA_Bharat_Data.bat` or click **Export Recovery Backup** inside CA Settings (`CA_PARTNER` only). Archives are stored locally under `D:\CA_Bharat_Local_Data\backups\` respecting retention (`BACKUP_RETENTION_COUNT=10`, `BACKUP_RETENTION_DAYS=90`; statutory milestone backups are preserved).
- **Restore:** Run `installer\Restore_CA_Bharat_Data.bat` and point to your backup `.zip` archive + matching `BACKUP_ENCRYPTION_KEY`.
- **CRITICAL KEY RECOVERY RULE:** Immediately store a printed or hardware-encrypted offline copy of `DOCUMENT_ENCRYPTION_KEY` and `BACKUP_ENCRYPTION_KEY` from `backend\.env` in the firm's physical safe. Without `DOCUMENT_ENCRYPTION_KEY` / `BACKUP_ENCRYPTION_KEY`, AES-encrypted client documents and backups cannot be decrypted on another machine.

---

## 5. Safe Application Updates
- Pull or copy updated application files (never overwriting `backend\.env` or `D:\CA_Bharat_Local_Data`), then run:
  ```bat
  installer\Update_And_Migrate.bat
  ```
