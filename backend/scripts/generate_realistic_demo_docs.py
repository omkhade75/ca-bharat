"""
Generates near-to-original official Indian tax & GST PDFs for:
1. Case 05: 05_consultant_property (Senior Consultant + 194J Form 16A + 194-IA Form 16B Property + 26AS + AIS + Capital Gains + Bank Statement)
2. Case 02 Shopkeeper GST Bills & GSTR-3B Summary (02_shopkeeper/gst_bills/*.pdf)

Preserves all existing 01_salary..04_student QA files untouched so regression suites remain 100% deterministic.
"""

import json
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


BASE_DIR = Path(__file__).resolve().parents[2] / "demo_data" / "CA_Bharat_AI_Demo_Data"
NAVY = colors.HexColor("#0F172A")
SLATE_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
BLUE_HDR = colors.HexColor("#1E3A8A")
AMBER_BG = colors.HexColor("#FEF3C7")


def _build_pdf(out_path: Path, elements: list):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    doc.build(elements)


def _table(rows, col_widths, header_bg=NAVY):
    styles = getSampleStyleSheet()
    hdr_p = ParagraphStyle("TH", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.0, leading=10, textColor=colors.white)
    cel_p = ParagraphStyle("TD", parent=styles["Normal"], fontName="Helvetica", fontSize=8.0, leading=10, textColor=NAVY)
    wrapped_rows = []
    for r_idx, row in enumerate(rows):
        st = hdr_p if r_idx == 0 else cel_p
        wrapped_rows.append([Paragraph(str(c), st) if not isinstance(c, Paragraph) else c for c in row])
    t = Table(wrapped_rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_BG]),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return t


