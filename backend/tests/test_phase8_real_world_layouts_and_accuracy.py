"""
Phase 08 Section 6 & 9 — Independent Real-World Multi-Layout Robustness,
Local Windows OCR (Native/Image/Rotated), Indian Currency Commas, Password PDFs,
and Marginal Relief Tax Accuracy Verification.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
import fitz
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from app.main import app
from app.engine.tax_calculator import TaxCalculator
from app.models.tax_models import IncomeHeadDetails, DeductionsDetail
from app.parsers.local_ocr import get_ocr_status


client_http = TestClient(app)


def _reg(tag: str) -> dict:
    from app.api.routes_auth import _ENDPOINT_BUCKETS
    _ENDPOINT_BUCKETS.clear()
    r = client_http.post(
        "/api/auth/register-firm",
        json={
            "firm_name": f"Phase8 Layout LLP {tag}",
            "partner_name": "CA Layout Reviewer",
            "email": f"p8-lay-{tag}-{uuid.uuid4().hex[:6]}@audit.test",
            "password": "StrongPassword#123",
        },
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _onboard(hdr: dict, name: str, pan: str) -> tuple[str, str]:
    r = client_http.post(
        "/api/clients",
        json={
            "id": f"cli-p8l-{uuid.uuid4().hex[:6]}",
            "pan": pan,
            "name": name,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "residential_status": "RESIDENT",
            "assessment_year": "2026-27",
            "is_synthetic_demo": False,
        },
        headers=hdr,
    )
    assert r.status_code == 200, r.text
    return r.json()["id"], r.json()["active_case_id"]


def _build_two_column_corporate_form16_b(path: Path, pan: str, gross: str = "12,34,567.00", std_ded: str = "75,000.00"):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    lines = [
        "FORM NO. 16 — PART B (CORPORATE HR PAYROLL SYSTEM v4.2)",
        f"PAN of Employee : {pan}   TAN of Employer : BLRA01234B",
        "Name of Employer : Sahyadri Robotics & Controls Pvt Ltd",
        "Name of Employee : Meera Narayanan   Assessment Year : 2026-27",
        "Certificate Reference : CORP-F16-2026-8812",
        f"Salary under section 17(1) : Rs. {gross}",
        "(b) Perquisites under section 17(2) : 0.00",
        "(c) Profits in lieu of salary under section 17(3) : 0.00",
        f"Total gross salary : Rs. {gross}",
        f"Standard deduction under section 16(ia) : Rs. {std_ded}",
        "Professional tax under section 16(iii) : 2,500.00",
        "Total tax deducted at source : Rs. 1,10,500.00",
        "Net tax payable : Rs. 1,10,500.00",
    ]
    y = 50
    for ln in lines:
        page.insert_text((45, y), ln, fontsize=10)
        y += 22
    doc.save(str(path))
    doc.close()


def _build_password_locked_pdf(path: Path, pan: str, secret: str):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((45, 60), "FORM NO. 16 — PART B (LOCKED PDF)", fontsize=11)
    page.insert_text((45, 88), f"PAN of Employee : {pan}", fontsize=10)
    page.insert_text((45, 114), "Assessment Year : 2026-27", fontsize=10)
    page.insert_text((45, 140), "Salary under section 17(1) : Rs. 18,50,000.00", fontsize=10)
    page.insert_text((45, 166), "Standard deduction under section 16(ia) : Rs. 75,000.00", fontsize=10)
    doc.save(str(path), encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=secret, owner_pw="owner_" + secret)
    doc.close()


def _build_scanned_image_pdf(path: Path, rotate_deg: int = 0):
    img = Image.new("RGB", (1400, 900), color="white")
    draw = ImageDraw.Draw(img)
    lines = [
        "STATE BANK OF INDIA - ANNUAL INTEREST CERTIFICATE",
        "Customer Name: Meera Narayanan   FY: 2025-26   AY: 2026-27",
        "Savings Bank Interest Credited: Rs. 14,250.00",
        "Fixed Deposit Gross Interest: Rs. 42,000.00",
        "TDS Deducted u/s 194A: Rs. 4,200.00",
    ]
    y = 80
    for ln in lines:
        draw.text((80, y), ln, fill="black")
        y += 90
    if rotate_deg:
        img = img.rotate(rotate_deg, expand=True)
    img_path = path.with_suffix(".png")
    img.save(str(img_path))

    pdf = fitz.open()
    pg = pdf.new_page(width=img.width, height=img.height)
    pg.insert_image(fitz.Rect(0, 0, img.width, img.height), filename=str(img_path))
    pdf.save(str(path))
    pdf.close()


def _build_multipage_repeated_header_26as(path: Path, pan: str):
    doc = fitz.open()
    for pno in range(1, 3):
        page = doc.new_page(width=595, height=842)
        page.insert_text((40, 40), f"TRACES ANNUAL TAX STATEMENT FORM 26AS - PAGE {pno}", fontsize=10)
        page.insert_text((40, 62), f"Assessee PAN : {pan}   Assessment Year : 2026-27", fontsize=9)
        if pno == 1:
            page.insert_text((40, 100), "Deductor : Sahyadri Robotics Pvt Ltd | TAN : BLRA01234B | Total Amount Credited : Rs. 12,34,567.00", fontsize=8)
            page.insert_text((40, 118), "| Total Tax Deducted : Rs. 1,10,500.00 | Total Tax Deposited : Rs. 1,10,500.00", fontsize=8)
        else:
            page.insert_text((40, 100), "Deductor : National Cooperative Bank | TAN : MUMB09876C | Section : 194A | Amount Credited : Rs. 42,000.00", fontsize=8)
            page.insert_text((40, 118), "| Tax Deposited : Rs. 4,200.00", fontsize=8)
    doc.save(str(path))
    doc.close()


def test_phase8_real_world_layouts_ocr_password_and_accuracy(tmp_path: Path):
    ocr_info = get_ocr_status()
    assert ocr_info["available"] is True, f"Local OCR backend required: {ocr_info}"

    hdr = _reg("real-layouts")
    pan = "ABCMN1234P"
    cid, case_id = _onboard(hdr, "Meera Narayanan", pan)

    accuracy_results = []

    # 1. Distinct Corporate 2-col Form 16 Part B with Indian Lakh commas (12,34,567.00)
    f16_corp = tmp_path / "corp_form16_partb.pdf"
    _build_two_column_corporate_form16_b(f16_corp, pan)
    up1 = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": (f16_corp.name, f16_corp.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up1.status_code == 200, up1.text
    ed1 = up1.json()["extracted_data"]
    gross_got = (ed1.get("part_b") or {}).get("gross_salary")
    std_got = (ed1.get("part_b") or {}).get("standard_deduction_us_16ia")
    accuracy_results.append({
        "layout": "Corporate Form 16 Part B (Indian 12,34,567.00 commas)",
        "expected": {"gross_salary": 1234567.0, "standard_deduction": 75000.0},
        "extracted": {"gross_salary": gross_got, "standard_deduction": std_got},
        "matched": gross_got == 1234567.0 and std_got == 75000.0,
    })
    assert gross_got == 1234567.0

    # 2. Password-Protected PDF: without password -> PASSWORD_REQUIRED; with right password -> PARSED
    locked_pdf = tmp_path / "locked_form16.pdf"
    _build_password_locked_pdf(locked_pdf, pan, "SECRET_CA_99")
    up_lock = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "assessment_year": "AY 2026-27"},
        files={"file": (locked_pdf.name, locked_pdf.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_lock.status_code == 200, up_lock.text
    assert up_lock.json()["processing_status"] == "PARSING_FAILED"
    assert up_lock.json()["extracted_data"].get("password_required") is True
    assert up_lock.json()["extracted_data"].get("document_state") == "PASSWORD_REQUIRED"

    up_unlock = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_16", "assessment_year": "AY 2026-27", "document_password": "SECRET_CA_99"},
        files={"file": ("unlocked_" + locked_pdf.name, locked_pdf.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_unlock.status_code == 200, up_unlock.text
    assert up_unlock.json()["processing_status"] == "PARSED"
    unlocked_gross = (up_unlock.json()["extracted_data"].get("part_b") or {}).get("gross_salary")
    accuracy_results.append({
        "layout": "AES-256 Password-Protected PDF Unlock",
        "expected": {"gross_salary": 1850000.0},
        "extracted": {"gross_salary": unlocked_gross},
        "matched": unlocked_gross == 1850000.0,
    })
    assert unlocked_gross == 1850000.0

    # 3. Image-Only Scanned PDF (Local Windows Media OCR) + 90-degree Rotated Scan
    scan_pdf = tmp_path / "scanned_interest_cert.pdf"
    _build_scanned_image_pdf(scan_pdf, rotate_deg=0)
    up_scan = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "OTHER_PROOF", "assessment_year": "AY 2026-27"},
        files={"file": (scan_pdf.name, scan_pdf.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_scan.status_code == 200, up_scan.text
    assert up_scan.json()["processing_status"] == "PARSED"

    rot_pdf = tmp_path / "rotated_90_scan.pdf"
    _build_scanned_image_pdf(rot_pdf, rotate_deg=90)
    up_rot = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "OTHER_PROOF", "assessment_year": "AY 2026-27"},
        files={"file": (rot_pdf.name, rot_pdf.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_rot.status_code == 200, up_rot.text
    accuracy_results.append({
        "layout": "Image-Only Scanned & 90-deg Rotated PDFs (Windows Media OCR)",
        "expected": {"ocr_engine": ocr_info["active_engine"], "status": "PARSED"},
        "extracted": {"scan_status": up_scan.json()["processing_status"], "rot_status": up_rot.json()["processing_status"]},
        "matched": up_scan.json()["processing_status"] == "PARSED" and up_rot.json()["processing_status"] == "PARSED",
    })

    # 4. Multi-page repeated-header Form 26AS (Part A + Part B)
    mp_26as = tmp_path / "multipage_26as.pdf"
    _build_multipage_repeated_header_26as(mp_26as, pan)
    up_26 = client_http.post(
        "/api/documents/upload",
        data={"client_id": cid, "case_id": case_id, "category": "FORM_26AS", "assessment_year": "AY 2026-27"},
        files={"file": (mp_26as.name, mp_26as.read_bytes(), "application/pdf")},
        headers=hdr,
    )
    assert up_26.status_code == 200
    tot_tds = up_26.json()["extracted_data"].get("total_tds_credit_claimed")
    accuracy_results.append({
        "layout": "Multi-page Repeated Header Form 26AS (192 + 194A)",
        "expected": {"total_tds": 114700.0},
        "extracted": {"total_tds": tot_tds},
        "matched": tot_tds == 114700.0,
    })
    assert tot_tds == 114700.0

    # Save measured accuracy summary to investor_demo_evidence/
    ev_out = Path(__file__).resolve().parents[2] / "investor_demo_evidence" / "core_backend_final" / "phase8_layout_accuracy.json"
    ev_out.parent.mkdir(parents=True, exist_ok=True)
    matched_cnt = sum(1 for r in accuracy_results if r["matched"])
    ev_out.write_text(
        json.dumps(
            {
                "ocr_backend": ocr_info,
                "layouts_tested": len(accuracy_results),
                "layouts_matched_100pct": matched_cnt,
                "accuracy_pct": round(matched_cnt / len(accuracy_results) * 100.0, 2),
                "details": accuracy_results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_phase8_surcharge_marginal_relief_exact_statutory():
    # New Regime AY 2026-27: At Rs. 50,50,000 taxable income (Salaried, Gross 51,25,000 - 75,000 = 50,50,000)
    # Slab tax on 50,50,000 = 1,095,000; 10% surcharge = 109,500 -> Raw Total 1,204,500
    # Marginal Relief Cap: tax at 50,00,000 = 1,080,000 + excess (50,000) = 1,130,000 -> Surcharge capped at 35,000!
    inc = IncomeHeadDetails(income_salaries=5125000.0)
    new_res = TaxCalculator.compute_new_regime(inc, assessment_year="2026-27")
    assert new_res.total_taxable_income == 5050000.0
    assert new_res.basic_tax == 1095000.0
    assert new_res.surcharge == 35000.0, f"Expected Marginal Relief surcharge=35,000, got {new_res.surcharge}"

    # Old Regime: Gross 51,00,000 - 50,000 = 50,50,000 taxable -> basic tax 1,327,500; tax@50L = 1,312,500; excess 50,000 -> cap 1,362,500 -> surcharge 35,000
    old_res = TaxCalculator.compute_old_regime(IncomeHeadDetails(income_salaries=5100000.0), DeductionsDetail(), assessment_year="2026-27")
    assert old_res.total_taxable_income == 5050000.0
    assert old_res.surcharge == 35000.0, f"Expected Old Regime Marginal Relief surcharge=35,000, got {old_res.surcharge}"
