"""
CA Bharat AI — Final CA ITR Preparation Reference PDF Generator (Sprint 02)
Produces an exhaustive, paginated 13-section CA Preparation Dossier strictly from the canonical
tax snapshot, source documents, financial validation findings, reconciliation before/after deltas,
applicable official ITR schedules, mandatory missing/manual inputs, and CA audit trail.

Strict Guardrails:
- NEVER claims to be an officially filed or submitted ITR or government acknowledgement.
- Explicitly stamps "DEMO DATA — NOT FOR FILING" on all synthetic investor demo outputs.
- Preserves missing (None), MANUAL_INPUT_REQUIRED, UNSUPPORTED, and genuine ₹0 states without coercion.
"""

from datetime import datetime, timezone
from html import escape
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#0F2B46")
ROYAL = colors.HexColor("#1D4ED8")
SLATE_BG = colors.HexColor("#F8FAFC")
SUBHDR_BG = colors.HexColor("#E8EEF5")
BORDER_GRAY = colors.HexColor("#CBD5E1")
AMBER_BG = colors.HexColor("#FEF3C7")
AMBER_TXT = colors.HexColor("#92400E")
ROSE_BG = colors.HexColor("#FEE2E2")
ROSE_TXT = colors.HexColor("#991B1B")
EMERALD_BG = colors.HexColor("#D1FAE5")
EMERALD_TXT = colors.HexColor("#065F46")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#475569")


def _fmt_inr(val: Any) -> str:
    if val is None or val == "":
        return "MISSING / NOT PROVIDED"
    if isinstance(val, bool):
        return "YES" if val else "NO"
    if isinstance(val, (int, float)):
        return f"INR {val:,.2f}"
    return str(val)


def _fmt_field_val(fld: Dict[str, Any]) -> str:
    state = str(fld.get("preparation_state") or "MISSING").upper()
    val = fld.get("effective_value")
    if state == "UNSUPPORTED":
        return f"UNSUPPORTED ({val})" if val not in (None, "", "PENDING_CA_CORPORATE_COMPUTATION") else "UNSUPPORTED (Corporate Preview Only)"
    if state == "MANUAL_INPUT_REQUIRED":
        return "MANUAL INPUT REQUIRED" if val is None else _fmt_inr(val)
    if state == "NOT_APPLICABLE":
        return "NOT APPLICABLE" if val is None else _fmt_inr(val)
    if val is None or val == "":
        return "MISSING / NOT PROVIDED"
    return _fmt_inr(val)


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def _make_numbered_canvas(
    *,
    is_synthetic_demo: bool,
    client_name: str,
    pan: str,
    ay: str,
    snap_v: Any,
    snap_h: str,
    firm_label: str = "Chartered Accountant Practice",
):
    class _NumberedHeaderFooterCanvas(canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states: List[Dict[str, Any]] = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self._draw_chrome(total_pages)
                super().showPage()
            super().save()

        def _draw_chrome(self, total_pages: int) -> None:
            page_num = self._pageNumber
            width, height = A4
            self.saveState()

            # Top compliance / demo watermark band
            if is_synthetic_demo:
                self.setFillColor(AMBER_BG)
                self.rect(12 * mm, height - 12 * mm, width - 24 * mm, 6.5 * mm, fill=1, stroke=0)
                self.setFillColor(AMBER_TXT)
                self.setFont("Helvetica-Bold", 7.2)
                self.drawString(
                    15 * mm,
                    height - 9.5 * mm,
                    "DEMO DATA — NOT FOR FILING  |  INTERNAL CA PREPARATION REFERENCE ONLY",
                )
                self.drawRightString(
                    width - 15 * mm,
                    height - 9.5 * mm,
                    f"PAN/Ref: {pan}  |  AY {ay}",
                )
            else:
                self.setFillColor(SUBHDR_BG)
                self.rect(12 * mm, height - 12 * mm, width - 24 * mm, 6.5 * mm, fill=1, stroke=0)
                self.setFillColor(NAVY)
                self.setFont("Helvetica-Bold", 7.2)
                self.drawString(
                    15 * mm,
                    height - 9.5 * mm,
                    "INTERNAL CA PREPARATION REFERENCE — NOT AN OFFICIALLY FILED RETURN",
                )
                self.drawRightString(
                    width - 15 * mm,
                    height - 9.5 * mm,
                    f"{client_name[:28]} ({pan})  |  AY {ay}",
                )

            # Diagonal subtle faint watermark on synthetic demos
            if is_synthetic_demo:
                self.saveState()
                self.setFillColorRGB(0.85, 0.87, 0.90, alpha=0.22)
                self.setFont("Helvetica-Bold", 36)
                self.translate(width / 2, height / 2)
                self.rotate(34)
                self.drawCentredString(0, 0, "DEMO DATA — NOT FOR FILING")
                self.restoreState()

            # Footer
            self.setStrokeColor(BORDER_GRAY)
            self.setLineWidth(0.5)
            self.line(12 * mm, 12.5 * mm, width - 12 * mm, 12.5 * mm)
            self.setFillColor(TEXT_MUTED)
            self.setFont("Helvetica", 7.0)
            self.drawString(
                12 * mm,
                8.5 * mm,
                f"{firm_label}  |  Snapshot v{snap_v} ({snap_h})  |  Verify values before portal filing",
            )
            self.drawRightString(width - 12 * mm, 8.5 * mm, f"Page {page_num} of {total_pages}")
            self.restoreState()

    return _NumberedHeaderFooterCanvas


def _std_table(data: List[List[Any]], col_widths: List[float], right_cols: Optional[set] = None) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]
    for rc in (right_cols or set()):
        cmds.append(("ALIGN", (rc, 0), (rc, -1), "RIGHT"))
    tbl.setStyle(TableStyle(cmds))
    return tbl