def generate_case_05():
    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("T", parent=styles["Heading2"], fontSize=12.5, textColor=NAVY, spaceAfter=4)
    sub_st = ParagraphStyle("S", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), spaceAfter=8)
    body_st = ParagraphStyle("B", parent=styles["Normal"], fontSize=9, leading=13, textColor=NAVY, spaceAfter=4)

    c5_dir = BASE_DIR / "05_consultant_property"
    up_dir = c5_dir / "upload_first"
    up_dir.mkdir(parents=True, exist_ok=True)

    profile = {
        "id": "05_consultant_property",
        "name": "Arjun Kulkarni",
        "taxpayer_type": "resident individual",
        "taxpayer_id": "DEMO-05",
        "assessment_year": "2026-27",
        "financial_year": "2025-26",
        "synthetic": True,
        "candidate_itr": "ITR-3 candidate",
        "occupation": "Independent Cloud Architect & Consultant (Sec 44ADA) + Capital Gains & Property Sale",
        "age": 38,
        "income_sources": ["profession", "capital_gains", "house_property", "interest"],
        "regime_preference": "new",
        "address": "Baner Road, Pune, Maharashtra",
        "bank_account": "DEMO-ACCOUNT-05",
        "consent": "synthetic testing only",
    }
    (c5_dir / "profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")

    # 1. Form 16A (TRACES Non-Salary Sec 194J Certificate)
    _build_pdf(
        up_dir / "form16a_consulting.pdf",
        [
            Paragraph("TRACES GOVERNMENT OF INDIA — FORM NO. 16A", title_st),
            Paragraph("Certificate under section 203 of the Income-tax Act, 1961 for Tax Deducted at Source (Non-Salary)", sub_st),
            _table(
                [
                    ["Certificate No: TRF16A992814", "Assessment Year: 2026-27"],
                    ["Name of Deductor: VERTEX CLOUD SYSTEMS PVT LTD", "TAN of the Deductor: BLRV04412D"],
                    ["PAN of the Deductee: DEMO-05", "Name of Deductee: Arjun Kulkarni"],
                ],
                [95 * mm, 85 * mm],
            ),
            Spacer(1, 5 * mm),
            Paragraph("Summary of Payment & TDS u/s 194J (Fees for Technical Services)", body_st),
            _table(
                [
                    ["Quarter", "Section", "Amount Paid / Credited (Rs.)", "Tax Deducted (Rs.)", "Tax Deposited (Rs.)"],
                    ["Q1", "194J", "350000.00", "35000.00", "35000.00"],
                    ["Q2", "194J", "350000.00", "35000.00", "35000.00"],
                    ["Q3", "194J", "350000.00", "35000.00", "35000.00"],
                    ["Q4", "194J", "350000.00", "35000.00", "35000.00"],
                    ["Total", "194J", "1400000.00", "140000.00", "140000.00"],
                ],
                [24 * mm, 24 * mm, 46 * mm, 43 * mm, 43 * mm],
            ),
            Spacer(1, 4 * mm),
            Paragraph("Total TDS deducted: Rs. 1,40,000.00", body_st),
        ],
    )

    # 2. Form 16B (Sec 194-IA Immovable Property TDS Certificate)
    _build_pdf(
        up_dir / "form16b_property_tds.pdf",
        [
            Paragraph("TRACES — FORM NO. 16B (SECTION 194-IA)", title_st),
            Paragraph("Certificate under section 203AA of the Income-tax Act, 1961 for TDS on Sale of Immovable Property", sub_st),
            _table(
                [
                    ["Acknowledgement No: 20251941289412", "Assessment Year: 2026-27"],
                    ["PAN of the Transferee (Buyer): AGTPB7741K", "PAN of the Transferor (Seller): DEMO-05"],
                    ["Name of Transferor: Arjun Kulkarni", "Section: 194-IA (1% Immovable Property TDS)"],
                ],
                [92 * mm, 88 * mm],
            ),
            Spacer(1, 5 * mm),
            Paragraph("Total Value of Consideration: Rs. 58,00,000.00", body_st),
            Paragraph("Total TDS deducted: Rs. 58,000.00", body_st),
            _table(
                [
                    ["Quarter", "Section", "Property Sale Consideration", "Tax Deducted", "Tax Deposited"],
                    ["Q3", "194-IA", "5800000.00", "58000.00", "58000.00"],
                ],
                [24 * mm, 26 * mm, 50 * mm, 40 * mm, 40 * mm],
            ),
        ],
    )

    # 3. Form 26AS (TRACES Part I + II + VI)
    _build_pdf(
        up_dir / "form26as.pdf",
        [
            Paragraph("FORM 26AS — ANNUAL TAX STATEMENT (TRACES)", title_st),
            Paragraph("Under Section 203AA of the Income-tax Act, 1961 | Permanent Account Number (PAN): DEMO-05 | Assessment Year: 2026-27", sub_st),
            Paragraph("Name of Assessee: Arjun Kulkarni", body_st),
            Spacer(1, 3 * mm),
            Paragraph("PART I & II — Details of Tax Deducted at Source", body_st),
            _table(
                [
                    ["Name of Deductor", "TAN", "Section", "Amount Credited", "Tax Deducted", "Tax Deposited", "Status"],
                    ["VERTEX CLOUD SYSTEMS PVT LTD", "BLRV04412D", "194J", "1400000.00", "140000.00", "140000.00", "MATCHED"],
                    ["ICICI BANK LTD (FD INTEREST)", "MUMI09128B", "194A", "54000.00", "5400.00", "5400.00", "MATCHED"],
                ],
                [52 * mm, 24 * mm, 16 * mm, 26 * mm, 22 * mm, 22 * mm, 18 * mm],
            ),
            Spacer(1, 5 * mm),
            Paragraph("PART IV — Details of Advance Tax Paid (Challan 280)", body_st),
            _table(
                [
                    ["Major Head", "Minor Head", "BSR Code", "Challan Serial", "Deposit Date", "Tax Paid (Rs.)"],
                    ["0021", "100 (Advance Tax)", "0510022", "18421", "15-Dec-2025", "45000.00"],
                ],
                [24 * mm, 34 * mm, 26 * mm, 28 * mm, 34 * mm, 34 * mm],
            ),
        ],
    )

    # 4. AIS / TIS Statement
    _build_pdf(
        up_dir / "ais.pdf",
        [
            Paragraph("INCOME TAX DEPARTMENT — ANNUAL INFORMATION STATEMENT (AIS)", title_st),
            Paragraph("PAN: DEMO-05 | Name of Assessee: Arjun Kulkarni | Financial Year: 2025-26 | Assessment Year: 2026-27", sub_st),
            _table(
                [
                    ["Info Code", "Description / Source Entity", "Reported Amount (Rs.)", "TDS (Rs.)"],
                    ["TDS-194J", "Fees for technical services - VERTEX CLOUD SYSTEMS PVT LTD", "1400000.00", "140000.00"],
                    ["INT-SAV", "Interest from savings bank account - HDFC BANK LTD", "24800.00", "0.00"],
                    ["INT-FD", "Time deposit interest - ICICI BANK LTD", "54000.00", "5400.00"],
                    ["DIV-001", "Dividend on listed equities - INFOSYS / TCS", "18200.00", "1820.00"],
                    ["SFT-017", "Long Term Capital Gain on Equity MF - ZERODHA", "215000.00", "0.00"],
                ],
                [26 * mm, 88 * mm, 36 * mm, 30 * mm],
            ),
        ],
    )

    # 5. Broker Capital Gains Statement
    _build_pdf(
        up_dir / "broker_capital_gains.pdf",
        [
            Paragraph("ZERODHA BROKING LTD — REALIZED TAX P&L & CAPITAL GAINS STATEMENT", title_st),
            Paragraph("Broker Name: Zerodha | Client PAN: DEMO-05 | Financial Year: 2025-26 | Equity & Mutual Funds", sub_st),
            _table(
                [
                    ["Asset Class / Summary Metric", "Sec Reference", "Amount (INR)"],
                    ["Gross Sale Proceeds / Total Sale Value", "Contract Notes", "14,50,000.00"],
                    ["Cost of Acquisition / Total Buy Value", "FIFO Verified", "11,66,500.00"],
                    ["Short-Term Capital Gain (STCG u/s 111A)", "Sec 111A @ 20%", "68,500.00"],
                    ["Long-Term Capital Gain (LTCG u/s 112A)", "Sec 112A @ 12.5%", "2,15,000.00"],
                    ["Total Dividend Income Credited", "AIS / Bank", "18,200.00"],
                ],
                [82 * mm, 46 * mm, 52 * mm],
            ),
        ],
    )

    # 6. Bank Statement
    _build_pdf(
        up_dir / "bank_statement.pdf",
        [
            Paragraph("HDFC BANK LTD — ANNUAL STATEMENT OF ACCOUNT", title_st),
            Paragraph("Bank Name: HDFC Bank | IFSC: HDFC0000104 | Account Number: XXXXXXXX9045 | FY 2025-26", sub_st),
            _table(
                [
                    ["Summary Particular", "Amount (INR)"],
                    ["Total Credits (Consultancy + Redemption + Interest)", "17,45,000.00"],
                    ["UPI / NEFT / IMPS Credits", "16,66,200.00"],
                    ["Total Cash Deposits", "0.00"],
                    ["Savings Bank Interest Credited", "24,800.00"],
                    ["Term Deposit Interest (Gross)", "54,000.00"],
                    ["Closing Balance as on 31-Mar-2026", "11,45,000.00"],
                ],
                [120 * mm, 60 * mm],
            ),
        ],
    )


