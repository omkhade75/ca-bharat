"""
Phase 02 Acceptance, Mutation & OCR Verification Test Suite
Covers Tasks 1-11:
- Local offline OCR adapter (scanned image-only PDF + 90-degree rotated PNG scan)
- Content-first classification across all 16+ document types (independent of filename) + manual override
- Full extraction of Government Employee 20L fixture pack (Form 16 Part A/B/16A, 26AS Initial & Corrected,
  AIS, TIS, Bank Statement 42 rows, Bank Interest Cert, FD Advice, GPF Statement, 12 Salary Slips, Correction Note)
- Per-field source evidence envelope & preservation of original extracted values vs CA corrections
- Isolated mutation fixtures (changing salary, interest, TDS with identical filenames)
- Missing value (None) vs explicit numeric zero (0.0), duplicate file, password-protected PDF, and failure status
"""

from __future__ import annotations

import csv
import io
import json
import os
import pathlib
import sys
import uuid

import fitz
import openpyxl
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))

from app.main import app
from app.parsers.ais_tis_parser import AISTISParser
from app.parsers.doc_classifier import classify_document_content
from app.parsers.form16_parser import Form16Parser
from app.parsers.form26as_parser import Form26ASParser
from app.parsers.local_ocr import get_ocr_status
from app.parsers.structured_doc_extractor import StructuredDocumentExtractor


client = TestClient(app)

FIXTURE_PACK_DIR = (
    pathlib.Path(__file__).resolve().parent
    / "fixtures"
    / "gov_emp_20l_pack"
    / "Government_Employee_20L"
)


def _hdr(token: str, ip: str) -> dict:
    return {"Authorization": f"Bearer {token}", "X-Forwarded-For": ip}


def _register_partner(tag: str):
    ip = f"10.52.{int(tag[:2], 16) % 200 + 1}.{int(tag[2:4], 16) % 200 + 1}"
    res = client.post(
        "/api/auth/register-firm",
        headers={"X-Forwarded-For": ip},
        json={
            "firm_name": f"Phase2 Audit CA Firm {tag}",
            "partner_name": f"CA Tester {tag}",
            "email": f"p2.{tag}@audit.test",
            "password": f"P2Strong!{tag}99",
        },
    )
    assert res.status_code == 200, res.text
    d = res.json()
    return d["access_token"], d["firm_id"], ip


def _make_pdf_bytes(lines: list[str], password: str | None = None) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=1100, height=842)
    y = 50
    for ln in lines:
        page.insert_text((40, y), ln, fontsize=10)
        y += 18
    if password:
        buf = doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            owner_pw=password + "_owner",
            user_pw=password,
        )
    else:
        buf = doc.tobytes()
    doc.close()
    return buf


def test_phase2_local_ocr_and_rotated_scanned_pdf(tmp_path):
    """Task 1 & 9: Honest OCR status check + real OCR extraction on pure image-only PDF & rotated PNG."""
    status = get_ocr_status()
    assert status["available"] is True, f"Expected local OCR backend available: {status}"
    assert status["active_engine"] in ("TESSERACT", "WINDOWS_MEDIA_OCR")

    # Render real Bank Interest Certificate into pure raster image-only PDF (no selectable text!)
    src_pdf = FIXTURE_PACK_DIR / "upload_first" / "08_Bank_Interest_Certificate.pdf"
    src_doc = fitz.open(str(src_pdf))
    pix = src_doc[0].get_pixmap(dpi=200)
    src_doc.close()

    scanned_pdf = tmp_path / "scanned_interest_cert.pdf"
    scan_doc = fitz.open()
    pg = scan_doc.new_page(width=pix.width, height=pix.height)
    pg.insert_image(pg.rect, pixmap=pix)
    # Confirm zero selectable text
    assert (pg.get_text("text") or "").strip() == ""
    scan_doc.save(str(scanned_pdf))
    scan_doc.close()

    res_pdf = StructuredDocumentExtractor.extract_pdf(str(scanned_pdf), "scanned_interest_cert.pdf")
    assert res_pdf["extraction_supported"] is True
    assert res_pdf["extraction_engine"] == "DETERMINISTIC_OCR"
    ed = res_pdf["extracted_data"]
    assert ed["document_subtype"] == "BANK_INTEREST_CERTIFICATE"
    assert ed["total_gross_interest"] == 64000.0
    assert ed["total_tds"] == 6000.0
    assert ed["net_interest_credited"] == 58000.0

    # Test 90-degree rotated PNG image scan
    rot_png = tmp_path / "rotated_interest_cert.png"
    im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples).rotate(90, expand=True)
    im.save(str(rot_png))
    res_img = StructuredDocumentExtractor.extract_image(str(rot_png), "rotated_interest_cert.png")
    assert res_img["extraction_supported"] is True
    assert res_img["extracted_data"]["ocr_rotation_applied"] in (90, 270)
    assert "64,000" in res_img["extracted_data"]["raw_ocr_text"]


