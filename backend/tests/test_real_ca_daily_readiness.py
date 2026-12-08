"""
Phase 09 — Real CA Daily Readiness & Real-World Format Acceptance Suite
Tests senior/super-senior slabs, Old Regime special-rate CG & Sec 80TTB, Sec 87A proviso
marginal relief, Sec 234A/234B/234C/234F interest computation, borderless Indian bank PDFs,
Income Tax Portal AIS JSON, standalone Challan 280 PDFs, Form 16C/16D, and Zerodha/Groww CG.
"""

from __future__ import annotations

import json
import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.engine.tax_calculator import TaxCalculator
from app.main import app
from app.models.tax_models import DeductionsDetail, IncomeHeadDetails
from app.parsers.bank_payroll_parser import BankAndPayrollExtractor
from app.parsers.form16_parser import Form16Parser
from app.parsers.real_world_parsers import (
    parse_broker_capital_gains_file,
    parse_challan_280_pdf,
    parse_portal_ais_json,
)
from tests.auth_helper import authenticate_test_client


def _make_pdf_from_lines(path, lines):
    doc = fitz.open()
    page = doc.new_page()
    y = 60
    for ln in lines:
        page.insert_text((45, y), ln, fontsize=9.5, fontname="cour")
        y += 16
        if y > 760:
            page = doc.new_page()
            y = 60
    doc.save(str(path))
    doc.close()


def test_senior_and_super_senior_old_regime_80ttb_and_special_cg():
    income = IncomeHeadDetails(
        income_salaries=0.0,
        savings_interest=18000.0,
        fd_interest=42000.0,
        total_other_sources=60000.0,
        stcg_111a=100000.0,
        ltcg_112a=225000.0,
        total_capital_gains=325000.0,
        income_pgbp=450000.0,
    )
    # Gross = 450k + 60k + 325k = 835k; Senior age 65 gets 80TTB 50k -> taxable 785k.
    # Slab portion = 785k - 325k = 460k -> Senior slab (0-3L 0%, 3-5L 5%) = 8,000
    # Special CG: STCG 111A (100k * 20% = 20,000) + LTCG 112A ((225k-125k)*12.5% = 12,500) = 32,500
    res_senior = TaxCalculator.compute_old_regime(
        income=income,
        deductions=DeductionsDetail(),
        assessment_year="2026-27",
        dob_or_doi="1960-05-10",
    )
    assert res_senior.taxpayer_age_used == 65
    assert res_senior.age_bracket_label == "SENIOR_CITIZEN_60_79"
    assert res_senior.total_deductions == 50000.0
    assert res_senior.total_taxable_income == 785000.0
    assert res_senior.basic_tax == 40500.0

    # Super senior age 82 (0-5L 0%) -> slab tax 0 on 460k, special CG 32,500
    res_super = TaxCalculator.compute_old_regime(
        income=income,
        deductions=DeductionsDetail(),
        assessment_year="2026-27",
        dob_or_doi="1943-08-15",
    )
    assert res_super.age_bracket_label == "SUPER_SENIOR_80_PLUS"
    assert res_super.basic_tax == 32500.0


def test_ay2627_87a_marginal_relief_and_234_interest_calculation():
    # Salary 12,85,000 - 75,000 std ded = 12,10,000 taxable in AY 2026-27.
    # Normal slab tax on 12.1L = 4-8L (20k) + 8-12L (40k) + 10k*15% (1.5k) = 61,500.
    # Proviso to Sec 87A caps normal tax at income excess over 12L = 10,000 (rebate = 51,500).
    res = TaxCalculator.compute_new_regime(
        income=IncomeHeadDetails(income_salaries=1285000.0),
        assessment_year="2026-27",
    )
    assert res.total_taxable_income == 1210000.0
    assert res.basic_tax == 61500.0
    assert res.rebate_87a == 51500.0
    assert res.tax_after_rebate == 10000.0
    assert res.interest_fee_status == "UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS"

    # With explicit late filing date (2026-10-15 after 2026-07-31 due date) and unpaid advance tax:
    res_late = TaxCalculator.compute_new_regime(
        income=IncomeHeadDetails(income_pgbp=1500000.0),
        prepaid_tax=0.0,
        advance_tax=0.0,
        assessment_year="2026-27",
        filing_date="2026-10-15",
        advance_tax_installments={"q1_jun15": 0.0, "q2_sep15": 0.0, "q3_dec15": 0.0, "q4_mar15": 0.0},
    )
    assert res_late.interest_fee_status == "COMPUTED_WITH_FILING_DATE"
    assert res_late.late_fee_234f == 5000.0
    assert res_late.interest_234a > 0
    assert res_late.interest_234b > 0
    assert res_late.interest_234c > 0
    assert res_late.total_interest_and_fee > 5000.0


