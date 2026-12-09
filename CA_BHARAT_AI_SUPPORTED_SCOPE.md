# CA BHARAT AI — SUPPORTED STATUTORY SCOPE (AY 2024-25 TO AY 2026-27)

## 1. Forms Supported for CA-Reviewed Preparation

### ITR-1 (Sahaj)
- Resident Individuals (not RNOR/NR), Total Income <= ₹50,00,000, up to 1 House Property, Salary/Pension, Other Sources (`Savings`, `FD`, `Dividend`, `Family Pension u/s 57(iia)`), Agricultural Income <= ₹5,000.
- Deductions: `16(ia)` (`₹75k` New / `₹50k` Old), `80C`, `80CCD(1B)`, `80CCD(2)` (`CGOV`/`SGOV` 14% Old+New; `OTH`/`PSU` 10% Old / 10% New AY24-25 / 14% New AY25-26+; `PE` 0%), `80D` (separate Self & Parents + preventive checkup ₹5k cash-allowed + uninsured senior medical exp), `80DD`, `80E`, `80G`, `80GGA`, `80U`, `80TTA`/`80TTB`, `Sec 89(1)` (with `Form 10E` tracking).

### ITR-2
- All `ITR-1` items plus Multiple House Properties (`Sec 71(3A)` ₹2L loss set-off cap Old Regime / disallowed New Regime), Capital Gains (`Sec 111A`, `Sec 112A` scrip-wise Jan 31, 2018 grandfathering, `Sec 112`), CYLA/BFLA/CFL carry-forward losses, `ScheduleFA` / `ScheduleFSI` foreign assets/income, `ScheduleAL` (`> ₹50L` AY24-25 / `> ₹1Cr` AY25-26+), **`ScheduleVDA` u/s `115BBH`** (30% flat, no loss set-off), **`Schedule115AD`** (FII/FPI securities).

### ITR-3
- Business/Profession with actual books of accounts: `ManufacturingAccount`, `TradingAccount`, `PARTA_PL`, `PARTA_BS`, `ScheduleDPM` / `ScheduleDEP` (`Sec 32` >= 180 / < 180 day half-rate depreciation), `PARTA_OI` (`Sec 36`/`37`/`40`/`40A(3)`/`43B`), `ScheduleBP`, `ScheduleGST`, `AuditInfo` (`Sec 44AA`/`44AB` `3CA`/`3CB`-`3CD` metadata), `ScheduleVDA`, `Schedule115AD`, plus all `ITR-2` schedules.

### ITR-4 (Sugam)
- Presumptive Taxation: `Sec 44AD` (`6%` digital / `8%` cash, `₹2 Cr` / `₹3 Cr` if cash <= 5%), `Sec 44ADA` (`50%`, `₹50L` / `₹75L` if cash <= 5%), `Sec 44AE` goods carriages, `Form 10-IEA` opt-out tracking, `Schedule80DD` & `Schedule80G`.

---

## 2. Entity Forms Supported for Local Computation & Workpapers (Portal JSON Export Blocked Pending Full Node Mapping)
- **ITR-5 (Firms / LLPs / AOPs / BOIs):** `Sec 40(b)(iv)/(v)` partner interest (<=12%) & AY-specific remuneration tiers, `LLP` presumptive block, `AOP 40(ba)`/`167B`, `30%` flat + `12%` surcharge w/ MR, `Sec 115JC` AMT + `115JD` credit, local PDF/Excel/JSON workpaper.
- **ITR-6 (Companies):** `Sec 115BAA` (`25.168%`), `Sec 115BAB` (`17.16%`), Normal Domestic (`25%` <= ₹400 Cr / `30%`), Foreign (`35%` AY25-26+ / `40%` AY24-25), `MAT u/s 115JB` (`15%`), `115JAA` MAT credit, `Form 29B` UDIN gate, local PDF/Excel/JSON workpaper.
- **ITR-7 (Trusts/Charitable Institutions):** `12AB`/`10(23C)` registration gate, `15%` accumulation & `85%` application test, `Form 9A`, `Form 10`, `Sec 115BBC` anonymous donations (`30%`), `Sec 115BBI`, `Form 10B`/`10BB` audit gate, local PDF/Excel/JSON workpaper.

---

## 3. Unsupported / Explicitly Blocked Workflows
- Direct unattended submission to `incometax.gov.in` (CA Bharat AI never auto-submits returns; Registered ERI Software ID or ITD Offline Utility import is required externally).
- Portal JSON finalization for `ITR-5`, `ITR-6`, `ITR-7` (awaiting full CBDT schedule mapping; official reference schemas are stored locally).
- **Tax Year 2026-27 (Income-tax Act, 2025):** Return filing & JSON generation remain blocked until official CBDT schemas are released (`IncomeTaxAct2025Engine` provides isolated advance-tax estimation only).
- Standalone `Form 3CA/3CB-3CD` XML/JSON utility submission generation & `Sec 115TD` / `Sec 13(1)(c)-(d)` exit-tax computations.