def test_phase2_content_classifier_without_filenames():
    """Task 2: Classification matches actual content regardless of filename; supports uncertain + manual override."""
    expected_map = {
        "upload_first/01_Form_16_Part_A.pdf": "FORM_16_PART_A",
        "upload_first/02_Form_16_Part_B.pdf": "FORM_16_PART_B",
        "upload_first/03_Form_16A_Bank_Interest_Q4.pdf": "FORM_16A",
        "upload_first/04_Form_26AS_Initial.pdf": "FORM_26AS",
        "follow_up/04_Form_26AS_Corrected.pdf": "FORM_26AS",
        "upload_first/05_AIS.pdf": "AIS",
        "upload_first/06_TIS.pdf": "TIS",
        "upload_first/07_Bank_Statement_Full_Year.pdf": "BANK_STATEMENT",
        "upload_first/08_Bank_Interest_Certificate.pdf": "BANK_INTEREST_CERTIFICATE",
        "upload_first/09_Fixed_Deposit_Advice.pdf": "FIXED_DEPOSIT_ADVICE",
        "upload_first/10_GPF_Contribution_Statement.pdf": "GPF_STATEMENT",
        "upload_first/salary_slips/01_PaySlip_2025-04.pdf": "SALARY_SLIP",
        "follow_up/Payroll_TDS_Correction_Note.pdf": "SUPPORTING_CERTIFICATE",
    }
    for rel, exp_type in expected_map.items():
        d = fitz.open(str(FIXTURE_PACK_DIR / rel))
        txt = "\n".join(p.get_text("text") for p in d)
        d.close()
        res = classify_document_content(txt, filename="completely_random_blob_999.pdf")
        assert res["document_type"] == exp_type, f"{rel} classified as {res['document_type']}"
        if exp_type == "FORM_16A":
            assert res["category"] != "FORM_16"

    # Combined Form 16 test + Financial statement + GST invoice + Business invoice + Uncertain manual override
    comb_cls = classify_document_content(
        "FORM NO. 16\nPART A - Rule 31(1)(a)\nTAN of Deductor: BLRA11111Z\nSummary of amount paid / credited\n"
        "PART B (Annexure-I)\nSalary under section 17(1): 15,00,000\nIncome chargeable under Salaries: 14,25,000",
        filename="x.pdf",
    )
    assert comb_cls["document_type"] == "COMBINED_FORM_16"

    fin_cls = classify_document_content("BALANCE SHEET\nLiabilities/Equity: 50,00,000\nAssets: 50,00,000", filename="x.pdf")
    assert fin_cls["document_type"] == "FINANCIAL_STATEMENT"

    gst_cls = classify_document_content("TAX INVOICE\nSupplier GSTIN: 27ABCDE1234F1Z5\nCGST: 900\nSGST: 900", filename="x.pdf")
    assert gst_cls["document_type"] == "GST_INVOICE"

    biz_cls = classify_document_content("CONSULTING INVOICE\nBill To: Acme Co\nInvoice No: INV-01\nAmount: 1,20,000", filename="x.pdf")
    assert biz_cls["document_type"] == "BUSINESS_PROFESSIONAL_INVOICE"

    unc_cls = classify_document_content("Miscellaneous handwritten memo note page", filename="memo.pdf")
    assert unc_cls["uncertain"] is True

    man_cls = classify_document_content("Miscellaneous memo", manual_document_type="BANK_INTEREST_CERTIFICATE")
    assert man_cls["classification_source"] == "MANUAL_OVERRIDE"
    assert man_cls["document_type"] == "BANK_INTEREST_CERTIFICATE"
    assert man_cls["uncertain"] is False