def generate_shopkeeper_gst_bills():
    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("TG", parent=styles["Heading2"], fontSize=12, textColor=NAVY, spaceAfter=4)
    sub_st = ParagraphStyle("SG", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), spaceAfter=8)
    body_st = ParagraphStyle("BG", parent=styles["Normal"], fontSize=9, leading=13, textColor=NAVY, spaceAfter=4)

    gst_dir = BASE_DIR / "02_shopkeeper" / "gst_bills"
    gst_dir.mkdir(parents=True, exist_ok=True)

    # 1. Vendor GST Purchase Bill (Inventory ITC Eligible)
    _build_pdf(
        gst_dir / "gst_purchase_bill_wholesale.pdf",
        [
            Paragraph("TAX INVOICE — PURCHASE BILL (ORIGINAL FOR RECIPIENT)", title_st),
            Paragraph("Supplier Name: Shree Mahalaxmi FMCG Distributors | Supplier GSTIN: 27AAHCM1182F1Z9", sub_st),
            Paragraph("Buyer Name: Amit Patil Retail Grocery | Buyer GSTIN: 27AABCP4412D1Z5 | Invoice No: INV-MH-2026-0842 | Invoice Date: 14-Jan-2026", body_st),
            Spacer(1, 3 * mm),
            _table(
                [
                    ["Description (Wholesale FMCG Goods)", "HSN/SAC Code", "Taxable Value (INR)", "CGST 9%", "SGST 9%", "Total (INR)"],
                    ["Packaged Grocery & Edible Oils Stock", "1509", "3,40,000.00", "30,600.00", "30,600.00", "4,01,200.00"],
                ],
                [56 * mm, 24 * mm, 32 * mm, 22 * mm, 22 * mm, 24 * mm],
            ),
            Spacer(1, 4 * mm),
            Paragraph("Sub-Total Before Tax: Rs. 3,40,000.00 | CGST @ 9%: Rs. 30,600.00 | SGST @ 9%: Rs. 30,600.00", body_st),
            Paragraph("Grand Total: Rs. 4,01,200.00 | Eligible ITC: Rs. 61,200.00 | Payment Mode: NEFT", body_st),
        ],
    )

    # 2. Outward GST Sales Invoice (B2B Digital Receipt)
    _build_pdf(
        gst_dir / "gst_sales_invoice_b2b.pdf",
        [
            Paragraph("TAX INVOICE — B2B OUTWARD SALES INVOICE", title_st),
            Paragraph("Supplier Name: Amit Patil Retail Grocery | Supplier GSTIN: 27AABCP4412D1Z5", sub_st),
            Paragraph("Billed To: Sahyadri Mart Pvt Ltd | Buyer GSTIN: 27AAACS9981E1Z2 | Invoice No: AP-SAL-2026-119 | Invoice Date: 22-Feb-2026", body_st),
            Spacer(1, 3 * mm),
            _table(
                [
                    ["Item Description", "HSN/SAC Code", "Taxable Value", "CGST 2.5%", "SGST 2.5%", "Total"],
                    ["Bulk Rice, Pulses & Sugar Supply", "1006", "1,85,000.00", "4,625.00", "4,625.00", "1,94,250.00"],
                ],
                [56 * mm, 24 * mm, 32 * mm, 22 * mm, 22 * mm, 24 * mm],
            ),
            Spacer(1, 4 * mm),
            Paragraph("Total Taxable Value: Rs. 1,85,000.00 | CGST @ 2.5%: Rs. 4,625.00 | SGST @ 2.5%: Rs. 4,625.00", body_st),
            Paragraph("Grand Total: Rs. 1,94,250.00 | Payment Mode: UPI / NEFT (6% Sec 44AD Digital Qualifying)", body_st),
        ],
    )

    # 3. Freight / Transport Expense Bill Paid in Cash > Rs 10,000 (triggers Sec 40A(3) alert!)
    _build_pdf(
        gst_dir / "gst_expense_freight_bill.pdf",
        [
            Paragraph("TAX INVOICE — TRANSPORT & FREIGHT EXPENSE BILL", title_st),
            Paragraph("Vendor Name: Konkan Cargo & Logistics | Supplier GSTIN: 27AABCK5520L1Z3", sub_st),
            Paragraph("Recipient Name: Amit Patil Retail Grocery | Buyer GSTIN: 27AABCP4412D1Z5 | Bill No: FR-9921 | Bill Date: 08-Mar-2026", body_st),
            Spacer(1, 3 * mm),
            _table(
                [
                    ["Service Description", "HSN/SAC Code", "Taxable Value", "CGST 6%", "SGST 6%", "Grand Total"],
                    ["Goods Freight & Cartage Delivery", "9965", "12,946.43", "776.79", "776.79", "14,500.00"],
                ],
                [56 * mm, 24 * mm, 32 * mm, 22 * mm, 22 * mm, 24 * mm],
            ),
            Spacer(1, 4 * mm),
            Paragraph("Total Taxable Value: Rs. 12,946.43 | CGST: Rs. 776.79 | SGST: Rs. 776.79 | Grand Total: Rs. 14,500.00", body_st),
            Paragraph("Payment Mode: CASH (Counter Cash Paid)", body_st),
        ],
    )

    # 4. GSTR-3B Annualized Summary
    _build_pdf(
        gst_dir / "gstr3b_summary.pdf",
        [
            Paragraph("FORM GSTR-3B — ANNUALIZED GST RETURN SUMMARY", title_st),
            Paragraph("Legal Name: Amit Patil Retail Grocery | GSTIN: 27AABCP4412D1Z5 | Return Period: FY 2025-26 (Apr-Mar)", sub_st),
            _table(
                [
                    ["GSTR-3B Section 3.1 / 4 Table", "Taxable Value (INR)", "CGST Paid", "SGST Paid", "Total ITC Claimed"],
                    ["3.1(a) Outward Taxable Supplies", "42,00,000.00", "1,26,000.00", "1,26,000.00", "1,82,400.00"],
                ],
                [56 * mm, 34 * mm, 28 * mm, 28 * mm, 34 * mm],
            ),
            Spacer(1, 4 * mm),
            Paragraph("Total Taxable Turnover: Rs. 42,00,000.00 | CGST Paid: Rs. 1,26,000.00 | SGST Paid: Rs. 1,26,000.00 | Total ITC Claimed: Rs. 1,82,400.00", body_st),
        ],
    )


