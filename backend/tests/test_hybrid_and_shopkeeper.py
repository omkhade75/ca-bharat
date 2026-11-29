"""
Integration & Unit Tests for 2-Layer Extraction (Layer 1 LLM/Layout + Layer 2 Python Hallucination Guard)
and Kirana Store / Shopkeeper (Sec 44AD) End-to-End Flow.
"""

import io
import os
import sys
import fitz
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))
from auth_helper import authenticate_test_client

from app.main import app
from app.parsers.hybrid_extractor import HybridTwoLayerExtractor

client = TestClient(app)


def _pdf_from_lines(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 55
    for line in lines:
        page.insert_text((45, y), line, fontsize=10)
        y += 20
    raw = doc.tobytes()
    doc.close()
    return raw


def test_layer2_python_verifier_blocks_hallucinated_llm_fields(monkeypatch):
    """Layer 2 Python cross-check must detect and isolate any LLM hallucination not present in PDF text."""
    pdf_bytes = _pdf_from_lines([
        "SHARMA KIRANA & GENERAL STORE",
        "Total Turnover: Rs. 24,00,000.00",
        "Digital / UPI Receipts: Rs. 15,00,000.00",
        "Cash Receipts: Rs. 9,00,000.00",
        "Net Profit: Rs. 1,92,000.00",
        "Closing Stock: Rs. 4,20,000.00",
    ])
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pages = [(1, doc[0].get_text("text"))]

    fake_llm_output = {
        "business_name": "SHARMA KIRANA & GENERAL STORE",
        "gstin": "27AABCS9999K1Z1",       # Hallucinated GSTIN not in PDF!
        "sundry_debtors": 999999.0,       # Hallucinated figure not in PDF!
        "closing_stock": 420000.0,        # Actually present in PDF text
    }

    python_extracted = HybridTwoLayerExtractor._layer1_python_layout("BUSINESS_RECORD", pages[0][1])
    verified, citations, score = HybridTwoLayerExtractor.cross_verify_extraction(
        category="BUSINESS_RECORD",
        extracted_data=python_extracted,
        pages_text=pages,
        pdf_doc=doc,
        filename="Kirana_Sales.pdf",
        layer1_source="MOCK_LLM_TEST",
        llm_candidate=fake_llm_output,
    )
    doc.close()

    # Ungrounded hallucinated LLM fields MUST NOT leak into verified_data
    assert "gstin" not in verified
    assert "sundry_debtors" not in verified
    # Grounded fields ARE retained with coordinates
    assert verified["closing_stock"] == 420000.0
    assert verified["gross_turnover"] == 2400000.0
    assert verified["digital_upi_receipts"] == 1500000.0
    assert verified["cash_receipts"] == 900000.0

    l2 = verified["_layer2_verification"]
    assert l2["hallucination_blocked"] == 2
    flagged_keys = {f["field_key"] for f in l2["hallucination_flags"]}
    assert flagged_keys == {"gstin", "sundry_debtors"}
    assert any(c.field_name == "gross_turnover" for c in citations)
    assert score > 0.8


def test_kirana_shopkeeper_end_to_end_extraction_reconciliation_and_itr4():
    """Tests Shopkeeper / Kirana Store Sec 44AD end-to-end backend flow without Form 16."""
    headers = authenticate_test_client(client)
    client_id = "client-kirana-01"
    pan = "ABCPK7711M"
    case_id = "case-kirana-ay2526"

    res_cli = client.post(
        "/api/clients",
        json={
            "id": client_id,
            "pan": pan,
            "name": "Ramesh Kirana Store",
            "legal_type": "INDIVIDUAL",
            "occupation_profile": "SHOPKEEPER_RETAIL",
            "category": "Individual - Retail Shopkeeper / Kirana Store (Sec 44AD)",
            "recommended_itr": "ITR-4 (Sugam)",
            "email": "ramesh.kirana@example.com",
            "mobile": "+91 98222 33445",
        },
        headers=headers,
    )
    assert res_cli.status_code == 200

    # 1. Sales & UPI Register + Closing Stock / Debtors / Creditors / Cash-in-Hand (BUSINESS_RECORD)
    sales_pdf = _pdf_from_lines([
        "RAMESH KIRANA & PROVISION STORE",
        "Shop Name: Ramesh Kirana Store",
        "GSTIN: 27ABCPK7711M1Z5",
        "Total Turnover: Rs. 42,00,000.00",
        "Digital / UPI Receipts: Rs. 25,00,000.00",
        "Cash Receipts: Rs. 17,00,000.00",
        "Net Profit: Rs. 3,10,000.00",
        "Closing Stock: Rs. 6,50,000.00",
        "Sundry Debtors: Rs. 85,000.00",
        "Sundry Creditors: Rs. 1,45,000.00",
        "Cash-in-Hand: Rs. 62,000.00",
    ])
    # 2. GSTR-3B Annual Summary (GST_RETURN)
    gst_pdf = _pdf_from_lines([
        "GSTR-3B ANNUAL CONSOLIDATED RETURN",
        "GSTIN: 27ABCPK7711M1Z5",
        "Legal Name: Ramesh Kirana Store",
        "Return Period: FY 2024-25",
        "Total Taxable Turnover: Rs. 42,00,000.00",
        "CGST Paid: Rs. 92,000.00",
        "SGST Paid: Rs. 92,000.00",
    ])
    # 3. Current + Savings Bank Statement (BANK_STATEMENT)
    bank_pdf = _pdf_from_lines([
        "STATE BANK OF INDIA STATEMENT",
        "Bank Name: State Bank of India",
        "IFSC Code: SBIN0000300",
        "Total Credits: Rs. 42,00,000.00",
        "UPI Credits: Rs. 25,00,000.00",
        "Savings Bank Interest: Rs. 14,500.00",
    ])

    uploaded_ids = []
    for fname, cat, content in [
        ("Kirana_Sales_Register.pdf", "BUSINESS_RECORD", sales_pdf),
        ("Kirana_GSTR3B_Summary.pdf", "GST_RETURN", gst_pdf),
        ("Kirana_SBI_Bank_Statement.pdf", "BANK_STATEMENT", bank_pdf),
    ]:
        up = client.post(
            "/api/documents/upload",
            data={"client_id": client_id, "case_id": case_id, "category": cat, "assessment_year": "AY 2025-26"},
            files={"file": (fname, io.BytesIO(content), "application/pdf")},
            headers=headers,
        )
        assert up.status_code == 200
        d = up.json()
        assert d["processing_status"] == "PARSED"
        assert d["extraction_supported"] is True
        assert "_layer2_verification" in d["extracted_data"]
        uploaded_ids.append(d["id"])
        # Mark VERIFIED by CA
        vr = client.patch(
            f"/api/documents/{d['id']}/status",
            json={"ca_review_status": "VERIFIED", "review_notes": "Verified retail records"},
            headers=headers,
        )
        assert vr.status_code == 200

    # Reconcile retail turnover & 44AD minimum profit (no Form 16 needed!)
    rec = client.post(
        f"/api/reconcile/client/{client_id}/run",
        json={"case_id": case_id, "assessment_year": "2025-26"},
        headers=headers,
    )
    assert rec.status_code == 200
    matrix = rec.json()
    row_ids = {r["id"] for r in matrix["rows"]}
    assert "row-business-turnover" in row_ids
    assert "row-44ad-profit" in row_ids
    # 25L * 6% + 17L * 8% = 150,000 + 136,000 = 286,000 <= declared 310,000 -> MATCHED
    row_44ad = next(r for r in matrix["rows"] if r["id"] == "row-44ad-profit")
    assert row_44ad["match_status"] == "MATCHED"
    assert matrix["all_reconciled"] is True

    # ITR Selection MUST select ITR-4 (Sugam) for 44AD Kirana store
    itr = client.get(f"/api/itr/client/{client_id}?case_id={case_id}", headers=headers)
    assert itr.status_code == 200
    assert itr.json()["form_code"] == "ITR-4"

    # Tax Calculator computes GTI = 310,000 profit + 14,500 interest = 324,500 (New Regime 0 tax due to 87A rebate)
    calc = client.post(
        f"/api/calculate/client/{client_id}/tax",
        json={"case_id": case_id, "assessment_year": "2025-26"},
        headers=headers,
    )
    assert calc.status_code == 200
    calc_json = calc.json()
    assert calc_json["validation_status"] == "READY"
    assert calc_json["income_summary"]["income_pgbp"] == 310000.0
    assert calc_json["income_summary"]["gross_total_income"] == 324500.0
    assert calc_json["new_regime"]["total_tax_liability"] == 0.0

    # Cleanup
    for did in uploaded_ids:
        client.delete(f"/api/documents/{did}", headers=headers)