def test_borderless_indian_bank_pdf_drcr_and_wrapped_narrations(tmp_path):
    pdf_path = tmp_path / "sbi_borderless.pdf"
    lines = [
        "STATE BANK OF INDIA - ACCOUNT STATEMENT",
        "Account Holder : RAJESH PATEL   Account No : 00000038192044112   IFSC : SBIN0001234",
        "Opening Balance : 1,00,000.00",
        "Date        Particulars                           Amount        Balance",
        "05 Apr 2025 NEFT SALARY CR ACME TECH              85,000.00 Cr  1,85,000.00 Cr",
        "12 Apr 2025 UPI/DR/410291/ZOMATO MEDIA             1,250.00 Dr  1,83,750.00 Cr",
        "25 Jun 2025 SB INT PD Q1                           1,450.00 Cr  1,85,200.00 Cr",
        "Closing Balance : 1,85,200.00",
    ]
    _make_pdf_from_lines(pdf_path, lines)

    res = BankAndPayrollExtractor.extract(
        pdf_path=str(pdf_path),
        filename="sbi_borderless.pdf",
        doc_type="BANK_STATEMENT",
    )
    assert res is not None
    ed = res["extracted_data"]
    assert len(ed["transactions"]) == 3
    assert ed["total_credits"] == 86450.0
    assert ed["total_debits"] == 1250.0
    assert ed["savings_interest_credits_identified"] == 1450.0
    assert ed["salary_credits_identified"] == 85000.0


