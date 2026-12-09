# FINAL ACCEPTANCE CHECKLIST — CA BHARAT AI (PHASE 12)

## Part A: Automated Technical & Statutory Acceptance (Verified Before Pilot Handoff)

| Check ID | Verification Item | Status | Evidence / Reference |
|---|---|---|---|
| A1 | Phase 11 statutory modules committed & pushed cleanly to `origin/main` | **PASSED** | Commit `ec1d1c7` (`ec1d1c7a224f2da7ae2c15996262d06e2651973a`) |
| A2 | Backend regression suite (`pytest backend/tests -q`) | **PASSED (182+)** | Phase 11 baseline `182 passed` + `test_phase12_release_acceptance.py` (`3 passed`) |
| A3 | Frontend test suite (`npm test -- --run`) & Vite build | **PASSED** | `15` test files / `51` tests passed; `vite build` 609 modules built |
| A4 | Official CBDT AY 2026-27 schemas verified locally for `ITR-1..ITR-4` (SHA-256) | **PASSED** | 12 schemas (`AY 2024-25..2026-27`) verified in `OfficialSchemaRegistry` |
| A5 | Official CBDT AY 2026-27 reference schemas & Validation PDFs downloaded for `ITR-5/6/7` | **PASSED** | Downloaded from `incometax.gov.in` & SHA-256 verified locally (`portal export blocked` preserved) |
| A6 | `Income-tax Act, 2025` (`TY 2026-27`) isolation & fail-closed 1961 guard | **PASSED** | `test_phase11_act_2025_framework.py` passed (`schemas_supported=False`) |
| A7 | Local OCR verified offline on Windows laptop | **PASSED** | `WINDOWS_MEDIA_OCR` (`en-GB`, `en-US`), zero cloud OCR calls |
| A8 | Cross-format duplicate detection, wrong-PAN mismatch, null-over-zero, restart persistence | **PASSED** | Verified across Phase 7–12 acceptance suites |
| A9 | Clean installable Git package hygiene (no `.db`, `.key`, `.pem`, `.env` secrets) | **PASSED** | `git ls-files` shows only `.env.example`; installer PowerShell AST passes (`0` errors) |

---

## Part B: Supervised Pilot Sign-Off Checklist (To Be Completed by Practicing CA Partner)

- [ ] **1. Install & Key Escrow:** Run `installer\Setup_CA_Bharat_AI.ps1` on CA office laptop; record `DOCUMENT_ENCRYPTION_KEY` and `BACKUP_ENCRYPTION_KEY` in physical vault.
- [ ] **2. First Partner Account & Backup Test:** Create Partner login, onboard 1 synthetic test case (`investor_demo_evidence/phase_12_itd_utility_kit/`), export encrypted backup, and verify restore.
- [ ] **3. Windows ITD Common Offline Utility Cross-Check:** Download official `ITDe-Filing_5-2026-Setup-1.0.4.exe_.zip` from `incometax.gov.in`, open the 4 baseline JSON files in `investor_demo_evidence/phase_12_itd_utility_kit/`, and record parity against `comparison_baseline_table.json`.
- [ ] **4. Anonymized Real Document Pilot (3–5 Cases):** Process real Form 16, 26AS, AIS, Bank Statements, and GST summaries for Salaried, Shopkeeper (`44AD`), Freelancer (`44ADA`), Investor (`112A`/`VDA`), and Corporate (`ITR-6`) workpapers; verify 100% of figures against `ITR_<N>_Filing_Worksheet.xlsx`.
- [ ] **5. Clean Second Windows Workstation Validation:** Execute full `Setup_CA_Bharat_AI.ps1` -> `Start_CA_Bharat_AI.bat` on a clean second Windows 10/11 PC and confirm local dependency setup & OCR operation.

**CA Partner Sign-Off:** _______________________  **ICAI Membership No.:** ______________  **Date:** ______________
