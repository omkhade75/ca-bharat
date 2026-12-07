# CA Bharat AI — Local Storage & Privacy Architecture (Verified)

## 1. Local-First Guarantees
- **Database Engine:** Local SQLite (`sqlite:///D:/CA_Bharat_Local_Data/database/ca_bharat.db` in runtime; isolated temporary SQLite under `%TEMP%\cabharat_pytest_*` during Pytest).
- **Cloud Database / Storage / AI Status:** Zero Supabase, Firebase, S3, OpenAI, Anthropic, or Gemini transmission. `backend/app/` contains only explicit runtime fail-closed guards rejecting `.supabase.co`/non-SQLite URLs when `LOCAL_ONLY_MODE=true`.
- **QA Isolation Guard:** Runtime code (`backend/app/`) never loads `qa_expected/` or ground-truth CSVs; `routes_demo.py` explicitly excludes `qa_expected` paths (`HTTP 403`).

## 2. Per-Firm, Per-Customer, Per-Assessment-Year Directory Hierarchy
```text
D:\CA_Bharat_Local_Data\
├── database\
│   └── ca_bharat.db
├── backups\
├── exports\
└── firms\
    └── <firm_id>\
        └── <client_id>_<Sanitized_Client_Name>\
            └── AY_2026_27\
                ├── 01_original_documents\   # Immutable SHA-256 prefixed uploaded originals
                ├── 02_extracted_json\       # Versioned Pydantic-validated document JSONs
                ├── 03_extracted_excel\      # 6-sheet deterministic Excel workbooks per doc
                ├── 04_validation\           # Versioned validation JSON snapshots
                ├── 05_reconciliation\       # Versioned reconciliation JSON snapshots
                ├── 06_tax_computation\      # Versioned tax calculation JSON snapshots
                ├── 07_itr_preparation\      # ITR_1_Prepared.pdf, Preparation.json, Worksheet.xlsx, CA report
                └── 08_financial_insights\   # Annual_Financial_Insights JSON & PDF
```

## 3. Collision & Tenant Isolation Rules
- Identical taxpayer names (e.g., two `"Rajesh Sharma"` clients) receive unique `<client_id>_Rajesh_Sharma` folders; uploading identical filenames (`SameName_Form16.pdf`) does not overwrite or leak across clients.
- Cross-firm and unauthenticated API calls to document extraction, reports, or insights return HTTP `401` / `403`.
- Sensitive paths (`*.db`, `*.sqlite*`, `backend/.env`, `CA_Bharat_Local_Data/`, `local_data/`) are excluded from Git via `.gitignore` and verified untracked by `git ls-files`.
