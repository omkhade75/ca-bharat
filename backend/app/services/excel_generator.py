"""
Professional Multi-Sheet CA Tax Workpaper Generator using openpyxl
Structures extracted data, 3-way reconciliation, and computation across 7 professional sheets.
Matches ICAI Guidance Notes & CA Practice Standards.
"""

from datetime import date, datetime
import os
from typing import Dict, Any, Optional, List
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from .financial_persistence_service import parse_excel_date, quantize_money, safe_excel_text

class CAWorkpaperExcelGenerator:
    """Generates an ICAI-standard multi-sheet Excel audit file ready for CA review and ITR filing."""

    # Corporate Navy & Teal Styling Palette
    FONT_FAMILY = "Segoe UI"
    HEADER_FILL = PatternFill(start_color="0B132B", end_color="0B132B", fill_type="solid")
    HEADER_FONT = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    
    SECTION_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    SECTION_FONT = Font(name="Segoe UI", size=10, bold=True, color="F8FAFC")
    
    SUBHEADER_FILL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    SUBHEADER_FONT = Font(name="Segoe UI", size=9, bold=True, color="0F172A")
    
    ALERT_AMBER_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    ALERT_AMBER_FONT = Font(name="Segoe UI", size=9, bold=True, color="92400E")
    
    MATCH_GREEN_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    MATCH_GREEN_FONT = Font(name="Segoe UI", size=9, bold=True, color="166534")

    REGULAR_FONT = Font(name="Segoe UI", size=9, color="1E293B")
    BOLD_FONT = Font(name="Segoe UI", size=9, bold=True, color="0F172A")
    ITALIC_FONT = Font(name="Segoe UI", size=8, italic=True, color="64748B")

    THIN_BORDER = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    DOUBLE_BOTTOM_BORDER = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="double", color="0F172A"),
    )

    @classmethod
    def generate_workpaper(
        cls,
        client: Dict[str, Any],
        f16_data: Optional[Dict[str, Any]] = None,
        f26as_data: Optional[Dict[str, Any]] = None,
        ais_data: Optional[Dict[str, Any]] = None,
        reconciliation: Optional[Dict[str, Any]] = None,
        tax_comp: Optional[Dict[str, Any]] = None,
        output_path: Any = "CA_Tax_Audit_Workpaper.xlsx",
        audit_events: Optional[list] = None,
        canon_payload: Optional[Dict[str, Any]] = None,
        documents: Optional[list] = None,
        extracted_line_items: Optional[list] = None,
        validation_findings: Optional[list] = None,
        workbench_view: Optional[Dict[str, Any]] = None,
        ca_corrections: Optional[list] = None,
        document_bundle: Optional[Dict[str, Any]] = None,
    ) -> Any:
        wb = Workbook()
        wb.remove(wb.active)

        from .excel_sprint01_sheets import build_sprint01_sheets
        build_sprint01_sheets(
            wb=wb,
            client=client,
            canon_payload=canon_payload,
            tax_comp=tax_comp,
            reconciliation=reconciliation,
            documents=documents,
            extracted_line_items=extracted_line_items,
            validation_findings=validation_findings,
            workbench_view=workbench_view,
            ca_corrections=ca_corrections,
        )

        cls._build_taxpayer_profile_sheet(wb, client, tax_comp=tax_comp)
        cls._build_form16_sheet(wb, f16_data, tax_comp=tax_comp)
        cls._build_salary_slips_and_bins_sheets(wb, f16_data=f16_data, bundle=document_bundle)
        cls._build_non_salary_tds_sheet(wb, bundle=document_bundle)
        cls._build_form26as_sheet(wb, f26as_data, bundle=document_bundle)
        cls._build_ais_sheet(wb, ais_data, bundle=document_bundle)
        cls._build_bank_and_interest_and_gpf_sheets(wb, bundle=document_bundle)
        cls._build_reconciliation_sheet(wb, reconciliation)
        cls._build_tax_computation_sheet(wb, client, tax_comp)
        cls._build_insights_sheet(wb, client, tax_comp=tax_comp, reconciliation=reconciliation)
        cls._build_audit_trail_sheet(wb, client, tax_comp=tax_comp, audit_events=audit_events)

        wb.active = 0
        if isinstance(output_path, (str, os.PathLike)):
            os.makedirs(os.path.dirname(os.path.abspath(str(output_path))), exist_ok=True)
            wb.save(output_path)
        else:
            wb.save(output_path)
        return output_path

    @classmethod
    def _build_taxpayer_profile_sheet(cls, wb: Workbook, client: Dict[str, Any], tax_comp: Optional[Dict[str, Any]] = None):
        ws = wb.create_sheet(title="Taxpayer_Profile")
        ws.views.sheetView[0].showGridLines = True

        # Header Title Banner
        ws.merge_cells("A1:F1")
        ws["A1"] = "CHARTERED ACCOUNTANT TAX AUDIT & ADVISORY WORKPAPER"
        ws["A1"].font = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        ay_lbl = str((tax_comp or {}).get("assessment_year") or client.get("assessment_year") or "2025-26").replace("AY ", "")
        fy_start = int(ay_lbl[:4]) - 1 if ay_lbl[:4].isdigit() else 2024
        fy_lbl = f"{fy_start}-{str(fy_start + 1)[-2:]}"
        firm_lbl = str(client.get("firm_name") or (tax_comp or {}).get("firm_name") or "Chartered Accountant Practice")

        ws.merge_cells("A2:F2")
        ws["A2"] = f"FIRM: {firm_lbl} • ENGAGEMENT AY {ay_lbl} (FY {fy_lbl})"
        ws["A2"].font = Font(name="Segoe UI", size=9, bold=True, color="E2E8F0")
        ws["A2"].fill = cls.SECTION_FILL
        ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 20

        # Section 1: Taxpayer Identification
        ws.cell(row=4, column=1, value="1. STATUTORY TAXPAYER IDENTIFICATION").font = cls.SUBHEADER_FONT
        ws.cell(row=4, column=1).fill = cls.SUBHEADER_FILL
        ws.cell(row=4, column=2).fill = cls.SUBHEADER_FILL

        fields = [
            ("Assessee Name", client.get("name") or "-"),
            ("Permanent Account Number (PAN)", client.get("pan") or "-"),
            ("Taxpayer Category (Sec 2(31))", client.get("category") or "Individual"),
            ("Recommended ITR Return Form", (tax_comp or {}).get("selected_itr_form") or client.get("recommended_itr") or "ITR-1"),
            ("Assessment Year (AY)", ay_lbl),
            ("Previous / Financial Year (FY)", fy_lbl),
            ("Employer / Trade Name", client.get("employer_or_trade_name") or "-"),
            ("Employer TAN", client.get("tan") or "-"),
            ("Contact Email", client.get("email") or "-"),
            ("Mobile / WhatsApp Alert No", client.get("mobile") or "-"),
        ]

        curr_row = 5
        for label, val in fields:
            ws.cell(row=curr_row, column=1, value=label).font = cls.BOLD_FONT
            ws.cell(row=curr_row, column=1).border = cls.THIN_BORDER
            ws.cell(row=curr_row, column=2, value=str(val)).font = cls.REGULAR_FONT
            ws.cell(row=curr_row, column=2).border = cls.THIN_BORDER
            curr_row += 1

        # Section 2: Bank Account Details
        curr_row += 1
        ws.cell(row=curr_row, column=1, value="2. BANK ACCOUNT FOR TAX REFUND (SEC 139A)").font = cls.SUBHEADER_FONT
        ws.cell(row=curr_row, column=1).fill = cls.SUBHEADER_FILL
        ws.cell(row=curr_row, column=2).fill = cls.SUBHEADER_FILL
        curr_row += 1

        bank = client.get("bank_details") or {}
        bank_fields = [
            ("Bank Name", bank.get("bank_name") or "Not Provided"),
            ("Account Number", bank.get("account_number") or "Not Provided"),
            ("IFSC Code", bank.get("ifsc_code") or "Not Provided"),
            ("Account Type", bank.get("account_type") or "SAVINGS"),
            ("Pre-validated for Direct Tax Refund?", "YES (Mandate Recorded)" if (bank.get("account_number") and bank.get("ifsc_code")) else "PENDING"),
        ]
        for label, val in bank_fields:
            ws.cell(row=curr_row, column=1, value=label).font = cls.BOLD_FONT
            ws.cell(row=curr_row, column=1).border = cls.THIN_BORDER
            ws.cell(row=curr_row, column=2, value=str(val)).font = cls.REGULAR_FONT
            ws.cell(row=curr_row, column=2).border = cls.THIN_BORDER
            curr_row += 1

        # Section 3: DPDP Act Consent Token
        curr_row += 1
        ws.cell(row=curr_row, column=1, value="3. DPDP ACT 2023 DIGITAL CONSENT TOKEN").font = cls.SUBHEADER_FONT
        ws.cell(row=curr_row, column=1).fill = cls.SUBHEADER_FILL
        ws.cell(row=curr_row, column=2).fill = cls.SUBHEADER_FILL
        curr_row += 1

        consent = client.get("consent") or {}
        consent_fields = [
            ("Digital Consent Token ID", consent.get("consent_id") or "Not recorded"),
            ("Consent Scope", consent.get("purpose") or "ITR Preparation & Verification"),
            ("Verification Mode", consent.get("verification_mode") or "N/A"),
            ("Authorization Timestamp", consent.get("granted_at") or "N/A"),
            ("Status", consent.get("status") or ("ACTIVE" if consent else "PENDING")),
        ]
        for label, val in consent_fields:
            ws.cell(row=curr_row, column=1, value=label).font = cls.BOLD_FONT
            ws.cell(row=curr_row, column=1).border = cls.THIN_BORDER
            ws.cell(row=curr_row, column=2, value=str(val)).font = cls.REGULAR_FONT
            ws.cell(row=curr_row, column=2).border = cls.THIN_BORDER
            curr_row += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_form16_sheet(cls, wb: Workbook, f16: Optional[Dict[str, Any]], tax_comp: Optional[Dict[str, Any]] = None):
        ws = wb.create_sheet(title="Form_16_Salary_TDS")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:E1")
        ws["A1"] = "FORM 16 (PART A & PART B) — EXTRACTED SALARY & TDS SCHEDULE"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        part_b = (f16 or {}).get("part_b", {})
        part_a = (f16 or {}).get("part_a", {})
        inc_sum = (tax_comp or {}).get("income_summary") or {}
        ded_sum = (tax_comp or {}).get("deductions_summary") or {}
        taxes_p = (tax_comp or {}).get("taxes_paid") or {}

        headers = ["Statutory Salary Component", "Statutory Section", "Amount (₹)", "Verification Status", "Source Reference"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if col_idx > 2 else "left")

        sal_17_1 = float(inc_sum.get("salary_17_1") or part_b.get("salary_us_17_1") or 0.0)
        perq_17_2 = float(inc_sum.get("perquisites_17_2") or part_b.get("perquisites_us_17_2") or 0.0)
        prof_17_3 = float(part_b.get("profits_in_lieu_us_17_3") or 0.0)
        gross_sal = float(inc_sum.get("income_salaries") or part_b.get("gross_salary") or (sal_17_1 + perq_17_2 + prof_17_3))
        ex_10 = float(inc_sum.get("exemptions_us_10") or (part_b.get("hra_us_10_13a") or 0.0) + (part_b.get("lta_us_10_5") or 0.0))
        std_ded = float(inc_sum.get("standard_deduction") or part_b.get("standard_deduction_us_16ia") or 0.0)
        prof_tax = float(inc_sum.get("professional_tax") or part_b.get("professional_tax_us_16iii") or 0.0)
        net_sal = float(inc_sum.get("net_salary") or part_b.get("income_chargeable_under_salaries") or max(0.0, gross_sal - ex_10 - std_ded - prof_tax))
        tds_sal = float(taxes_p.get("tds_salary_192") or part_a.get("total_tax_deposited") or 0.0)
        src_lbl = "Canonical Case Snapshot" if inc_sum else ("Form 16 PDF" if f16 else "Not Uploaded (0.00)")

        items = [
            ("Salary as per provisions contained in Sec 17(1)", "Sec 17(1)", sal_17_1, src_lbl, "Canonical / Form 16"),
            ("Value of perquisites under Sec 17(2)", "Sec 17(2)", perq_17_2, src_lbl, "Canonical / Form 16"),
            ("Profits in lieu of salary under Sec 17(3)", "Sec 17(3)", prof_17_3, src_lbl, "Canonical / Form 16"),
            ("Gross Salary", "Sec 17 Total", gross_sal, "Subtotal Computed", "Computed"),
            ("Allowances exempt under Sec 10", "Sec 10", ex_10, src_lbl, "Canonical / Form 16"),
            ("Standard Deduction under Sec 16(ia)", "Sec 16(ia)", std_ded, "Statutory Baseline", "Sec 16(ia)"),
            ("Professional Tax under Sec 16(iii)", "Sec 16(iii)", prof_tax, src_lbl, "Canonical / Form 16"),
            ("Income Chargeable under Salaries", "Head 1 Total", net_sal, "Net Head Income", "Computed"),
            ("Deduction u/s 80C", "Chapter VI-A", float(ded_sum.get("sec_80c") or 0.0), src_lbl, "Chapter VI-A"),
            ("Deduction u/s 80CCD(1B) (NPS)", "Chapter VI-A", float(ded_sum.get("sec_80ccd_1b_nps") or 0.0), src_lbl, "Chapter VI-A"),
            ("Deduction u/s 80D (Health Insurance)", "Chapter VI-A", float(ded_sum.get("sec_80d_health") or 0.0), src_lbl, "Chapter VI-A"),
            ("Total Tax Deducted at Source on Salary (TDS)", "Sec 192", tds_sal, "Verified Credit", "Form 26AS / 16"),
        ]

        row_num = 4
        for name, sec, amt, status, src in items:
            ws.cell(row=row_num, column=1, value=name).font = cls.BOLD_FONT if "Total" in name or "Gross" in name else cls.REGULAR_FONT
            ws.cell(row=row_num, column=2, value=sec).font = cls.ITALIC_FONT
            c_amt = ws.cell(row=row_num, column=3, value=float(amt))
            c_amt.font = cls.BOLD_FONT if "Total" in name else cls.REGULAR_FONT
            c_amt.number_format = "#,##0.00"
            c_amt.alignment = Alignment(horizontal="right")
            ws.cell(row=row_num, column=4, value=status).font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=5, value=src).font = cls.ITALIC_FONT

            for c in range(1, 6):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _set_cell(cls, ws, row: int, col: int, val: Any, *, kind: str = "text", bold: bool = False) -> Any:
        cell = ws.cell(row=row, column=col)
        cell.border = cls.THIN_BORDER
        cell.font = cls.BOLD_FONT if bold else cls.REGULAR_FONT
        if val is None:
            cell.value = None
            return cell
        if kind == "date":
            dt = parse_excel_date(val)
            if dt is not None:
                cell.value = dt
                cell.number_format = "yyyy-mm-dd"
                cell.alignment = Alignment(horizontal="center")
                return cell
        if kind == "currency":
            num = quantize_money(val)
            cell.value = num
            if num is not None:
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right")
            return cell
        if kind == "int" and isinstance(val, (int, float)):
            cell.value = int(val)
            cell.alignment = Alignment(horizontal="right")
            return cell
        cell.value = safe_excel_text(val)
        return cell

    @classmethod
    def _build_form26as_sheet(cls, wb: Workbook, f26as: Optional[Dict[str, Any]], bundle: Optional[Dict[str, Any]] = None):
        ws = wb.create_sheet(title="Form_26AS_Tax_Credits")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:I1")
        ws["A1"] = "FORM 26AS (TRACES) — STATEMENT VERSIONS & TRANSACTION CREDITS (INITIAL vs CORRECTED NEVER SUMMED)"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Part / Version", "Deductor Name", "TAN", "Section", "Total Credit Amount (₹)", "Total Tax Deducted (₹)", "Total Deposited (₹)", "Booking Status", "As On / Note"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER
            cell.alignment = Alignment(horizontal="right" if col_idx in (5, 6, 7) else "left")

        statements: List[tuple] = []
        if f26as:
            statements.append((str(f26as.get("statement_version") or "INITIAL"), f26as))
        followup = (bundle or {}).get("f26as_followup") or {}
        fu_norm = followup.get("normalized") or followup.get("effective") or {}
        if fu_norm:
            statements.append((str(fu_norm.get("statement_version") or "CORRECTED"), fu_norm))

        row_num = 4
        if not statements or not any((st.get("tds_salary_part_a") or st.get("tds_non_salary_part_b") or st.get("transactions")) for _, st in statements):
            cls._set_cell(ws, row_num, 1, None)
            cls._set_cell(ws, row_num, 2, "No Form 26AS TDS entries extracted for this case.")
            cls._set_cell(ws, row_num, 8, "PENDING")
            cls._auto_fit_columns(ws)
            return

        for ver_lbl, st_dict in statements:
            as_on = st_dict.get("statement_as_on")
            for item in (st_dict.get("tds_salary_part_a") or []):
                cls._set_cell(ws, row_num, 1, f"Part I (Salary) [{ver_lbl}]")
                cls._set_cell(ws, row_num, 2, item.get("deductor_name"), bold=True)
                cls._set_cell(ws, row_num, 3, item.get("deductor_tan"))
                cls._set_cell(ws, row_num, 4, f"Sec {item.get('section', '')}")
                cls._set_cell(ws, row_num, 5, item.get("total_amount_credited"), kind="currency")
                cls._set_cell(ws, row_num, 6, item.get("total_tax_deducted"), kind="currency")
                cls._set_cell(ws, row_num, 7, item.get("total_tax_deposited"), kind="currency")
                cls._set_cell(ws, row_num, 8, item.get("booking_status"))
                cls._set_cell(ws, row_num, 9, as_on, kind="date")
                row_num += 1

            for item in (st_dict.get("tds_non_salary_part_b") or []):
                cls._set_cell(ws, row_num, 1, f"Part II (Non-Salary) [{ver_lbl}]")
                cls._set_cell(ws, row_num, 2, item.get("deductor_name"), bold=True)
                cls._set_cell(ws, row_num, 3, item.get("deductor_tan"))
                cls._set_cell(ws, row_num, 4, f"Sec {item.get('section', '')}")
                cls._set_cell(ws, row_num, 5, item.get("total_amount_credited"), kind="currency")
                cls._set_cell(ws, row_num, 6, item.get("total_tax_deducted"), kind="currency")
                cls._set_cell(ws, row_num, 7, item.get("total_tax_deposited"), kind="currency")
                cls._set_cell(ws, row_num, 8, item.get("booking_status"))
                cls._set_cell(ws, row_num, 9, as_on, kind="date")
                row_num += 1

        # Transaction-level lines across Initial & Corrected versions (kept separate)
        tx_rows_all = []
        for ver_lbl, st_dict in statements:
            for tr in (st_dict.get("transactions") or []):
                tx_rows_all.append((ver_lbl, tr))
        if tx_rows_all:
            row_num += 1
            cls._set_cell(ws, row_num, 1, "FORM 26AS PER-TRANSACTION DETAILS", bold=True)
            row_num += 1
            tx_hdrs = ["Statement Version", "Deductor / TAN", "Section", "Transaction Date", "Amount Paid (₹)", "Tax Deducted (₹)", "TDS Deposited (₹)", "Booking Status", "Booking Date"]
            for col_idx, h in enumerate(tx_hdrs, 1):
                c = ws.cell(row=row_num, column=col_idx, value=h)
                c.font = cls.HEADER_FONT
                c.fill = cls.SECTION_FILL
                c.border = cls.THIN_BORDER
            row_num += 1
            for ver_lbl, tr in tx_rows_all:
                cls._set_cell(ws, row_num, 1, ver_lbl)
                cls._set_cell(ws, row_num, 2, f"{tr.get('deductor_name') or ''} ({tr.get('deductor_tan') or ''})")
                cls._set_cell(ws, row_num, 3, f"Sec {tr.get('section', '')}")
                cls._set_cell(ws, row_num, 4, tr.get("transaction_date"), kind="date")
                cls._set_cell(ws, row_num, 5, tr.get("amount_paid_credited"), kind="currency")
                cls._set_cell(ws, row_num, 6, tr.get("tax_deducted"), kind="currency")
                cls._set_cell(ws, row_num, 7, tr.get("tds_deposited"), kind="currency")
                cls._set_cell(ws, row_num, 8, tr.get("booking_status"))
                cls._set_cell(ws, row_num, 9, tr.get("booking_date"), kind="date")
                row_num += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_ais_sheet(cls, wb: Workbook, ais: Optional[Dict[str, Any]], bundle: Optional[Dict[str, Any]] = None):
        ws = wb.create_sheet(title="AIS_TIS_Financials")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:H1")
        ws["A1"] = "ANNUAL INFORMATION STATEMENT (AIS) & TAXPAYER INFORMATION SUMMARY (TIS)"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Code", "Category", "Description", "Reporting Entity", "Reported Amount (₹)", "TDS Withheld (₹)", "Evidence Source", "Overlap / Feedback Status"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER

        ais_rows: List[Dict[str, Any]] = []
        if ais:
            for e in (ais.get("tds_tcs_entries") or []):
                ais_rows.append({
                    "info_code": e.get("info_code"),
                    "category": e.get("category") or "TDS/TCS",
                    "description": e.get("description") or e.get("information_description") or e.get("info_code"),
                    "source_reporting_entity": e.get("reporting_source") or e.get("source_reporting_entity"),
                    "taxable_amount": e.get("reported_value") if e.get("reported_value") is not None else e.get("taxable_amount"),
                    "tax_deducted": e.get("tds_deposited") if e.get("tds_deposited") is not None else e.get("tax_deducted"),
                    "source_type": "AIS (Part B1 TDS/TCS)",
                    "status": e.get("feedback_status") or "No feedback",
                })
            for e in (ais.get("sft_entries") or []):
                ov = e.get("overlaps_with")
                ais_rows.append({
                    "info_code": e.get("info_code"),
                    "category": e.get("category") or "SFT",
                    "description": e.get("description") or e.get("information_description") or e.get("info_code"),
                    "source_reporting_entity": e.get("reporting_source") or e.get("source_reporting_entity"),
                    "taxable_amount": e.get("reported_value") if e.get("reported_value") is not None else e.get("taxable_amount"),
                    "tax_deducted": None,
                    "source_type": "AIS (Part B2 SFT)",
                    "status": f"OVERLAPS WITH {ov} (NOT ADDED TWICE)" if ov else (e.get("feedback_status") or "No feedback"),
                })
            if not ais_rows:
                for it in (ais.get("items") or []):
                    ais_rows.append({**it, "source_type": "AIS", "status": it.get("feedback_status") or "No feedback"})

        tis = (bundle or {}).get("tis_data") or {}
        for ts in (tis.get("tis_source_wise_summary") or []):
            ais_rows.append({
                "info_code": ts.get("info_code"),
                "category": ts.get("information_category"),
                "description": f"TIS Summary — {ts.get('information_category')}",
                "source_reporting_entity": ts.get("reporting_source"),
                "taxable_amount": ts.get("processed_value") if ts.get("processed_value") is not None else ts.get("reported_value"),
                "tax_deducted": None,
                "source_type": "TIS (Separate Summary)",
                "status": ts.get("feedback_status") or "No feedback",
            })

        if not ais_rows:
            cls._set_cell(ws, 4, 1, None)
            cls._set_cell(ws, 4, 2, "No AIS/TIS financial line items extracted for this case.")
            cls._set_cell(ws, 4, 8, "PENDING")
            cls._auto_fit_columns(ws)
            return

        row_num = 4
        for it in ais_rows:
            cls._set_cell(ws, row_num, 1, it.get("info_code"), bold=True)
            cls._set_cell(ws, row_num, 2, it.get("category"))
            cls._set_cell(ws, row_num, 3, it.get("description"))
            cls._set_cell(ws, row_num, 4, it.get("source_reporting_entity"))
            cls._set_cell(ws, row_num, 5, it.get("taxable_amount"), kind="currency")
            cls._set_cell(ws, row_num, 6, it.get("tax_deducted"), kind="currency")
            cls._set_cell(ws, row_num, 7, it.get("source_type") or "AIS")
            cls._set_cell(ws, row_num, 8, it.get("status") or "No feedback")
            row_num += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_salary_slips_and_bins_sheets(
        cls,
        wb: Workbook,
        *,
        f16_data: Optional[Dict[str, Any]] = None,
        bundle: Optional[Dict[str, Any]] = None,
    ) -> None:
        by_sub = (bundle or {}).get("parsed_by_subtype") or {}
        part_a = (f16_data or {}).get("part_a") or {}

        # 1. Salary TDS & BIN Schedule
        ws_tds = wb.create_sheet(title="Salary_TDS_BINs")
        ws_tds.views.sheetView[0].showGridLines = True
        ws_tds.merge_cells("A1:G1")
        ws_tds["A1"] = "SALARY TDS (FORM 16 PART A) & FORM 24G / BIN BOOK-ADJUSTMENT SCHEDULE"
        ws_tds["A1"].font = cls.HEADER_FONT
        ws_tds["A1"].fill = cls.HEADER_FILL
        ws_tds.row_dimensions[1].height = 24

        q_hdrs = ["Quarter", "Receipt Number", "Amount Paid / Credited (₹)", "Tax Deducted (₹)", "Tax Deposited (₹)", "Employer TAN", "Certificate Reference"]
        for c_i, h in enumerate(q_hdrs, 1):
            cell = ws_tds.cell(row=3, column=c_i, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER
        r = 4
        qtrs = part_a.get("quarters") or []
        if not qtrs:
            cls._set_cell(ws_tds, r, 1, None)
            cls._set_cell(ws_tds, r, 2, "No Form 16 Part A quarterly salary TDS rows extracted.")
            cls._set_cell(ws_tds, r, 6, "PENDING")
            r += 1
        else:
            for q in qtrs:
                cls._set_cell(ws_tds, r, 1, q.get("quarter"), bold=True)
                cls._set_cell(ws_tds, r, 2, q.get("receipt_number"))
                cls._set_cell(ws_tds, r, 3, q.get("amount_paid_credited"), kind="currency")
                cls._set_cell(ws_tds, r, 4, q.get("tax_deducted"), kind="currency")
                cls._set_cell(ws_tds, r, 5, q.get("tax_deposited"), kind="currency")
                cls._set_cell(ws_tds, r, 6, part_a.get("employer_tan"))
                cls._set_cell(ws_tds, r, 7, part_a.get("certificate_no"))
                r += 1

        bins = part_a.get("bin_records") or []
        if bins:
            r += 1
            cls._set_cell(ws_tds, r, 1, "FORM 24G / BIN BOOK-ADJUSTMENT DEPOSIT RECORDS", bold=True)
            r += 1
            b_hdrs = ["Sl #", "Form 24G Receipt #", "DDO Serial", "Voucher Date", "Tax Deposited (₹)", "Matching Status", "Source Page"]
            for c_i, h in enumerate(b_hdrs, 1):
                cell = ws_tds.cell(row=r, column=c_i, value=h)
                cell.font = cls.HEADER_FONT
                cell.fill = cls.SECTION_FILL
                cell.border = cls.THIN_BORDER
            r += 1
            for b in bins:
                cls._set_cell(ws_tds, r, 1, b.get("sl_no"), kind="int")
                cls._set_cell(ws_tds, r, 2, b.get("form_24g_receipt"))
                cls._set_cell(ws_tds, r, 3, b.get("ddo_serial"))
                cls._set_cell(ws_tds, r, 4, b.get("transfer_voucher_date"), kind="date")
                cls._set_cell(ws_tds, r, 5, b.get("tax_deposited"), kind="currency")
                cls._set_cell(ws_tds, r, 6, b.get("matching_status"))
                cls._set_cell(ws_tds, r, 7, b.get("page_number"), kind="int")
                r += 1
        cls._auto_fit_columns(ws_tds)

        # 2. Monthly Salary Slips Schedule
        ws_slp = wb.create_sheet(title="Salary_Slips_Schedule")
        ws_slp.views.sheetView[0].showGridLines = True
        ws_slp.merge_cells("A1:L1")
        ws_slp["A1"] = "MONTHLY SALARY PAYSLIPS & COMPONENT BREAKUP"
        ws_slp["A1"].font = cls.HEADER_FONT
        ws_slp["A1"].fill = cls.HEADER_FILL
        ws_slp.row_dimensions[1].height = 24

        slp_hdrs = ["Pay Month", "Pay Date", "Basic Pay (₹)", "DA (₹)", "HRA (₹)", "Other Allow (₹)", "Gross Salary (₹)", "GPF (₹)", "Prof Tax (₹)", "Income Tax TDS (₹)", "Net Credited (₹)", "Source File"]
        for c_i, h in enumerate(slp_hdrs, 1):
            cell = ws_slp.cell(row=3, column=c_i, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER

        slip_entries = by_sub.get("SALARY_SLIP") or []
        r = 4
        if not slip_entries:
            cls._set_cell(ws_slp, r, 1, None)
            cls._set_cell(ws_slp, r, 2, None)
            cls._set_cell(ws_slp, r, 12, "No monthly salary slips uploaded / PENDING")
            cls._auto_fit_columns(ws_slp)
            return

        start_r = r
        for ent in slip_entries:
            eff = ent.get("effective") or {}
            earn = eff.get("earnings") or {}
            ded = eff.get("deductions") or {}
            cls._set_cell(ws_slp, r, 1, eff.get("pay_month"), bold=True)
            cls._set_cell(ws_slp, r, 2, eff.get("pay_date"), kind="date")
            cls._set_cell(ws_slp, r, 3, earn.get("basic_pay"), kind="currency")
            cls._set_cell(ws_slp, r, 4, earn.get("dearness_allowance"), kind="currency")
            cls._set_cell(ws_slp, r, 5, earn.get("hra"), kind="currency")
            cls._set_cell(ws_slp, r, 6, earn.get("other_taxable_allowance"), kind="currency")
            cls._set_cell(ws_slp, r, 7, eff.get("gross_salary") if eff.get("gross_salary") is not None else earn.get("gross_earnings"), kind="currency")
            cls._set_cell(ws_slp, r, 8, eff.get("gpf_subscription") if eff.get("gpf_subscription") is not None else ded.get("gpf_subscription"), kind="currency")
            cls._set_cell(ws_slp, r, 9, eff.get("professional_tax") if eff.get("professional_tax") is not None else ded.get("professional_tax"), kind="currency")
            cls._set_cell(ws_slp, r, 10, eff.get("tds_deducted") if eff.get("tds_deducted") is not None else ded.get("income_tax_tds"), kind="currency")
            cls._set_cell(ws_slp, r, 11, eff.get("net_pay_credited"), kind="currency")
            cls._set_cell(ws_slp, r, 12, ent.get("filename"))
            r += 1
        end_r = r - 1
        cls._set_cell(ws_slp, r, 1, "TOTAL PAYSLIPS", bold=True)
        cls._set_cell(ws_slp, r, 2, None)
        for col_i in range(3, 12):
            cl = get_column_letter(col_i)
            tot_c = ws_slp.cell(row=r, column=col_i, value=f"=SUM({cl}{start_r}:{cl}{end_r})")
            tot_c.font = cls.BOLD_FONT
            tot_c.number_format = "#,##0.00"
            tot_c.border = cls.DOUBLE_BOTTOM_BORDER
        cls._set_cell(ws_slp, r, 12, f"{len(slip_entries)} slips", bold=True)
        cls._auto_fit_columns(ws_slp)

    @classmethod
    def _build_non_salary_tds_sheet(cls, wb: Workbook, *, bundle: Optional[Dict[str, Any]] = None) -> None:
        ws = wb.create_sheet(title="Non_Salary_TDS_16A")
        ws.views.sheetView[0].showGridLines = True
        ws.merge_cells("A1:J1")
        ws["A1"] = "NON-SALARY TDS SCHEDULE (FORM 16A CERTIFICATES — STRICTLY ISOLATED FROM SALARY TDS)"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws.row_dimensions[1].height = 24

        hdrs = ["Certificate Ref", "Deductor Name", "Deductor TAN", "Section", "Quarter / Receipt", "Payment Date", "Gross Amount Paid (₹)", "Tax Deducted (₹)", "Tax Deposited (₹)", "Classification / CIN"]
        for c_i, h in enumerate(hdrs, 1):
            c = ws.cell(row=3, column=c_i, value=h)
            c.font = cls.HEADER_FONT
            c.fill = cls.SECTION_FILL
            c.border = cls.THIN_BORDER

        certs = (bundle or {}).get("f16a_data") or []
        r = 4
        if not certs:
            cls._set_cell(ws, r, 1, None)
            cls._set_cell(ws, r, 2, "No Form 16A non-salary TDS certificates uploaded / NOT_APPLICABLE")
            cls._auto_fit_columns(ws)
            return

        for f16a in certs:
            q_list = f16a.get("quarters") or [{}]
            cin_list = f16a.get("cin_challans") or [{}]
            tx_list = f16a.get("payment_transactions") or [{}]
            cls._set_cell(ws, r, 1, f16a.get("certificate_reference"), bold=True)
            cls._set_cell(ws, r, 2, f16a.get("deductor_name"))
            cls._set_cell(ws, r, 3, f16a.get("deductor_tan"))
            cls._set_cell(ws, r, 4, f16a.get("section"))
            cls._set_cell(ws, r, 5, f"{q_list[0].get('quarter') or ''} {q_list[0].get('receipt_number') or ''}".strip())
            cls._set_cell(ws, r, 6, tx_list[0].get("payment_date"), kind="date")
            cls._set_cell(ws, r, 7, f16a.get("amount_paid_credited"), kind="currency")
            cls._set_cell(ws, r, 8, f16a.get("tax_deducted"), kind="currency")
            cls._set_cell(ws, r, 9, f16a.get("tax_deposited"), kind="currency")
            cin_lbl = cin_list[0].get("challan_serial") or ""
            cls._set_cell(ws, r, 10, f"NON_SALARY {cin_lbl}".strip())
            r += 1
        cls._auto_fit_columns(ws)

    @classmethod
    def _build_bank_and_interest_and_gpf_sheets(cls, wb: Workbook, *, bundle: Optional[Dict[str, Any]] = None) -> None:
        by_sub = (bundle or {}).get("parsed_by_subtype") or {}
        bank_entries = by_sub.get("BANK_STATEMENT") or by_sub.get("BANK_TRANSACTIONS") or []
        bank_eff = (bank_entries[-1].get("effective") if bank_entries else None) or (bundle or {}).get("bank_data") or {}

        # 1. Bank Transactions
        ws_b = wb.create_sheet(title="Bank_Transactions")
        ws_b.views.sheetView[0].showGridLines = True
        ws_b.merge_cells("A1:H1")
        ws_b["A1"] = "EXTRACTED BANK STATEMENT LEDGER & BALANCE RECONCILIATION"
        ws_b["A1"].font = cls.HEADER_FONT
        ws_b["A1"].fill = cls.HEADER_FILL
        ws_b.row_dimensions[1].height = 24

        summary_items = [
            ("Account Holder", bank_eff.get("account_holder"), "text"),
            ("Opening Balance (₹)", bank_eff.get("opening_balance"), "currency"),
            ("Closing Balance (₹)", bank_eff.get("closing_balance"), "currency"),
            ("Total Credits (₹)", bank_eff.get("total_credits"), "currency"),
            ("Total Debits (₹)", bank_eff.get("total_debits"), "currency"),
            ("Running Balance Reconciled", bank_eff.get("running_balance_reconciled"), "text"),
        ]
        r = 3
        for lbl, val, kind in summary_items:
            cls._set_cell(ws_b, r, 1, lbl, bold=True)
            cls._set_cell(ws_b, r, 2, ("YES" if val is True else ("NO" if val is False else val)), kind=kind)
            r += 1

        r += 1
        b_hdrs = ["Row #", "Date", "Narration", "Reference", "Debit (₹)", "Credit (₹)", "Running Balance (₹)", "Status"]
        for c_i, h in enumerate(b_hdrs, 1):
            c = ws_b.cell(row=r, column=c_i, value=h)
            c.font = cls.HEADER_FONT
            c.fill = cls.SECTION_FILL
            c.border = cls.THIN_BORDER
        r += 1
        txns = bank_eff.get("transactions") or []
        if not txns:
            cls._set_cell(ws_b, r, 1, None)
            cls._set_cell(ws_b, r, 3, "No bank transaction table extracted for this case / PENDING")
            cls._set_cell(ws_b, r, 8, "PENDING")
        else:
            rec_st = "RECONCILED" if bank_eff.get("running_balance_reconciled") else "EXTRACTED"
            for tr in txns:
                cls._set_cell(ws_b, r, 1, tr.get("row_number"), kind="int")
                cls._set_cell(ws_b, r, 2, tr.get("date"), kind="date")
                cls._set_cell(ws_b, r, 3, tr.get("narration"))
                cls._set_cell(ws_b, r, 4, tr.get("reference"))
                cls._set_cell(ws_b, r, 5, tr.get("debit"), kind="currency")
                cls._set_cell(ws_b, r, 6, tr.get("credit"), kind="currency")
                cls._set_cell(ws_b, r, 7, tr.get("balance"), kind="currency")
                cls._set_cell(ws_b, r, 8, rec_st)
                r += 1
        cls._auto_fit_columns(ws_b)

        # 2. Interest Income & FD Non-Income Principal Schedule
        ws_int = wb.create_sheet(title="Interest_Income")
        ws_int.views.sheetView[0].showGridLines = True
        ws_int.merge_cells("A1:G1")
        ws_int["A1"] = "BANK INTEREST CERTIFICATE, FIXED DEPOSIT ADVICE & INTEREST INCOME"
        ws_int["A1"].font = cls.HEADER_FONT
        ws_int["A1"].fill = cls.HEADER_FILL
        ws_int.row_dimensions[1].height = 24

        int_hdrs = ["Stream / Reference", "Date / Period", "Rate / Note", "Gross Interest (₹)", "TDS Withheld (₹)", "Net Credited (₹)", "Tax Classification"]
        for c_i, h in enumerate(int_hdrs, 1):
            c = ws_int.cell(row=3, column=c_i, value=h)
            c.font = cls.HEADER_FONT
            c.fill = cls.SECTION_FILL
            c.border = cls.THIN_BORDER

        ic_entries = by_sub.get("BANK_INTEREST_CERTIFICATE") or by_sub.get("INTEREST_CERTIFICATE") or []
        fd_entries = by_sub.get("FIXED_DEPOSIT_ADVICE") or []
        r = 4
        if not ic_entries and not fd_entries:
            cls._set_cell(ws_int, r, 1, "No Bank Interest Certificate or FD Advice uploaded / PENDING")
            cls._set_cell(ws_int, r, 7, "PENDING")
        else:
            for ic in ic_entries:
                eff = ic.get("effective") or {}
                for td in (eff.get("term_deposit_interest") or []):
                    cls._set_cell(ws_int, r, 1, f"FD Interest ({td.get('deposit_reference') or ''})", bold=True)
                    cls._set_cell(ws_int, r, 2, eff.get("period"))
                    cls._set_cell(ws_int, r, 3, f"Principal {td.get('principal') or ''} @ {td.get('annual_rate') or ''}")
                    cls._set_cell(ws_int, r, 4, td.get("gross_interest"), kind="currency")
                    cls._set_cell(ws_int, r, 5, td.get("tds"), kind="currency")
                    cls._set_cell(ws_int, r, 6, td.get("net_paid"), kind="currency")
                    cls._set_cell(ws_int, r, 7, "TAXABLE_INCOME_OS")
                    r += 1
                for sc in (eff.get("savings_interest_credits") or []):
                    cls._set_cell(ws_int, r, 1, "Savings Bank Interest Credit")
                    cls._set_cell(ws_int, r, 2, sc.get("credit_date"), kind="date")
                    cls._set_cell(ws_int, r, 3, "Quarterly savings interest")
                    cls._set_cell(ws_int, r, 4, sc.get("amount"), kind="currency")
                    cls._set_cell(ws_int, r, 5, 0.0, kind="currency")
                    cls._set_cell(ws_int, r, 6, sc.get("amount"), kind="currency")
                    cls._set_cell(ws_int, r, 7, "TAXABLE_INCOME_OS")
                    r += 1
            for fd in fd_entries:
                eff = fd.get("effective") or {}
                cls._set_cell(ws_int, r, 1, f"FD Principal ({eff.get('deposit_reference') or ''})", bold=True)
                cls._set_cell(ws_int, r, 2, eff.get("deposit_date"), kind="date")
                cls._set_cell(ws_int, r, 3, eff.get("interest_rate"))
                cls._set_cell(ws_int, r, 4, eff.get("principal_amount"), kind="currency")
                cls._set_cell(ws_int, r, 5, None, kind="currency")
                cls._set_cell(ws_int, r, 6, None, kind="currency")
                cls._set_cell(ws_int, r, 7, "NON_INCOME_PRINCIPAL_EXCLUDED")
                r += 1
        cls._auto_fit_columns(ws_int)

        # 3. GPF Contribution Schedule
        ws_gpf = wb.create_sheet(title="Deductions_GPF_Schedule")
        ws_gpf.views.sheetView[0].showGridLines = True
        ws_gpf.merge_cells("A1:E1")
        ws_gpf["A1"] = "GPF CONTRIBUTION STATEMENT & CHAPTER VI-A ELIGIBILITY SCHEDULE"
        ws_gpf["A1"].font = cls.HEADER_FONT
        ws_gpf["A1"].fill = cls.HEADER_FILL
        ws_gpf.row_dimensions[1].height = 24

        g_hdrs = ["GPF Account Ref", "Pay Month", "Monthly Subscription (₹)", "Section", "New Regime (115BAC) Note"]
        for c_i, h in enumerate(g_hdrs, 1):
            c = ws_gpf.cell(row=3, column=c_i, value=h)
            c.font = cls.HEADER_FONT
            c.fill = cls.SECTION_FILL
            c.border = cls.THIN_BORDER
        gpf_entries = by_sub.get("GPF_STATEMENT") or []
        r = 4
        if not gpf_entries:
            cls._set_cell(ws_gpf, r, 1, None)
            cls._set_cell(ws_gpf, r, 2, "No GPF Statement uploaded / NOT_APPLICABLE")
        else:
            for ge in gpf_entries:
                eff = ge.get("effective") or {}
                ref = eff.get("gpf_reference")
                start_g = r
                for mc in (eff.get("monthly_contributions") or []):
                    cls._set_cell(ws_gpf, r, 1, ref)
                    cls._set_cell(ws_gpf, r, 2, mc.get("pay_month"))
                    cls._set_cell(ws_gpf, r, 3, mc.get("subscription"), kind="currency")
                    cls._set_cell(ws_gpf, r, 4, "Sec 80C (Gross)")
                    cls._set_cell(ws_gpf, r, 5, "0.00 deductible under Sec 115BAC New Regime")
                    r += 1
                if r > start_g:
                    cls._set_cell(ws_gpf, r, 1, "TOTAL GPF", bold=True)
                    cls._set_cell(ws_gpf, r, 2, f"{r - start_g} months", bold=True)
                    tot_cell = ws_gpf.cell(row=r, column=3, value=f"=SUM(C{start_g}:C{r - 1})")
                    tot_cell.font = cls.BOLD_FONT
                    tot_cell.number_format = "#,##0.00"
                    tot_cell.border = cls.DOUBLE_BOTTOM_BORDER
                    cls._set_cell(ws_gpf, r, 4, "Sec 80C")
                    cls._set_cell(ws_gpf, r, 5, "Reported total verified")
                    r += 1
        cls._auto_fit_columns(ws_gpf)

    @classmethod
    def _build_reconciliation_sheet(cls, wb: Workbook, recon: Optional[Dict[str, Any]]):
        ws = wb.create_sheet(title="3Way_Reconciliation")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:H1")
        ws["A1"] = "3-WAY STATUTORY RECONCILIATION MATRIX (FORM 16 vs 26AS vs AIS/TIS)"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Category", "Financial Item", "Form 16 (₹)", "Form 26AS (₹)", "AIS / TIS (₹)", "Variance (₹)", "Status & Risk", "Statutory Rule & CA Action"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER

        rows = (recon or {}).get("rows", []) or []
        if not rows:
            ws.cell(row=4, column=1, value="-").font = cls.ITALIC_FONT
            ws.cell(row=4, column=2, value="No 3-way reconciliation rows recorded yet.").font = cls.ITALIC_FONT
            for c in range(1, 9):
                ws.cell(row=4, column=c).border = cls.THIN_BORDER
            cls._auto_fit_columns(ws)
            return

        row_num = 4
        for r in rows:
            ws.cell(row=row_num, column=1, value=r.get("category", "")).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=2, value=r.get("field_label", "")).font = cls.REGULAR_FONT

            for c_idx, key in enumerate(["form_16_value", "form_26as_value", "ais_value", "variance"], 3):
                val = r.get(key)
                cell = ws.cell(row=row_num, column=c_idx, value=float(val) if val is not None else "-")
                if val is not None:
                    cell.number_format = "#,##0.00"
                    cell.alignment = Alignment(horizontal="right")
                else:
                    cell.alignment = Alignment(horizontal="center")

            # Status cell with styling
            from .excel_sprint01_sheets import _enum_str
            is_res = bool(r.get("is_resolved") if r.get("is_resolved") is not None else r.get("is_accepted"))
            status = _enum_str(r.get("match_status") or "MATCHED")
            risk_str = _enum_str(r.get("notice_risk") or "LOW")
            disp_status = "RESOLVED" if is_res else status
            c_status = ws.cell(row=row_num, column=7, value=f"{disp_status} ({risk_str})")
            if not is_res and ("MISMATCH" in status or risk_str == "HIGH"):
                c_status.fill = cls.ALERT_AMBER_FILL
                c_status.font = cls.ALERT_AMBER_FONT
            else:
                c_status.fill = cls.MATCH_GREEN_FILL
                c_status.font = cls.MATCH_GREEN_FONT

            ws.cell(row=row_num, column=8, value=r.get("ca_notes") or r.get("simple_explanation") or r.get("explanation") or "").font = cls.REGULAR_FONT

            for c in range(1, 9):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_tax_computation_sheet(cls, wb: Workbook, client: Dict[str, Any], tax_comp: Optional[Dict[str, Any]]):
        ws = wb.create_sheet(title="Tax_Computation")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:D1")
        ws["A1"] = "DETERMINISTIC STATUTORY TAX COMPUTATION & REGIME COMPARISON"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Computation Line Item", "Statutory Rule / Section", "New Regime u/s 115BAC (₹)", "Old Tax Regime (₹)"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER
            cell.alignment = Alignment(horizontal="right" if col_idx > 2 else "left")

        new_r = (tax_comp or {}).get("new_regime", {}) or {}
        old_r = (tax_comp or {}).get("old_regime", {}) or {}
        ded_sum = (tax_comp or {}).get("deductions_summary") or {}
        has_live = bool(tax_comp and (new_r or old_r))
        std_old = float(ded_sum.get("standard_deduction", 50000.0 if (float(old_r.get("gross_total_income", 0.0)) > 0 and float(old_r.get("total_deductions", 0.0)) > 0) else 0.0)) if has_live else 0.0
        old_via = max(0.0, float(old_r.get("total_deductions", 0.0)) - std_old) if has_live else 0.0

        comp_rows = [
            ("Gross Total Income across 5 Heads", "Sec 14 Total", new_r.get("gross_total_income", 0.0), old_r.get("gross_total_income", 0.0)),
            ("Less: Standard Deduction u/s 16(ia)", "Statutory Rule", new_r.get("total_deductions", 0.0), min(float(old_r.get("total_deductions", 0.0)), std_old)),
            ("Less: Chapter VI-A Deductions (80C, 80CCD, 80D)", "Sec 80C to 80U", 0.0, old_via),
            ("Total Taxable Income (Rounded u/s 288A)", "Sec 288A", new_r.get("total_taxable_income", 0.0), old_r.get("total_taxable_income", 0.0)),
            ("Basic Tax on Slab Rates", "Statutory Slabs", new_r.get("basic_tax", 0.0), old_r.get("basic_tax", 0.0)),
            ("Less: Tax Rebate u/s 87A", "Sec 87A", new_r.get("rebate_87a", 0.0), old_r.get("rebate_87a", 0.0)),
            ("Tax Payable after Rebate", "Subtotal", new_r.get("tax_after_rebate", 0.0), old_r.get("tax_after_rebate", 0.0)),
            ("Add: Surcharge", "Sec 2(31) Rates", new_r.get("surcharge", 0.0), old_r.get("surcharge", 0.0)),
            ("Add: Health and Education Cess @ 4%", "Cess @ 4%", new_r.get("health_and_education_cess", 0.0), old_r.get("health_and_education_cess", 0.0)),
            ("Total Tax Liability", "Tax Payable", new_r.get("total_tax_liability", 0.0), old_r.get("total_tax_liability", 0.0)),
            ("Less: Prepaid Taxes (TDS / TCS / Advance Tax)", "Prepaid Credits", new_r.get("total_prepaid_tax", 0.0), old_r.get("total_prepaid_tax", 0.0)),
            ("Net Tax Payable / (Refund Eligible)", "Final Balance", new_r.get("net_tax_payable_or_refund", 0.0), old_r.get("net_tax_payable_or_refund", 0.0)),
        ]

        row_num = 4
        for label, sec, new_val, old_val in comp_rows:
            is_bold = "Total" in label or "Net" in label or "Gross" in label
            ws.cell(row=row_num, column=1, value=label).font = cls.BOLD_FONT if is_bold else cls.REGULAR_FONT
            ws.cell(row=row_num, column=2, value=sec).font = cls.ITALIC_FONT

            c_new = ws.cell(row=row_num, column=3, value=float(new_val))
            c_new.font = cls.BOLD_FONT if is_bold else cls.REGULAR_FONT
            c_new.number_format = "#,##0.00"
            c_new.alignment = Alignment(horizontal="right")

            c_old = ws.cell(row=row_num, column=4, value=float(old_val))
            c_old.font = cls.BOLD_FONT if is_bold else cls.REGULAR_FONT
            c_old.number_format = "#,##0.00"
            c_old.alignment = Alignment(horizontal="right")

            border_style = cls.DOUBLE_BOTTOM_BORDER if "Net Tax" in label else cls.THIN_BORDER
            for c in range(1, 5):
                ws.cell(row=row_num, column=c).border = border_style
            row_num += 1

        # Summary Recommendation Box
        row_num += 1
        ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=4)
        new_liab = float(new_r.get("total_tax_liability", 0.0))
        old_liab = float(old_r.get("total_tax_liability", 0.0))
        savings = abs(new_liab - old_liab)
        rec_lbl = str((tax_comp or {}).get("recommended_regime") or ("NEW_REGIME_115BAC" if new_liab <= old_liab else "OLD_REGIME"))
        rec_human = "Old Tax Regime" if "OLD" in rec_lbl.upper() else "Section 115BAC New Tax Regime"
        ws.cell(
            row=row_num,
            column=1,
            value=f"RECOMMENDATION: {rec_human} selected (tax difference ₹ {savings:,.2f}).",
        ).font = cls.ALERT_AMBER_FONT
        ws.cell(row=row_num, column=1).fill = cls.ALERT_AMBER_FILL

        # Signature & CA Sign-off Block + Canonical Snapshot Provenance
        row_num += 2
        snap_v = (tax_comp or {}).get("canonical_snapshot_version")
        snap_h = (tax_comp or {}).get("canonical_snapshot_hash")
        approver_lbl = (tax_comp or {}).get("ca_approver") or "Pending CA Partner Sign-Off"
        review_status_lbl = (tax_comp or {}).get("ca_review_status") or "PENDING_CA_REVIEW"
        ws.cell(row=row_num, column=1, value="CA REVIEW & CANONICAL SNAPSHOT:").font = cls.BOLD_FONT
        row_num += 1
        ws.cell(row=row_num, column=1, value=f"Authorised Chartered Accountant: {approver_lbl}").font = cls.REGULAR_FONT
        ws.cell(row=row_num, column=3, value=f"Snapshot: v{snap_v or 1} ({snap_h or 'N/A'})").font = cls.REGULAR_FONT
        row_num += 1
        ws.cell(row=row_num, column=1, value=f"Approval Status: {review_status_lbl}").font = cls.MATCH_GREEN_FONT if "APPROVED" in str(review_status_lbl) else cls.ALERT_AMBER_FONT
        ws.cell(row=row_num, column=3, value=f"Package Checksum / Hash: {(tax_comp or {}).get('verification_hash') or 'PENDING'}").font = cls.ITALIC_FONT

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_audit_trail_sheet(
        cls,
        wb: Workbook,
        client: Dict[str, Any],
        tax_comp: Optional[Dict[str, Any]] = None,
        audit_events: Optional[list] = None,
    ):
        ws = wb.create_sheet(title="Audit_Trail")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:F1")
        ws["A1"] = "IMMUTABLE AUDIT STREAM & REGULATORY EVIDENCE LOG (DPDP ACT 2023)"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Event ID", "Timestamp (UTC)", "Actor Name & Role", "Action Code", "Details", "Snapshot Ref"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER

        events = []
        if audit_events:
            for idx, ev in enumerate(audit_events, 1):
                if isinstance(ev, dict):
                    events.append((
                        ev.get("id") or f"EVT-{idx:03d}",
                        str(ev.get("timestamp") or ""),
                        str(ev.get("actor") or ""),
                        str(ev.get("action") or ""),
                        str(ev.get("details") or ""),
                        str(ev.get("snapshot_ref") or f"v{(tax_comp or {}).get('canonical_snapshot_version') or 1}"),
                    ))
        if not events:
            events = [(
                "EVT-SNAPSHOT",
                str((tax_comp or {}).get("ca_approval_timestamp") or "Canonical Sync"),
                str((tax_comp or {}).get("ca_approver") or "Canonical Engine"),
                str((tax_comp or {}).get("ca_review_status") or "CANONICAL_SNAPSHOT_COMPILED"),
                f"Workpaper compiled from immutable canonical snapshot v{(tax_comp or {}).get('canonical_snapshot_version') or 1} for {client.get('name', '')} ({client.get('pan', '')}).",
                str((tax_comp or {}).get("canonical_snapshot_hash") or "N/A"),
            )]

        row_num = 4
        for eid, ts, actor, action, details, ip in events:
            ws.cell(row=row_num, column=1, value=eid).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=2, value=ts).font = cls.ITALIC_FONT
            ws.cell(row=row_num, column=3, value=actor).font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=4, value=action).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=5, value=details).font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=6, value=ip).font = cls.ITALIC_FONT

            for c in range(1, 7):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_insights_sheet(
        cls,
        wb: Workbook,
        client: Dict[str, Any],
        tax_comp: Optional[Dict[str, Any]] = None,
        reconciliation: Optional[Dict[str, Any]] = None,
    ):
        ws = wb.create_sheet(title="Financial_Insights_Advisory")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:E1")
        ws["A1"] = "ENGINE 2 — PERSONAL FINANCE INSIGHTS & TAX-SAVING OPPORTUNITIES"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        inc = (tax_comp or {}).get("income_summary") or {}
        ded = (tax_comp or {}).get("deductions_summary") or {}
        tp = (tax_comp or {}).get("taxes_paid") or {}
        old_tax = float((tax_comp or {}).get("old_regime_tax") or 0.0)
        new_tax = float((tax_comp or {}).get("new_regime_tax") or 0.0)
        rec_reg = str((tax_comp or {}).get("recommended_regime") or "NEW")
        gti = float(inc.get("gross_total_income") or 0.0)
        best_tax = new_tax if "NEW" in rec_reg.upper() else old_tax
        eff_rate = round((best_tax / gti) * 100.0, 2) if gti > 0 else 0.0
        tds_paid = float(tp.get("total_taxes_paid") or (tax_comp or {}).get("tds_credits") or 0.0)
        savings_int = float(inc.get("savings_interest") or 0.0)
        used_80c = float(ded.get("sec_80c") or 0.0)
        used_80d = float(ded.get("sec_80d_health") or 0.0)
        used_nps = float(ded.get("sec_80ccd_1b_nps") or 0.0)
        ltcg_val = float(inc.get("ltcg_112a") or 0.0)

        headers = ["Advisory Pillar", "Metric / Opportunity", "Current Figure (₹)", "Headroom / Potential", "Recommended CA Action"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER

        rows = [
            ("Regime Optimization", f"Recommended Regime ({rec_reg})", best_tax, abs(old_tax - new_tax), f"Saves ₹{abs(old_tax - new_tax):,.0f} vs alternative regime."),
            ("Effective Tax Rate", "Total Tax / Gross Income", eff_rate, max(0.0, tds_paid - best_tax), "Refund due" if tds_paid >= best_tax else "Balance payable"),
            ("Section 80C Utilization", "EPF / PPF / ELSS / Home Loan Principal", used_80c, max(0.0, 150000.0 - used_80c), "Cap ₹1,50,000 (Old Regime)"),
            ("Section 80CCD(1B) NPS", "Additional NPS Tier-I Deduction", used_nps, max(0.0, 50000.0 - used_nps), "Cap ₹50,000 (Old Regime)"),
            ("Section 80D Health", "Mediclaim Self & Parents", used_80d, max(0.0, 50000.0 - used_80d), "Cap ₹25,000–₹75,000"),
            ("Idle Bank Cash Yield", "Savings Bank Interest (est. ~3% yield)", savings_int, round((savings_int / 0.03) * 0.0375, 2) if savings_int > 10000 else 0.0, "Consider sweep-in FD / liquid fund above emergency buffer"),
            ("Sec 112A LTCG Quota", "Annual ₹1.25L Tax-Free Equity Gains", ltcg_val, max(0.0, 125000.0 - ltcg_val), "Consider March 31 tax harvesting for unused tax-free gains"),
        ]

        row_num = 4
        for pillar, metric, cur_v, pot_v, action in rows:
            ws.cell(row=row_num, column=1, value=pillar).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=2, value=metric).font = cls.REGULAR_FONT
            c3 = ws.cell(row=row_num, column=3, value=float(cur_v))
            c3.number_format = "0.00\"%\"" if "Rate" in pillar else "₹#,##0.00"
            c3.font = cls.REGULAR_FONT
            c4 = ws.cell(row=row_num, column=4, value=float(pot_v))
            c4.number_format = "₹#,##0.00"
            c4.font = cls.MATCH_GREEN_FONT if pot_v > 0 else cls.REGULAR_FONT
            ws.cell(row=row_num, column=5, value=action).font = cls.REGULAR_FONT
            for c in range(1, 6):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        cls._auto_fit_columns(ws)

    @staticmethod
    def _auto_fit_columns(ws):
        """Automatically expands column widths to make text readable without truncation."""
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val = str(cell.value or "")
                # Avoid taking huge length for merged title
                if cell.coordinate in ["A1", "A2"] and len(val) > 40:
                    continue
                max_len = max(max_len, len(val))
            ws.column_dimensions[col_letter].width = max(max_len + 3, 12)