def test_real_world_portal_ais_json_challan280_cg_and_16c_16d_e2e(tmp_path):
    # 1. Portal AIS JSON
    ais_json_path = tmp_path / "portal_ais_AY2026.json"
    ais_json_path.write_text(
        json.dumps(
            {
                "taxpayerInfo": {"pan": "ABCDE1234F", "assessmentYear": "2026-27", "financialYear": "2025-26"},
                "tdsTcsDetails": [
                    {
                        "infoCode": "TDS-192",
                        "infoDescription": "Salary received",
                        "informationSource": "INFOSYS LTD",
                        "tan": "BLRI01234A",
                        "reportedValue": 1450000,
                        "tdsDeducted": 125000,
                    }
                ],
                "sftDetails": [
                    {
                        "infoCode": "INT-SAV",
                        "infoDescription": "Interest from savings bank",
                        "informationSource": "HDFC BANK",
                        "reportedValue": 18500,
                        "tdsDeducted": 0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    ais_parsed = parse_portal_ais_json(str(ais_json_path), "portal_ais_AY2026.json")
    assert ais_parsed["extracted_data"]["pan"] == "ABCDE1234F"
    assert ais_parsed["extracted_data"]["salary_from_ais"] == 1450000.0
    assert ais_parsed["extracted_data"]["savings_interest"] == 18500.0
    assert ais_parsed["extracted_data"]["total_tds_claimed"] == 125000.0

    # 2. Standalone Challan 280 PDF
    ch_path = tmp_path / "Challan_ITNS280.pdf"
    _make_pdf_from_lines(
        ch_path,
        [
            "CHALLAN NO. ITNS 280 / e-Pay Tax Receipt",
            "PAN : ABCDE1234F",
            "Assessment Year : 2026-27",
            "Minor Head : (100) Advance Tax",
            "BSR Code : 0220481",
            "Challan Serial No : 49281",
            "Date of Deposit : 15/12/2025",
            "Total Amount Paid : Rs. 45,000.00",
        ],
    )
    ch_parsed = parse_challan_280_pdf(str(ch_path), "Challan_ITNS280.pdf")
    assert ch_parsed["extracted_data"]["bsr_code"] == "0220481"
    assert ch_parsed["extracted_data"]["challan_serial_no"] == "49281"
    assert ch_parsed["extracted_data"]["minor_head"] == "100"
    assert ch_parsed["extracted_data"]["advance_tax"] == 45000.0

    # 3. Zerodha Capital Gains XLSX
    cg_path = tmp_path / "zerodha_taxpnl.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Equity"
    ws.append(["Symbol", "ISIN", "Entry Date", "Exit Date", "Buy Value", "Sell Value", "Profit"])
    ws.append(["INFY", "INE009A01021", "2024-02-01", "2024-07-10", 100000, 140000, 40000])
    ws.append(["TCS", "INE467B01029", "2023-01-01", "2024-09-15", 200000, 350000, 150000])
    wb.save(str(cg_path))
    wb.close()

    cg_parsed = parse_broker_capital_gains_file(str(cg_path), "zerodha_taxpnl.xlsx", ".xlsx")
    assert cg_parsed["extracted_data"]["stcg_111a"] == 40000.0
    assert cg_parsed["extracted_data"]["ltcg_112a"] == 150000.0
    assert cg_parsed["extracted_data"]["post_july_23_2024_ltcg"] == 150000.0
    assert cg_parsed["extracted_data"]["trades_count"] == 2

    # 4. Form 16C (Rent 194-IB) & Form 16D (194M)
    f16c_path = tmp_path / "Form16C_Rent.pdf"
    _make_pdf_from_lines(
        f16c_path,
        [
            "FORM NO. 16C",
            "Certificate of deduction of tax at source u/s 194-IB",
            "Acknowledgement No : ACK99887766",
            "PAN of Deductor : BBBCC1122D   PAN of Deductee : ABCDE1234F",
            "Total Amount Paid/Credited : Rs. 6,00,000.00",
            "Total Tax Deposited : Rs. 30,000.00",
        ],
    )
    f16c_res = Form16Parser().parse(str(f16c_path), "Form16C_Rent.pdf")
    assert f16c_res.extracted_data["tds_classification"] == "NON_SALARY_RENT_194IB"
    assert f16c_res.extracted_data["form_16c"]["amount_paid_credited"] == 600000.0

    # 5. Live Upload API test for Portal AIS JSON & Challan 280 PDF end-to-end
    client = TestClient(app)
    hdr = authenticate_test_client(client)
    create_res = client.post(
        "/api/clients",
        headers=hdr,
        json={
            "name": "Meera Senior",
            "pan": "ABCDE1234F",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "assessment_year": "2026-27",
            "dob_or_doi": "1960-05-10",
        },
    )
    assert create_res.status_code == 200, create_res.text
    cid = create_res.json()["id"]
    case_id = create_res.json()["active_case_id"]

    up_ais = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "AIS", "auto_extract": "true"},
        files={"file": ("portal_ais_AY2026.json", ais_json_path.read_bytes(), "application/json")},
    )
    assert up_ais.status_code == 200, up_ais.text
    up_json = up_ais.json()
    assert up_json["processing_status"] == "PARSED"
    assert up_json["extracted_data"]["salary_from_ais"] == 1450000.0

    up_ch = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "OTHER_PROOF", "auto_extract": "true"},
        files={"file": ("Challan_ITNS280.pdf", ch_path.read_bytes(), "application/pdf")},
    )
    assert up_ch.status_code == 200, up_ch.text
    assert up_ch.json()["extracted_data"]["detected_classification"] == "CHALLAN_280"
    assert up_ch.json()["extracted_data"]["advance_tax"] == 45000.0

    # 6. Auto-unlock real Indian TRACES PDF password (lowercase PAN + DDMMYYYY) without explicit password param
    enc_pdf_path = tmp_path / "traces_locked_form16.pdf"
    plain_doc = fitz.open()
    pg = plain_doc.new_page()
    pg.insert_text((45, 70), "FORM NO. 16\nPART B\nEmployee PAN : ABCDE1234F\nSalary as per provisions contained in section 17(1) : Rs. 14,50,000.00\nGross Salary : Rs. 14,50,000.00", fontsize=10, fontname="cour")
    plain_doc.save(
        str(enc_pdf_path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="abcde1234f10051960",
        owner_pw="owner-secret-123",
    )
    plain_doc.close()

    up_enc = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "auto_extract": "true"},
        files={"file": ("traces_locked_form16.pdf", enc_pdf_path.read_bytes(), "application/pdf")},
    )
    assert up_enc.status_code == 200, up_enc.text
    assert up_enc.json()["processing_status"] == "PARSED"
    assert up_enc.json()["extracted_data"]["part_b"]["salary_us_17_1"] == 1450000.0

    # 7. Customer search by name (?q=) and retrieval of ALL documents + physical stage files by customer name
    search_res = client.get("/api/clients?q=Meera%20Senior", headers=hdr)
    assert search_res.status_code == 200
    assert any(c["pan"] == "ABCDE1234F" for c in search_res.json())

    by_name_res = client.get("/api/clients/by-name/Meera%20Senior/documents", headers=hdr)
    assert by_name_res.status_code == 200, by_name_res.text
    bn_payload = by_name_res.json()
    assert bn_payload["matches_count"] >= 1
    cust_rec = bn_payload["customers"][0]
    assert "Meera_Senior" in cust_rec["storage_folder_slug"]
    assert cust_rec["documents_count"] >= 3
    assert len(cust_rec["stage_files"]["01_original_documents"]) >= 3
    assert len(cust_rec["stage_files"]["02_extracted_json"]) >= 3

    # 8. Portable storage path recovery when storage_path references an old moved drive mount
    from pathlib import Path
    from app.services.storage_service import PrivateStorageService, StorageIntegrityError, get_storage_root
    import pytest

    first_doc_path = cust_rec["documents"][0]["storage_path"]
    rel_under_root = str(Path(first_doc_path).resolve().relative_to(get_storage_root())).replace("\\", "/")
    moved_path = f"Z:/RestoredBackupDrive/CA_Bharat_Local_Data/firms/{rel_under_root}"
    recovered_bytes = PrivateStorageService.read_private_file(storage_path=moved_path)
    assert len(recovered_bytes) > 0

    with pytest.raises(StorageIntegrityError) as exc_info:
        PrivateStorageService.read_private_file(storage_path="Z:/RestoredBackupDrive/firms/../../etc/passwd")
    assert exc_info.value.status_code == 403


