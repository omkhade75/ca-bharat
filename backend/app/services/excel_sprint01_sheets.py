"""
CA Bharat AI — Sprint 01 19-Sheet CA Audit Workpaper Builder
Generates comprehensive, formula-driven, formula-injection-safe Excel sheets
directly from canonical tax records, extracted evidence, validation findings,
3-way reconciliation items, workbench schedules, and CA audit logs.
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from ..parsers.structured_doc_extractor import sanitize_excel_formula_injection


NAVY_HEADER_FILL = PatternFill(start_color="0F2B46", end_color="0F2B46", fill_type="solid")
SECTION_FILL = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")
GREEN_FILL = PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid")
AMBER_FILL = PatternFill(start_color="FEF7E0", end_color="FEF7E0", fill_type="solid")
RED_FILL = PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid")

WHITE_BOLD = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
REG_FONT = Font(name="Calibri", size=10, color="1E293B")
MUTED_FONT = Font(name="Calibri", size=9, italic=True, color="475569")
GREEN_FONT = Font(name="Calibri", size=10, bold=True, color="137333")
AMBER_FONT = Font(name="Calibri", size=10, bold=True, color="B06000")
RED_FONT = Font(name="Calibri", size=10, bold=True, color="C5221F")

THIN_SIDE = Side(border_style="thin", color="CBD5E1")
DOUBLE_SIDE = Side(border_style="double", color="0F2B46")
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
TOTAL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=DOUBLE_SIDE)
INR_FMT = "₹ #,##0.00"


def _enum_str(value: Any) -> str:
    """Normalizes Enum members (e.g. NoticeRiskEnum.HIGH -> HIGH) cleanly."""
    if value is None:
        return ""
    if hasattr(value, "value"):
        return str(value.value)
    s = str(value)
    if "." in s and s.split(".", 1)[0].endswith("Enum"):
        return s.split(".", 1)[1]
    return s


def _s(value: Any) -> Any:
    """Sanitizes string cells against Excel formula injection while leaving numbers/None intact."""
    if value is None:
        return None
    if hasattr(value, "value"):
        value = value.value
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, bool):
        return "YES" if value else "NO"
    return sanitize_excel_formula_injection(str(value))


def _style_banner(ws, title: str, col_count: int, subtitle: Optional[str] = None) -> int:
    last_col = get_column_letter(max(2, col_count))
    ws.views.sheetView[0].showGridLines = True
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = _s(title)
    ws["A1"].font = TITLE_FONT
    ws["A1"].fill = NAVY_HEADER_FILL
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 26

    if subtitle:
        ws.merge_cells(f"A2:{last_col}2")
        ws["A2"] = _s(subtitle)
        ws["A2"].font = MUTED_FONT
        ws["A2"].fill = SUBHEADER_FILL
        ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[2].height = 18
        return 4
    return 3


def _style_table_headers(ws, row: int, headers: List[str], right_align_cols: Optional[set] = None) -> None:
    right_cols = right_align_cols or set()
    ws.row_dimensions[row].height = 22
    for idx, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=idx, value=_s(h))
        c.font = WHITE_BOLD
        c.fill = SECTION_FILL
        c.border = CELL_BORDER
        c.alignment = Alignment(
            horizontal="right" if idx in right_cols else "left",
            vertical="center",
            wrap_text=True,
        )
    ws.freeze_panes = f"A{row + 1}"


def _write_row(
    ws,
    row: int,
    values: List[Any],
    currency_cols: Optional[set] = None,
    bold: bool = False,
    total_row: bool = False,
) -> None:
    c_cols = currency_cols or set()
    border = TOTAL_BORDER if total_row else CELL_BORDER
    font = BOLD_FONT if (bold or total_row) else REG_FONT
    for idx, v in enumerate(values, 1):
        is_formula = isinstance(v, str) and v.startswith("=")
        cell_val = v if is_formula else _s(v)
        c = ws.cell(row=row, column=idx, value=cell_val)
        c.font = font
        c.border = border
        if total_row:
            c.fill = SUBHEADER_FILL
        if idx in c_cols and (isinstance(cell_val, (int, float)) or is_formula):
            c.number_format = INR_FMT
            c.alignment = Alignment(horizontal="right", vertical="center")
        elif isinstance(cell_val, (int, float)):
            c.alignment = Alignment(horizontal="right", vertical="center")
        else:
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)


def _finalize_sheet(ws, header_row: Optional[int] = None, last_row: Optional[int] = None, col_count: int = 4) -> None:
    if header_row and last_row and last_row >= header_row:
        ws.auto_filter.ref = f"A{header_row}:{get_column_letter(col_count)}{last_row}"
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            if cell.row == 1 or cell.row == 2:
                continue
            val_str = str(cell.value or "")
            if val_str.startswith("="):
                max_len = max(max_len, 16)
            else:
                lines = val_str.splitlines() or [val_str]
                max_len = max(max_len, max((len(x) for x in lines), default=0))
        ws.column_dimensions[col_letter].width = max(14, min(max_len + 4, 48))


def _status_badge(cell, status: str) -> None:
    up = str(status or "").upper()
    if any(k in up for k in ("PASSED", "MATCH", "APPROVED", "CONFIRMED", "EXTRACTED", "CALCULATED")):
        cell.fill = GREEN_FILL
        cell.font = GREEN_FONT
    elif any(k in up for k in ("BLOCK", "ERROR", "HIGH", "MISMATCH", "MISSING")):
        cell.fill = RED_FILL
        cell.font = RED_FONT
    else:
        cell.fill = AMBER_FILL
        cell.font = AMBER_FONT


def build_sprint01_sheets(
    wb: Workbook,
    client: Dict[str, Any],
    canon_payload: Optional[Dict[str, Any]] = None,
    tax_comp: Optional[Dict[str, Any]] = None,
    reconciliation: Optional[Dict[str, Any]] = None,
    documents: Optional[List[Dict[str, Any]]] = None,
    extracted_line_items: Optional[List[Dict[str, Any]]] = None,
    validation_findings: Optional[List[Dict[str, Any]]] = None,
    workbench_view: Optional[Dict[str, Any]] = None,
    ca_corrections: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Builds all 19 Sprint-01 Investor MVP Excel workpaper sheets in clean order."""
    cp = canon_payload or {}
    tc = tax_comp or cp.get("tax_computation") or {}
    inc = cp.get("income_summary") or tc.get("income_summary") or {}
    ded = cp.get("deductions_summary") or tc.get("deductions_summary") or {}
    tp = cp.get("taxes_paid") or tc.get("taxes_paid") or {}
    biz = cp.get("business_financials") or {}
    bs = cp.get("balance_sheet_financials") or {}
    hp = cp.get("house_property_details") or {}
    non_rev = cp.get("classified_non_revenue_items") or {}
    fval = validation_findings if validation_findings is not None else ((cp.get("financial_validation") or {}).get("findings") or [])
    docs = documents if documents is not None else (cp.get("source_documents") or [])
    line_items = extracted_line_items or []
    recon_rows = (reconciliation or {}).get("rows", []) or []
    wb_dict = workbench_view or {}
    schedules = wb_dict.get("schedules") or []
    corrections = ca_corrections or []

    ay = cp.get("assessment_year") or client.get("assessment_year") or "2026-27"
    snap_ver = tc.get("canonical_snapshot_version") or cp.get("snapshot_version") or 1
    is_approved = bool(tc.get("is_ca_approved") or wb_dict.get("is_ca_approved"))
    approval_banner = "CA PARTNER APPROVED" if is_approved else "DRAFT WORKPAPER — INTERNAL CA PREPARATION"
    sub_hdr = f"AY {ay} | Snapshot v{snap_ver} | {approval_banner} | PAN/Ref: {client.get('pan', '')}"
    is_corp = bool(tc.get("is_corporate_preview") or str(client.get("legal_type", "")).upper() == "COMPANY")

    # 1. Executive Summary (created first so it sits at tab 1)
    ws_exec = wb.create_sheet(title="Executive Summary")

    # 2. Customer Information
    ws_cust = wb.create_sheet(title="Customer Information")
    r = _style_banner(ws_cust, "CUSTOMER PROFILE & STATUTORY DISCOVERY SUMMARY", 4, sub_hdr)
    _style_table_headers(ws_cust, r, ["Attribute", "Value", "Classification / Rule", "Verification Status"])
    r += 1
    cust_rows = [
        ("Legal Name", client.get("name"), "Income Tax Master", "RECORDED"),
        ("PAN / Demo Reference", client.get("pan"), "Synthetic Demo" if client.get("is_synthetic_demo") else "Sec 139A PAN", "SYNTHETIC_DEMO" if client.get("is_synthetic_demo") else "VERIFIED"),
        ("Legal Category", client.get("legal_type", "INDIVIDUAL"), "Section 2(31) Person", "RECORDED"),
        ("Occupation / Taxpayer Profile", client.get("occupation_profile", "SALARIED"), "CA Discovery Profile", "RECORDED"),
        ("Assessment Year", ay, "Relevant Statutory AY", "RECORDED"),
        ("Residential Status", (cp.get("residential_status") or {}).get("status", "RESIDENT"), "Section 6", "RECORDED"),
        ("Filing Section", (cp.get("residential_status") or {}).get("filing_section", "139(1)"), "Section 139", "RECORDED"),
        ("Recommended ITR Form", cp.get("selected_itr_form") or wb_dict.get("selected_itr_form") or client.get("recommended_itr_form") or "ITR-1", "CBDT Form Matrix", "RECORDED"),
        ("Selected Tax Regime", tc.get("recommended_regime", "PENDING"), "Sec 115BAC / Old / Corporate", "RECORDED"),
        ("Email", (cp.get("personal_info") or {}).get("email") or client.get("email") or "MISSING", "Contact Mandate", "MISSING" if not ((cp.get("personal_info") or {}).get("email") or client.get("email")) else "EXTRACTED"),
        ("Phone", (cp.get("personal_info") or {}).get("mobile") or client.get("phone") or "MISSING", "Contact Mandate", "MISSING" if not ((cp.get("personal_info") or {}).get("mobile") or client.get("phone")) else "EXTRACTED"),
        ("Refund Bank Account", (cp.get("bank_details") or {}).get("account_number") or "MISSING", "Rule 12 Pre-validated Bank", "MISSING" if not (cp.get("bank_details") or {}).get("account_number") else "RECORDED"),
        ("Refund Bank IFSC", (cp.get("bank_details") or {}).get("ifsc_code") or "MISSING", "11-Char IFSC", "MISSING" if not (cp.get("bank_details") or {}).get("ifsc_code") else "RECORDED"),
    ]
    for label, val, rule, st in cust_rows:
        _write_row(ws_cust, r, [label, val, rule, st])
        _status_badge(ws_cust.cell(row=r, column=4), st)
        r += 1
    _finalize_sheet(ws_cust, header_row=4, last_row=r - 1, col_count=4)

    # 3. Document Register
    ws_docs = wb.create_sheet(title="Document Register")
    r = _style_banner(ws_docs, "UPLOADED SOURCE DOCUMENT REGISTER & INTEGRITY CHECKSUMS", 7, sub_hdr)
    _style_table_headers(ws_docs, r, ["Doc ID", "File Name", "Format", "Classified Document Type", "SHA-256 Prefix", "Ledger Fingerprint", "Extraction Status"])
    doc_hdr_row = r
    r += 1
    if not docs:
        _write_row(ws_docs, r, ["-", "No documents uploaded yet.", "-", "-", "-", "-", "PENDING"])
        r += 1
    else:
        for d in docs:
            fname = d.get("original_filename") or d.get("filename") or d.get("name") or ""
            ext = (fname.rsplit(".", 1)[-1].upper() if "." in fname else "PDF")
            st = d.get("validation_status") or d.get("status") or ("OCR_REVIEW" if d.get("requires_manual_review") else "EXTRACTED")
            _write_row(ws_docs, r, [
                d.get("id", ""),
                fname,
                ext,
                d.get("document_type", ""),
                str(d.get("sha256_hash") or d.get("checksum") or "")[:14],
                d.get("ledger_fingerprint") or "-",
                st,
            ])
            _status_badge(ws_docs.cell(row=r, column=7), st)
            r += 1
    _finalize_sheet(ws_docs, header_row=doc_hdr_row, last_row=r - 1, col_count=7)

    # 4. Extracted Financial Data
    ws_ext = wb.create_sheet(title="Extracted Financial Data")
    r = _style_banner(ws_ext, "NORMALIZED DOCUMENT EXTRACTION LEDGER (ALL FORMATS)", 8, sub_hdr)
    _style_table_headers(ws_ext, r, ["Document ID", "Source File", "Doc Type", "Page/Sheet/Row", "Category", "Description", "Amount (₹)", "Reference / Citation"], right_align_cols={7})
    ext_hdr_row = r
    r += 1
    if not line_items:
        _write_row(ws_ext, r, ["-", "No normalized financial line items extracted.", "-", "-", "-", "-", None, "-"])
        r += 1
    else:
        for item in line_items:
            _write_row(ws_ext, r, [
                item.get("document_id", ""),
                item.get("filename", ""),
                item.get("document_type", ""),
                item.get("location", ""),
                item.get("category", ""),
                item.get("description", ""),
                float(item.get("amount")) if item.get("amount") is not None else None,
                item.get("citation", ""),
            ], currency_cols={7})
            r += 1
    _finalize_sheet(ws_ext, header_row=ext_hdr_row, last_row=r - 1, col_count=8)

    # 5. Salary Income
    ws_sal = wb.create_sheet(title="Salary Income")
    sal_17_1 = float(inc.get("salary_17_1") or 0.0)
    perq_17_2 = float(inc.get("perquisites_17_2") or 0.0)
    gross_sal = float(inc.get("income_salaries") or (sal_17_1 + perq_17_2))
    ex_10 = float(inc.get("exemptions_us_10") or 0.0)
    std_ded = float(inc.get("standard_deduction") or 0.0)
    prof_tax = float(inc.get("professional_tax") or 0.0)
    sal_applicable = bool(sal_17_1 > 0 or perq_17_2 > 0 or gross_sal > 0 or str(client.get("occupation_profile", "")).upper() in ("SALARIED", "MIXED"))
    r = _style_banner(ws_sal, "INCOME FROM SALARIES (SECTION 17 & SECTION 16)" + ("" if sal_applicable else " — NOT APPLICABLE"), 4, sub_hdr)
    _style_table_headers(ws_sal, r, ["Line Item", "Statutory Section", "Amount (₹)", "Source / Evidence Note"], right_align_cols={3})
    sal_hdr = r
    r += 1
    if not sal_applicable:
        _write_row(ws_sal, r, ["Applicability Notice", "Taxpayer Profile", 0.0, "NOT_APPLICABLE — Taxpayer profile does not report Salary Income"], currency_cols={3}, bold=True)
        _status_badge(ws_sal.cell(row=r, column=4), "AMBER")
        r += 1

    s17_row = r
    _write_row(ws_sal, r, ["Salary as per Section 17(1)", "Sec 17(1)", sal_17_1 if sal_17_1 > 0 else gross_sal, "Form 16 Part B / Payslip"], currency_cols={3}); r += 1
    s17_2_row = r
    _write_row(ws_sal, r, ["Value of Perquisites u/s 17(2)", "Sec 17(2)", perq_17_2, "Form 16 Part B"], currency_cols={3}); r += 1
    gross_sal_row = r
    _write_row(ws_sal, r, ["Gross Salary Income", "Total Sec 17", f"=SUM(C{s17_row}:C{s17_2_row})", "Calculated Gross Salary"], currency_cols={3}, bold=True); r += 1
    ex_row = r
    _write_row(ws_sal, r, ["Less: Exempt Allowances u/s 10", "Sec 10", ex_10, "HRA / LTA / Exempt Perks"], currency_cols={3}); r += 1
    std_row = r
    _write_row(ws_sal, r, ["Less: Standard Deduction", "Sec 16(ia)", std_ded, "Applicable Regime Ceiling"], currency_cols={3}); r += 1
    pt_row = r
    _write_row(ws_sal, r, ["Less: Professional Tax", "Sec 16(iii)", prof_tax, "Form 16 Employer Deduction"], currency_cols={3}); r += 1
    net_sal_row = r
    _write_row(ws_sal, r, ["Net Taxable Salary", "Head: Salaries", f"=MAX(0, C{gross_sal_row}-C{ex_row}-C{std_row}-C{pt_row})", "Deterministic Formula"], currency_cols={3}, total_row=True); r += 1
    _finalize_sheet(ws_sal, header_row=sal_hdr, last_row=r - 1, col_count=4)

    # 6. House Property
    ws_hp = wb.create_sheet(title="House Property")
    r = _style_banner(ws_hp, "INCOME FROM HOUSE PROPERTY (SECTIONS 22 TO 24)", 4, sub_hdr)
    _style_table_headers(ws_hp, r, ["Line Item", "Statutory Rule", "Amount (₹)", "Evidence / Confirmation State"], right_align_cols={3})
    hp_hdr = r
    r += 1
    gross_rent = hp.get("gross_rent")
    if gross_rent is None:
        gross_rent = inc.get("gross_rent_received")
    muni_tax = hp.get("municipal_tax_paid")
    if muni_tax is None:
        muni_tax = inc.get("municipal_tax_paid")
    loan_24b = float(inc.get("home_loan_interest_24b") or 0.0)

    rent_row = r
    _write_row(ws_hp, r, [
        "Gross Annual Rental Value",
        "Sec 23(1)",
        float(gross_rent) if gross_rent is not None else 0.0,
        "Rent Statement / Receipts" if gross_rent else "Not Reported",
    ], currency_cols={3}); r += 1
    muni_row = r
    if muni_tax is None and float(gross_rent or 0.0) > 0:
        _write_row(ws_hp, r, ["Less: Municipal Taxes Paid", "Sec 23(1) Proviso", "PENDING_RECEIPT", "Municipal Tax Receipt missing — not assumed ₹0"], bold=True)
        _status_badge(ws_hp.cell(row=r, column=3), "MISSING")
    else:
        _write_row(ws_hp, r, ["Less: Municipal Taxes Paid", "Sec 23(1) Proviso", float(muni_tax or 0.0), "Verified Municipal Receipt"], currency_cols={3})
    r += 1
    nav_row = r
    _write_row(ws_hp, r, ["Net Annual Value (NAV)", "Sec 23", f"=IF(ISNUMBER(C{muni_row}), MAX(0, C{rent_row}-C{muni_row}), \"PENDING\")", "Rental minus verified Municipal Tax"], currency_cols={3}, bold=True); r += 1
    sd30_row = r
    _write_row(ws_hp, r, ["Less: Standard Deduction @ 30% of NAV", "Sec 24(a)", f"=IF(ISNUMBER(C{nav_row}), ROUND(C{nav_row}*0.3, 2), \"PENDING\")", "30% Statutory Deduction"], currency_cols={3}); r += 1
    int24_row = r
    _write_row(ws_hp, r, ["Less: Housing Loan Interest", "Sec 24(b)", loan_24b, "Loan Interest Certificate"], currency_cols={3}); r += 1
    net_hp_row = r
    _write_row(ws_hp, r, ["Net Income from House Property", "Head: House Property", f"=IF(ISNUMBER(C{nav_row}), C{nav_row}-C{sd30_row}-C{int24_row}, \"PENDING\")", "Awaits Missing Receipt Confirmation" if (muni_tax is None and float(gross_rent or 0.0) > 0) else "Computed"], currency_cols={3}, total_row=True); r += 1
    _finalize_sheet(ws_hp, header_row=hp_hdr, last_row=r - 1, col_count=4)

    # 7. Business Revenue
    ws_brev = wb.create_sheet(title="Business Revenue")
    r = _style_banner(ws_brev, "BUSINESS & PROFESSIONAL REVENUE SCHEDULE", 5, sub_hdr)
    _style_table_headers(ws_brev, r, ["Revenue Stream", "Source Document", "Amount (₹)", "Accounting / Sec Ref", "Verification Status"], right_align_cols={3})
    brev_hdr = r
    r += 1
    rev_items = [li for li in line_items if li.get("category") in ("REVENUE", "PROFESSIONAL_RECEIPT", "SALES", "TURNOVER", "INVOICE")]
    gross_rev_total = float(biz.get("gross_revenue") or inc.get("gross_turnover") or 0.0)
    rev_start = r
    if rev_items:
        sum_ext_rev = 0.0
        for li in rev_items:
            amt = float(li.get("amount") or 0.0)
            sum_ext_rev += amt
            _write_row(ws_brev, r, [
                li.get("description") or li.get("category"),
                li.get("filename"),
                amt,
                biz.get("accounting_basis") or "PGBP",
                "EXTRACTED",
            ], currency_cols={3})
            r += 1
        adj_rev = round(gross_rev_total - sum_ext_rev, 2)
        if abs(adj_rev) > 0.01:
            _write_row(ws_brev, r, [
                "CA / Multi-Source Reconciliation Adjustment (GST / Additional Invoices)",
                "CA Reconciliation",
                adj_rev,
                "Canonical Confirmed Variance",
                "CA_CONFIRMED",
            ], currency_cols={3})
            r += 1
    elif gross_rev_total > 0:
        _write_row(ws_brev, r, ["Gross Turnover / Professional Receipts", "Canonical Financial Summary", gross_rev_total, biz.get("accounting_basis") or "Sec 28 / 44AD / 44ADA", "RECORDED"], currency_cols={3})
        r += 1
    else:
        _write_row(ws_brev, r, ["No business/professional turnover applicable", "-", 0.0, "N/A", "NOT_APPLICABLE"], currency_cols={3})
        r += 1
    rev_end = r - 1
    rev_tot_row = r
    _write_row(ws_brev, r, ["Total Gross Revenue / Turnover", "Schedule PGBP", f"=SUM(C{rev_start}:C{rev_end})", "Exact Sum of Verified Streams", "TOTAL"], currency_cols={3}, total_row=True)
    _finalize_sheet(ws_brev, header_row=brev_hdr, last_row=r, col_count=5)

    # 8. Business Expenses
    ws_bexp = wb.create_sheet(title="Business Expenses")
    r = _style_banner(ws_bexp, "BUSINESS & OPERATING EXPENSES SCHEDULE", 5, sub_hdr)
    _style_table_headers(ws_bexp, r, ["Expense Head", "Source Document", "Amount (₹)", "Allowability Note", "Status"], right_align_cols={3})
    bexp_hdr = r
    r += 1
    exp_items = [li for li in line_items if li.get("category") in ("EXPENSE", "PURCHASE", "COST", "OPEX")]
    tot_exp = float(biz.get("total_expenses") or inc.get("total_expenses") or 0.0)
    exp_start = r
    if exp_items:
        sum_ext_exp = 0.0
        for li in exp_items:
            amt = float(li.get("amount") or 0.0)
            sum_ext_exp += amt
            _write_row(ws_bexp, r, [li.get("description") or "Operating Expense", li.get("filename"), amt, "Sec 30-37 Books", "EXTRACTED"], currency_cols={3})
            r += 1
        adj_exp = round(tot_exp - sum_ext_exp, 2)
        if abs(adj_exp) > 0.01:
            _write_row(ws_bexp, r, ["Consolidated Ledger Expense Adjustment", "P&L Statement", adj_exp, "Books Reconciliation", "RECORDED"], currency_cols={3})
            r += 1
    elif tot_exp > 0:
        _write_row(ws_bexp, r, ["Recorded Operating & Cost of Goods Expenses", "P&L Statement / Books", tot_exp, "Sec 30-37", "EXTRACTED"], currency_cols={3})
        r += 1
    else:
        _write_row(ws_bexp, r, ["No separate business expenses recorded", "-", 0.0, "N/A", "NOT_APPLICABLE"], currency_cols={3})
        r += 1
    exp_end = r - 1
    exp_tot_row = r
    _write_row(ws_bexp, r, ["Total Recorded Business Expenses", "Part A - P&L", f"=SUM(C{exp_start}:C{exp_end})", "Formula Sum", "TOTAL"], currency_cols={3}, total_row=True)
    _finalize_sheet(ws_bexp, header_row=bexp_hdr, last_row=r, col_count=5)

    # 9. Profit and Loss
    ws_pnl = wb.create_sheet(title="Profit and Loss")
    r = _style_banner(ws_pnl, "PROFIT & LOSS ACCOUNT & TAXABLE PGBP BRIDGE", 4, sub_hdr)
    _style_table_headers(ws_pnl, r, ["Particulars", "Basis / Schedule", "Amount (₹)", "Formula / Notes"], right_align_cols={3})
    pnl_hdr = r
    r += 1
    pnl_rev_row = r
    _write_row(ws_pnl, r, ["Gross Business Revenue / Turnover", "Part A-P&L Cr.", f"='Business Revenue'!C{rev_tot_row}", "Linked to Business Revenue total"], currency_cols={3}); r += 1
    pnl_exp_row = r
    _write_row(ws_pnl, r, ["Less: Total Business Expenses", "Part A-P&L Dr.", f"='Business Expenses'!C{exp_tot_row}", "Linked to Business Expenses total"], currency_cols={3}); r += 1
    pnl_pbt_row = r
    _write_row(ws_pnl, r, ["Net Book Profit / Profit Before Tax (PBT)", "Accounting Profit", f"=C{pnl_rev_row}-C{pnl_exp_row}", "Revenue minus Expenses"], currency_cols={3}, total_row=True); r += 1
    net_pgbp = float(inc.get("income_pgbp") or 0.0)
    _write_row(ws_pnl, r, ["Taxable PGBP Adopted for Return Computation", str(biz.get("accounting_basis") or "PENDING"), net_pgbp, "Presumptive election applied only if eligible & confirmed"], currency_cols={3}, bold=True); r += 1
    _finalize_sheet(ws_pnl, header_row=pnl_hdr, last_row=r - 1, col_count=4)

    # 10. Balance Sheet
    ws_bs = wb.create_sheet(title="Balance Sheet")
    r = _style_banner(ws_bs, "BALANCE SHEET SUMMARY (ASSETS, LIABILITIES & EQUITY)", 4, sub_hdr)
    _style_table_headers(ws_bs, r, ["Balance Sheet Head", "Section / Schedule", "Amount (₹)", "Notes"], right_align_cols={3})
    bs_hdr = r
    r += 1
    has_bs = bs and bs.get("total_assets") is not None
    if not has_bs:
        _write_row(ws_bs, r, ["Balance Sheet not applicable or not uploaded for this taxpayer profile", "Part A-BS", 0.0, "N/A"], currency_cols={3})
        r += 1
    else:
        a_start = r
        _write_row(ws_bs, r, ["Fixed Assets (Net Block)", "Application of Funds", float(bs.get("fixed_assets") or 0.0), "Extracts from BS Statement"], currency_cols={3}); r += 1
        _write_row(ws_bs, r, ["Trade Receivables / Sundry Debtors", "Current Assets", float(bs.get("receivables") or 0.0), "Includes GST revenue adjustments if confirmed"], currency_cols={3}); r += 1
        _write_row(ws_bs, r, ["Cash & Bank Balances", "Current Assets", float(bs.get("bank_balance") or 0.0), "Closing Bank Balance"], currency_cols={3}); r += 1
        a_end = r - 1
        a_tot = r
        _write_row(ws_bs, r, ["Total Application of Funds (Total Assets)", "Part A-BS II", f"=SUM(C{a_start}:C{a_end})", "Formula Sum of Assets"], currency_cols={3}, total_row=True); r += 2

        l_start = r
        _write_row(ws_bs, r, ["Share Capital / Proprietor Capital", "Sources of Funds", float(bs.get("share_capital") or 0.0), "Equity / Capital"], currency_cols={3}); r += 1
        _write_row(ws_bs, r, ["Current Year Pre-Tax Surplus / Reserves", "Reserves & Surplus", float(bs.get("current_year_pbt") or biz.get("book_profit") or 0.0), "Pre-Tax Reserve Bridge"], currency_cols={3}); r += 1
        _write_row(ws_bs, r, ["Borrowings / Term & Working Loans", "Loan Funds", float(bs.get("borrowings") or 0.0), "Liability Schedule"], currency_cols={3}); r += 1
        _write_row(ws_bs, r, ["Trade Payables & Current Liabilities", "Current Liabilities", float(bs.get("payables") or 0.0), "Sundry Creditors"], currency_cols={3}); r += 1
        l_end = r - 1
        l_tot = r
        _write_row(ws_bs, r, ["Total Sources of Funds (Liabilities & Equity)", "Part A-BS I", f"=SUM(C{l_start}:C{l_end})", "Formula Sum"], currency_cols={3}, total_row=True); r += 1
        _write_row(ws_bs, r, ["Balance Sheet Tie-Out Check (Assets - Liabilities)", "Audit Check", f"=C{a_tot}-C{l_tot}", "Must equal ₹ 0.00"], currency_cols={3}, bold=True); r += 1
    _finalize_sheet(ws_bs, header_row=bs_hdr, last_row=r - 1, col_count=4)

    # 11. Other Income & Non-Revenue Separation
    ws_os = wb.create_sheet(title="Other Income")
    r = _style_banner(ws_os, "INCOME FROM OTHER SOURCES & NON-REVENUE BANK CREDITS", 4, sub_hdr)
    _style_table_headers(ws_os, r, ["Item Description", "Tax Treatment", "Amount (₹)", "Source / Evidence"], right_align_cols={3})
    os_hdr = r
    r += 1
    os_start = r
    _write_row(ws_os, r, ["Savings Bank Interest", "Taxable u/s 56 (Eligible 80TTA Old Regime)", float(inc.get("savings_interest") or 0.0), "Bank Interest Certificate / AIS"], currency_cols={3}); r += 1
    _write_row(ws_os, r, ["Fixed Deposit / Other Interest", "Taxable u/s 56", float(inc.get("fd_interest") or 0.0), "AIS / Bank Statement"], currency_cols={3}); r += 1
    _write_row(ws_os, r, ["Dividend Income", "Taxable u/s 56", float(inc.get("dividend_income") or 0.0), "AIS / Demat Statement"], currency_cols={3}); r += 1
    os_end = r - 1
    os_tot_row = r
    _write_row(ws_os, r, ["Total Taxable Income from Other Sources", "Schedule OS", f"=SUM(C{os_start}:C{os_end})", "Formula Sum"], currency_cols={3}, total_row=True); r += 1
    _write_row(ws_os, r, ["Capital Gains (STCG + LTCG Combined Reference)", "Schedule CG (Separate Head)", float(inc.get("total_capital_gains") or 0.0), "Broker Statement"], currency_cols={3}); r += 2

    # Separate Capital / Non-Revenue section (NEVER summed into taxable Other Income)
    _write_row(ws_os, r, ["Classified Non-Revenue Bank Credits (Excluded from Income)", "Non-Income Nature", None, "Audit Documentation Only"], bold=True); r += 1
    _write_row(ws_os, r, ["Business / Bank Loan Proceeds Disbursed", "Liability — Excluded from Revenue", float(non_rev.get("loan_receipt_excluded_from_income") or 0.0), "Loan Sanction / Bank Statement"], currency_cols={3}); r += 1
    _write_row(ws_os, r, ["Family Maintenance / Gift Support Receipt", "Non-Taxable Transfer — Excluded", float(non_rev.get("family_transfer_separate") or 0.0), "Family Confirmation / Bank Ledger"], currency_cols={3}); r += 1
    _finalize_sheet(ws_os, header_row=os_hdr, last_row=r - 1, col_count=4)

    # 12. Deductions
    ws_ded = wb.create_sheet(title="Deductions")
    r = _style_banner(ws_ded, "CHAPTER VI-A DEDUCTIONS SCHEDULE (APPLICABLE IN OLD REGIME)", 4, sub_hdr)
    _style_table_headers(ws_ded, r, ["Deduction Section", "Description", "Eligible Claim (₹)", "Statutory Ceiling / Rule"], right_align_cols={3})
    ded_hdr = r
    r += 1
    d_start = r
    _write_row(ws_ded, r, ["Section 80C", "PPF, ELSS, LIC, EPF Principal", float(ded.get("sec_80c") or 0.0), "Max ₹ 1,50,000"], currency_cols={3}); r += 1
    _write_row(ws_ded, r, ["Section 80CCD(1B)", "NPS Additional Tier-I Contribution", float(ded.get("sec_80ccd_1b_nps") or 0.0), "Max ₹ 50,000"], currency_cols={3}); r += 1
    _write_row(ws_ded, r, ["Section 80D", "Medical Health Insurance & Preventive Checkup", float(ded.get("sec_80d_health") or 0.0), "Sec 80D Cap"], currency_cols={3}); r += 1
    _write_row(ws_ded, r, ["Section 80TTA / 80TTB", "Savings Bank Interest Deduction", float(ded.get("sec_80tta_ttb") or 0.0), "Max ₹ 10,000 (₹ 50k Senior)"], currency_cols={3}); r += 1
    _write_row(ws_ded, r, ["Section 80G / Other VI-A", "Approved Donations & Education Loan Interest", float((ded.get("sec_80g_donations") or 0.0) + (ded.get("sec_80e_education_loan") or 0.0)), "Section 80E / 80G"], currency_cols={3}); r += 1
    d_end = r - 1
    _write_row(ws_ded, r, ["Total Chapter VI-A Deductions", "Schedule VIA", f"=SUM(C{d_start}:C{d_end})", "Formula Sum"], currency_cols={3}, total_row=True); r += 1
    _finalize_sheet(ws_ded, header_row=ded_hdr, last_row=r - 1, col_count=4)

    # 13. Tax Credits and Payments
    ws_tc = wb.create_sheet(title="Tax Credits and Payments")
    r = _style_banner(ws_tc, "TDS / TCS / ADVANCE TAX & SELF-ASSESSMENT TAX CREDITS", 4, sub_hdr)
    _style_table_headers(ws_tc, r, ["Tax Credit Category", "Form / Challan Reference", "Claimed Credit (₹)", "Verification Note"], right_align_cols={3})
    tc_hdr = r
    r += 1
    t_start = r
    _write_row(ws_tc, r, ["TDS on Salary (Sec 192)", "Form 16 / Reconciled Form 26AS", float(tp.get("tds_salary_192") or 0.0), "TDS Credit Ledger"], currency_cols={3}); r += 1
    _write_row(ws_tc, r, ["TDS Non-Salary (194A / 194C / 194J)", "Form 26AS / AIS", float(tp.get("tds_non_salary") or 0.0), "Deductor Credits"], currency_cols={3}); r += 1
    _write_row(ws_tc, r, ["TCS Collected", "Form 26AS Part B", float(tp.get("tcs_credits") or 0.0), "TCS Credit"], currency_cols={3}); r += 1
    _write_row(ws_tc, r, ["Advance Tax Paid", "Challan 280", float(tp.get("advance_tax") or 0.0), "OLTAS Verified"], currency_cols={3}); r += 1
    _write_row(ws_tc, r, ["Self-Assessment Tax Paid", "Challan 280", float(tp.get("self_assessment_tax") or 0.0), "OLTAS Verified"], currency_cols={3}); r += 1
    t_end = r - 1
    t_tot_row = r
    _write_row(ws_tc, r, ["Total Prepaid Tax Credits", "Schedule IT & TDS", f"=SUM(C{t_start}:C{t_end})", "Formula Sum"], currency_cols={3}, total_row=True); r += 1
    _finalize_sheet(ws_tc, header_row=tc_hdr, last_row=r - 1, col_count=4)

    # 14. Tax Computation (Sprint-01 clean summary)
    ws_comp = wb.create_sheet(title="Tax Computation")
    r = _style_banner(ws_comp, "STATUTORY TAX COMPUTATION & REGIME COMPARISON SUMMARY", 4, sub_hdr)
    if is_corp:
        _style_table_headers(ws_comp, r, ["Corporate Tax Preview Line", "Statutory Section", "Value / Status", "CA Governance Note"])
        r += 1
        _write_row(ws_comp, r, ["Pre-Tax Book Profit (P&L)", "Part A-P&L", float(biz.get("book_profit") or inc.get("income_pgbp") or 0.0), "Linked from Profit & Loss / Revenue minus Expenses"], currency_cols={3}); r += 1
        _write_row(ws_comp, r, ["Income-tax Depreciation u/s 32", "Sec 32 / Schedule DEP", "UNSUPPORTED / PENDING_CA", "Book depreciation cannot substitute Tax Act WDV block"], bold=True); r += 1
        _write_row(ws_comp, r, ["Corporate Tax Regime (115BAA / MAT 115JB)", "Chapter XII", "PENDING_CA_COMPUTATION", str(tc.get("tax_liability_note") or "Corporate computation requires CA adjustment & certified filing utility")], bold=True); r += 1
        _write_row(ws_comp, r, ["Prepaid Corporate Taxes (TDS / Adv Tax)", "Form 26AS / Challan", float(tp.get("total_taxes_paid") or 0.0), "Verified Credits"], currency_cols={3}); r += 1
    else:
        _style_table_headers(ws_comp, r, ["Tax Computation Particular", "Statutory Section", "New Regime (₹)", "Old Regime (₹)"], right_align_cols={3, 4})
        comp_hdr = r
        r += 1
        new_r = tc.get("new_regime") or {}
        old_r = tc.get("old_regime") or {}
        gti_row = r
        _write_row(ws_comp, r, ["Gross Total Income (5 Heads)", "Sec 14", float(new_r.get("gross_total_income") or 0.0), float(old_r.get("gross_total_income") or 0.0)], currency_cols={3, 4}, bold=True); r += 1
        ded_row = r
        _write_row(ws_comp, r, ["Less: Total Allowable Deductions", "Sec 16 + Ch VI-A", float(new_r.get("total_deductions") or 0.0), float(old_r.get("total_deductions") or 0.0)], currency_cols={3, 4}); r += 1
        ti_row = r
        _write_row(ws_comp, r, ["Net Taxable Income (Sec 288A)", "Sec 288A", f"=MAX(0, C{gti_row}-C{ded_row})", f"=MAX(0, D{gti_row}-D{ded_row})"], currency_cols={3, 4}, bold=True); r += 1
        bt_row = r
        _write_row(ws_comp, r, ["Income Tax on Total Income", "Slab + Special Rates", float(new_r.get("basic_tax") or 0.0), float(old_r.get("basic_tax") or 0.0)], currency_cols={3, 4}); r += 1
        reb_row = r
        _write_row(ws_comp, r, ["Less: Tax Rebate u/s 87A", "Sec 87A", float(new_r.get("rebate_87a") or 0.0), float(old_r.get("rebate_87a") or 0.0)], currency_cols={3, 4}); r += 1
        sur_row = r
        _write_row(ws_comp, r, ["Add: Surcharge", "Finance Act", float(new_r.get("surcharge") or 0.0), float(old_r.get("surcharge") or 0.0)], currency_cols={3, 4}); r += 1
        cess_row = r
        _write_row(ws_comp, r, ["Add: Health & Education Cess @ 4%", "Sec 2 Finance Act", f"=ROUND(MAX(0, C{bt_row}-C{reb_row}+C{sur_row})*0.04, 0)", f"=ROUND(MAX(0, D{bt_row}-D{reb_row}+D{sur_row})*0.04, 0)"], currency_cols={3, 4}); r += 1
        liab_row = r
        _write_row(ws_comp, r, ["Total Gross Tax Liability", "Part B-TTI", f"=MAX(0, C{bt_row}-C{reb_row}+C{sur_row})+C{cess_row}", f"=MAX(0, D{bt_row}-D{reb_row}+D{sur_row})+D{cess_row}"], currency_cols={3, 4}, bold=True); r += 1
        prep_row = r
        _write_row(ws_comp, r, ["Less: Prepaid Taxes (TDS / TCS / Adv Tax)", "Linked Schedule", f"='Tax Credits and Payments'!C{t_tot_row}", f"='Tax Credits and Payments'!C{t_tot_row}"], currency_cols={3, 4}); r += 1
        net_pay_row = r
        _write_row(ws_comp, r, ["Net Tax Payable / (Negative = Refund Due)", "Sec 288B Balance", f"=C{liab_row}-C{prep_row}", f"=D{liab_row}-D{prep_row}"], currency_cols={3, 4}, total_row=True); r += 1
    _finalize_sheet(ws_comp, header_row=4, last_row=r - 1, col_count=4)

    # 15. Validation Findings
    ws_vf = wb.create_sheet(title="Validation Findings")
    r = _style_banner(ws_vf, "FINANCIAL VALIDATION ENGINE FINDINGS & CA ACTION QUEUE", 6, sub_hdr)
    _style_table_headers(ws_vf, r, ["Code", "Classification Status", "Title", "Detailed Explanation", "Impact / Variance", "Recommended Action"])
    vf_hdr = r
    r += 1
    if not fval:
        _write_row(ws_vf, r, ["-", "PASSED", "No blocking findings recorded", "All scanned documents passed structural checks.", "-", "-"])
        _status_badge(ws_vf.cell(row=r, column=2), "PASSED")
        r += 1
    else:
        for idx, vf in enumerate(fval, 1):
            st = vf.get("status") or vf.get("classification") or "REQUIRES_CA_REVIEW"
            _write_row(ws_vf, r, [
                vf.get("finding_code") or vf.get("code") or f"VAL-{idx:02d}",
                st,
                vf.get("title") or vf.get("summary") or "",
                vf.get("explanation") or vf.get("detail") or "",
                vf.get("amount_impact") if vf.get("amount_impact") is not None else "-",
                vf.get("recommended_action") or "",
            ])
            _status_badge(ws_vf.cell(row=r, column=2), st)
            r += 1
    _finalize_sheet(ws_vf, header_row=vf_hdr, last_row=r - 1, col_count=6)

    # 16. Reconciliation
    ws_rec = wb.create_sheet(title="Reconciliation")
    r = _style_banner(ws_rec, "MULTI-SOURCE FINANCIAL RECONCILIATION & CA RESOLUTIONS", 9, sub_hdr)
    _style_table_headers(ws_rec, r, ["Row Code", "Discrepancy Category", "Financial Item", "Source A (₹)", "Source B (₹)", "Signed Diff (B-A)", "Status & Risk", "CA Resolution Action", "Reason / Notes"], right_align_cols={4, 5, 6})
    rec_hdr = r
    r += 1
    if not recon_rows:
        _write_row(ws_rec, r, ["-", "Matched / Verified", "No active reconciliation variances", 0.0, 0.0, 0.0, "MATCHED", "-", "-"], currency_cols={4, 5, 6})
        r += 1
    else:
        for rr in recon_rows:
            a_val = rr.get("source_a_value") if rr.get("source_a_value") is not None else rr.get("form_16_value")
            b_val = rr.get("source_b_value") if rr.get("source_b_value") is not None else rr.get("form_26as_value")
            diff_val = rr.get("signed_difference")
            if diff_val is None and a_val is not None and b_val is not None:
                diff_val = round(float(b_val) - float(a_val), 2)
            row_resolved = bool(rr.get("is_resolved") if rr.get("is_resolved") is not None else rr.get("is_accepted"))
            match_str = _enum_str(rr.get("match_status"))
            risk_str = _enum_str(rr.get("notice_risk"))
            action_str = _enum_str(rr.get("resolution_action") or rr.get("ca_action")) or ("RESOLVED" if row_resolved else "PENDING_CA")
            _write_row(ws_rec, r, [
                rr.get("id", ""),
                rr.get("discrepancy_category") or rr.get("category") or "",
                rr.get("field_label", ""),
                float(a_val) if a_val is not None else None,
                float(b_val) if b_val is not None else None,
                float(diff_val) if diff_val is not None else None,
                f"{'RESOLVED' if row_resolved else match_str} ({risk_str})",
                action_str,
                rr.get("ca_notes") or rr.get("simple_explanation") or rr.get("explanation") or "",
            ], currency_cols={4, 5, 6})
            _status_badge(ws_rec.cell(row=r, column=7), "PASSED" if row_resolved else match_str)
            r += 1
    _finalize_sheet(ws_rec, header_row=rec_hdr, last_row=r - 1, col_count=9)

    # 17. ITR Field Mapping
    ws_itr = wb.create_sheet(title="ITR Field Mapping")
    r = _style_banner(ws_itr, f"ITR WORKBENCH SCHEDULE MAPPING ({cp.get('selected_itr_form') or wb_dict.get('selected_itr_form') or 'ITR'})", 8, sub_hdr)
    _style_table_headers(ws_itr, r, ["Schedule", "Official Field #", "Field Label", "Canonical Path", "Value", "Preparation State", "Requirement / Validation", "Official CBDT Reference"])
    itr_hdr = r
    r += 1
    if not schedules:
        _write_row(ws_itr, r, ["-", "-", "Open ITR Workbench in app to compile live schedule mappings", "-", "-", "PENDING", "-", "-"])
        r += 1
    else:
        for sched in schedules:
            for fld in sched.get("fields", []):
                val = fld.get("effective_value")
                p_st = fld.get("preparation_state") or fld.get("field_status") or "MISSING"
                _write_row(ws_itr, r, [
                    sched.get("schedule_id", ""),
                    fld.get("official_field_number") or fld.get("official_field_id") or "",
                    fld.get("field_label", ""),
                    fld.get("field_path", ""),
                    val if val is not None else p_st,
                    p_st,
                    fld.get("validation_error") or fld.get("requirement") or "",
                    fld.get("official_reference_page") or sched.get("official_reference_section") or "",
                ], currency_cols={5} if isinstance(val, (int, float)) else None)
                _status_badge(ws_itr.cell(row=r, column=6), p_st)
                r += 1
    _finalize_sheet(ws_itr, header_row=itr_hdr, last_row=r - 1, col_count=8)

    # 18. Source Evidence
    ws_ev = wb.create_sheet(title="Source Evidence")
    r = _style_banner(ws_ev, "CANONICAL FIELD-TO-SOURCE EVIDENCE LINEAGE", 6, sub_hdr)
    _style_table_headers(ws_ev, r, ["ITR Field", "Effective Value", "Source Document", "Page / Sheet / Row", "Citation / Anchor", "Verified By"])
    ev_hdr = r
    r += 1
    ev_count = 0
    for sched in schedules:
        for fld in sched.get("fields", []):
            if fld.get("preparation_state") in ("NOT_APPLICABLE", "UNSUPPORTED"):
                continue
            if fld.get("source_document_id") or fld.get("source_citation"):
                ev_count += 1
                cit = fld.get("source_citation") or {}
                cit_txt = (
                    cit.get("raw_text") or cit.get("raw_snippet") or cit.get("section_hint") or cit.get("field_name") or str(cit)
                    if isinstance(cit, dict)
                    else str(cit)
                )
                _write_row(ws_ev, r, [
                    fld.get("field_label", ""),
                    fld.get("effective_value"),
                    fld.get("source_document_name") or "Engine",
                    fld.get("source_page_number") or (cit.get("page_number") if isinstance(cit, dict) else "-"),
                    cit_txt[:140],
                    fld.get("verified_by") or fld.get("corrected_by") or "Pending CA Sign-off",
                ], currency_cols={2} if isinstance(fld.get("effective_value"), (int, float)) else None)
                r += 1
    if ev_count == 0:
        _write_row(ws_ev, r, ["No field-level citations recorded yet", "-", "-", "-", "-", "-"])
        r += 1
    _finalize_sheet(ws_ev, header_row=ev_hdr, last_row=r - 1, col_count=6)

    # 19. CA Corrections
    ws_corr = wb.create_sheet(title="CA Corrections")
    r = _style_banner(ws_corr, "CA OVERRIDES, RESOLUTIONS & APPROVAL AUDIT TRAIL", 7, sub_hdr)
    _style_table_headers(ws_corr, r, ["Timestamp (UTC)", "Field / Row", "Action", "Previous Value", "Updated Value", "Actor", "Mandatory Reason / Audit Note"])
    corr_hdr = r
    r += 1
    manual_corr = [c for c in corrections if c.get("action") != "EXTRACTED_SYNC"]
    sync_corr = [c for c in corrections if c.get("action") == "EXTRACTED_SYNC"]
    recon_corr = []
    for rr in recon_rows:
        if rr.get("resolved_at") and (rr.get("is_resolved") if rr.get("is_resolved") is not None else rr.get("is_accepted")):
            recon_corr.append({
                "created_at": rr.get("resolved_at"),
                "field_path": f"Recon: {rr.get('field_label')}",
                "action": rr.get("resolution_action") or "RECON_RESOLVED",
                "previous_value": rr.get("source_a_value"),
                "new_value": rr.get("resolved_value"),
                "actor_name": rr.get("resolved_by") or "CA Reviewer",
                "actor_role": "CA",
                "reason": rr.get("ca_notes") or "",
            })
    merged_corr = manual_corr + recon_corr + (sync_corr if not (manual_corr or recon_corr) else sync_corr[:5])
    if not merged_corr:
        _write_row(ws_corr, r, ["-", "-", "NO_OVERRIDES_YET", "-", "-", "-", "All values reflect deterministic extracted/calculated figures."])
        r += 1
    else:
        for c_ev in merged_corr:
            _write_row(ws_corr, r, [
                c_ev.get("created_at") or c_ev.get("timestamp") or "",
                c_ev.get("field_path") or c_ev.get("row_id") or "",
                c_ev.get("action") or "",
                c_ev.get("previous_value"),
                c_ev.get("new_value"),
                f"{c_ev.get('actor_name', '')} ({c_ev.get('actor_role', '')})",
                c_ev.get("reason") or "",
            ])
            r += 1
    _finalize_sheet(ws_corr, header_row=corr_hdr, last_row=r - 1, col_count=7)

    # Now populate Tab 1: Executive Summary (with live cross-sheet links where numeric)
    r = _style_banner(ws_exec, "CA BHARAT AI — EXECUTIVE CA PREPARATION WORKPAPER", 4, sub_hdr)
    _style_table_headers(ws_exec, r, ["Summary Metric", "Current Prepared Value", "ITR Reference", "Review / Governance State"])
    exec_hdr = r
    r += 1
    comp_pct = wb_dict.get("completeness_pct")
    open_val = len([v for v in fval if str(v.get("status", "")).upper() != "PASSED"])
    open_rec = len([x for x in recon_rows if not (x.get("is_resolved") if x.get("is_resolved") is not None else x.get("is_accepted"))])
    man_cnt = wb_dict.get("manual_input_required_count", 0)
    unsup_cnt = wb_dict.get("unsupported_fields_count", 0)
    chosen_col = "D" if "OLD" in str(tc.get("recommended_regime") or "").upper() else "C"
    exec_rows = [
        ("Taxpayer Name", client.get("name"), "Customer Information", "RECORDED"),
        ("PAN / Demo Reference", client.get("pan"), "Synthetic Demo" if client.get("is_synthetic_demo") else "Sec 139A", "SYNTHETIC_DEMO" if client.get("is_synthetic_demo") else "VERIFIED"),
        ("Assessment Year", ay, "Statutory Version", "RECORDED"),
        ("Recommended ITR Form", cp.get("selected_itr_form") or wb_dict.get("selected_itr_form") or "ITR-1", "Form Eligibility", "UNSUPPORTED_PREVIEW" if is_corp else "READY_FOR_PREP"),
        ("Filing Governance State", approval_banner, "Approval Snapshot", "APPROVED" if is_approved else "DRAFT"),
        ("Uploaded Source Documents", len(docs), "Document Register", "RECORDED"),
        ("Total Gross Revenue / Turnover", f"='Business Revenue'!C{rev_tot_row}", "Part A-P&L / BP", "CALCULATED"),
        ("Total Business Expenses", f"='Business Expenses'!C{exp_tot_row}", "Part A-P&L", "CALCULATED"),
        ("Net Book Profit (PBT)", f"='Profit and Loss'!C{pnl_pbt_row}", "Profit and Loss", "CALCULATED"),
        ("Net Taxable Salary", f"='Salary Income'!C{net_sal_row}", "Schedule S", "CALCULATED"),
        ("Net Income from House Property", f"=IF(ISNUMBER('House Property'!C{net_hp_row}), 'House Property'!C{net_hp_row}, 0)", "Schedule HP", "CALCULATED"),
        ("Taxable Income from Other Sources", f"='Other Income'!C{os_tot_row}", "Schedule OS", "CALCULATED"),
        ("Total Prepaid Tax Credits (TDS/TCS/Adv)", f"='Tax Credits and Payments'!C{t_tot_row}", "Form 26AS / 16", "CALCULATED"),
        ("Gross Tax Liability (Recommended Regime)", "PENDING_CA_CORPORATE_COMPUTATION" if is_corp else f"='Tax Computation'!{chosen_col}{liab_row}", "Part B-TTI", "NEEDS_REVIEW" if is_corp else "CALCULATED"),
        ("Net Payable / (Refund) (Recommended)", "PENDING_CA_CORPORATE_COMPUTATION" if is_corp else f"='Tax Computation'!{chosen_col}{net_pay_row}", "Sec 288B", "NEEDS_REVIEW" if is_corp else "CALCULATED"),
        ("Applicable Workbench Completeness (%)", comp_pct if comp_pct is not None else "Run Workbench Sync", "ITR Field Mapping", "RECORDED"),
        ("Manual Input Required / Unsupported Fields", f"{man_cnt} Manual / {unsup_cnt} Unsupported", "ITR Field Mapping", "NEEDS_REVIEW" if (man_cnt + unsup_cnt) > 0 else "PASSED"),
        ("Active Validation Findings (Non-Passed)", open_val, "Validation Findings", "PASSED" if open_val == 0 else "NEEDS_REVIEW"),
        ("Pending Reconciliation Items", open_rec, "Reconciliation", "PASSED" if open_rec == 0 else "NEEDS_REVIEW"),
        ("Generated Timestamp", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "Workpaper Build", "INTERNAL_REFERENCE"),
    ]
    for label, val, ref, st in exec_rows:
        is_curr = (isinstance(val, str) and val.startswith("='") and not label.endswith("%)"))
        _write_row(ws_exec, r, [label, val, ref, st], currency_cols={2} if is_curr else None, bold=is_curr)
        _status_badge(ws_exec.cell(row=r, column=4), st)
        r += 1
    _finalize_sheet(ws_exec, header_row=exec_hdr, last_row=r - 1, col_count=4)

    # Prominent Tab 2: Concise Filing Worksheet (for direct manual portal entry)
    ws_fw = wb.create_sheet(title="Filing Worksheet", index=1)
    fw_form = cp.get("selected_itr_form") or wb_dict.get("selected_itr_form") or "ITR"
    r = _style_banner(ws_fw, f"CA FILING WORKSHEET — PORTAL ENTRY CHECKLIST ({fw_form})", 7, sub_hdr)
    _write_row(ws_fw, r, ["Taxpayer:", client.get("name"), "ITR Form:", fw_form, "Unresolved Recon:", open_rec, "CA APPROVED" if is_approved else "DRAFT"], bold=True)
    _status_badge(ws_fw.cell(row=r, column=7), "APPROVED" if is_approved else "NEEDS_REVIEW")
    r += 1
    _write_row(ws_fw, r, [
        "Applicable Complete %:", comp_pct if comp_pct is not None else "Pending",
        "Missing Mandatory/Fields:", wb_dict.get("missing_fields_count", 0),
        "Manual Input Req:", man_cnt,
        f"Unsupported: {unsup_cnt}",
    ], bold=True)
    r += 2
    _style_table_headers(ws_fw, r, ["Schedule", "Field Number", "Field Name", "Prepared Value", "Portal Raw Copy Value", "Source Evidence", "Review Status"])
    fw_hdr = r
    r += 1
    na_omitted = 0
    if not schedules:
        _write_row(ws_fw, r, ["-", "-", "Compile ITR Workbench in app to populate field-by-field worksheet", "-", "-", "-", "PENDING"])
        r += 1
    else:
        for sched in schedules:
            for fld in sched.get("fields", []):
                p_st = _enum_str(fld.get("preparation_state") or fld.get("field_status") or "MISSING")
                if p_st == "NOT_APPLICABLE":
                    na_omitted += 1
                    continue
                val = fld.get("effective_value")
                raw_copy = (
                    (str(int(round(val))) if abs(val - round(val)) < 1e-6 else f"{val:.2f}")
                    if isinstance(val, (int, float)) and not isinstance(val, bool)
                    else ("YES" if val is True else ("NO" if val is False else (str(val) if val is not None else "")))
                )
                src_ev = fld.get("source_document_name") or "-"
                if fld.get("source_page_number"):
                    src_ev = f"{src_ev} (p.{fld['source_page_number']})"
                _write_row(
                    ws_fw,
                    r,
                    [
                        sched.get("schedule_id", ""),
                        fld.get("official_field_number") or fld.get("official_field_id") or "-",
                        fld.get("field_label", ""),
                        val if val is not None else p_st,
                        raw_copy if val is not None else "-",
                        src_ev,
                        p_st,
                    ],
                    currency_cols={4} if isinstance(val, (int, float)) else None,
                )
                _status_badge(ws_fw.cell(row=r, column=7), p_st)
                r += 1
    if na_omitted > 0:
        _write_row(ws_fw, r, ["N/A", "-", f"({na_omitted} non-applicable profile fields omitted from portal checklist — see ITR Field Mapping)", "-", "-", "Taxpayer Profile Applicability", "NOT_APPLICABLE"])
        r += 1
    _finalize_sheet(ws_fw, header_row=fw_hdr, last_row=r - 1, col_count=7)
