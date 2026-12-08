"""
Phase 09B — Closing All Remaining Phase 09 Gaps Verification Suite

Tests:
1. Task 1: Cross-format Invoice Duplication (PDF <-> XLSX <-> CSV, Leading-Zero Normalization,
   Credit Note vs Debit Note distinction, Distinct Equal-Amount Invoices NOT merged,
   Partial Register Overlap row-level deduplication, & zero inflation in /gst-bills & validation).
2. Task 2: Statutory Edge Cases (80D cash preventive checkup <=5k & Self/Parents strict cap,
   80CCD(2) Basic+DA across AY 2024-25..2026-27 & Govt vs Private, Sec 57(iia) 1/3rd vs ceiling,
   Sec 89(1) Form 10E provenance & manual-vs-auto warning, Sec 80U Form 10-IA/UDID warning).
3. Task 4: Post-DB-commit Deletion Journal & Orphan Cleanup Sweep, Configurable Backup Retention
   Pruning, Missing-File/Invalid-Fernet/Unavailable-OCR failure modes, & Restart/Migration safety.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from unittest.mock import patch

import fitz
import openpyxl
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.db.models import DBUploadedDocument
from app.db.session import SessionLocal, init_db
from app.engine.tax_calculator import TaxCalculator
from app.main import app
from app.models.tax_models import DeductionsDetail, IncomeHeadDetails
from app.services.duplicate_detector import normalize_invoice_number
from app.services.storage_service import BackupRecoveryService, DeletionJournalService, StorageIntegrityError
from tests.auth_helper import authenticate_test_client


def _make_pdf(path: Path, lines: list[str]) -> None:
    doc = fitz.open()
    pg = doc.new_page()
    y = 55
    for ln in lines:
        pg.insert_text((42, y), ln, fontsize=9.5, fontname="cour")
        y += 15
    doc.save(str(path))
    doc.close()


# ==============================================================================
# TASK 1: CROSS-FORMAT INVOICE DUPLICATION & CONSOLIDATION INTEGRITY
# ==============================================================================


def test_phase9b_cross_format_invoice_dedup_registers_notes_and_gst_totals(tmp_path):
    """Verifies PDF <-> XLSX <-> CSV invoice deduplication, leading zeros, CN/DN separation, and partial registers."""
    assert normalize_invoice_number("INV-0045") == "INV-45"
    assert normalize_invoice_number("INV/00045") == "INV-45"
    assert normalize_invoice_number("0045") == "45"

    client = TestClient(app)
    hdr = authenticate_test_client(client)

    cr = client.post(
        "/api/clients",
        headers=hdr,
        json={
            "name": "Cross Format Trader",
            "pan": "CRXFM1122K",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "BUSINESS_OWNER",
            "assessment_year": "2026-27",
        },
    )
    assert cr.status_code == 200
    cid = cr.json()["id"]
    case_id = cr.json()["active_case_id"]

    # 1. Original PDF Outward Sales Invoice: INV-2026-0045 (Rs 1,00,000 taxable + Rs 18,000 GST)
    inv_pdf = tmp_path / "inv_0045.pdf"
    _make_pdf(
        inv_pdf,
        [
            "TAX INVOICE (OUTWARD SUPPLY)",
            "Invoice Number : INV-2026-0045",
            "Invoice Date : 2025-10-12",
            "Supplier : Cross Format Trader",
            "Supplier GSTIN : 27AABCU9603R1ZM",
            "Buyer : Metro Buyers Pvt Ltd",
            "Buyer GSTIN : 29AABCM1234K1Z5",
            "Taxable Value : Rs. 1,00,000.00",
            "CGST @ 9% : Rs. 9,000.00",
            "SGST @ 9% : Rs. 9,000.00",
            "Grand Total : Rs. 1,18,000.00",
            "Taxpayer : Cross Format Trader",
        ],
    )
    r_pdf = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "GST_RETURN"},
        files={"file": ("inv_0045.pdf", inv_pdf.read_bytes(), "application/pdf")},
    )
    assert r_pdf.status_code == 200
    pdf_doc_id = r_pdf.json()["id"]

    # 2. Same invoice in Excel (.xlsx) with leading-zero difference (INV-2026-45) -> MUST flag duplicate!
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Invoice Number", "Invoice Date", "Supplier GSTIN", "Customer GSTIN", "Transaction Type", "Taxable Amount", "CGST", "SGST", "IGST", "Invoice Total"])
    ws.append(["INV-2026-45", "2025-10-12", "27AABCU9603R1ZM", "29AABCM1234K1Z5", "SALES", 100000.0, 9000.0, 9000.0, 0.0, 118000.0])
    inv_xlsx = tmp_path / "inv_0045.xlsx"
    wb.save(str(inv_xlsx))
    r_xlsx = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "GST_RETURN"},
        files={"file": ("inv_0045.xlsx", inv_xlsx.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r_xlsx.status_code == 200
    assert r_xlsx.json()["is_duplicate"] is True
    assert r_xlsx.json()["duplicate_of_doc_id"] == pdf_doc_id
    assert any("INV-2026-45" in str(m.get("invoice_number") or "") and m.get("matched_doc_id") == pdf_doc_id for m in (r_xlsx.json().get("duplicate_matches") or []))

    # 3. Same invoice in CSV (INV/2026/0045) -> MUST flag duplicate!
    inv_csv = tmp_path / "inv_0045.csv"
    inv_csv.write_text(
        "Invoice Number,Invoice Date,Supplier GSTIN,Customer GSTIN,Transaction Type,Taxable Amount,CGST,SGST,IGST,Invoice Total\n"
        "INV/2026/0045,2025-10-12,27AABCU9603R1ZM,29AABCM1234K1Z5,SALES,100000.00,9000.00,9000.00,0.00,118000.00\n",
        encoding="utf-8",
    )
    r_csv = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "GST_RETURN"},
        files={"file": ("inv_0045.csv", inv_csv.read_bytes(), "text/csv")},
    )
    assert r_csv.status_code == 200
    assert r_csv.json()["is_duplicate"] is True

    # 4. Credit Note vs Debit Note with SAME reference & amount -> MUST NOT collide as duplicate!
    cn_pdf = tmp_path / "credit_note.pdf"
    _make_pdf(
        cn_pdf,
        [
            "CREDIT NOTE",
            "Invoice Number : CN-2026-0045",
            "Invoice Date : 2025-10-15",
            "Supplier GSTIN : 27AABCU9603R1ZM",
            "Taxable Value : Rs. 1,00,000.00",
            "Grand Total : Rs. 1,18,000.00",
        ],
    )
    dn_pdf = tmp_path / "debit_note.pdf"
    _make_pdf(
        dn_pdf,
        [
            "DEBIT NOTE",
            "Invoice Number : CN-2026-0045",
            "Invoice Date : 2025-10-15",
            "Supplier GSTIN : 27AABCU9603R1ZM",
            "Taxable Value : Rs. 1,00,000.00",
            "Grand Total : Rs. 1,18,000.00",
        ],
    )
    r_cn = client.post("/api/documents/upload", headers=hdr, data={"client_id": cid, "case_id": case_id, "category": "GST_RETURN"}, files={"file": ("credit_note.pdf", cn_pdf.read_bytes(), "application/pdf")})
    r_dn = client.post("/api/documents/upload", headers=hdr, data={"client_id": cid, "case_id": case_id, "category": "GST_RETURN"}, files={"file": ("debit_note.pdf", dn_pdf.read_bytes(), "application/pdf")})
    assert r_cn.status_code == 200 and r_dn.status_code == 200
    assert r_cn.json()["is_duplicate"] is False
    assert r_dn.json()["is_duplicate"] is False

    # 5. Distinct invoice INV-2026-0099 with IDENTICAL amount (1,18,000) -> NEVER treated as duplicate!
    inv_99 = tmp_path / "inv_0099.pdf"
    _make_pdf(
        inv_99,
        [
            "TAX INVOICE (OUTWARD SUPPLY)",
            "Invoice Number : INV-2026-0099",
            "Invoice Date : 2025-11-01",
            "Supplier GSTIN : 27AABCU9603R1ZM",
            "Buyer GSTIN : 29AABCM1234K1Z5",
            "Taxable Value : Rs. 1,00,000.00",
            "CGST @ 9% : Rs. 9,000.00",
            "SGST @ 9% : Rs. 9,000.00",
            "Grand Total : Rs. 1,18,000.00",
        ],
    )
    r_99 = client.post("/api/documents/upload", headers=hdr, data={"client_id": cid, "case_id": case_id, "category": "GST_RETURN"}, files={"file": ("inv_0099.pdf", inv_99.read_bytes(), "application/pdf")})
    assert r_99.status_code == 200
    assert r_99.json()["is_duplicate"] is False

    # 6. Partial register overlap CSV: contains duplicate INV-2026-0045 (1,00,000) + NEW INV-2026-0105 (50,000)
    reg_csv = tmp_path / "partial_sales_register.csv"
    reg_csv.write_text(
        "Invoice Number,Invoice Date,Supplier GSTIN,Customer GSTIN,Transaction Type,Taxable Amount,CGST,SGST,IGST,Invoice Total\n"
        "INV-2026-0045,2025-10-12,27AABCU9603R1ZM,29AABCM1234K1Z5,SALES,100000.00,9000.00,9000.00,0.00,118000.00\n"
        "INV-2026-0105,2025-11-20,27AABCU9603R1ZM,29AABCM1234K1Z5,SALES,50000.00,4500.00,4500.00,0.00,59000.00\n",
        encoding="utf-8",
    )
    r_reg = client.post("/api/documents/upload", headers=hdr, data={"client_id": cid, "case_id": case_id, "category": "BUSINESS_RECORD"}, files={"file": ("partial_sales_register.csv", reg_csv.read_bytes(), "text/csv")})
    assert r_reg.status_code == 200
    dup_an = r_reg.json()["extracted_data"]["_phase8_duplicate_analysis"]
    assert dup_an["requires_ca_review"] is True
    assert dup_an["invoice_deduplication"]["duplicate_invoice_count"] == 1
    assert dup_an["invoice_deduplication"]["unique_invoice_count"] == 1
    assert dup_an["invoice_deduplication"]["deduplicated_taxable_amount"] == 50000.0

    # 7. Consolidated GST summary must include ONLY unique amounts (1,00,000 + 1,00,000 + 50,000 = 2,50,000, NOT 4,50,000!)
    gst_sum = client.get(f"/api/documents/client/{cid}/gst-bills?case_id={case_id}", headers=hdr)
    assert gst_sum.status_code == 200
    outward_tot = gst_sum.json()["summary"]["outward_sales_taxable"]
    assert outward_tot == 250000.0, f"Duplicate invoices inflated outward sales to {outward_tot}"

    # Clean up test customer
    client.delete(f"/api/clients/{cid}?confirm_permanent_delete=true", headers=hdr)


# ==============================================================================
# TASK 2: STATUTORY EDGE-CASE VERIFICATION
# ==============================================================================


def test_phase9b_statutory_edge_cases_80d_80ccd2_57iia_89_80u():
    """Independently verifies 80D cash preventive, Self/Parents boundaries, 80CCD(2), 57(iia) 1/3rd rule, 89(1), and 80U."""
    sal_12l = IncomeHeadDetails(income_salaries=1200000.0)

    # 80D Edge Case A: Preventive checkup paid in cash (Rs 5,000) MUST NOT be rejected even if paid_in_cash=True
    r_prev_cash = TaxCalculator.compute_old_regime(
        sal_12l,
        DeductionsDetail(sec_80d_preventive_checkup=5000.0, sec_80d_paid_in_cash=True),
        assessment_year="2026-27",
        dob_or_doi="1992-05-01",
    )
    assert r_prev_cash.deduction_80d_eligible == 5000.0

    # 80D Edge Case B: Self insurance 23k + Preventive 5k with NO parents claim -> strictly capped at Self ceiling 25k!
    r_no_spill = TaxCalculator.compute_old_regime(
        sal_12l,
        DeductionsDetail(sec_80d_self_family=23000.0, sec_80d_preventive_checkup=5000.0, parents_senior_citizen=False),
        assessment_year="2026-27",
        dob_or_doi="1992-05-01",
    )
    assert r_no_spill.deduction_80d_eligible == 25000.0

    # 80D Edge Case C: Self 23k + Parents 22k + combined Preventive 5k -> 2k fits in Self (25k) + 3k fits in Parents (25k) = 50k!
    r_split_prev = TaxCalculator.compute_old_regime(
        sal_12l,
        DeductionsDetail(sec_80d_self_family=23000.0, sec_80d_parents=22000.0, sec_80d_preventive_checkup=5000.0),
        assessment_year="2026-27",
        dob_or_doi="1992-05-01",
    )
    assert r_split_prev.deduction_80d_eligible == 50000.0

    # Sec 80CCD(2): Gross salary 20L but Basic+DA = 10L -> Employer caps strictly apply on Basic+DA (10L), NOT 20L!
    inc_nps = IncomeHeadDetails(income_salaries=2000000.0, salary_basic_plus_da=1000000.0, employer_category="OTH")
    ded_nps = DeductionsDetail(sec_80ccd_2_employer_nps=200000.0, employer_category="OTH")
    assert TaxCalculator.compute_new_regime(inc_nps, deductions=ded_nps, assessment_year="2026-27").deduction_80ccd_2 == 140000.0
    assert TaxCalculator.compute_old_regime(inc_nps, deductions=ded_nps, assessment_year="2026-27").deduction_80ccd_2 == 100000.0
    assert TaxCalculator.compute_new_regime(inc_nps, deductions=ded_nps, assessment_year="2024-25").deduction_80ccd_2 == 100000.0

    # Sec 57(iia) Family Pension: Rs 30,000 -> 1/3rd is Rs 10,000 (< 15k/25k cap) under BOTH regimes!
    fp_small = TaxCalculator.compare_and_optimize(
        client_pan="FMPNS0001A",
        client_name="Small Family Pensioner",
        income=IncomeHeadDetails(family_pension_income=30000.0, employer_category="NA"),
        deductions=DeductionsDetail(),
        assessment_year="2026-27",
    )
    assert fp_small.new_regime.family_pension_deduction == 10000.0
    assert fp_small.old_regime.family_pension_deduction == 10000.0

    # Sec 57(iia): Rs 60,000 -> 1/3rd is Rs 20,000 -> New AY 26-27 gets 20,000; Old Regime capped at 15,000!
    fp_mid = TaxCalculator.compare_and_optimize(
        client_pan="FMPNS0002B",
        client_name="Mid Family Pensioner",
        income=IncomeHeadDetails(family_pension_income=60000.0, employer_category="NA"),
        deductions=DeductionsDetail(),
        assessment_year="2026-27",
    )
    assert fp_mid.new_regime.family_pension_deduction == 20000.0
    assert fp_mid.old_regime.family_pension_deduction == 15000.0

    # Sec 89(1) & Sec 80U Provenance Warnings vs Verified Certificates
    unv = TaxCalculator.compute_old_regime(
        sal_12l,
        DeductionsDetail(relief_us_89=12000.0, sec_80u_disability=75000.0),
        assessment_year="2026-27",
        dob_or_doi="1990-01-01",
    )
    assert unv.relief_us_89_source == "UNVERIFIED_MANUAL_PENDING_FORM_10E"
    assert unv.form_10e_warning is not None and "Form 10E" in unv.form_10e_warning
    assert unv.sec_80u_certificate_warning is not None and "Form 10-IA" in unv.sec_80u_certificate_warning

    ver = TaxCalculator.compute_old_regime(
        sal_12l,
        DeductionsDetail(
            relief_us_89=12000.0,
            form_10e_filed=True,
            form_10e_ack_number="ACK10E2026991",
            sec_80u_disability=75000.0,
            sec_80u_certificate_ref="FORM10IA-DEL-2026-11",
        ),
        assessment_year="2026-27",
        dob_or_doi="1990-01-01",
    )
    assert ver.relief_us_89_source == "CA_MANUAL_VERIFIED"
    assert ver.form_10e_warning is None
    assert ver.sec_80u_certificate_warning is None


# ==============================================================================
# TASK 4: DELETION JOURNAL ORPHAN RECOVERY, RETENTION POLICY & FAILURE MODES
# ==============================================================================


def test_phase9b_deletion_journal_retention_and_failure_modes(tmp_path, monkeypatch):
    """Tests post-commit locked-file Deletion Journal + Sweep, Backup Retention Policy, invalid keys, missing files & DB persistence."""
    bkp_key = Fernet.generate_key().decode("utf-8")
    doc_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", bkp_key)
    monkeypatch.setenv("DOCUMENT_ENCRYPTION_KEY", doc_key)
    monkeypatch.setenv("BACKUP_RETENTION_COUNT", "2")

    client = TestClient(app)
    hdr = authenticate_test_client(client)

    cr = client.post(
        "/api/clients",
        headers=hdr,
        json={"name": "Journal Safety Client", "pan": "JRNLS9900T", "legal_type": "INDIVIDUAL", "assessment_year": "2026-27"},
    )
    assert cr.status_code == 200
    cid = cr.json()["id"]
    case_id = cr.json()["active_case_id"]

    pdf_p = tmp_path / "locked_orphan.pdf"
    _make_pdf(pdf_p, ["FORM NO. 16", "Employee PAN : JRNLS9900T", "Gross Salary : Rs. 10,00,000.00"])
    up = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16"},
        files={"file": ("locked_orphan.pdf", pdf_p.read_bytes(), "application/pdf")},
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    with SessionLocal() as db:
        stored_path = Path(db.query(DBUploadedDocument).filter(DBUploadedDocument.id == doc_id).first().storage_path)
    assert stored_path.exists()

    # 1. Simulate Windows file lock AFTER DB commit succeeds (secure_delete_file & rmtree fail)
    with patch("app.api.routes_clients.secure_delete_file", side_effect=OSError("WinError 32: file in use")), patch(
        "app.api.routes_clients.shutil.rmtree", side_effect=OSError("WinError 32: dir in use")
    ):
        del_res = client.delete(f"/api/clients/{cid}?confirm_permanent_delete=true", headers=hdr)
        assert del_res.status_code == 200
        stats = del_res.json()["purge_stats"]
        assert stats["orphan_files_pending"] >= 1
        j_id = stats["deletion_journal_id"]

    # Orphan still exists on disk and is tracked as PENDING_RETRY in deletion_journal
    assert stored_path.exists()
    j_get = client.get("/api/storage/deletion-journal", headers=hdr)
    assert j_get.status_code == 200
    assert j_get.json()["pending_count"] >= 1

    # 2. Release lock & run sweep -> orphan removed safely and journal marks SWEPT
    sw = client.post("/api/storage/deletion-journal/sweep", headers=hdr)
    assert sw.status_code == 200
    assert sw.json()["swept_entries"] >= 1
    assert not stored_path.exists()

    # 3. Backup retention policy (BACKUP_RETENTION_COUNT=2): export 3 backups, verify only 2 remain locally!
    for i in range(3):
        b_res = client.post("/api/storage/backup", headers=hdr)
        assert b_res.status_code == 200
        if i < 2:
            time.sleep(0.05)
    lst = client.get("/api/storage/backups", headers=hdr)
    assert lst.status_code == 200
    assert len(lst.json()["backups"]) <= 2

    # 4. Invalid backup encryption key fails closed (403); missing file raises StorageIntegrityError cleanly
    wrong_bkp_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", wrong_bkp_key)
    v_fail = client.post(
        "/api/storage/backup/verify",
        headers=hdr,
        files={"file": ("backup.zip", b_res.content, "application/zip")},
    )
    assert v_fail.status_code == 403

    try:
        from app.services.storage_service import PrivateStorageService, get_storage_root
        PrivateStorageService.read_private_file(storage_path=str(get_storage_root() / "does_not_exist.pdf.enc"), is_encrypted=True)
        assert False, "Expected StorageIntegrityError for missing file"
    except StorageIntegrityError as exc:
        assert exc.status_code in (404, 409)

    # 4b. Unavailable OCR engine on image-only scan -> fails safely with manual review note (no crash)
    from app.parsers.structured_doc_extractor import StructuredDocumentExtractor
    img_pdf = tmp_path / "img_no_ocr.pdf"
    src_d = fitz.open(); sp = src_d.new_page(); sp.insert_text((45, 70), "FORM 16 SCAN TEST", fontsize=14)
    pix = sp.get_pixmap(dpi=120); src_d.close()
    id_doc = fitz.open(); ip = id_doc.new_page(width=pix.width, height=pix.height); ip.insert_image(ip.rect, stream=pix.tobytes("png")); id_doc.save(str(img_pdf)); id_doc.close()
    with patch("app.parsers.local_ocr.ocr_pdf_pages", return_value={"ok": False, "pages": [], "engine": "NONE"}):
        no_ocr_res = StructuredDocumentExtractor.extract_pdf(str(img_pdf), "img_no_ocr.pdf")
        assert no_ocr_res["manual_review_required"] is True

    # 5. Restart / migration safety: re-running init_db() preserves existing seeded/created records
    before_cnt = len(client.get("/api/clients", headers=hdr).json())
    init_db()
    after_cnt = len(client.get("/api/clients", headers=hdr).json())
    assert after_cnt == before_cnt

    # 6. FinancialInsightsAgent handles list-typed term_deposit_interest cleanly (zero HTTP 500 regression)
    c_ins = client.post("/api/clients", headers=hdr, json={"name": "Insights List Int", "pan": "INSLI1122K", "legal_type": "INDIVIDUAL", "assessment_year": "2026-27"})
    assert c_ins.status_code == 200
    cid_i, case_i = c_ins.json()["id"], c_ins.json()["active_case_id"]
    ic_pdf = tmp_path / "fd_cert.pdf"
    _make_pdf(ic_pdf, ["BANK INTEREST CERTIFICATE", "Term Deposit Interest : Rs. 60,000.00", "FD Interest Earned : Rs. 60,000.00"])
    client.post("/api/documents/upload", headers=hdr, data={"client_id": cid_i, "case_id": case_i, "category": "BANK_STATEMENT"}, files={"file": ("fd_cert.pdf", ic_pdf.read_bytes(), "application/pdf")})
    ins_res = client.get(f"/api/insights/client/{cid_i}?case_id={case_i}", headers=hdr)
    assert ins_res.status_code == 200
    client.delete(f"/api/clients/{cid_i}?confirm_permanent_delete=true", headers=hdr)