def test_mixed_digital_and_scanned_multipage_pdf_runs_ocr_on_scanned_page(tmp_path):
    from PIL import Image, ImageDraw
    from app.parsers.local_ocr import get_ocr_status
    from app.parsers.pdf_utils import open_pdf_with_text_and_ocr

    if not get_ocr_status()["available"]:
        return  # Skip safely only if host OS lacks local OCR

    # Create crisp 200-DPI scanned Page 2 image (matching real office scanner output)
    tmp_src = fitz.open()
    sp = tmp_src.new_page()
    sp.insert_text((50, 80), "SCANNED ANNEXURE PAGE TWO\nINTEREST CREDITED : RS. 24,500.00", fontsize=14, fontname="helv")
    scan_img = tmp_path / "page2_scan.png"
    sp.get_pixmap(dpi=200).save(str(scan_img))
    tmp_src.close()

    mixed_pdf = tmp_path / "mixed_digital_and_scan.pdf"
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text((45, 60), "COVER LETTER DIGITAL TEXT ONLY PAGE ONE", fontsize=12)
    p2 = doc.new_page()
    p2.insert_image(fitz.Rect(20, 40, 550, 260), filename=str(scan_img))
    doc.save(str(mixed_pdf))
    doc.close()

    ctx = open_pdf_with_text_and_ocr(str(mixed_pdf))
    try:
        assert "COVER LETTER DIGITAL TEXT" in ctx["all_text"]
        assert "24500" in ctx["all_text"] or "ANNEXURE" in ctx["all_text"].upper()
        assert ctx["used_ocr"] is True
    finally:
        ctx["doc"].close()


def test_tax_engine_real_world_rules_hp_loss_nps_senior_80d_and_surcharge_cap():
    from app.engine.tax_calculator import TaxCalculator
    from app.models.tax_models import DeductionsDetail, IncomeHeadDetails

    # 1. House Property loss: disallowed u/s 115BAC New Regime, capped at Rs 2L u/s 71(3A) in Old Regime
    # + Sec 80CCD(2) employer NPS allowed in New Regime (14% of salary) + Senior >=60 Sec 80D ceiling Rs 1L
    inc = IncomeHeadDetails(
        income_salaries=1500000.0,
        income_house_property=-350000.0,
    )
    ded = DeductionsDetail(
        sec_80c=150000.0,
        sec_80ccd_2_employer_nps=120000.0,
        sec_80d_health=95000.0,
        parents_senior_citizen=True,
    )
    comp = TaxCalculator.compare_and_optimize(
        client_pan="SENRT1234A",
        client_name="Senior Homeowner",
        income=inc,
        deductions=ded,
        assessment_year="2026-27",
        dob_or_doi="1960-05-10",
    )
    # New Regime: GTI ignores -3.5L HP loss -> 15,00,000; deductions = 75,000 std ded + 1,20,000 NPS = 1,95,000 -> TI = 13,05,000
    assert comp.new_regime.gross_total_income == 1500000.0
    assert comp.new_regime.total_deductions == 195000.0
    assert comp.new_regime.total_taxable_income == 1305000.0

    # Old Regime: HP loss capped at -2,00,000 -> GTI = 13,00,000; ded = 50k + 1.5L(80C) + 1.2L(80CCD2) + 95k(senior 80D <= 1L) = 4,15,000
    assert comp.old_regime.gross_total_income == 1300000.0
    assert comp.old_regime.total_deductions == 415000.0
    assert comp.old_regime.total_taxable_income == 885000.0

    # 2. High-income surcharge cap: above Rs 2 Cr, normal slab tax gets 25% surcharge while Sec 112A LTCG stays capped at 15%
    hi_inc = IncomeHeadDetails(
        income_salaries=22075000.0,  # After 75k std ded = 2,20,00,000 slab
        ltcg_112a=5125000.0,        # Taxable 112A after 1.25L exempt = 50,00,000 (@ 12.5% = 6,25,000)
        total_capital_gains=5125000.0,
    )
    hi_res = TaxCalculator.compute_new_regime(hi_inc, assessment_year="2026-27")
    cg_tax = round(5000000.0 * 0.125, 2)
    slab_tax = round(hi_res.tax_after_rebate - cg_tax, 2)
    expected_capped_surcharge = round(slab_tax * 0.25 + cg_tax * 0.15, 2)
    assert hi_res.surcharge == expected_capped_surcharge


