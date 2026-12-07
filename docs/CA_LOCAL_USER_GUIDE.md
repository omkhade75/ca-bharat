# CA Bharat AI — Chartered Accountant Local Installation & Operations Guide

## 1. Local Privacy & Storage Guarantee
CA Bharat AI runs **100% locally on your Windows laptop**:
- **SQLite Database & Private Vault:** Configured during setup (default: `D:\CA_Bharat_Local_Data`). Zero customer files or numbers are uploaded to external cloud servers, third-party AI APIs, Supabase, or S3.
- **OCR:** Uses local Windows OCR (`Windows.Media.Ocr`) or local Tesseract if installed.
- **Demo Mode Disabled:** Production CA setups set `STRICT_PRODUCTION_SECURITY=true` and `ALLOW_PROTOTYPE_AUTH=false` so demo quick-login is locked out.

## 2. First-Time Installation (3 Steps)
1. Right-click **`installer\Setup_CA_Bharat_AI.ps1`** -> **Run with PowerShell** (or run from terminal: `powershell -ExecutionPolicy Bypass -File installer\Setup_CA_Bharat_AI.ps1`).
2. Enter your preferred encrypted/BitLocker-protected local folder path (e.g., `D:\CA_Bharat_Local_Data`) when prompted. Setup automatically initializes SQLite, generates a unique local 256-bit `SESSION_SECRET_KEY`, and checks OCR readiness.
3. Double-click **`installer\Start_CA_Bharat_AI.bat`** to start the app and open `http://127.0.0.1:5173`, then register your CA Partner Firm account via **Register Firm**.

## 3. Daily Startup
Double-click **`installer\Start_CA_Bharat_AI.bat`**. You do not need to type manual Python or Node commands daily.

## 4. Backup & Restore Controls
- **Create Verified Backup:** Double-click **`installer\Backup_CA_Bharat_Data.bat`**. Creates an online consistent SQLite snapshot and encrypted-vault ZIP under `<DataRoot>\backups\`. Store a weekly copy on your firm's BitLocker USB/NAS drive.
- **Restore Backup:** Run `installer\Restore_CA_Bharat_Data.bat "<path_to_backup.zip>"`. Always captures a pre-restore safety snapshot before extracting.

## 5. Updating CA Bharat AI Safely
Run **`installer\Update_And_Migrate.bat`** after pulling or copying a new release folder. It backs up your active database first, installs dependencies, runs additive schema checks cleanly, and rebuilds the frontend.

## 6. Troubleshooting
| Symptom | Resolution |
|---|---|
| `PASSWORD_REQUIRED` on PDF upload | Re-upload supplying the taxpayer PDF password (`PAN + DOB` or bank format). |
| `REVIEW_REQUIRED` (`pan_mismatch`) | Document's extracted PAN differs from the active customer's PAN. Confirm ownership or delete and upload to the right customer. |
| `PARSING_FAILED` / Corrupt File | Ensure PDF opens cleanly in Adobe/Edge; avoid renamed executables or 0-byte scans. |
| Return blocked at Finalization Gate | Open **ITR Preparation Studio -> Finalization Gate** (`GET /api/filing/client/{id}/finalization-gate`) to resolve pending CA document reviews, reconciliation items, or missing mandatory fields. |
| Unfamiliar ITR form (`ITR-2`..`ITR-7`) | Use the extracted Excel/JSON workpapers and finalize tax computation in the official Income Tax Department offline utility as indicated by the CA disclaimer. |
