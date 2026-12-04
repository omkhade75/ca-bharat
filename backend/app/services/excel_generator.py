"""
Professional Multi-Sheet CA Tax Workpaper Generator using openpyxl
Structures extracted data, 3-way reconciliation, and computation across 7 professional sheets.
Matches ICAI Guidance Notes & CA Practice Standards.
"""

import os
from typing import Dict, Any, Optional
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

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
        output_path: str = "CA_Tax_Audit_Workpaper.xlsx",
        audit_events: Optional[list] = None,
        canon_payload: Optional[Dict[str, Any]] = None,
        documents: Optional[list] = None,
        extracted_line_items: Optional[list] = None,
        validation_findings: Optional[list] = None,
        workbench_view: Optional[Dict[str, Any]] = None,
        ca_corrections: Optional[list] = None,
    ) -> str:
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
        cls._build_form26as_sheet(wb, f26as_data)
        cls._build_ais_sheet(wb, ais_data)
        cls._build_reconciliation_sheet(wb, reconciliation)
        cls._build_tax_computation_sheet(wb, client, tax_comp)
        cls._build_insights_sheet(wb, client, tax_comp=tax_comp, reconciliation=reconciliation)
        cls._build_audit_trail_sheet(wb, client, tax_comp=tax_comp, audit_events=audit_events)

        wb.active = 0
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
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
    def _build_form26as_sheet(cls, wb: Workbook, f26as: Optional[Dict[str, Any]]):
        ws = wb.create_sheet(title="Form_26AS_Tax_Credits")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:G1")
        ws["A1"] = "FORM 26AS (TRACES) — ANNUAL TAX STATEMENT OF PREPAID TAXES & CREDITS"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Part", "Deductor Name", "TAN", "Section", "Total Credit Amount (₹)", "Total Tax Deducted (₹)", "Total Deposited (₹)"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER
            cell.alignment = Alignment(horizontal="center" if col_idx > 4 else "left")

        row_num = 4
        sal_items = (f26as or {}).get("tds_salary_part_a", []) or []
        non_sal_items = (f26as or {}).get("tds_non_salary_part_b", []) or []
        if not sal_items and not non_sal_items:
            ws.cell(row=row_num, column=1, value="-").font = cls.ITALIC_FONT
            ws.cell(row=row_num, column=2, value="No Form 26AS TDS entries extracted for this case.").font = cls.ITALIC_FONT
            for c in range(1, 8):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            cls._auto_fit_columns(ws)
            return

        for item in sal_items:
            ws.cell(row=row_num, column=1, value="Part I (Salary)").font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=2, value=item.get("deductor_name", "")).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=3, value=item.get("deductor_tan", "")).font = cls.ITALIC_FONT
            ws.cell(row=row_num, column=4, value=f"Sec {item.get('section', '')}").font = cls.REGULAR_FONT
            
            c1 = ws.cell(row=row_num, column=5, value=float(item.get("total_amount_credited", 0.0)))
            c1.number_format = "#,##0.00"
            c2 = ws.cell(row=row_num, column=6, value=float(item.get("total_tax_deducted", 0.0)))
            c2.number_format = "#,##0.00"
            c3 = ws.cell(row=row_num, column=7, value=float(item.get("total_tax_deposited", 0.0)))
            c3.number_format = "#,##0.00"

            for c in range(1, 8):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        # Add Non-Salary items (Part II)
        for item in non_sal_items:
            ws.cell(row=row_num, column=1, value="Part II (Non-Salary)").font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=2, value=item.get("deductor_name", "")).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=3, value=item.get("deductor_tan", "")).font = cls.ITALIC_FONT
            ws.cell(row=row_num, column=4, value=f"Sec {item.get('section', '')}").font = cls.REGULAR_FONT
            
            c1 = ws.cell(row=row_num, column=5, value=float(item.get("total_amount_credited", 0.0)))
            c1.number_format = "#,##0.00"
            c2 = ws.cell(row=row_num, column=6, value=float(item.get("total_tax_deducted", 0.0)))
            c2.number_format = "#,##0.00"
            c3 = ws.cell(row=row_num, column=7, value=float(item.get("total_tax_deposited", 0.0)))
            c3.number_format = "#,##0.00"

            for c in range(1, 8):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        cls._auto_fit_columns(ws)

    @classmethod
    def _build_ais_sheet(cls, wb: Workbook, ais: Optional[Dict[str, Any]]):
        ws = wb.create_sheet(title="AIS_TIS_Financials")
        ws.views.sheetView[0].showGridLines = True

        ws.merge_cells("A1:F1")
        ws["A1"] = "ANNUAL INFORMATION STATEMENT (AIS) & TAXPAYER INFORMATION SUMMARY (TIS)"
        ws["A1"].font = cls.HEADER_FONT
        ws["A1"].fill = cls.HEADER_FILL
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24

        headers = ["Code", "Category", "Description", "Reporting Entity", "Reported Amount (₹)", "TDS Withheld (₹)"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col_idx, value=h)
            cell.font = cls.HEADER_FONT
            cell.fill = cls.SECTION_FILL
            cell.border = cls.THIN_BORDER

        items = (ais or {}).get("items", []) or []
        if not items:
            ws.cell(row=row_num if False else 4, column=1, value="-").font = cls.ITALIC_FONT
            ws.cell(row=4, column=2, value="No AIS/TIS financial line items extracted for this case.").font = cls.ITALIC_FONT
            for c in range(1, 7):
                ws.cell(row=4, column=c).border = cls.THIN_BORDER
            cls._auto_fit_columns(ws)
            return

        row_num = 4
        for it in items:
            ws.cell(row=row_num, column=1, value=it.get("info_code", "")).font = cls.BOLD_FONT
            ws.cell(row=row_num, column=2, value=it.get("category", "")).font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=3, value=it.get("description", "")).font = cls.REGULAR_FONT
            ws.cell(row=row_num, column=4, value=it.get("source_reporting_entity", "")).font = cls.ITALIC_FONT
            
            c1 = ws.cell(row=row_num, column=5, value=float(it.get("taxable_amount", 0.0)))
            c1.number_format = "#,##0.00"
            c2 = ws.cell(row=row_num, column=6, value=float(it.get("tax_deducted", 0.0)))
            c2.number_format = "#,##0.00"

            for c in range(1, 7):
                ws.cell(row=row_num, column=c).border = cls.THIN_BORDER
            row_num += 1

        cls._auto_fit_columns(ws)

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