def test_delete_single_customer_purges_all_db_records_and_local_disk_folder(tmp_path):
    from pathlib import Path
    from app.db.models import DBGeneratedArtifact, DBUploadedDocument
    from app.db.session import SessionLocal

    client = TestClient(app)
    hdr = authenticate_test_client(client)

    pan = "PURGE8811K"
    create_res = client.post(
        "/api/clients",
        headers=hdr,
        json={
            "name": "Purge Test Customer",
            "pan": pan,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "assessment_year": "2026-27",
        },
    )
    assert create_res.status_code == 200, create_res.text
    cid = create_res.json()["id"]
    case_id = create_res.json()["active_case_id"]

    pdf_path = tmp_path / "purge_f16.pdf"
    _make_pdf_from_lines(
        pdf_path,
        [
            "FORM NO. 16",
            "PART B",
            f"Employee PAN : {pan}",
            "Gross Salary : Rs. 10,00,000.00",
        ],
    )
    up_res = client.post(
        "/api/documents/upload",
        headers=hdr,
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "auto_extract": "true"},
        files={"file": ("purge_f16.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert up_res.status_code == 200, up_res.text

    wp_res = client.get(f"/api/export/workpaper/{pan}", headers=hdr)
    assert wp_res.status_code == 200

    bn_res = client.get("/api/clients/by-name/Purge%20Test%20Customer/documents", headers=hdr)
    assert bn_res.status_code == 200
    folder_path = Path(bn_res.json()["customers"][0]["storage_folder_path"])
    assert folder_path.exists()

    del_res = client.delete(f"/api/clients/{cid}?confirm_permanent_delete=true", headers=hdr)
    assert del_res.status_code == 200, del_res.text

    assert client.get(f"/api/clients/{pan}", headers=hdr).status_code == 404
    assert not folder_path.exists()

    db = SessionLocal()
    try:
        assert db.query(DBUploadedDocument).filter(DBUploadedDocument.client_id == cid).count() == 0
        assert db.query(DBGeneratedArtifact).filter(DBGeneratedArtifact.client_id == cid).count() == 0
    finally:
        db.close()


def test_firm_user_add_update_and_delete_single_staff_user():
    client = TestClient(app)
    hdr = authenticate_test_client(client)

    me_res = client.get("/api/auth/me", headers=hdr)
    assert me_res.status_code == 200
    my_id = me_res.json()["actor_id"]

    # Add 1 staff user
    add_res = client.post(
        "/api/firm/users",
        headers=hdr,
        json={
            "full_name": "Riya Demo Staff",
            "email": "riya.staff.crud@cabharat.demo",
            "password": "StrongPassword!99",
            "role": "CA_STAFF",
        },
    )
    assert add_res.status_code == 200, add_res.text
    staff_id = add_res.json()["id"]

    # Update name, phone & deactivate
    upd_res = client.patch(
        f"/api/firm/users/{staff_id}",
        headers=hdr,
        json={"full_name": "Riya Senior Staff", "phone": "9876500001", "is_active": False},
    )
    assert upd_res.status_code == 200, upd_res.text
    assert upd_res.json()["full_name"] == "Riya Senior Staff"
    assert upd_res.json()["is_active"] is False

    # Block self-deletion cleanly
    assert client.delete(f"/api/firm/users/{my_id}", headers=hdr).status_code == 400

    # Delete 1 staff user cleanly
    del_res = client.delete(f"/api/firm/users/{staff_id}", headers=hdr)
    assert del_res.status_code == 200, del_res.text
    roster_ids = [u["id"] for u in client.get("/api/firm/users", headers=hdr).json()]
    assert staff_id not in roster_ids