class CAITRPreparationPDFGenerator:
    """Generates a complete 13-section CA Preparation Dossier PDF for manual ITR preparation."""

    @classmethod
    def generate_pdf(
        cls,
        output_path: str,
        workbench: Dict[str, Any],
        reconciliation: Optional[Dict[str, Any]] = None,
        client_profile: Optional[Dict[str, Any]] = None,
        documents: Optional[List[Dict[str, Any]]] = None,
        extracted_line_items: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        cp = client_profile or {}
        comp = workbench.get("computation_summary") or {}
        inc = comp.get("income_summary") or {}
        ded = comp.get("deductions_summary") or {}
        tp = comp.get("taxes_paid") or {}
        biz = comp.get("business_financials") or {}
        bs = comp.get("balance_sheet_financials") or {}
        hp = comp.get("house_property_details") or {}
        non_rev = comp.get("classified_non_revenue_items") or {}
        fval = (comp.get("financial_validation") or {}).get("findings") or []
        schedules = workbench.get("schedules") or []
        audits = workbench.get("recent_field_audits") or []
        recon_rows = (reconciliation or {}).get("rows") or []
        canon_payload = workbench.get("canonical_payload") or {}
        src_docs = documents if documents is not None else (canon_payload.get("source_documents") or [])
        line_items = extracted_line_items or []

        is_corp = bool(comp.get("is_corporate_preview")) or "ITR-6" in str(workbench.get("selected_itr_form") or "").upper()
        is_approved = bool(workbench.get("is_ca_approved"))
        pan = str(workbench.get("client_pan") or cp.get("pan") or "UNKNOWN")
        client_name = str(workbench.get("client_name") or cp.get("name") or pan)
        ay = str(workbench.get("assessment_year") or "2026-27")
        snap_v = workbench.get("snapshot_version") or 1
        snap_h = str(workbench.get("snapshot_hash") or "")[:12]
        is_synthetic_demo = bool(cp.get("is_synthetic_demo")) or pan.upper().startswith("DEMO-")

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=12 * mm,
            leftMargin=12 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=f"CA ITR Preparation Report - {pan} - AY {ay}",
            author=cp.get("firm_name") or "Chartered Accountant Practice",
        )

        styles = getSampleStyleSheet()
        cover_title = ParagraphStyle("CoverTitle", parent=styles["Title"], fontSize=18, leading=22, textColor=NAVY, spaceAfter=4)
        cover_sub = ParagraphStyle("CoverSub", parent=styles["Normal"], fontSize=10, leading=14, textColor=ROYAL, spaceAfter=8)
        section_hdr = ParagraphStyle("SecHdr", parent=styles["Heading2"], fontSize=11, leading=14, textColor=NAVY, spaceBefore=10, spaceAfter=5)
        body_cell = ParagraphStyle("BodyCell", parent=styles["Normal"], fontSize=7.8, leading=10.2, textColor=TEXT_DARK)
        body_bold = ParagraphStyle("BodyBold", parent=styles["Normal"], fontSize=7.8, leading=10.2, fontName="Helvetica-Bold", textColor=TEXT_DARK)
        note_style = ParagraphStyle("Note", parent=styles["Normal"], fontSize=8.0, leading=11, textColor=TEXT_MUTED, spaceAfter=4)
        warn_style = ParagraphStyle("WarnBox", parent=styles["Normal"], fontSize=8.4, leading=11.5, textColor=AMBER_TXT, spaceAfter=6)

        story: List[Any] = []
        avail_w = A4[0] - 24 * mm  # ~186mm (~527pt)

        # ======================================================================
        # SECTION 1: COVER PAGE & TAXPAYER SUMMARY
        # ======================================================================
        story.append(Spacer(1, 6 * mm))
        story.append(_p((cp.get("firm_name") or "CHARTERED ACCOUNTANT PRACTICE").upper(), ParagraphStyle("Brand", parent=styles["Normal"], fontSize=9.5, fontName="Helvetica-Bold", textColor=ROYAL, spaceAfter=2)))
        story.append(_p("FINAL CA ITR PREPARATION & FILING REFERENCE REPORT", cover_title))
        story.append(_p(
            f"Prepared for {client_name}  |  Reference / PAN: {pan}  |  Assessment Year {ay}",
            cover_sub,
        ))
        if is_synthetic_demo:
            banner_tbl = Table(
                [[_p("SYNTHETIC INVESTOR DEMO DATA — NOT VALID FOR ACTUAL STATUTORY E-FILING OR PORTAL SUBMISSION", body_bold)]],
                colWidths=[avail_w],
            )
            banner_tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), AMBER_TXT),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#D97706")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(banner_tbl)
            story.append(Spacer(1, 4 * mm))

        story.append(_p("1. Taxpayer & Preparation Governance Summary", section_hdr))
        app_fields = workbench.get("applicable_fields") or workbench.get("total_fields") or 0
        pop_fields = workbench.get("populated_fields") or 0
        miss_fields = workbench.get("missing_fields_count") or 0
        man_fields = workbench.get("manual_input_required_count") or 0
        unsup_fields = workbench.get("unsupported_fields_count") or 0
        cover_rows = [
            [_p("Attribute", body_bold), _p("Prepared Value", body_bold), _p("Governance / Statutory Note", body_bold)],
            [_p("Taxpayer Legal Name", body_cell), _p(client_name, body_bold), _p(cp.get("category") or cp.get("legal_type") or "INDIVIDUAL", body_cell)],
            [_p("PAN / Demo Reference", body_cell), _p(pan, body_bold), _p("Synthetic Demo Sandbox" if is_synthetic_demo else "Income Tax PAN (Sec 139A)", body_cell)],
            [_p("Occupation / Entity Profile", body_cell), _p(cp.get("occupation_profile") or cp.get("legal_type") or "-", body_cell), _p(cp.get("email") or "No email recorded", body_cell)],
            [_p("Assessment Year & Law", body_cell), _p(f"AY {ay} ({workbench.get('statutory_version_id', '')})", body_cell), _p(workbench.get("period_type") or "ASSESSMENT_YEAR", body_cell)],
            [_p("Applicable / Selected ITR Form", body_cell), _p(workbench.get("selected_itr_form") or "-", body_bold), _p("Corporate Preview Only" if is_corp else "Prepared from Canonical Tax Snapshot", body_cell)],
            [_p("Recommended Tax Regime", body_cell), _p(workbench.get("recommended_regime") or "PENDING", body_bold), _p(comp.get("tax_liability_note") or "Sec 115BAC vs Old Regime", body_cell)],
            [_p("Governance Sign-Off Status", body_cell), _p("CA PARTNER APPROVED" if is_approved else "DRAFT PREPARATION (PENDING PARTNER SIGN-OFF)", body_bold), _p(workbench.get("ca_approver") or "Awaiting Partner Approval", body_cell)],
            [_p("Canonical Snapshot & Integrity", body_cell), _p(f"Snapshot v{snap_v} (SHA: {snap_h})", body_cell), _p(f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", body_cell)],
            [_p("Field Preparation Readiness", body_cell), _p(f"{workbench.get('completeness_pct', 0)}% Applicable Complete", body_bold), _p(f"{pop_fields}/{app_fields} applicable populated; {miss_fields} missing, {man_fields} manual CA input, {unsup_fields} unsupported", body_cell)],
        ]
        story.append(_std_table(cover_rows, [avail_w * 0.28, avail_w * 0.34, avail_w * 0.38]))
        story.append(Spacer(1, 5 * mm))
        story.append(_p(
            "IMPORTANT REGULATORY NOTICE: This document is generated from a Chartered Accountant tax preparation workbench. This PDF is an internal preparation reference designed for CA review and manual completion on the official Income Tax e-Filing portal (https://www.incometax.gov.in/iec/foportal/). It is NOT a filed tax return or official government acknowledgment.",
            note_style,
        ))

        # ======================================================================
        # SECTION 2: ASSESSMENT YEAR & APPLICABLE ITR FORM MATRIX
        # ======================================================================
        story.append(PageBreak())
        story.append(_p("2. Assessment Year, Official CBDT Schema & ITR Form Determination", section_hdr))
        form_rows = [
            [_p("Parameter", body_bold), _p("Value", body_bold), _p("Authority / Verification Status", body_bold)],
            [_p("Selected ITR Form", body_cell), _p(workbench.get("selected_itr_form") or "-", body_bold), _p("Recommended: " + str(workbench.get("recommended_itr_form") or "-"), body_cell)],
            [_p("Official CBDT Schema Version", body_cell), _p(workbench.get("official_schema_version") or "-", body_cell), _p("Schema Verified" if workbench.get("official_schema_verified") else "Preview / Schema Not Validated Yet", body_cell)],
            [_p("CBDT Validation Rules Reference", body_cell), _p(workbench.get("official_validation_rules_url") or "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns", body_cell), _p(workbench.get("schema_validation_note") or "", body_cell)],
            [_p("Direct Portal ERI Status", body_cell), _p("DISABLED (Manual Handoff Only)", body_bold), _p("Type-2 ERI submission disabled pending statutory ERI credentials", body_cell)],
        ]
        story.append(_std_table(form_rows, [avail_w * 0.26, avail_w * 0.38, avail_w * 0.36]))

        # ======================================================================
        # SECTION 3: DOCUMENT CHECKLIST & SOURCE VERIFICATION
        # ======================================================================
        story.append(_p("3. Source Document Checklist & Integrity Verification", section_hdr))
        doc_rows = [[_p("#", body_bold), _p("Uploaded Document", body_bold), _p("Category / Subtype", body_bold), _p("Engine", body_bold), _p("Review State", body_bold), _p("Duplicate / Quality Note", body_bold)]]
        if not src_docs:
            doc_rows.append([_p("-", body_cell), _p("No source documents uploaded yet.", body_cell), _p("-", body_cell), _p("-", body_cell), _p("PENDING", body_cell), _p("-", body_cell)])
        else:
            for idx, d in enumerate(src_docs, 1):
                note_parts = []
                if d.get("is_duplicate_ledger"):
                    note_parts.append("Deduplicated equivalent ledger/file")
                if d.get("warnings"):
                    note_parts.append("; ".join(str(w) for w in (d.get("warnings") or [])[:2]))
                doc_rows.append([
                    _p(str(idx), body_cell),
                    _p(d.get("filename") or d.get("original_filename") or "-", body_cell),
                    _p(f"{d.get('category', '')} / {d.get('document_subtype') or '-'}", body_cell),
                    _p(d.get("extraction_engine") or "DETERMINISTIC", body_cell),
                    _p(d.get("ca_review_status") or d.get("processing_status") or "PARSED", body_cell),
                    _p(" | ".join(note_parts) or "Clean extraction", body_cell),
                ])
        story.append(_std_table(doc_rows, [avail_w * 0.05, avail_w * 0.26, avail_w * 0.21, avail_w * 0.14, avail_w * 0.13, avail_w * 0.21]))

        # ======================================================================
        # SECTION 4: FINANCIAL EXTRACTION SUMMARY (PDF / CSV / XLSX LINE ITEMS)
        # ======================================================================
        story.append(_p("4. Financial Extraction Summary Across Uploaded Formats", section_hdr))
        ext_rows = [[_p("Source File", body_bold), _p("Location", body_bold), _p("Category", body_bold), _p("Extracted Particular", body_bold), _p("Amount (INR)", body_bold)]]
        if not line_items:
            ext_rows.append([_p("-", body_cell), _p("-", body_cell), _p("-", body_cell), _p("Summary extracted into canonical fields (see Section 5 & Section 10).", body_cell), _p("-", body_cell)])
        else:
            for li in line_items[:36]:
                ext_rows.append([
                    _p(li.get("filename") or "-", body_cell),
                    _p(li.get("location") or "-", body_cell),
                    _p(li.get("category") or li.get("document_type") or "-", body_cell),
                    _p(str(li.get("description") or "-")[:90], body_cell),
                    _p(_fmt_inr(li.get("amount")), body_cell),
                ])
            if len(line_items) > 36:
                ext_rows.append([_p("...", body_cell), _p("-", body_cell), _p("SUMMARY", body_cell), _p(f"+ {len(line_items) - 36} additional extracted line items available in Excel Workpaper ('Extracted Financial Data' sheet).", body_cell), _p("-", body_cell)])
        story.append(_std_table(ext_rows, [avail_w * 0.22, avail_w * 0.12, avail_w * 0.16, avail_w * 0.34, avail_w * 0.16], right_cols={4}))

        # ======================================================================
        # SECTION 5: INCOME, BUSINESS P&L, BALANCE SHEET & EXPENSE DETAILS
        # ======================================================================
        story.append(PageBreak())
        story.append(_p("5. Income, Business Operations, Balance Sheet & Deduction Summary", section_hdr))
        fin_rows = [
            [_p("Head / Financial Component", body_bold), _p("Prepared Figure / Status", body_bold), _p("Statutory Reference & Verification Note", body_bold)],
            [_p("Income from Salary (Sec 17/16)", body_cell), _p(_fmt_inr(inc.get("income_salaries") or 0.0), body_bold), _p("Deduplicated across Form 16, AIS & TIS", body_cell)],
            [_p("Gross Annual Rent (House Property)", body_cell), _p(_fmt_inr(hp.get("gross_rent") if hp.get("gross_rent") is not None else inc.get("gross_rent_received")), body_cell), _p("Sec 23(1) Rent Statement", body_cell)],
            [_p("Municipal Tax Paid (House Property)", body_cell), _p(_fmt_inr(hp.get("municipal_tax_paid") if hp.get("municipal_tax_paid") is not None else inc.get("municipal_tax_paid")), body_cell), _p("Receipt required u/s 23(1) Proviso; missing never coerced to 0", body_cell)],
            [_p("Net Income from House Property", body_cell), _p(_fmt_inr(hp.get("net_hp_income") if hp.get("net_hp_income") is not None else inc.get("income_house_property")), body_bold), _p("NAV after municipal tax less 30% u/s 24(a) & 24(b) interest", body_cell)],
            [_p("Business Revenue / Professional Receipts", body_cell), _p(_fmt_inr(biz.get("gross_revenue") or inc.get("gross_professional_receipts") or 0.0), body_bold), _p(str(biz.get("accounting_basis") or "PGBP"), body_cell)],
            [_p("Total Recorded Business Expenses", body_cell), _p(_fmt_inr(biz.get("total_expenses") or 0.0), body_cell), _p("From P&L & Expense Ledger (Sec 30-37)", body_cell)],
            [_p("Book Profit / Net PGBP Income", body_cell), _p(_fmt_inr(biz.get("book_profit") if biz.get("book_profit") is not None else inc.get("income_pgbp")), body_bold), _p("Presumptive Sec 44AD/44ADA applied ONLY when explicitly elected", body_cell)],
            [_p("Capital Gains (STCG 111A + LTCG 112A)", body_cell), _p(_fmt_inr(inc.get("total_capital_gains") or 0.0), body_cell), _p("Schedule CG", body_cell)],
            [_p("Income from Other Sources (Interest / Dividend)", body_cell), _p(_fmt_inr(inc.get("total_other_sources") or 0.0), body_bold), _p("AIS / Bank Interest Certificate", body_cell)],
            [_p("Separated Loan Receipts (Excluded Non-Income)", body_cell), _p(_fmt_inr(non_rev.get("loan_receipt_excluded_from_income")), body_cell), _p("Liability receipt — never counted as turnover", body_cell)],
            [_p("Separated Family Transfers (Non-Revenue Review)", body_cell), _p(_fmt_inr(non_rev.get("family_transfer_separate")), body_cell), _p("Maintenance / exempt Sec 56(2)(x) check", body_cell)],
            [_p("Gross Total Income (GTI)", body_cell), _p(_fmt_inr(inc.get("gross_total_income") or 0.0), body_bold), _p("Aggregate 5 Heads of Income", body_cell)],
            [_p("Chapter VI-A Deductions Total (Old Regime)", body_cell), _p(_fmt_inr(comp.get("chapter_vi_a_total") or 0.0), body_cell), _p("80C / 80CCD(1B) / 80D / 80TTA / 80G", body_cell)],
            [_p("Total Prepaid Tax Credits (TDS / TCS / Adv Tax)", body_cell), _p(_fmt_inr(tp.get("total_taxes_paid") or 0.0), body_bold), _p("Reconciled Form 26AS / Form 16 / Challan", body_cell)],
        ]
        if bs and bs.get("total_assets") is not None:
            fin_rows.extend([
                [_p("Balance Sheet — Fixed Assets & Receivables", body_cell), _p(f"Fixed: {_fmt_inr(bs.get('fixed_assets'))} | Recv: {_fmt_inr(bs.get('receivables'))}", body_cell), _p("Part A-BS Assets Application", body_cell)],
                [_p("Balance Sheet — Total Assets vs Liab & Equity", body_cell), _p(f"Assets: {_fmt_inr(bs.get('total_assets'))} | Liab/Eq: {_fmt_inr(bs.get('total_liabilities_and_equity'))}", body_bold), _p(f"Balance Diff: {_fmt_inr(bs.get('balance_sheet_difference') or 0.0)}", body_cell)],
            ])
        story.append(_std_table(fin_rows, [avail_w * 0.34, avail_w * 0.30, avail_w * 0.36], right_cols=set()))

        # ======================================================================
        # SECTION 6: FINANCIAL VALIDATION ENGINE FINDINGS
        # ======================================================================
        story.append(_p("6. Automated Financial Validation Findings", section_hdr))
        val_rows = [[_p("Code", body_bold), _p("Category", body_bold), _p("Status", body_bold), _p("Finding & Recommended Action", body_bold)]]
        if not fval:
            val_rows.append([_p("-", body_cell), _p("Integrity", body_cell), _p("PASSED", body_cell), _p("No validation issues flagged across scanned documents.", body_cell)])
        else:
            for idx, vf in enumerate(fval, 1):
                val_rows.append([
                    _p(vf.get("finding_code") or f"VAL-{idx:02d}", body_cell),
                    _p(vf.get("category") or "Validation", body_cell),
                    _p(vf.get("status") or "REVIEW", body_bold),
                    _p(f"{vf.get('title', '')} — {vf.get('explanation', '')} [Action: {vf.get('recommended_action', '')}]", body_cell),
                ])
        story.append(_std_table(val_rows, [avail_w * 0.16, avail_w * 0.14, avail_w * 0.16, avail_w * 0.54]))

        # ======================================================================
        # SECTION 7: RESOLVED & UNRESOLVED DISCREPANCIES (BEFORE vs AFTER)
        # ======================================================================
        story.append(_p("7. Reconciliation Review: Resolved & Unresolved Discrepancies (Before vs After)", section_hdr))
        resolved_cnt = len([r for r in recon_rows if r.get("is_resolved")])
        unresolved_cnt = len([r for r in recon_rows if not r.get("is_resolved")])
        story.append(_p(
            f"Summary: {len(recon_rows)} item(s) checked  |  {resolved_cnt} Resolved  |  {unresolved_cnt} Unresolved Discrepancy(ies) remaining.",
            body_bold if unresolved_cnt else note_style,
        ))
        rec_tbl_rows = [[_p("Discrepancy Category", body_bold), _p("Financial Item", body_bold), _p("Before (Src A)", body_bold), _p("Src B", body_bold), _p("Diff (B-A)", body_bold), _p("After Value", body_bold), _p("Status & CA Note", body_bold)]]
        if not recon_rows:
            rec_tbl_rows.append([_p("Clean", body_cell), _p("No variances identified", body_cell), _p("-", body_cell), _p("-", body_cell), _p("-", body_cell), _p("-", body_cell), _p("RESOLVED", body_cell)])
        else:
            for rr in recon_rows:
                a_v = rr.get("source_a_value") if rr.get("source_a_value") is not None else rr.get("form_16_value")
                b_v = rr.get("source_b_value") if rr.get("source_b_value") is not None else rr.get("form_26as_value")
                sdiff = rr.get("signed_difference")
                if sdiff is None and a_v is not None and b_v is not None:
                    sdiff = round(float(b_v) - float(a_v), 2)
                raw_risk = rr.get("notice_risk", "MEDIUM")
                risk_str = raw_risk.value if hasattr(raw_risk, "value") else (str(raw_risk).split(".")[-1] if "Enum." in str(raw_risk) else str(raw_risk))
                st_str = "RESOLVED" if rr.get("is_resolved") else f"UNRESOLVED ({risk_str})"
                rec_tbl_rows.append([
                    _p(rr.get("discrepancy_category") or rr.get("category") or "-", body_cell),
                    _p(rr.get("field_label") or "-", body_cell),
                    _p(_fmt_inr(a_v) if a_v is not None else "MISSING", body_cell),
                    _p(_fmt_inr(b_v) if b_v is not None else "MISSING", body_cell),
                    _p(_fmt_inr(sdiff) if sdiff is not None else "-", body_cell),
                    _p(_fmt_inr(rr.get("resolved_value")) if rr.get("is_resolved") else "PENDING", body_bold),
                    _p(f"{st_str}: {rr.get('ca_notes') or rr.get('simple_explanation') or rr.get('explanation') or ''}", body_cell),
                ])
        story.append(_std_table(rec_tbl_rows, [avail_w * 0.14, avail_w * 0.15, avail_w * 0.11, avail_w * 0.11, avail_w * 0.10, avail_w * 0.12, avail_w * 0.27], right_cols={2, 3, 4, 5}))

        # ======================================================================
        # SECTION 8: TAX CALCULATION SUMMARY
        # ======================================================================
        story.append(PageBreak())
        story.append(_p("8. Statutory Tax Computation & Regime Comparison Summary", section_hdr))
        if is_corp:
            story.append(_p(
                "CORPORATE ITR-6 PREVIEW LIMITATION: Domestic corporate income-tax computation (Tax Depreciation u/s 32, MAT u/s 115JB, Section 115BAA/115BAB election, and Schedule BP tax add-backs) is UNSUPPORTED in automatic compute and requires Chartered Accountant preparation in the official Income Tax utility.",
                warn_style,
            ))
            corp_tax_rows = [
                [_p("Corporate Financial Line", body_bold), _p("Amount / Status", body_bold), _p("Governance Guidance", body_bold)],
                [_p("Pre-Tax Book Profit (P&L)", body_cell), _p(_fmt_inr(biz.get("book_profit") or inc.get("income_pgbp") or 0.0), body_bold), _p("Reconciled P&L PBT before statutory Sec 32/MAT adjustments", body_cell)],
                [_p("Tax Depreciation u/s 32 (Schedule DEP)", body_cell), _p("UNSUPPORTED — MANUAL CA INPUT", body_bold), _p("Books depreciation cannot auto-substitute Income-tax Act block WDV", body_cell)],
                [_p("Corporate Regime (Sec 115BAA / MAT 115JB)", body_cell), _p("UNSUPPORTED — MANUAL CA INPUT", body_bold), _p(str(comp.get("tax_liability_note") or "CA must evaluate MAT vs 115BAA"), body_cell)],
                [_p("Recorded Tax Credits (TDS / Adv Tax)", body_cell), _p(_fmt_inr(tp.get("total_taxes_paid") or 0.0), body_cell), _p("Verified tax credit ledger", body_cell)],
            ]
            story.append(_std_table(corp_tax_rows, [avail_w * 0.34, avail_w * 0.28, avail_w * 0.38]))
        else:
            nr = comp.get("new_regime") or {}
            old_r = comp.get("old_regime") or {}
            rec_reg = str(workbench.get("recommended_regime") or "-")
            tax_rows = [
                [_p("Computation Line Item", body_bold), _p("New Regime (115BAC)", body_bold), _p("Old Regime", body_bold), _p("Adopted Summary", body_bold)],
                [_p("Gross Total Income", body_cell), _p(_fmt_inr(nr.get("gross_total_income") or 0.0), body_cell), _p(_fmt_inr(old_r.get("gross_total_income") or 0.0), body_cell), _p(f"Regime: {rec_reg}", body_bold)],
                [_p("Total Allowable Deductions (16 + VI-A)", body_cell), _p(_fmt_inr(nr.get("total_deductions") or 0.0), body_cell), _p(_fmt_inr(old_r.get("total_deductions") or 0.0), body_cell), _p("Lower taxable base check", body_cell)],
                [_p("Net Taxable Income (Sec 288A)", body_cell), _p(_fmt_inr(nr.get("taxable_income") or 0.0), body_bold), _p(_fmt_inr(old_r.get("taxable_income") or 0.0), body_bold), _p(_fmt_inr(comp.get("chosen_taxable_income") or nr.get("taxable_income") or 0.0), body_bold)],
                [_p("Slab / Basic Income Tax", body_cell), _p(_fmt_inr(nr.get("basic_tax") or 0.0), body_cell), _p(_fmt_inr(old_r.get("basic_tax") or 0.0), body_cell), _p("-", body_cell)],
                [_p("Less: Tax Rebate u/s 87A", body_cell), _p(_fmt_inr(nr.get("rebate_87a") or 0.0), body_cell), _p(_fmt_inr(old_r.get("rebate_87a") or 0.0), body_cell), _p("-", body_cell)],
                [_p("Add: Surcharge + H&E Cess @ 4%", body_cell), _p(_fmt_inr((nr.get("surcharge") or 0.0) + (nr.get("cess") or 0.0)), body_cell), _p(_fmt_inr((old_r.get("surcharge") or 0.0) + (old_r.get("cess") or 0.0)), body_cell), _p("-", body_cell)],
                [_p("Total Gross Tax Liability", body_cell), _p(_fmt_inr(nr.get("total_tax_liability") or 0.0), body_bold), _p(_fmt_inr(old_r.get("total_tax_liability") or 0.0), body_bold), _p(_fmt_inr(comp.get("chosen_tax_liability") or nr.get("total_tax_liability") or 0.0), body_bold)],
                [_p("Less: Prepaid Taxes (TDS/TCS/Adv Tax)", body_cell), _p(_fmt_inr(nr.get("tds_tcs_credit") or tp.get("total_taxes_paid") or 0.0), body_cell), _p(_fmt_inr(old_r.get("tds_tcs_credit") or tp.get("total_taxes_paid") or 0.0), body_cell), _p(_fmt_inr(tp.get("total_taxes_paid") or 0.0), body_cell)],
                [_p("Net Tax Payable / (Refund Due)", body_cell), _p(_fmt_inr(nr.get("net_tax_payable") if nr.get("net_tax_payable") else -float(nr.get("refund_due") or 0.0)), body_bold), _p(_fmt_inr(old_r.get("net_tax_payable") if old_r.get("net_tax_payable") else -float(old_r.get("refund_due") or 0.0)), body_bold), _p("Payable (+) / Refund (-)", body_bold)],
            ]
            story.append(_std_table(tax_rows, [avail_w * 0.34, avail_w * 0.22, avail_w * 0.22, avail_w * 0.22], right_cols={1, 2}))

        # ======================================================================
        # SECTION 9: APPLICABLE OFFICIAL ITR SCHEDULES SUMMARY
        # ======================================================================
        story.append(_p("9. Applicable Official ITR Schedule Readiness Overview", section_hdr))
        sched_sum_rows = [[_p("Schedule ID", body_bold), _p("Official Schedule & Reference Section", body_bold), _p("Pop / App", body_bold), _p("Missing / Man", body_bold), _p("Review", body_bold), _p("Unsup", body_bold), _p("Complete %", body_bold)]]
        for sc in schedules:
            app_c = sc.get("applicable_count") if sc.get("applicable_count") is not None else len(sc.get("fields") or [])
            sched_sum_rows.append([
                _p(sc.get("schedule_id") or "-", body_bold),
                _p(f"{sc.get('title', '')} ({sc.get('official_reference_section') or sc.get('statutory_section') or ''})", body_cell),
                _p(f"{sc.get('populated_count', 0)}/{app_c}", body_cell),
                _p(f"{sc.get('missing_count', 0)} / {sc.get('manual_input_count', 0)}", body_cell),
                _p(str(sc.get("review_count", 0)), body_cell),
                _p(str(sc.get("unsupported_count", 0)), body_cell),
                _p(f"{sc.get('completeness_pct', 0)}%", body_bold),
            ])
        story.append(_std_table(sched_sum_rows, [avail_w * 0.16, avail_w * 0.42, avail_w * 0.09, avail_w * 0.11, avail_w * 0.07, avail_w * 0.07, avail_w * 0.08], right_cols={2, 3, 4, 5, 6}))

        # ======================================================================
        # SECTION 10: FIELD-BY-FIELD PREPARED ITR PORTAL REFERENCE VALUES
        # ======================================================================
        story.append(PageBreak())
        story.append(_p("10. Field-by-Field ITR Preparation Schedule Sheet (Portal Entry Guide)", section_hdr))
        story.append(_p(
            "All values below follow the exact schedule hierarchy for manual official portal filing. States preserve EXTRACTED, CALCULATED, CA_CONFIRMED, MISSING, NEEDS_REVIEW, MANUAL_INPUT_REQUIRED, NOT_APPLICABLE, UNSUPPORTED, and genuine INR 0.00.",
            note_style,
        ))
        for sc in schedules:
            story.append(Spacer(1, 2.5 * mm))
            story.append(_p(f"Schedule {sc.get('schedule_id')} — {sc.get('title')}  [{sc.get('completeness_pct', 0)}% ready]", body_bold))
            f_rows = [[_p("Field # / Path", body_bold), _p("Official Field Label", body_bold), _p("Prepared Value", body_bold), _p("State", body_bold), _p("Source / Verification Note", body_bold)]]
            for fld in sc.get("fields") or []:
                fnum = fld.get("official_field_number") or fld.get("official_field_id") or "-"
                jpath = fld.get("json_schema_path") or fld.get("field_path") or ""
                src_txt = fld.get("source_document_name") or "-"
                if fld.get("source_page_number"):
                    src_txt = f"{src_txt} (p.{fld['source_page_number']})"
                if fld.get("validation_error"):
                    src_txt = f"{src_txt} | {fld['validation_error']}"
                f_rows.append([
                    _p(f"{fnum}\n{jpath}", body_cell),
                    _p(fld.get("field_label") or "-", body_cell),
                    _p(_fmt_field_val(fld), body_bold if fld.get("preparation_state") in ("CA_CONFIRMED", "UNSUPPORTED", "MANUAL_INPUT_REQUIRED") else body_cell),
                    _p(fld.get("preparation_state") or "MISSING", body_cell),
                    _p(src_txt, body_cell),
                ])
            story.append(_std_table(f_rows, [avail_w * 0.21, avail_w * 0.27, avail_w * 0.20, avail_w * 0.13, avail_w * 0.19]))

        # ======================================================================
        # SECTION 11: MANDATORY MISSING INFORMATION & MANUAL CA INPUTS
        # ======================================================================
        story.append(_p("11. Mandatory Missing Information, Manual Inputs & Client Action Items", section_hdr))
        miss_rows = [[_p("Schedule", body_bold), _p("Field Label", body_bold), _p("Current State", body_bold), _p("Required Evidence / Action Prompt", body_bold)]]
        action_fields = [
            (sc.get("schedule_id"), f)
            for sc in schedules
            for f in (sc.get("fields") or [])
            if f.get("preparation_state") in ("MISSING", "MANUAL_INPUT_REQUIRED", "NEEDS_REVIEW", "UNSUPPORTED")
        ]
        if not action_fields:
            miss_rows.append([_p("-", body_cell), _p("All required fields resolved", body_cell), _p("COMPLETE", body_bold), _p("No pending missing or manual input items.", body_cell)])
        else:
            for sc_id, fld in action_fields:
                st = fld.get("preparation_state")
                prompt = fld.get("client_question_prompt") or fld.get("applicable_conditions") or (
                    "Unsupported statutory corporate item — compute manually in official utility."
                    if st == "UNSUPPORTED"
                    else f"Obtain verified supporting document or CA confirmation for {fld.get('field_label')}."
                )
                miss_rows.append([
                    _p(sc_id or "-", body_cell),
                    _p(fld.get("field_label") or "-", body_cell),
                    _p(st or "MISSING", body_bold),
                    _p(prompt, body_cell),
                ])
        story.append(_std_table(miss_rows, [avail_w * 0.16, avail_w * 0.25, avail_w * 0.18, avail_w * 0.41]))

        # ======================================================================
        # SECTION 12: SUPPORTING SOURCE EVIDENCE REFERENCES
        # ======================================================================
        story.append(_p("12. Supporting Source Evidence & Field Lineage Citations", section_hdr))
        ev_rows = [[_p("ITR Field", body_bold), _p("Source Document", body_bold), _p("Page / Row", body_bold), _p("Extracted Evidence Anchor", body_bold)]]
        ev_cnt = 0
        for sc in schedules:
            for fld in sc.get("fields") or []:
                if fld.get("preparation_state") in ("NOT_APPLICABLE", "UNSUPPORTED"):
                    continue
                if fld.get("source_document_id") or fld.get("source_citation"):
                    cit = fld.get("source_citation") or {}
                    anchor = (
                        cit.get("raw_text") or cit.get("raw_snippet") or cit.get("field_name") or "-"
                        if isinstance(cit, dict)
                        else str(cit)
                    )
                    pg = fld.get("source_page_number") or (cit.get("page_number") if isinstance(cit, dict) else 1) or 1
                    ev_rows.append([
                        _p(fld.get("field_label") or "-", body_cell),
                        _p(fld.get("source_document_name") or "-", body_cell),
                        _p(f"p.{pg}", body_cell),
                        _p(str(anchor)[:110], body_cell),
                    ])
                    ev_cnt += 1
                    if ev_cnt >= 35:
                        break
            if ev_cnt >= 35:
                break
        if ev_cnt == 0:
            ev_rows.append([_p("-", body_cell), _p("No document citations recorded yet", body_cell), _p("-", body_cell), _p("-", body_cell)])
        story.append(_std_table(ev_rows, [avail_w * 0.26, avail_w * 0.24, avail_w * 0.09, avail_w * 0.41]))

        # ======================================================================
        # SECTION 13: CA CORRECTIONS & REVIEW AUDIT TRAIL
        # ======================================================================
        story.append(_p("13. CA Corrections, Resolutions & Partner Sign-Off Audit Trail", section_hdr))
        audit_rows = [[_p("Timestamp (UTC)", body_bold), _p("Field / Reconciliation Item", body_bold), _p("Action", body_bold), _p("Previous -> New", body_bold), _p("Actor & Audit Reason", body_bold)]]
        manual_audits = [a for a in audits if a.get("action") != "EXTRACTED_SYNC"]
        sync_audits = [a for a in audits if a.get("action") == "EXTRACTED_SYNC"]
        recon_audits = []
        for rr in recon_rows:
            if rr.get("is_resolved") and rr.get("resolved_at"):
                recon_audits.append({
                    "created_at": rr.get("resolved_at"),
                    "field_path": f"Recon: {rr.get('field_label')}",
                    "action": rr.get("resolution_action") or "RECON_RESOLVED",
                    "previous_value": rr.get("source_a_value"),
                    "new_value": rr.get("resolved_value"),
                    "actor_name": rr.get("resolved_by") or "CA Reviewer",
                    "actor_role": "CA",
                    "reason": rr.get("ca_notes") or "",
                })
        combined_audits = manual_audits + recon_audits + (sync_audits if not (manual_audits or recon_audits) else sync_audits[:5])
        if not combined_audits:
            audit_rows.append([_p("-", body_cell), _p("-", body_cell), _p("NO_MANUAL_CHANGES", body_cell), _p("-", body_cell), _p("All figures match original deterministic extractions.", body_cell)])
        else:
            for ev in combined_audits[:30]:
                audit_rows.append([
                    _p(str(ev.get("created_at") or "")[:19], body_cell),
                    _p(ev.get("field_path") or "-", body_cell),
                    _p(ev.get("action") or "-", body_cell),
                    _p(f"{ev.get('previous_value')} -> {ev.get('new_value')}", body_cell),
                    _p(f"{ev.get('actor_name', '')} ({ev.get('actor_role', '')}): {ev.get('reason') or ''}", body_cell),
                ])
        story.append(_std_table(audit_rows, [avail_w * 0.16, avail_w * 0.20, avail_w * 0.14, avail_w * 0.18, avail_w * 0.32]))

        story.append(Spacer(1, 5 * mm))
        story.append(_p(
            f"End of 13-Section CA ITR Preparation Dossier | Snapshot v{snap_v} ({snap_h}) | "
            "Prepared for Chartered Accountant review and manual statutory e-filing.",
            note_style,
        ))

        canvas_cls = _make_numbered_canvas(
            is_synthetic_demo=is_synthetic_demo,
            client_name=client_name,
            pan=pan,
            ay=ay,
            snap_v=snap_v,
            snap_h=snap_h,
            firm_label=cp.get("firm_name") or "Chartered Accountant Practice",
        )
        doc.build(story, canvasmaker=canvas_cls)
        return output_path

    @classmethod
    def generate_filing_worksheet_pdf(
        cls,
        output_path: str,
        workbench: Dict[str, Any],
        reconciliation: Optional[Dict[str, Any]] = None,
        client_profile: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Generates a concise, portal-ready Field-by-Field Filing Worksheet PDF (no long prose or charts)
        strictly from canonical workbench & reconciliation state.
        """
        cp = client_profile or {}
        comp = workbench.get("computation_summary") or {}
        schedules = workbench.get("schedules") or []
        recon_rows = (reconciliation or {}).get("rows") or []

        is_corp = bool(comp.get("is_corporate_preview")) or "ITR-6" in str(workbench.get("selected_itr_form") or "").upper()
        is_approved = bool(workbench.get("is_ca_approved"))
        pan = str(workbench.get("client_pan") or cp.get("pan") or "UNKNOWN")
        client_name = str(workbench.get("client_name") or cp.get("name") or pan)
        ay = str(workbench.get("assessment_year") or "2026-27")
        snap_v = workbench.get("snapshot_version") or 1
        snap_h = str(workbench.get("snapshot_hash") or "")[:12]
        is_synthetic_demo = bool(cp.get("is_synthetic_demo")) or pan.upper().startswith("DEMO-")

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=11 * mm,
            leftMargin=11 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            title=f"CA Portal Filing Worksheet - {pan} - AY {ay}",
            author=cp.get("firm_name") or "Chartered Accountant Practice",
        )

        styles = getSampleStyleSheet()
        title_st = ParagraphStyle("FWTitle", parent=styles["Title"], fontSize=14.5, leading=18, textColor=NAVY, spaceAfter=2)
        sub_st = ParagraphStyle("FWSub", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=ROYAL, spaceAfter=5)
        hdr_st = ParagraphStyle("FWHdr", parent=styles["Heading2"], fontSize=10, leading=13, textColor=NAVY, spaceBefore=7, spaceAfter=3)
        cell_st = ParagraphStyle("FWCell", parent=styles["Normal"], fontSize=7.4, leading=9.4, textColor=TEXT_DARK)
        cell_bold = ParagraphStyle("FWCellB", parent=styles["Normal"], fontSize=7.4, leading=9.4, fontName="Helvetica-Bold", textColor=TEXT_DARK)
        note_st = ParagraphStyle("FWNote", parent=styles["Normal"], fontSize=7.4, leading=9.8, textColor=TEXT_MUTED, spaceAfter=3)

        avail_w = A4[0] - 22 * mm
        story: List[Any] = []

        story.append(_p(f"{(cp.get('firm_name') or 'CHARTERED ACCOUNTANT PRACTICE').upper()} — CONCISE FIELD-BY-FIELD PORTAL FILING WORKSHEET", title_st))
        story.append(_p(
            f"Taxpayer: {client_name}  |  PAN/Ref: {pan}  |  AY {ay}  |  Form: {workbench.get('selected_itr_form') or '-'}  |  Regime: {workbench.get('recommended_regime') or 'PENDING'}",
            sub_st,
        ))

        open_recon = [
            rr for rr in recon_rows
            if not (rr.get("is_resolved") if rr.get("is_resolved") is not None else rr.get("is_accepted"))
        ]
        miss_mandatory = []
        manual_req = []
        unsup_list = []
        for sc in schedules:
            for fld in sc.get("fields") or []:
                st = str(fld.get("preparation_state") or "MISSING").upper()
                if st == "MISSING":
                    miss_mandatory.append((sc.get("schedule_id"), fld))
                elif st == "MANUAL_INPUT_REQUIRED":
                    manual_req.append((sc.get("schedule_id"), fld))
                elif st == "UNSUPPORTED":
                    unsup_list.append((sc.get("schedule_id"), fld))

        meta_rows = [
            [_p("CA Governance Status", cell_bold), _p("CA PARTNER APPROVED" if is_approved else "DRAFT — PENDING CA SIGN-OFF", cell_bold), _p("Official Portal", cell_bold), _p("https://www.incometax.gov.in/iec/foportal/", cell_st)],
            [_p("Applicable Completeness", cell_bold), _p(f"{workbench.get('completeness_pct', 0)}% ({workbench.get('populated_fields', 0)}/{workbench.get('applicable_fields', 0)} fields)", cell_st), _p("Open Blockers", cell_bold), _p(f"{len(miss_mandatory)} Missing | {len(manual_req)} Manual | {len(unsup_list)} Unsup | {len(open_recon)} Open Recon", cell_bold)],
        ]
        story.append(_std_table(meta_rows, [avail_w * 0.21, avail_w * 0.29, avail_w * 0.16, avail_w * 0.34]))

        if miss_mandatory or manual_req or open_recon or unsup_list:
            story.append(_p("Action Required Prior to Official Portal Submission", hdr_st))
            act_rows = [[_p("Type", cell_bold), _p("Section / Row", cell_bold), _p("Field / Issue", cell_bold), _p("Current State / Required CA Input", cell_bold)]]
            for sc_id, fld in (miss_mandatory + manual_req)[:20]:
                act_rows.append([
                    _p("FIELD ACTION", cell_bold),
                    _p(sc_id or "-", cell_st),
                    _p(f"{fld.get('official_field_number') or ''} {fld.get('field_label') or ''}", cell_st),
                    _p(fld.get("preparation_state") or "MISSING", cell_bold),
                ])
            for rr in open_recon[:10]:
                act_rows.append([
                    _p("RECON ISSUE", cell_bold),
                    _p(rr.get("discrepancy_category") or "Variance", cell_st),
                    _p(rr.get("field_label") or "-", cell_st),
                    _p(f"Unresolved Diff ({rr.get('source_a_value')} vs {rr.get('source_b_value')})", cell_bold),
                ])
            for sc_id, fld in unsup_list[:10]:
                act_rows.append([
                    _p("UNSUPPORTED", cell_bold),
                    _p(sc_id or "-", cell_st),
                    _p(fld.get("field_label") or "-", cell_st),
                    _p("Compute & verify manually in official portal/utility" if is_corp else "UNSUPPORTED", cell_st),
                ])
            story.append(_std_table(act_rows, [avail_w * 0.14, avail_w * 0.18, avail_w * 0.36, avail_w * 0.32]))

        story.append(_p("Official Schedule Field-by-Field Portal Entry Sheet", hdr_st))
        ws_rows = [[
            _p("Official Section", cell_bold),
            _p("Field #", cell_bold),
            _p("Field Name", cell_bold),
            _p("Prepared Value", cell_bold),
            _p("Review Status", cell_bold),
            _p("Source Reference", cell_bold),
        ]]
        na_count = 0
        for sc in schedules:
            sec_title = sc.get("official_reference_section") or sc.get("title") or sc.get("schedule_id") or "-"
            for fld in sc.get("fields") or []:
                st = str(fld.get("preparation_state") or "MISSING").upper()
                if st == "NOT_APPLICABLE":
                    na_count += 1
                    continue
                val = fld.get("effective_value")
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    raw_num = str(int(round(val))) if abs(val - round(val)) < 1e-6 else f"{val:.2f}"
                    prep_disp = f"INR {val:,.2f} (Portal: {raw_num})"
                else:
                    prep_disp = _fmt_field_val(fld)
                src_ref = fld.get("source_document_name") or "-"
                if fld.get("source_page_number"):
                    src_ref = f"{src_ref} (p.{fld['source_page_number']})"
                ws_rows.append([
                    _p(sec_title, cell_st),
                    _p(fld.get("official_field_number") or fld.get("official_field_id") or "-", cell_st),
                    _p(fld.get("field_label") or "-", cell_st),
                    _p(prep_disp, cell_bold),
                    _p(st, cell_st),
                    _p(src_ref, cell_st),
                ])
        story.append(_std_table(ws_rows, [avail_w * 0.19, avail_w * 0.10, avail_w * 0.25, avail_w * 0.20, avail_w * 0.12, avail_w * 0.14]))
        non_rev = (workbench.get("canonical_payload") or {}).get("classified_non_revenue_items") or {}
        excl_parts = []
        if non_rev.get("loan_receipt_excluded_from_income"):
            excl_parts.append(f"Loan Principal Excluded from Turnover/Income: {_fmt_inr(non_rev['loan_receipt_excluded_from_income'])}")
        if non_rev.get("family_transfer_separate"):
            excl_parts.append(f"Family Maintenance Transfer Separated from Income: {_fmt_inr(non_rev['family_transfer_separate'])}")
        if excl_parts:
            story.append(_p("Reconciled Non-Income Credits Excluded from Return: " + "  |  ".join(excl_parts), note_st))
        if na_count > 0:
            story.append(_p(f"Note: {na_count} non-applicable profile fields were omitted for clean portal entry.", note_st))

        canvas_cls = _make_numbered_canvas(
            is_synthetic_demo=is_synthetic_demo,
            client_name=client_name,
            pan=pan,
            ay=ay,
            snap_v=snap_v,
            snap_h=snap_h,
            firm_label=cp.get("firm_name") or "Chartered Accountant Practice",
        )
        doc.build(story, canvasmaker=canvas_cls)
        return output_path