def update_manifest():
    manifest_path = BASE_DIR / "manifest.json"
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing_files = {e.get("file") for e in entries}

    additions = [
        {"case": "02_shopkeeper", "file": "02_shopkeeper/gst_bills/gst_purchase_bill_wholesale.pdf", "phase": "gst_sample", "document_type": "GST Vendor Purchase Bill (Input Tax Credit)"},
        {"case": "02_shopkeeper", "file": "02_shopkeeper/gst_bills/gst_sales_invoice_b2b.pdf", "phase": "gst_sample", "document_type": "GST Outward B2B Sales Invoice"},
        {"case": "02_shopkeeper", "file": "02_shopkeeper/gst_bills/gst_expense_freight_bill.pdf", "phase": "gst_sample", "document_type": "GST Freight Expense Bill (Cash > 10k Check)"},
        {"case": "02_shopkeeper", "file": "02_shopkeeper/gst_bills/gstr3b_summary.pdf", "phase": "gst_sample", "document_type": "GSTR-3B Consolidated Turnover & ITC Summary"},
        {"case": "05_consultant_property", "file": "05_consultant_property/upload_first/form16a_consulting.pdf", "phase": "initial", "document_type": "Form 16A (Sec 194J Technical Consultancy TDS)"},
        {"case": "05_consultant_property", "file": "05_consultant_property/upload_first/form16b_property_tds.pdf", "phase": "initial", "document_type": "Form 16B (Sec 194-IA Property Sale TDS)"},
        {"case": "05_consultant_property", "file": "05_consultant_property/upload_first/form26as.pdf", "phase": "initial", "document_type": "Form 26AS (TRACES Part I/II/IV)"},
        {"case": "05_consultant_property", "file": "05_consultant_property/upload_first/ais.pdf", "phase": "initial", "document_type": "AIS Annual Information Statement"},
        {"case": "05_consultant_property", "file": "05_consultant_property/upload_first/broker_capital_gains.pdf", "phase": "initial", "document_type": "Broker Realized Capital Gains Statement"},
        {"case": "05_consultant_property", "file": "05_consultant_property/upload_first/bank_statement.pdf", "phase": "initial", "document_type": "Bank Account Passbook Summary"},
    ]
    for item in additions:
        if item["file"] not in existing_files:
            entries.append(item)
    manifest_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    print(f"Updated manifest.json -> {len(entries)} entries total.")


if __name__ == "__main__":
    generate_case_05()
    generate_shopkeeper_gst_bills()
    update_manifest()
    print("Generated Case 05 and Shopkeeper GST Bill PDFs successfully.")