def test_phase2_government_employee_pack_end_to_end_and_evidence():
    """Tasks 3-10: Upload & extract complete Government Employee 20L pack through FastAPI routes and verify vs expected."""
    expected = json.loads((FIXTURE_PACK_DIR / "qa_expected" / "expected_values.json").read_text())
    suffix = uuid.uuid4().hex[:6]
    tok, firm_id, ip = _register_partner(suffix)

    l4 = chr(65 + (int(suffix[:2], 16) % 26))
    l5 = chr(65 + (int(suffix[2:4], 16) % 26))
    pan = f"GVT{l4}{l5}2026K"

    cli_res = client.post(
        "/api/clients",
        headers=_hdr(tok, ip),
        json={
            "name": "Vikram Kulkarni Phase2",
            "pan": pan,
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SALARIED",
            "assessment_year": "2026-27",
        },
    )
    assert cli_res.status_code == 200, cli_res.text
    client_obj = cli_res.json()
    cid = client_obj["id"]
    case_id = client_obj["active_case_id"]

    def _upload(rel_path: str, category: str = "OTHER_PROOF", reject_dup: bool = False):
        p = FIXTURE_PACK_DIR / rel_path
        with open(p, "rb") as fh:
            return client.post(
                "/api/documents/upload",
                headers=_hdr(tok, ip),
                data={
                    "client_id": cid,
                    "case_id": case_id,
                    "assessment_year": "2026-27",
                    "category": category,
                    "reject_duplicates": "true" if reject_dup else "false",
                },
                files={"file": (p.name, fh, "application/pdf")},
            )

    # Upload statutory & bank/payroll documents
    r_f16a = _upload("upload_first/01_Form_16_Part_A.pdf", "FORM_16")
    r_f16b = _upload("upload_first/02_Form_16_Part_B.pdf", "FORM_16")
    r_16a = _upload("upload_first/03_Form_16A_Bank_Interest_Q4.pdf", "OTHER_PROOF")
    r_26i = _upload("upload_first/04_Form_26AS_Initial.pdf", "FORM_26AS")
    r_26c = _upload("follow_up/04_Form_26AS_Corrected.pdf", "FORM_26AS")
    r_ais = _upload("upload_first/05_AIS.pdf", "AIS")
    r_tis = _upload("upload_first/06_TIS.pdf", "TIS")
    r_bnk = _upload("upload_first/07_Bank_Statement_Full_Year.pdf", "BANK_STATEMENT")
    r_icrt = _upload("upload_first/08_Bank_Interest_Certificate.pdf", "OTHER_PROOF")
    r_fda = _upload("upload_first/09_Fixed_Deposit_Advice.pdf", "OTHER_PROOF")
    r_gpf = _upload("upload_first/10_GPF_Contribution_Statement.pdf", "INVESTMENT_PROOF")
    r_note = _upload("follow_up/Payroll_TDS_Correction_Note.pdf", "OTHER_PROOF")

    for r in (r_f16a, r_f16b, r_16a, r_26i, r_26c, r_ais, r_tis, r_bnk, r_icrt, r_fda, r_gpf, r_note):
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["processing_status"] == "PARSED"
        ev_list = body["extracted_data"].get("field_evidence") or []
        assert len(ev_list) >= 1, f"Missing field_evidence for {body['filename']}"
        assert ev_list[0]["document_id"] == body["id"]
        assert ev_list[0]["filename"] == body["filename"]
        assert ev_list[0]["parser_version"]

    # 1. Verify Form 16 Part A (BINs, quarters, annual totals, period)
    d_f16a = r_f16a.json()["extracted_data"]["part_a"]
    assert d_f16a["certificate_no"] == "TEST-SAL-2026-001"
    assert len(d_f16a["quarters"]) == 4
    assert len(d_f16a["bin_records"]) == 12
    assert d_f16a["total_tax_deducted"] == expected["salary_tds_form16"]
    assert d_f16a["reported_annual_totals"]["amount_paid_credited"] == expected["gross_salary"]

    # 2. Verify Form 16 Part B (17(1), Sec 16, Chapter VI-A, employer tax computation)
    d_f16b = r_f16b.json()["extracted_data"]["part_b"]
    assert d_f16b["salary_us_17_1"] == expected["gross_salary"]
    assert d_f16b["gross_salary"] == expected["gross_salary"]
    assert d_f16b["standard_deduction_us_16ia"] == expected["standard_deduction"]
    assert d_f16b["income_chargeable_under_salaries"] == expected["income_chargeable_salary"]
    assert d_f16b["employer_reported_tax_computation"]["tax_on_total_income"] == 185000.0
    assert d_f16b["employer_reported_tax_computation"]["health_and_education_cess"] == 7400.0
    assert d_f16b["employer_reported_tax_computation"]["net_tax_payable"] == 192400.0
    ch6_80c = next(x for x in d_f16b["chapter_via_schedule"] if x["section"] == "80C")
    assert ch6_80c["gross_amount"] == 144000.0
    assert ch6_80c["deductible_amount"] == 0.0

    # 3. Verify Form 16A non-salary TDS NEVER classified as salary TDS
    b_16a = r_16a.json()
    assert b_16a["category"] == "OTHER_PROOF"
    d_16a = b_16a["extracted_data"]
    assert d_16a["tds_classification"] == "NON_SALARY"
    assert "part_a" not in d_16a
    assert d_16a["form_16a"]["section"] == "194A"
    assert d_16a["form_16a"]["amount_paid_credited"] == expected["fd_interest_gross"]
    assert d_16a["form_16a"]["tax_deposited"] == expected["bank_tds"]
    assert len(d_16a["form_16a"]["cin_challans"]) == 1

    # 4. Verify Form 26AS Initial & Corrected preserved as separate versions (never summed)
    b_26i, b_26c = r_26i.json(), r_26c.json()
    assert b_26c["version_number"] == 2
    assert b_26i["extracted_data"]["statement_version"] == "INITIAL"
    assert b_26i["extracted_data"]["tds_salary_part_a"][0]["total_tax_deposited"] == expected["initial_salary_tds_deposited_26as"]
    assert b_26c["extracted_data"]["statement_version"] == "CORRECTED"
    assert b_26c["extracted_data"]["tds_salary_part_a"][0]["total_tax_deposited"] == expected["corrected_salary_tds_deposited_26as"]
    assert b_26c["extracted_data"]["total_tds_credit_claimed"] == expected["corrected_total_tds_credit"]
    assert len(b_26c["extracted_data"]["transactions"]) == 13

    # 5. Verify AIS & TIS separate + overlap flagged without double counting
    d_ais = r_ais.json()["extracted_data"]
    d_tis = r_tis.json()["extracted_data"]
    assert d_ais["source_type"] == "AIS"
    assert d_tis["source_type"] == "TIS"
    assert d_ais["tds_tcs_entries"][0]["feedback_status"] == "No feedback"
    assert d_ais["sft_entries"][0]["overlaps_with"] == "TDS-194A"
    assert d_ais["total_reported_income"] == expected["gross_salary"] + expected["income_other_sources"]
    assert d_tis["total_reported_income"] == expected["gross_salary"] + expected["income_other_sources"]

    # 6. Verify Bank Statement 42 transactions vs truth CSV + opening/closing/reconciliation
    d_bnk = r_bnk.json()["extracted_data"]
    assert d_bnk["opening_balance"] == expected["bank_opening_balance"]
    assert d_bnk["closing_balance"] == expected["bank_closing_balance"]
    assert d_bnk["total_credits"] == expected["bank_credits"]
    assert d_bnk["total_debits"] == expected["bank_debits"]
    assert d_bnk["running_balance_reconciled"] is True
    assert d_bnk["transaction_count"] == 42

    # 7. Verify Bank Interest Cert, FD Advice, GPF Statement, and Payroll Note
    assert r_icrt.json()["extracted_data"]["fd_gross_interest"] == expected["fd_interest_gross"]
    assert r_icrt.json()["extracted_data"]["savings_interest_total"] == expected["savings_interest"]
    assert r_fda.json()["extracted_data"]["principal_amount"] == expected["fd_principal_transfer_non_income"]
    assert r_gpf.json()["extracted_data"]["total_subscription"] == expected["gpf_subscription"]
    assert r_note.json()["extracted_data"]["difference_to_resolve"] == expected["initial_salary_tds_difference"]

    # 8. Upload all 12 PaySlips & verify monthly sum equals expected payroll totals
    slip_sum_gross = slip_sum_tds = slip_sum_net = 0.0
    for sp in sorted((FIXTURE_PACK_DIR / "upload_first" / "salary_slips").glob("*.pdf")):
        rs = _upload(f"upload_first/salary_slips/{sp.name}", "OTHER_PROOF")
        assert rs.status_code == 200
        sed = rs.json()["extracted_data"]
        slip_sum_gross += sed["earnings"]["gross_earnings"]
        slip_sum_tds += sed["deductions"]["income_tax_tds"]
        slip_sum_net += sed["net_pay_credited"]
    assert slip_sum_gross == expected["gross_salary"]
    assert slip_sum_tds == expected["salary_tds_form16"]
    assert slip_sum_net == expected["net_salary_bank_credits"]

    # 9. Verify CA correction preserves original extracted values cleanly
    doc_b_id = r_f16b.json()["id"]
    corr_res = client.patch(
        f"/api/documents/{doc_b_id}/fields/part_b.salary_us_17_1",
        headers=_hdr(tok, ip),
        json={
            "field_key": "part_b.salary_us_17_1",
            "corrected_value": 2050000.0,
            "correction_reason": "Verified supplementary arrear notification.",
            "case_id": case_id,
        },
    )
    assert corr_res.status_code == 200, corr_res.text
    corr_body = corr_res.json()
    assert corr_body["extracted_data"]["part_b"]["salary_us_17_1"] == expected["gross_salary"]
    assert corr_body["corrected_fields"]["part_b.salary_us_17_1"]["corrected_value"] == 2050000.0

    # 10. Verify duplicate rejection
    dup_res = _upload("upload_first/01_Form_16_Part_A.pdf", "FORM_16", reject_dup=True)
    assert dup_res.status_code == 409

    # 11. Verify Manual Classification Override endpoint
    ov_res = client.patch(
        f"/api/documents/{r_note.json()['id']}/classification",
        headers=_hdr(tok, ip),
        json={"document_type": "SUPPORTING_CERTIFICATE"},
    )
    assert ov_res.status_code == 200
    assert ov_res.json()["extracted_data"]["classification"]["classification_source"] == "MANUAL_OVERRIDE"


def test_phase2_mutations_missing_zero_password_corrupt_and_spreadsheets(tmp_path):
    """Tasks 9 & 11: Prove real extraction via mutated salary/interest/TDS, explicit 0 vs missing None, passwords & corrupt PDFs."""
    # A. Isolated Mutation 1: Mutate Form 16 Part A + B with DIFFERENT amounts while keeping 01_Form_16_Part_A.pdf filename
    mut_f16_path = tmp_path / "01_Form_16_Part_A.pdf"
    mut_f16_path.write_bytes(
        _make_pdf_bytes([
            "FORM NO. 16 - PART A",
            "[Rule 31(1)(a)] | Salary TDS certificate (section 192)",
            "Certificate No.: MUT-CERT-999",
            "Name and address of employer: Mutated State Corp Ltd",
            "TAN of deductor: DELM99999Z",
            "PAN of employee: MUTPA9999K",
            "Assessment Year: 2026-27",
            "Period from / to: 01/04/2025 to 31/03/2026",
            "Total tax deducted at source: Rs. 2,85,000.00",
        ])
    )
    mut_f16_res = Form16Parser().parse(str(mut_f16_path), file_name="01_Form_16_Part_A.pdf")
    assert mut_f16_res.extracted_data["part_a"]["total_tax_deducted"] == 285000.0
    assert mut_f16_res.extracted_data["part_a"]["employer_tan"] == "DELM99999Z"

    # B. Isolated Mutation 2: Mutate Part B with Salary=24,50,000, Explicit Perquisites=0, and OMIT Basic Pay (must stay None!)
    mut_partb_path = tmp_path / "02_Form_16_Part_B.pdf"
    mut_partb_path.write_bytes(
        _make_pdf_bytes([
            "FORM NO. 16 - PART B (Annexure-I)",
            "Employee: Mutated Earner",
            "PAN: MUTPA9999K",
            "Employer: Mutated State Corp Ltd",
            "Salary as per provisions contained in sec 17(1): Rs. 24,50,000.00",
            "Value of perquisites under section 17(2): Rs. 0.00",
            "Standard deduction under sec 16(ia): Rs. 75,000.00",
            "Income chargeable under Salaries: Rs. 23,75,000.00",
            "Tax on total income: Rs. 2,97,500.00",
            "Net tax payable: Rs. 3,09,400.00",
        ])
    )
    mut_b_res = Form16Parser().parse(str(mut_partb_path), file_name="02_Form_16_Part_B.pdf")
    assert mut_b_res.extracted_data["part_b"]["salary_us_17_1"] == 2450000.0
    assert mut_b_res.extracted_data["part_b"]["perquisites_us_17_2"] == 0.0  # Explicit numeric zero
    assert mut_b_res.extracted_data["part_b"]["salary_components_optional"]["basic_pay"] is None  # Missing -> None, NOT 0!
    assert mut_b_res.extracted_data["part_b"]["employer_reported_tax_computation"]["net_tax_payable"] == 309400.0

    # C. Isolated Mutation 3: Mutated FD Interest (95,000 & TDS 9,500) & Mutated AIS
    mut_26as_path = tmp_path / "04_Form_26AS_Initial.pdf"
    mut_26as_path.write_bytes(
        _make_pdf_bytes([
            "FORM 26AS - ANNUAL TAX STATEMENT",
            "Assessee PAN: MUTPA9999K",
            "Name: Mutated Earner",
            "PART I - Details of tax deducted at source",
            "Deductor: Mutated State Corp Ltd | TAN: DELM99999Z | Total Amount Credited: Rs. 24,50,000.00 | Total Tax Deducted: Rs. 2,85,000.00 | Total Tax Deposited: Rs. 2,85,000.00",
            "Deductor: Mutated Bank | TAN: MUMB77777A | Section: 194A | Amount Credited: Rs. 95,000.00 | Tax Deposited: Rs. 9,500.00",
        ])
    )
    mut_26_res = Form26ASParser().parse(str(mut_26as_path), file_name="04_Form_26AS_Initial.pdf")
    assert mut_26_res.extracted_data["total_tds_credit_claimed"] == 294500.0

    # D. Password-Protected PDF: fail closed without password, succeed with authorized password via API
    suffix = uuid.uuid4().hex[:6]
    tok, _, ip = _register_partner(suffix)
    cli = client.post(
        "/api/clients",
        headers=_hdr(tok, ip),
        json={"name": "Locked Doc Tester", "pan": f"LCK{chr(65 + int(suffix[:2], 16) % 26)}A1111Z", "assessment_year": "2026-27"},
    ).json()
    enc_bytes = _make_pdf_bytes(
        [
            "FORM NO. 16 - PART A",
            "Employer: Encrypted Payroll Unit",
            "TAN of Deductor: MUMX55555Z",
            f"PAN of Employee: {cli['pan']}",
            "Total tax deducted at source: Rs. 1,12,000.00",
        ],
        password="VaultUnlock2026",
    )
    # Wrong / missing password -> explicit PARSING_FAILED
    fail_up = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={"client_id": cli["id"], "case_id": cli["active_case_id"], "category": "FORM_16"},
        files={"file": ("locked.pdf", io.BytesIO(enc_bytes), "application/pdf")},
    )
    assert fail_up.status_code == 200
    assert fail_up.json()["processing_status"] == "PARSING_FAILED"

    # Correct authorized password -> unlocks & parses cleanly
    ok_up = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={
            "client_id": cli["id"],
            "case_id": cli["active_case_id"],
            "category": "FORM_16",
            "document_password": "VaultUnlock2026",
        },
        files={"file": ("locked_unlocked.pdf", io.BytesIO(enc_bytes), "application/pdf")},
    )
    assert ok_up.status_code == 200
    assert ok_up.json()["processing_status"] == "PARSED"
    assert ok_up.json()["extracted_data"]["part_a"]["total_tax_deducted"] == 112000.0

    # E. Corrupt PDF -> PARSING_FAILED explicitly
    corrupt_up = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={"client_id": cli["id"], "case_id": cli["active_case_id"], "category": "OTHER_PROOF"},
        files={"file": ("corrupt.pdf", io.BytesIO(b"NOT_A_VALID_PDF_BYTES_12345"), "application/pdf")},
    )
    assert corrupt_up.status_code == 200
    assert corrupt_up.json()["processing_status"] == "PARSING_FAILED"

    # F. XLSX & CSV spreadsheet readers with worksheet_cell & table_row provenance
    xlsx_p = tmp_path / "ledger.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BankSummary"
    ws.append(["Category", "Amount (INR)"])
    ws.append(["Savings Bank Interest", 4250.50])
    ws.append(["Total Credits", 1719100.00])
    wb.save(str(xlsx_p))
    wb.close()

    with open(xlsx_p, "rb") as xf:
        up_x = client.post(
            "/api/documents/upload",
            headers=_hdr(tok, ip),
            data={"client_id": cli["id"], "case_id": cli["active_case_id"], "category": "BANK_STATEMENT"},
            files={"file": ("ledger.xlsx", xf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
    assert up_x.status_code == 200
    ux_ed = up_x.json()["extracted_data"]
    assert ux_ed["line_items"][0]["amount"] == 4250.50
    assert any(ev.get("worksheet_cell") for ev in ux_ed["field_evidence"])

    csv_buf = io.StringIO()
    cw = csv.writer(csv_buf)
    cw.writerow(["Expense Category", "Amount (INR)"])
    cw.writerow(["Shop Rent", "120000.00"])
    cw.writerow(["Total Expenses", "120000.00"])
    up_c = client.post(
        "/api/documents/upload",
        headers=_hdr(tok, ip),
        data={"client_id": cli["id"], "case_id": cli["active_case_id"], "category": "BUSINESS_RECORD"},
        files={"file": ("expenses.csv", io.BytesIO(csv_buf.getvalue().encode("utf-8")), "text/csv")},
    )
    assert up_c.status_code == 200
    uc_ed = up_c.json()["extracted_data"]
    assert uc_ed["line_items"][0]["amount"] == 120000.0
    assert any(ev.get("table_row") for ev in uc_ed["field_evidence"])
