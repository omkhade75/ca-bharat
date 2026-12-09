"""
Document Collection, Document Vault & Deterministic Extraction API Routes (Step 05 & Step 06)
Governed by ICAI Documentation Standards & DPDP Act, 2023.
Zero-LLM Deterministic Architecture.

Security:
All document APIs enforce strict Bearer token authentication, RBAC role checks,
and client/case ownership verification — including legacy PAN endpoints.
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query, Response
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from ..db.session import get_db
from ..db.repository import TaxpayerRepository
from ..db.models import DBTaxCase, DBUploadedDocument
from ..models.document_models import (
    DocumentRecord,
    DocumentCategoryEnum,
    DocumentProcessingStatusEnum,
    CAReviewStatusEnum,
    DocumentStatusUpdateRequest,
    MissingDocRequestPayload,
    MissingDocDraftNotice,
    FieldCorrectionRequest,
    FieldVerifyRequest,
    BatchExtractRequest,
)
from ..services.case_manager import case_manager
from ..parsers.form16_parser import Form16Parser
from ..parsers.form26as_parser import Form26ASParser
from ..parsers.ais_tis_parser import AISTISParser
from ..parsers.hybrid_extractor import HybridTwoLayerExtractor
from ..parsers.doc_classifier import classify_document_content
from ..parsers.evidence_builder import build_evidence_from_citations, stamp_document_id_on_evidence
from ..parsers.gst_bill_extractor import GstBillClassifierExtractor, detect_document_classification
from ..parsers.real_world_parsers import (
    parse_broker_capital_gains_file,
    parse_challan_280_pdf,
    parse_portal_ais_json,
)
from ..parsers.phase11_entity_parsers import (
    detect_phase11_document_subtype,
    parse_vda_crypto_file,
    parse_donation_80g_receipt,
    parse_partnership_deed_or_remuneration,
    parse_corporate_mat_29b,
    parse_trust_10b_10bb_or_receipt,
)
from ..parsers.structured_doc_extractor import StructuredDocumentExtractor, sanitize_excel_formula_injection
from ..services.tenant_resolver import resolve_authorized_client
from ..services.storage_service import (
    PrivateStorageService,
    StorageIntegrityError,
    get_firm_retention_policy,
    get_storage_root,
    sanitize_filename,
    secure_delete_file,
)
from .auth_context import (
    ActorContext,
    require_authenticated_actor,
    assert_client_case_access,
)

router = APIRouter(prefix="/api/documents", tags=["Document Vault & Extraction"])

# Maximum file size: 25 MB
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".csv", ".xlsx", ".json", ".png", ".jpg", ".jpeg"}

SUPPORTED_ENGINE_NAMES = {
    "DETERMINISTIC_PDF",
    "DETERMINISTIC_CSV",
    "DETERMINISTIC_XLSX",
    "DETERMINISTIC_JSON",
    "DETERMINISTIC_OCR",
}

# Categories backed by verified deterministic PDF parsers
SUPPORTED_DETERMINISTIC_CATEGORIES = {
    DocumentCategoryEnum.FORM_16.value,
    DocumentCategoryEnum.FORM_26AS.value,
    DocumentCategoryEnum.AIS.value,
    DocumentCategoryEnum.TIS.value,
    "AIS_TIS",
}

# Business / banking / asset categories handled by Layer 1 (LLM / Python Layout) + Layer 2 Python Cross-Check
HYBRID_SUPPORTING_CATEGORIES = {
    DocumentCategoryEnum.BUSINESS_RECORD.value,
    DocumentCategoryEnum.GST_RETURN.value,
    DocumentCategoryEnum.BANK_STATEMENT.value,
    DocumentCategoryEnum.CAPITAL_GAINS_STATEMENT.value,
    DocumentCategoryEnum.PROPERTY_DOCUMENT.value,
    DocumentCategoryEnum.INVESTMENT_PROOF.value,
    DocumentCategoryEnum.OTHER_PROOF.value,
}

# Storage & sample data directories (delegated to confined PrivateStorageService)
BACKEND_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_ROOT_DIR = os.path.dirname(BACKEND_APP_DIR)
STORAGE_BASE_DIR = str(get_storage_root())
SAMPLE_DATA_DIR = os.path.join(BACKEND_ROOT_DIR, "sample_data")

SEEDED_SAMPLE_FILES = {
    "doc-arun-f16": os.path.join(SAMPLE_DATA_DIR, "Form16_Arun_TCS.pdf"),
    "doc-arun-26as": os.path.join(SAMPLE_DATA_DIR, "Form26AS_Arun.pdf"),
    "doc-arun-ais": os.path.join(SAMPLE_DATA_DIR, "AIS_TIS_Arun.pdf"),
}


def _normalize_citations(raw_cit: Any, filename: str) -> List[Dict[str, Any]]:
    """Normalizes list or legacy dict citations into standard SourceCitation dict list."""
    if isinstance(raw_cit, list):
        normalized = []
        for item in raw_cit:
            if not isinstance(item, dict):
                continue
            cit = dict(item)
            if "evidence_score" not in cit and "confidence" in cit:
                cit["evidence_score"] = cit.pop("confidence")
            cit.setdefault("evidence_status", "COORDINATE_VERIFIED" if cit.get("bounding_box", [0, 0, 0, 0]) != [0.0, 0.0, 0.0, 0.0] else "NOT_LOCATED")
            normalized.append(cit)
        return normalized
    if isinstance(raw_cit, dict):
        return [
            {
                "field_name": k,
                "page_number": v.get("page", 1) if isinstance(v, dict) else 1,
                "bounding_box": v.get("box", [0.0, 0.0, 0.0, 0.0]) if isinstance(v, dict) else [0.0, 0.0, 0.0, 0.0],
                "raw_text": str(v.get("raw_text", "")) if isinstance(v, dict) else "",
                "evidence_score": float(v.get("evidence_score", v.get("confidence", 1.0))) if isinstance(v, dict) else 1.0,
                "evidence_status": "COORDINATE_VERIFIED",
                "document_name": filename,
            }
            for k, v in raw_cit.items()
        ]
    return []


def _db_doc_to_record(d: DBUploadedDocument) -> DocumentRecord:
    """Converts DBUploadedDocument ORM row into DocumentRecord response schema."""
    checklist_items: List[str] = []
    if d.checklist_item_ids_json:
        try:
            checklist_items = json.loads(d.checklist_item_ids_json)
        except Exception:
            pass

    extracted_data: Optional[Dict[str, Any]] = None
    if d.extracted_data_json:
        try:
            parsed = json.loads(d.extracted_data_json)
            if isinstance(parsed, dict):
                extracted_data = parsed
        except Exception:
            pass

    citations: List[Dict[str, Any]] = []
    if d.citations_json:
        try:
            raw_cit = json.loads(d.citations_json)
            citations = _normalize_citations(raw_cit, d.filename)
        except Exception:
            pass

    corrected_fields: Dict[str, Any] = {}
    if getattr(d, "corrected_fields_json", None):
        try:
            parsed_corr = json.loads(d.corrected_fields_json)
            if isinstance(parsed_corr, dict):
                corrected_fields = parsed_corr
        except Exception:
            pass

    cat_upper = (d.category or "").upper()
    engine = getattr(d, "extraction_engine", None)
    if not engine:
        engine = "DETERMINISTIC_PDF" if cat_upper in SUPPORTED_DETERMINISTIC_CATEGORIES else "UNSUPPORTED_TYPE"

    ev_score = getattr(d, "evidence_score", None)
    if ev_score is None:
        ev_score = getattr(d, "ocr_confidence", None)

    dup_meta = (extracted_data or {}).get("_phase8_duplicate_analysis") or {}
    id_meta = (extracted_data or {}).get("_phase8_identity_check") or {}
    val_warns = list((extracted_data or {}).get("_phase8_validation_warnings") or [])
    if id_meta.get("warnings"):
        val_warns.extend([w for w in id_meta["warnings"] if w not in val_warns])

    return DocumentRecord(
        id=d.id,
        client_id=d.client_id,
        client_pan=d.client_pan,
        case_id=d.case_id,
        assessment_year=d.assessment_year or "AY 2025-26",
        filename=d.filename,
        original_filename=getattr(d, "original_filename", None) or d.filename,
        category=d.category,
        page_count=d.page_count or 1,
        processing_status=d.processing_status or "PARSED",
        ca_review_status=d.ca_review_status or "PENDING_REVIEW",
        version_number=int(getattr(d, "version_number", None) or 1),
        parent_document_id=getattr(d, "parent_document_id", None),
        is_latest_version=bool(getattr(d, "is_latest_version", True)),
        is_duplicate=bool(getattr(d, "is_duplicate", False)),
        duplicate_of_doc_id=getattr(d, "duplicate_of_doc_id", None),
        checklist_item_ids=checklist_items,
        file_size_bytes=d.file_size_bytes or 0,
        file_hash_sha256=d.file_hash_sha256,
        file_type=d.file_type or "application/pdf",
        storage_path=d.storage_path,
        extracted_json_path=getattr(d, "extracted_json_path", None),
        review_notes=d.review_notes,
        waive_reason=d.waive_reason,
        citations_count=len(citations),
        extracted_data=extracted_data,
        citations=citations,
        corrected_fields=corrected_fields,
        extraction_engine=engine,
        extraction_supported=(engine in SUPPORTED_ENGINE_NAMES),
        evidence_score=ev_score,
        evidence_methodology="COORDINATE_LOCALIZATION_RATIO" if engine in SUPPORTED_ENGINE_NAMES and ev_score is not None else None,
        duplicate_level=dup_meta.get("duplicate_level"),
        duplicate_label=dup_meta.get("duplicate_label"),
        duplicate_matches=dup_meta.get("matches") or None,
        revision_diff=dup_meta.get("revision_diff") or None,
        supersedes_doc_id=dup_meta.get("supersedes_doc_id"),
        validation_warnings=val_warns or None,
        pan_mismatch=bool(id_meta.get("pan_mismatch", False)),
        ay_mismatch=bool(id_meta.get("ay_mismatch", False)),
        uploaded_at=d.uploaded_at.isoformat() if d.uploaded_at else datetime.now(timezone.utc).isoformat(),
    )


def _sync_extracted_to_case_manager(pan: str, category: str, filename: str, doc_id: str, extracted_data: Dict[str, Any]):
    """Keeps CaseManager's reconciliation input cache aligned with latest extracted PDF data."""
    pan_upper = pan.upper()
    doc_type = "AIS_TIS" if category in ("AIS", "TIS", "AIS_TIS") else category
    existing_list = case_manager.documents.setdefault(pan_upper, [])
    updated = False
    for entry in existing_list:
        if entry.get("document_id") == doc_id or entry.get("document_type") == doc_type:
            entry["extracted_data"] = extracted_data
            entry["file_name"] = filename
            updated = True
            break
    if not updated:
        existing_list.append({
            "document_id": doc_id,
            "document_type": doc_type,
            "file_name": filename,
            "extracted_data": extracted_data,
        })


def _build_client_unlock_passwords(client: Any, fallback_pan: str) -> List[str]:
    """
    Builds common Indian taxpayer PDF password candidates (TRACES Form 16/26AS, IT Portal AIS,
    Bank Statements): uppercase/lowercase PAN, DDMMYYYY/YYYYMMDD DOB variants, PAN+DDMMYYYY,
    and first-4-letters-of-name + DDMM.
    """
    candidates: List[str] = []

    def _add(val: Optional[str]) -> None:
        if val and val not in candidates:
            candidates.append(val)

    pan_val = (getattr(client, "pan", None) or fallback_pan or "").strip()
    if pan_val:
        _add(pan_val.upper())
        _add(pan_val.lower())

    dob_raw = str(getattr(client, "dob_or_doi", None) or "").strip()
    ddmmyyyy = ""
    ddmmyy = ""
    ddmm = ""
    digits = "".join(ch for ch in dob_raw if ch.isdigit())
    if dob_raw:
        from datetime import datetime
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y"):
            try:
                dt = datetime.strptime(dob_raw[:11].strip(), fmt)
                ddmmyyyy = dt.strftime("%d%m%Y")
                ddmmyy = dt.strftime("%d%m%y")
                ddmm = dt.strftime("%d%m")
                break
            except ValueError:
                continue
        if not ddmmyyyy and len(digits) == 8:
            ddmmyyyy = digits
            ddmmyy = digits[:4] + digits[6:]
            ddmm = digits[:4]

    if pan_val and ddmmyyyy:
        _add(f"{pan_val.lower()}{ddmmyyyy}")
        _add(f"{pan_val.upper()}{ddmmyyyy}")
    if ddmmyyyy:
        _add(ddmmyyyy)
    if ddmmyy:
        _add(ddmmyy)
    if digits:
        _add(digits)

    name_alpha = "".join(ch for ch in str(getattr(client, "name", None) or "") if ch.isalpha())
    if len(name_alpha) >= 4 and ddmm:
        p4 = name_alpha[:4]
        _add(f"{p4.lower()}{ddmm}")
        _add(f"{p4.upper()}{ddmm}")
        if ddmmyyyy:
            _add(f"{p4.lower()}{ddmmyyyy}")
            _add(f"{p4.upper()}{ddmmyyyy}")
    return candidates


def _run_two_layer_extraction(
    *,
    cat_upper: str,
    ext: str,
    target_path: str,
    filename: str,
    unlock_passwords: List[str],
    default_page_count: int = 1,
    for_reextract: bool = False,
    manual_document_type: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Shared Layer 1 (Deterministic / Local OCR + Layout) + Layer 2 (Python Cross-Verification) pipeline.
    Preserves strict distinction between verified extractable documents and unparseable/unsupported files.
    """
    unsupported_status = (
        DocumentProcessingStatusEnum.UPLOADED.value
        if for_reextract
        else DocumentProcessingStatusEnum.PARSED.value
    )
    unsupported_payload = {
        "extracted_data": {
            "_extraction_notice": (
                f"Automated deterministic extraction requires a readable text PDF/JSON/spreadsheet for '{cat_upper}' ({ext or 'unknown'}). "
                "Manual CA review and field verification required."
            ),
            "extraction_supported": False,
        },
        "citations": [],
        "extraction_engine": "UNSUPPORTED_TYPE",
        "processing_status": unsupported_status,
        "evidence_score": None,
        "page_count": default_page_count,
    }

    if ext == ".json" and cat_upper in ("AIS", "TIS", "AIS_TIS", "OTHER_PROOF"):
        try:
            portal_ais = parse_portal_ais_json(target_path, filename)
            if (portal_ais.get("extracted_data") or {}).get("items") or (portal_ais.get("extracted_data") or {}).get("pan"):
                return {
                    "extracted_data": portal_ais["extracted_data"],
                    "citations": portal_ais["citations"],
                    "extraction_engine": portal_ais["extraction_engine"],
                    "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                    "evidence_score": portal_ais["evidence_score"],
                    "page_count": 1,
                }
        except ValueError:
            pass
        except Exception:
            pass

    if ext in (".csv", ".xlsx"):
        try:
            with open(target_path, "r", encoding="utf-8-sig", errors="ignore") as _f:
                _probe_hdr = _f.read(4096) if ext == ".csv" else ""
            if ext == ".csv" and detect_phase11_document_subtype(_probe_hdr, filename=filename) == "VDA_STATEMENT":
                vda_res = parse_vda_crypto_file(target_path, filename, ext)
                if vda_res.get("extraction_supported") and not vda_res.get("manual_review_required"):
                    return {
                        "extracted_data": vda_res["extracted_data"],
                        "citations": vda_res["citations"],
                        "extraction_engine": vda_res["extraction_engine"],
                        "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                        "evidence_score": vda_res["evidence_score"],
                        "page_count": 1,
                    }
        except Exception:
            pass

    if ext == ".csv":
        if cat_upper == DocumentCategoryEnum.CAPITAL_GAINS_STATEMENT.value:
            try:
                cg_res = parse_broker_capital_gains_file(target_path, filename, ext)
                if cg_res.get("extraction_supported") and not cg_res.get("manual_review_required"):
                    return {
                        "extracted_data": cg_res["extracted_data"],
                        "citations": cg_res["citations"],
                        "extraction_engine": cg_res["extraction_engine"],
                        "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                        "evidence_score": cg_res["evidence_score"],
                        "page_count": 1,
                    }
            except Exception:
                pass
        try:
            res = StructuredDocumentExtractor.extract_csv(target_path, filename)
        except ValueError as csv_exc:
            raise HTTPException(status_code=422, detail=str(csv_exc))
        ed = res["extracted_data"]
        ed.setdefault("field_evidence", build_evidence_from_citations(res["citations"], filename=filename, extraction_method="PYTHON_CSV_READER"))
        return {
            "extracted_data": ed,
            "citations": res["citations"],
            "extraction_engine": res["extraction_engine"],
            "processing_status": DocumentProcessingStatusEnum.PARSED.value,
            "evidence_score": res["evidence_score"],
            "page_count": res["page_count"] or 1,
        }

    if ext == ".xlsx":
        if cat_upper == DocumentCategoryEnum.CAPITAL_GAINS_STATEMENT.value:
            try:
                cg_res = parse_broker_capital_gains_file(target_path, filename, ext)
                if cg_res.get("extraction_supported") and not cg_res.get("manual_review_required"):
                    return {
                        "extracted_data": cg_res["extracted_data"],
                        "citations": cg_res["citations"],
                        "extraction_engine": cg_res["extraction_engine"],
                        "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                        "evidence_score": cg_res["evidence_score"],
                        "page_count": 1,
                    }
            except Exception:
                pass
        try:
            res = StructuredDocumentExtractor.extract_xlsx(target_path, filename)
        except ValueError as xlsx_exc:
            raise HTTPException(status_code=422, detail=str(xlsx_exc))
        ed = res["extracted_data"]
        ed.setdefault("field_evidence", build_evidence_from_citations(res["citations"], filename=filename, extraction_method="OPENPYXL_XLSX_CELLS"))
        return {
            "extracted_data": ed,
            "citations": res["citations"],
            "extraction_engine": res["extraction_engine"],
            "processing_status": DocumentProcessingStatusEnum.PARSED.value,
            "evidence_score": res["evidence_score"],
            "page_count": res["page_count"] or 1,
        }

    if ext in (".png", ".jpg", ".jpeg"):
        img_res = StructuredDocumentExtractor.extract_image(target_path, filename)
        img_data = img_res.get("extracted_data") or {}
        if img_res.get("extraction_supported") and isinstance(img_data, dict):
            raw_ocr = str(img_data.get("raw_ocr_text") or "") or "\n".join(str(c.get("raw_text") or "") for c in (img_res.get("citations") or []))
            if raw_ocr:
                gst_meta = GstBillClassifierExtractor.extract(raw_ocr, filename=filename)
                for gk, gv in gst_meta.items():
                    if gv not in (None, "", [], 0.0) and gk not in img_data:
                        img_data[gk] = gv
            img_data.setdefault("field_evidence", build_evidence_from_citations(img_res["citations"], filename=filename, extraction_method=str(img_data.get("ocr_engine") or "LOCAL_OCR")))
        return {
            "extracted_data": img_data,
            "citations": img_res["citations"],
            "extraction_engine": img_res["extraction_engine"],
            "processing_status": DocumentProcessingStatusEnum.PARSED.value if img_res.get("extraction_supported") else unsupported_status,
            "evidence_score": img_res.get("evidence_score"),
            "page_count": 1,
        }

    # Content-based classification probe for PDFs (never relies exclusively on filenames)
    effective_cat = cat_upper
    cls_info: Optional[Dict[str, Any]] = None
    if ext == ".pdf":
        try:
            probe_text, _, probe_pdf, _ = HybridTwoLayerExtractor.extract_text_from_file(
                target_path, filename, passwords=unlock_passwords
            )
            if probe_pdf is not None:
                probe_pdf.close()
        except Exception as probe_exc:
            # Preserve legacy unsupported fallback for synthetic %PDF- stub fixtures in supporting categories
            # while failing closed on corrupt non-PDF files, password-locked PDFs, or deterministic tax forms.
            is_pdf_stub = False
            try:
                with open(target_path, "rb") as _fh:
                    is_pdf_stub = _fh.read(8).startswith(b"%PDF-")
            except Exception:
                is_pdf_stub = False
            err_low = str(probe_exc).lower()
            if "password" in err_low:
                return {
                    "extracted_data": {
                        "error": f"Document '{filename}' is password-protected. Supply document_password to unlock and extract.",
                        "password_required": True,
                        "document_state": DocumentProcessingStatusEnum.PASSWORD_REQUIRED.value,
                        "extraction_supported": True,
                    },
                    "citations": [],
                    "extraction_engine": "DETERMINISTIC_PDF",
                    "processing_status": DocumentProcessingStatusEnum.PARSING_FAILED.value,
                    "evidence_score": 0.0,
                    "page_count": default_page_count,
                }
            if (
                is_pdf_stub
                and "password" not in err_low
                and cat_upper not in SUPPORTED_DETERMINISTIC_CATEGORIES
            ):
                return unsupported_payload
            return {
                "extracted_data": {"error": f"Extraction failed: {str(probe_exc)}", "extraction_supported": False},
                "citations": [],
                "extraction_engine": "DETERMINISTIC_PDF",
                "processing_status": DocumentProcessingStatusEnum.PARSING_FAILED.value,
                "evidence_score": 0.0,
                "page_count": default_page_count,
            }

        cls_info = classify_document_content(
            probe_text,
            filename=filename,
            requested_category=cat_upper,
            manual_document_type=manual_document_type,
        )
        doc_t = cls_info["document_type"]
        # Form 16A is non-salary TDS: keep strictly out of FORM_16 salary pipeline
        if doc_t == "FORM_16A":
            res16a = Form16Parser().parse(target_path, file_name=filename, passwords=unlock_passwords)
            ed16a = dict(res16a.extracted_data)
            ed16a["classification"] = cls_info
            ed16a["detected_classification"] = "FORM_16A"
            cits16a = [c.model_dump() for c in res16a.citations]
            return {
                "extracted_data": ed16a,
                "citations": cits16a,
                "extraction_engine": "DETERMINISTIC_PDF",
                "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                "evidence_score": res16a.evidence_score,
                "page_count": default_page_count,
            }
        if doc_t in ("FORM_16B", "FORM_16C", "FORM_16D"):
            res16x = Form16Parser().parse(target_path, file_name=filename, passwords=unlock_passwords)
            ed16x = dict(res16x.extracted_data)
            ed16x["classification"] = cls_info
            ed16x["detected_classification"] = doc_t
            cits16x = [c.model_dump() for c in res16x.citations]
            return {
                "extracted_data": ed16x,
                "citations": cits16x,
                "extraction_engine": "DETERMINISTIC_PDF",
                "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                "evidence_score": res16x.evidence_score,
                "page_count": default_page_count,
            }
        if doc_t == "CHALLAN_280":
            ch_res = parse_challan_280_pdf(target_path, filename=filename, passwords=unlock_passwords)
            ed_ch = dict(ch_res["extracted_data"])
            ed_ch["classification"] = cls_info
            ed_ch["detected_classification"] = "CHALLAN_280"
            return {
                "extracted_data": ed_ch,
                "citations": ch_res["citations"],
                "extraction_engine": ch_res["extraction_engine"],
                "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                "evidence_score": ch_res["evidence_score"],
                "page_count": ch_res.get("page_count") or default_page_count,
            }
        if cat_upper == DocumentCategoryEnum.CAPITAL_GAINS_STATEMENT.value or doc_t == "CAPITAL_GAINS_STATEMENT":
            try:
                cg_pdf = parse_broker_capital_gains_file(target_path, filename, ext, passwords=unlock_passwords)
                if cg_pdf.get("extraction_supported") and not cg_pdf.get("manual_review_required"):
                    ed_cg = dict(cg_pdf["extracted_data"])
                    ed_cg["classification"] = cls_info
                    return {
                        "extracted_data": ed_cg,
                        "citations": cg_pdf["citations"],
                        "extraction_engine": cg_pdf["extraction_engine"],
                        "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                        "evidence_score": cg_pdf["evidence_score"],
                        "page_count": default_page_count,
                    }
            except Exception:
                pass
        p11_sub = (
            detect_phase11_document_subtype(probe_text, filename=filename)
            if doc_t not in ("FORM_16_PART_A", "FORM_16_PART_B", "COMBINED_FORM_16", "FORM_16A", "FORM_16B", "FORM_26AS", "AIS", "TIS", "SALARY_SLIP", "BANK_STATEMENT", "CHALLAN_280")
            else None
        )
        if p11_sub:
            _p11_fn = {
                "VDA_STATEMENT": parse_vda_crypto_file,
                "DONATION_RECEIPT_80G": parse_donation_80g_receipt,
                "PARTNERSHIP_REMUNERATION_DEED": parse_partnership_deed_or_remuneration,
                "CORPORATE_MAT_29B": parse_corporate_mat_29b,
                "TRUST_AUDIT_FORM_10B": parse_trust_10b_10bb_or_receipt,
            }.get(p11_sub)
            if _p11_fn:
                try:
                    p11_res = _p11_fn(target_path, filename, ext, passwords=unlock_passwords)
                    if p11_res.get("extraction_supported"):
                        ed_p11 = dict(p11_res["extracted_data"])
                        ed_p11["classification"] = cls_info
                        ed_p11["detected_classification"] = p11_sub
                        return {
                            "extracted_data": ed_p11,
                            "citations": p11_res["citations"],
                            "extraction_engine": p11_res["extraction_engine"],
                            "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                            "evidence_score": p11_res["evidence_score"],
                            "page_count": p11_res.get("page_count") or default_page_count,
                        }
                except Exception:
                    pass

        if manual_document_type:
            effective_cat = cls_info["category"]
        elif cat_upper in ("OTHER_PROOF", "BUSINESS_RECORD"):
            if doc_t in ("FORM_16_PART_A", "FORM_16_PART_B", "COMBINED_FORM_16"):
                effective_cat = DocumentCategoryEnum.FORM_16.value
            elif doc_t == "FORM_26AS":
                effective_cat = DocumentCategoryEnum.FORM_26AS.value
            elif doc_t == "AIS":
                effective_cat = DocumentCategoryEnum.AIS.value
            elif doc_t == "TIS":
                effective_cat = DocumentCategoryEnum.TIS.value
            elif doc_t == "BANK_STATEMENT" and cat_upper == "OTHER_PROOF":
                effective_cat = DocumentCategoryEnum.BANK_STATEMENT.value
            elif doc_t == "GST_INVOICE" and cat_upper == "OTHER_PROOF":
                effective_cat = DocumentCategoryEnum.GST_RETURN.value

    if effective_cat in SUPPORTED_DETERMINISTIC_CATEGORIES:
        if ext != ".pdf":
            return unsupported_payload
        try:
            struct_res = StructuredDocumentExtractor.extract_pdf(
                target_path, filename, passwords=unlock_passwords, manual_document_type=manual_document_type
            )
            if struct_res.get("manual_review_required"):
                return {
                    "extracted_data": struct_res["extracted_data"],
                    "citations": [],
                    "extraction_engine": struct_res["extraction_engine"],
                    "processing_status": unsupported_status,
                    "evidence_score": None,
                    "page_count": struct_res.get("page_count") or default_page_count,
                }

            if effective_cat == DocumentCategoryEnum.FORM_16.value:
                res = Form16Parser().parse(target_path, file_name=filename, passwords=unlock_passwords)
            elif effective_cat == DocumentCategoryEnum.FORM_26AS.value:
                res = Form26ASParser().parse(target_path, file_name=filename, passwords=unlock_passwords)
            else:
                res = AISTISParser().parse(target_path, file_name=filename, passwords=unlock_passwords)

            full_text, pages_text, pdf_doc, page_cnt = HybridTwoLayerExtractor.extract_text_from_file(
                target_path, filename, passwords=unlock_passwords
            )
            try:
                verified_data, citations, _ = HybridTwoLayerExtractor.cross_verify_extraction(
                    category=effective_cat,
                    extracted_data=res.extracted_data,
                    pages_text=pages_text,
                    pdf_doc=pdf_doc,
                    filename=filename,
                    existing_citations=list(res.citations),
                    layer1_source=f"{effective_cat}_DETERMINISTIC_PARSER",
                )
            finally:
                if pdf_doc is not None:
                    pdf_doc.close()

            s_data = struct_res.get("extracted_data") or {}
            if isinstance(verified_data, dict):
                if effective_cat == DocumentCategoryEnum.FORM_16.value:
                    if s_data.get("document_subtype") == "FORM_16_PART_B" and float((verified_data.get("part_b") or {}).get("gross_salary") or 0) == 0.0:
                        verified_data["part_b"] = {**(verified_data.get("part_b") or {}), **(s_data.get("part_b") or {})}
                    if s_data.get("document_subtype") == "FORM_16_PART_A" and float((verified_data.get("part_a") or {}).get("total_tax_deducted") or 0) == 0.0:
                        verified_data["part_a"] = {**(verified_data.get("part_a") or {}), **(s_data.get("part_a") or {})}
                elif effective_cat == DocumentCategoryEnum.FORM_26AS.value:
                    if (
                        float(verified_data.get("total_tds_credit_claimed") or 0) == 0.0
                        and not verified_data.get("tds_non_salary_part_b")
                        and s_data.get("tds_salary_part_a")
                        and float(s_data.get("total_tds_credit_claimed") or 0.0) > 0.0
                    ):
                        verified_data["tds_salary_part_a"] = s_data["tds_salary_part_a"]
                        verified_data["total_tds_credit_claimed"] = s_data.get("total_tds_credit_claimed", 0.0)
                elif effective_cat in (DocumentCategoryEnum.AIS.value, DocumentCategoryEnum.TIS.value, "AIS_TIS"):
                    if not (verified_data.get("items") or []) and s_data.get("items"):
                        verified_data["items"] = s_data["items"]

                if s_data.get("document_subtype") in ("CORRECTED_FORM_26AS", "FORM_16_PART_A", "FORM_16_PART_B", "AIS", "TIS"):
                    if verified_data.get("document_subtype") not in ("FORM_16_COMBINED", "AIS", "TIS"):
                        verified_data["document_subtype"] = s_data["document_subtype"]
                for meta_k in ("identity_metadata", "normalized_financials", "line_items", "ledger_fingerprint", "warnings", "is_corrected_statement", "is_overlapping_summary"):
                    if s_data.get(meta_k) is not None and verified_data.get(meta_k) is None:
                        verified_data[meta_k] = s_data[meta_k]
                if cls_info:
                    verified_data.setdefault("classification", cls_info)
                    verified_data.setdefault("detected_classification", cls_info["document_type"])

            citations_dicts = [c.model_dump() for c in citations]
            if struct_res.get("citations"):
                existing_raws = {c.get("raw_text") for c in citations_dicts}
                for sc in struct_res["citations"]:
                    if sc.get("raw_text") not in existing_raws:
                        citations_dicts.append(sc)
            if isinstance(verified_data, dict):
                verified_data["field_evidence"] = build_evidence_from_citations(
                    citations_dicts,
                    filename=filename,
                    extraction_method=str(verified_data.get("extraction_method") or "DETERMINISTIC_PDF"),
                    existing_evidence=verified_data.get("field_evidence"),
                )
            return {
                "extracted_data": verified_data,
                "citations": citations_dicts,
                "extraction_engine": struct_res.get("extraction_engine", "DETERMINISTIC_PDF"),
                "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                "evidence_score": res.evidence_score if citations else struct_res.get("evidence_score", 0.85),
                "page_count": page_cnt or default_page_count,
            }
        except Exception as ex:
            return {
                "extracted_data": {"error": f"Extraction failed: {str(ex)}", "extraction_supported": False},
                "citations": [],
                "extraction_engine": "DETERMINISTIC_PDF",
                "processing_status": DocumentProcessingStatusEnum.PARSING_FAILED.value,
                "evidence_score": 0.0,
                "page_count": default_page_count,
            }

    # Supporting / Business / GST / Bank / Interest / FD / PaySlip / GPF / Property / Other categories:
    if effective_cat in HYBRID_SUPPORTING_CATEGORIES and ext in (".pdf", ".json"):
        try:
            if ext == ".pdf":
                struct_res = StructuredDocumentExtractor.extract_pdf(
                    target_path, filename, passwords=unlock_passwords, manual_document_type=manual_document_type
                )
                if struct_res.get("manual_review_required"):
                    return {
                        "extracted_data": struct_res["extracted_data"],
                        "citations": [],
                        "extraction_engine": struct_res["extraction_engine"],
                        "processing_status": unsupported_status,
                        "evidence_score": None,
                        "page_count": struct_res.get("page_count") or default_page_count,
                    }
            else:
                struct_res = None

            full_text, _, pdf_doc_probe, page_cnt_probe = HybridTwoLayerExtractor.extract_text_from_file(
                target_path, filename, passwords=unlock_passwords
            )
            if pdf_doc_probe is not None:
                pdf_doc_probe.close()
            if len((full_text or "").strip()) < 25:
                return unsupported_payload

            s_data = (struct_res or {}).get("extracted_data") or {}
            is_specialized_bank_payroll = bool(
                s_data
                and any(
                    k in s_data
                    for k in ("transactions", "term_deposit_interest", "earnings", "monthly_contributions", "deposit_reference", "difference_to_resolve")
                )
            )
            if is_specialized_bank_payroll:
                merged_data = dict(s_data)
                citations_dicts = list((struct_res or {}).get("citations") or [])
                ev_score = (struct_res or {}).get("evidence_score", 0.85)
                page_cnt = (struct_res or {}).get("page_count") or page_cnt_probe
            else:
                verified_data, citations, ev_score, page_cnt = HybridTwoLayerExtractor.extract_and_verify(
                    file_path=target_path,
                    filename=filename,
                    category=effective_cat,
                    passwords=unlock_passwords,
                )
                merged_data = dict(verified_data) if isinstance(verified_data, dict) else {}
                citations_dicts = [c.model_dump() for c in citations]
                if isinstance(s_data, dict):
                    for k, v in s_data.items():
                        if k not in merged_data or merged_data.get(k) in (None, "", 0, 0.0, [], {}):
                            merged_data[k] = v
                    existing_raws = {c.get("raw_text") for c in citations_dicts}
                    for sc in ((struct_res or {}).get("citations") or []):
                        if sc.get("raw_text") not in existing_raws:
                            citations_dicts.append(sc)

            if full_text and (
                effective_cat in ("GST_RETURN", "BUSINESS_RECORD")
                or (cls_info and cls_info.get("document_type") in ("GST_INVOICE", "BUSINESS_PROFESSIONAL_INVOICE"))
            ):
                gst_meta = GstBillClassifierExtractor.extract(full_text, filename=filename)
                for gk, gv in gst_meta.items():
                    if gv not in (None, "", [], 0.0) and gk not in merged_data:
                        merged_data[gk] = gv
                if gst_meta.get("bill_classification") in ("GST_CREDIT_NOTE", "GST_DEBIT_NOTE"):
                    merged_data["bill_classification"] = gst_meta["bill_classification"]
                    merged_data["document_subtype"] = gst_meta["bill_classification"]
                    merged_data["transaction_type"] = gst_meta["bill_classification"]

            if cls_info:
                merged_data.setdefault("classification", cls_info)
                merged_data.setdefault("detected_classification", cls_info["document_type"])
            merged_data["field_evidence"] = build_evidence_from_citations(
                citations_dicts,
                filename=filename,
                extraction_method=str(merged_data.get("extraction_method") or (struct_res or {}).get("extraction_engine") or "DETERMINISTIC_PDF"),
                existing_evidence=merged_data.get("field_evidence"),
            )

            non_meta_fields = [
                k for k in merged_data.keys() if not k.startswith("_") and k not in ("error", "extraction_supported")
            ]
            if not non_meta_fields:
                return unsupported_payload

            return {
                "extracted_data": merged_data,
                "citations": citations_dicts,
                "extraction_engine": (struct_res or {}).get("extraction_engine", "DETERMINISTIC_PDF"),
                "processing_status": DocumentProcessingStatusEnum.PARSED.value,
                "evidence_score": (struct_res.get("evidence_score") if struct_res and citations_dicts else (ev_score if citations_dicts else 0.75)),
                "page_count": page_cnt or page_cnt_probe or default_page_count,
            }
        except Exception as ex:
            return {
                "extracted_data": {"error": f"Extraction failed: {str(ex)}", "extraction_supported": False},
                "citations": [],
                "extraction_engine": "DETERMINISTIC_PDF",
                "processing_status": DocumentProcessingStatusEnum.PARSING_FAILED.value,
                "evidence_score": 0.0,
                "page_count": default_page_count,
            }

    return unsupported_payload


def extract_document_bytes(
    *,
    content: bytes,
    cat_upper: str,
    ext: str,
    filename: str,
    unlock_passwords: List[str],
    default_page_count: int = 1,
    for_reextract: bool = False,
    manual_document_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Runs deterministic two-layer extraction on plaintext bytes with bounded retry on transient I/O errors."""
    last_exc: Optional[Exception] = None
    for attempt in range(2):
        tmp_path: Optional[str] = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="cabharat_extract_", suffix=ext or ".pdf")
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
            return _run_two_layer_extraction(
                cat_upper=cat_upper,
                ext=ext,
                target_path=tmp_path,
                filename=filename,
                unlock_passwords=unlock_passwords,
                default_page_count=default_page_count,
                for_reextract=for_reextract,
                manual_document_type=manual_document_type,
            )
        except (OSError, PermissionError) as io_exc:
            last_exc = io_exc
            if attempt == 1:
                return {
                    "extracted_data": {"error": f"Transient file access error after retry: {io_exc}", "extraction_supported": False},
                    "citations": [],
                    "extraction_engine": "DETERMINISTIC_PDF",
                    "processing_status": DocumentProcessingStatusEnum.PARSING_FAILED.value,
                    "evidence_score": 0.0,
                    "page_count": default_page_count,
                }
        finally:
            if tmp_path:
                secure_delete_file(tmp_path)
    raise last_exc or RuntimeError("Extraction retry exhausted")


def _execute_extraction_for_db_doc(d: DBUploadedDocument, repo: TaxpayerRepository) -> DBUploadedDocument:
    """Runs Layer 1 + Layer 2 extractor on stored PDF/JSON or marks unsupported types without fabrication."""
    cat_upper = (d.category or "").upper()
    _, ext = os.path.splitext((d.filename or "").lower())

    file_bytes: Optional[bytes] = None
    if d.storage_path:
        try:
            file_bytes = PrivateStorageService.read_private_file(
                storage_path=d.storage_path,
                expected_sha256=d.file_hash_sha256,
                is_encrypted=bool(getattr(d, "storage_encrypted", False)),
            )
        except StorageIntegrityError:
            file_bytes = None

    if file_bytes is None and d.id in SEEDED_SAMPLE_FILES:
        sample_candidate = SEEDED_SAMPLE_FILES[d.id]
        if os.path.exists(sample_candidate):
            with open(sample_candidate, "rb") as sf:
                file_bytes = sf.read()

    if file_bytes is None:
        if cat_upper not in SUPPORTED_DETERMINISTIC_CATEGORIES:
            return repo.save_document_extraction(
                doc_id=d.id,
                extracted_data={"_extraction_notice": "Manual CA review required.", "extraction_supported": False},
                citations=[],
                extraction_engine="UNSUPPORTED_TYPE",
                processing_status=DocumentProcessingStatusEnum.UPLOADED.value,
                evidence_score=None,
            )
        return repo.save_document_extraction(
            doc_id=d.id,
            extracted_data={"error": "Original file not found or failed integrity check in private storage; cannot execute extraction."},
            citations=[],
            extraction_engine="DETERMINISTIC_PDF",
            processing_status=DocumentProcessingStatusEnum.PARSING_FAILED.value,
            evidence_score=0.0,
        )

    client = case_manager.get_client_by_id(d.client_id) if d.client_id else case_manager.get_client(d.client_pan)
    unlock_passwords = _build_client_unlock_passwords(client, d.client_pan)
    outcome = extract_document_bytes(
        content=file_bytes,
        cat_upper=cat_upper,
        ext=ext,
        filename=d.filename,
        unlock_passwords=unlock_passwords,
        default_page_count=d.page_count or 1,
        for_reextract=True,
    )

    updated_doc = repo.save_document_extraction(
        doc_id=d.id,
        extracted_data=stamp_document_id_on_evidence(outcome["extracted_data"], d.id),
        citations=outcome["citations"],
        extraction_engine=outcome["extraction_engine"],
        processing_status=outcome["processing_status"],
        evidence_score=outcome["evidence_score"],
        page_count=outcome["page_count"],
    )
    if updated_doc:
        try:
            from ..services.financial_persistence_service import persist_document_json_and_excel
            persist_document_json_and_excel(
                db=repo.db,
                doc=updated_doc,
                actor_label="Re-Extraction Engine",
                customer_name=getattr(client, "name", None),
            )
        except Exception:
            repo.db.rollback()
    if (
        outcome["extraction_engine"] in SUPPORTED_ENGINE_NAMES
        and outcome["processing_status"] == DocumentProcessingStatusEnum.PARSED.value
    ):
        _sync_extracted_to_case_manager(
            d.client_pan, cat_upper, d.filename, d.id, outcome["extracted_data"]
        )
    return updated_doc


# ==============================================================================
# STEP 06 AUTHENTICATED ROUTES (NO PAN EXPOSED IN URL)
# IMPORTANT: Declare literal/specific paths BEFORE wildcard `/{pan}`!
# ==============================================================================

@router.get("/client/{client_id}", response_model=List[DocumentRecord])
def get_documents_by_authenticated_client(
    client_id: str,
    case_id: Optional[str] = Query(None, description="Tax case ID filter"),
    category: Optional[str] = Query(None, description="Document category filter"),
    classification: Optional[str] = Query(None, description="Auto-detected classification filter (e.g. GST_PURCHASE_BILL)"),
    q: Optional[str] = Query(None, description="Search query across filename, supplier, GSTIN, invoice number"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Fetches all documents linked to a client and optional tax case with optional
    category, bill classification, and text retrieval filters without exposing PAN in the URL.
    """
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

    repo = TaxpayerRepository(db)
    db_docs = repo.get_documents_by_client_id(client_id, case_id=case_id)
    records = [_db_doc_to_record(d) for d in db_docs]
    if category:
        cat_f = category.strip().upper()
        records = [r for r in records if (r.category or "").upper() == cat_f]
    if classification:
        cls_f = classification.strip().upper()
        records = [
            r for r in records
            if str((r.extracted_data or {}).get("bill_classification") or (r.extracted_data or {}).get("detected_classification") or "").upper() == cls_f
        ]
    if q:
        q_low = q.strip().lower()
        filtered = []
        for r in records:
            ed = r.extracted_data or {}
            haystack = " ".join([
                str(r.filename or ""),
                str(r.category or ""),
                str(ed.get("bill_classification") or ""),
                str(ed.get("detected_classification") or ""),
                str(ed.get("invoice_number") or ""),
                str(ed.get("supplier_name") or ""),
                str(ed.get("supplier_gstin") or ""),
                str(ed.get("gstin") or ""),
                str(ed.get("expense_category") or ""),
            ]).lower()
            if q_low in haystack:
                filtered.append(r)
        records = filtered
    return records


@router.get("/client/{client_id}/gst-bills")
def get_classified_gst_bills_for_client(
    client_id: str,
    case_id: Optional[str] = Query(None, description="Optional tax case ID filter"),
    classification: Optional[str] = Query(None, description="Filter: GST_SALES_INVOICE, GST_PURCHASE_BILL, GST_EXPENSE_BILL, GSTR_3B_SUMMARY"),
    payment_mode: Optional[str] = Query(None, description="Filter: DIGITAL, CASH"),
    q: Optional[str] = Query(None, description="Search GSTIN, invoice number, supplier, or HSN"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Retrieves and classifies all GST Bills, Shopkeeper Purchase/Expense Invoices, and GSTR Returns
    from local storage & DB, returning itemized classification and Sec 44AD / ITC / Sec 40A(3) totals.
    """
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=client_id,
        case_id=case_id,
        require_ca_role=False,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

    repo = TaxpayerRepository(db)
    db_docs = repo.get_documents_by_client_id(client_id, case_id=case_id)
    bills: List[Dict[str, Any]] = []

    gst_classifications = {
        "GST_SALES_INVOICE",
        "GST_PURCHASE_BILL",
        "GST_EXPENSE_BILL",
        "GST_INVOICE",
        "GST_CREDIT_NOTE",
        "GST_DEBIT_NOTE",
        "SALES_INVOICE",
        "PROFESSIONAL_FEE_INVOICE",
        "GSTR_1_OUTWARD",
        "GSTR_3B_SUMMARY",
        "GSTR_2B_ITC",
        "GST_SUMMARY",
        "INVOICE_REGISTER",
        "SALES_REGISTER",
        "EXPENSE_LEDGER",
    }

    for d in db_docs:
        ed = {}
        if d.extracted_data_json:
            try:
                ed = json.loads(d.extracted_data_json) or {}
            except Exception:
                ed = {}
        cls_name = str(ed.get("bill_classification") or ed.get("document_subtype") or ed.get("detected_classification") or "").upper()
        is_gst_cat = (d.category or "").upper() in ("GST_RETURN", "BUSINESS_RECORD") or cls_name in gst_classifications or bool(ed.get("gstin") or ed.get("supplier_gstin") or ed.get("invoice_number"))
        if not is_gst_cat:
            continue

        dup_meta = ed.get("_phase8_duplicate_analysis") or {}
        inv_dedup = dup_meta.get("invoice_deduplication") or {}
        is_sup = str(d.processing_status or "").upper() == "SUPERSEDED" or not bool(getattr(d, "is_latest_version", True))
        is_dup_row = bool(getattr(d, "is_duplicate", False)) or bool(dup_meta.get("is_duplicate_or_possible", False))
        raw_taxable = float(ed.get("taxable_value") or ed.get("taxable_turnover") or ed.get("gross_turnover") or 0.0)
        eff_taxable = raw_taxable
        if is_dup_row or is_sup:
            eff_taxable = 0.0
        elif inv_dedup.get("duplicate_invoice_count", 0) > 0 and inv_dedup.get("unique_invoice_count", 0) >= 0:
            eff_taxable = float(inv_dedup.get("deduplicated_taxable_amount") or 0.0)

        bill_row = {
            "doc_id": d.id,
            "filename": d.filename,
            "category": d.category,
            "bill_classification": cls_name or ("GST_RETURN" if d.category == "GST_RETURN" else "BUSINESS_RECORD"),
            "expense_category": ed.get("expense_category") or "General Business",
            "invoice_number": ed.get("invoice_number") or "—",
            "invoice_date": ed.get("invoice_date") or ed.get("return_period") or (d.uploaded_at.strftime("%Y-%m-%d") if d.uploaded_at else "—"),
            "supplier_name": ed.get("supplier_name") or ed.get("legal_name") or ed.get("business_name") or "—",
            "supplier_gstin": ed.get("supplier_gstin") or ed.get("gstin") or "—",
            "buyer_gstin": ed.get("buyer_gstin") or "—",
            "hsn_sac_codes": ed.get("hsn_sac_codes") or [],
            "taxable_value": raw_taxable,
            "effective_taxable_value": round(eff_taxable, 2),
            "cgst_amount": float(ed.get("cgst_amount") or ed.get("cgst_paid") or 0.0),
            "sgst_amount": float(ed.get("sgst_amount") or ed.get("sgst_paid") or 0.0),
            "igst_amount": float(ed.get("igst_amount") or ed.get("igst_paid") or 0.0),
            "total_gst": float(ed.get("total_gst") or (float(ed.get("cgst_amount") or ed.get("cgst_paid") or 0.0) + float(ed.get("sgst_amount") or ed.get("sgst_paid") or 0.0) + float(ed.get("igst_amount") or ed.get("igst_paid") or 0.0))),
            "grand_total": float(ed.get("grand_total") or ed.get("taxable_value") or ed.get("taxable_turnover") or ed.get("gross_turnover") or 0.0),
            "itc_eligibility": ed.get("itc_eligibility") or "REVIEW_REQUIRED",
            "itc_eligible_amount": 0.0 if (is_dup_row or is_sup) else float(ed.get("itc_eligible_amount") or ed.get("itc_claimed") or 0.0),
            "payment_mode": ed.get("payment_mode") or "UNSPECIFIED",
            "sec_44ad_rate_pct": ed.get("sec_44ad_rate_pct"),
            "sec_40a3_cash_violation": bool(ed.get("sec_40a3_cash_violation")),
            "digital_upi_receipts": float(ed.get("digital_upi_receipts") or 0.0),
            "cash_receipts": float(ed.get("cash_receipts") or 0.0),
            "transaction_type": str(ed.get("transaction_type") or "").upper(),
            "is_duplicate": is_dup_row,
            "is_superseded": is_sup,
            "duplicate_of_doc_id": getattr(d, "duplicate_of_doc_id", None) or dup_meta.get("primary_match_doc_id"),
            "duplicate_level": dup_meta.get("duplicate_level"),
            "duplicate_label": dup_meta.get("duplicate_label"),
            "requires_ca_review": bool(dup_meta.get("requires_ca_review", False)),
            "duplicate_matches": dup_meta.get("matches") or [],
            "evidence_score": d.evidence_score,
        }
        bills.append(bill_row)

    # Apply query filters after extracting summary context
    filtered_bills = list(bills)
    if classification:
        cf = classification.strip().upper()
        filtered_bills = [b for b in filtered_bills if b["bill_classification"] == cf]
    if payment_mode:
        pmf = payment_mode.strip().upper()
        filtered_bills = [b for b in filtered_bills if b["payment_mode"] == pmf]
    if q:
        ql = q.strip().lower()
        filtered_bills = [
            b for b in filtered_bills
            if ql in " ".join([
                b["filename"], b["supplier_name"], b["supplier_gstin"], b["invoice_number"], b["expense_category"], " ".join(b["hsn_sac_codes"])
            ]).lower()
        ]

    active_bills = [b for b in bills if not b["is_duplicate"] and not b["is_superseded"]]
    total_outward = round(
        sum(
            b["effective_taxable_value"]
            for b in active_bills
            if b["bill_classification"] in ("GST_SALES_INVOICE", "SALES_INVOICE", "PROFESSIONAL_FEE_INVOICE", "GSTR_1_OUTWARD", "GSTR_3B_SUMMARY", "GST_SUMMARY", "SALES_REGISTER", "INVOICE_REGISTER")
            or (b["bill_classification"] == "GST_INVOICE" and (b["itc_eligibility"] == "OUTWARD_SUPPLY" or b["transaction_type"] == "SALES"))
        ),
        2,
    )
    total_purchases = round(sum(b["effective_taxable_value"] for b in active_bills if b["bill_classification"] == "GST_PURCHASE_BILL"), 2)
    total_expenses = round(sum(b["effective_taxable_value"] for b in active_bills if b["bill_classification"] == "GST_EXPENSE_BILL"), 2)
    total_itc = round(sum(b["itc_eligible_amount"] for b in active_bills if b["itc_eligibility"] in ("ELIGIBLE_ITC", "RCM_APPLICABLE", "RETURN_SUMMARY")), 2)
    cash_alerts = sum(1 for b in active_bills if b["sec_40a3_cash_violation"])
    digital_sum = sum(b["digital_upi_receipts"] for b in active_bills) + sum(b["grand_total"] for b in active_bills if b["bill_classification"] == "GST_SALES_INVOICE" and b["payment_mode"] == "DIGITAL")
    cash_sum = sum(b["cash_receipts"] for b in active_bills) + sum(b["grand_total"] for b in active_bills if b["bill_classification"] == "GST_SALES_INVOICE" and b["payment_mode"] == "CASH")
    split_total = digital_sum + cash_sum
    digital_pct = round((digital_sum / split_total) * 100.0, 1) if split_total > 0 else 0.0

    return {
        "client_id": client_id,
        "summary": {
            "total_documents_classified": len(bills),
            "outward_sales_taxable": total_outward,
            "inward_purchases_taxable": total_purchases,
            "expense_bills_taxable": total_expenses,
            "eligible_itc_total": total_itc,
            "digital_upi_share_pct": digital_pct,
            "sec_44ad_taxable_6pct": round(digital_sum * 0.06, 2),
            "sec_44ad_taxable_8pct": round(cash_sum * 0.08, 2),
            "sec_40a3_cash_alerts": cash_alerts,
        },
        "bills": filtered_bills,
    }


@router.post("/extract-all", response_model=List[DocumentRecord])
def extract_all_client_documents(
    payload: BatchExtractRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Triggers deterministic extraction on all documents for the specified client_id and case_id.
    Enforces CA role, firm isolation & ownership checks without exposing PAN in the URL.
    """
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=payload.client_id,
        case_id=payload.case_id,
        require_ca_role=True,
    )
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{payload.client_id}' not found.")

    repo = TaxpayerRepository(db)
    docs = repo.get_documents_by_client_id(payload.client_id, case_id=payload.case_id)
    updated_records: List[DocumentRecord] = []

    for d in docs:
        updated_doc = _execute_extraction_for_db_doc(d, repo)
        updated_records.append(_db_doc_to_record(updated_doc))

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="BATCH_EXTRACTION_EXECUTED",
        details=f"Executed extraction across {len(updated_records)} document(s) for client {payload.client_id} (case: {payload.case_id or 'ALL'}).",
        pan=client.pan,
    )
    return updated_records


@router.post("/{doc_id}/extract", response_model=DocumentRecord)
def extract_single_document(
    doc_id: str,
    case_id: Optional[str] = Query(None, description="Optional case ownership verification ID"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Runs deterministic extraction on a stored Vault document by ID.
    Verifies client/case ownership and CA role before executing.
    """
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")

    if case_id and doc.case_id and doc.case_id != case_id:
        raise HTTPException(status_code=403, detail="Access denied: tax case ownership mismatch.")

    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=case_id or doc.case_id,
        require_ca_role=True,
        target_firm_id=doc.firm_id,
    )

    updated_doc = _execute_extraction_for_db_doc(doc, repo)
    rec = _db_doc_to_record(updated_doc)

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_EXTRACTION_EXECUTED",
        details=(
            f"Ran extraction for '{rec.filename}' ({doc_id}). Engine: {rec.extraction_engine}, "
            f"Status: {rec.processing_status}, Evidence Score: {rec.evidence_score}."
        ),
        pan=doc.client_pan,
    )
    return rec


@router.patch("/{doc_id}/fields/{field_key}", response_model=DocumentRecord)
def correct_extracted_field(
    doc_id: str,
    field_key: str,
    payload: FieldCorrectionRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Allows Chartered Accountant / CA Staff to correct an extracted field value.
    Strictly preserves immutable original extracted value and citations, storing
    the corrected value separately with CA identity, mandatory reason, and timestamp.
    """
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")

    if payload.case_id and doc.case_id and doc.case_id != payload.case_id:
        raise HTTPException(status_code=403, detail="Access denied: tax case ownership mismatch.")

    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=payload.case_id or doc.case_id,
        require_ca_role=True,
        target_firm_id=doc.firm_id,
    )

    clean_reason = (payload.correction_reason or "").strip()
    if len(clean_reason) < 3:
        raise HTTPException(status_code=400, detail="Mandatory correction reason (min 3 characters) is required.")

    effective_field_key = payload.field_key or field_key
    updated_doc = repo.update_document_field_correction(
        doc_id=doc_id,
        field_key=effective_field_key,
        corrected_value=payload.corrected_value,
        reason=clean_reason,
        ca_identity=actor.actor_name,
        ca_actor_id=actor.actor_id,
        ca_actor_role=actor.role,
    )
    if updated_doc:
        try:
            from ..services.financial_persistence_service import (
                persist_document_json_and_excel,
                persist_consolidated_json_and_excel,
            )
            from ..services.canonical_service import CanonicalTaxCaseService
            from ..services.filing_lifecycle import invalidate_active_approvals_if_drifted

            persist_document_json_and_excel(
                db=db,
                doc=updated_doc,
                actor_label=f"{actor.actor_name} ({actor.role})",
            )
            repo.invalidate_downstream_approvals_and_artifacts(
                firm_id=updated_doc.firm_id,
                client_id=updated_doc.client_id,
                case_id=updated_doc.case_id,
                reason=f"Field '{effective_field_key}' corrected in {updated_doc.filename}",
            )
            canon_obj = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
                db=db,
                firm_id=updated_doc.firm_id,
                client_id=updated_doc.client_id,
                case_id=updated_doc.case_id,
                actor_id=actor.actor_id,
                actor_name=actor.actor_name,
                actor_role=actor.role,
                force_refresh_sources=True,
            )
            invalidate_active_approvals_if_drifted(
                db=db,
                canon=canon_obj,
                actor_id=actor.actor_id,
                actor_name=actor.actor_name,
                actor_role=actor.role,
                reason=f"Field '{effective_field_key}' corrected in {updated_doc.filename}",
            )
            persist_consolidated_json_and_excel(
                db=db,
                firm_id=updated_doc.firm_id,
                client_id=updated_doc.client_id,
                case_id=updated_doc.case_id,
                actor_label=f"{actor.actor_name} ({actor.role})",
            )
        except Exception:
            db.rollback()

    rec = _db_doc_to_record(updated_doc)
    corr_entry = rec.corrected_fields.get(effective_field_key, {})

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="EXTRACTED_FIELD_CORRECTED",
        details=(
            f"Corrected field '{effective_field_key}' in doc '{doc.filename}' ({doc_id}). "
            f"Original: {corr_entry.get('original_value')} -> Corrected: {payload.corrected_value}. "
            f"Reason: {clean_reason}"
        ),
        pan=doc.client_pan,
    )
    return rec


@router.patch("/{doc_id}/fields/{field_key}/verify", response_model=DocumentRecord)
def verify_extracted_field(
    doc_id: str,
    field_key: str,
    payload: Optional[FieldVerifyRequest] = None,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Marks a specific extracted field as VERIFIED by CA staff/partner."""
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")

    if payload and payload.case_id and doc.case_id and doc.case_id != payload.case_id:
        raise HTTPException(status_code=403, detail="Access denied: tax case ownership mismatch.")

    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=(payload.case_id if payload else None) or doc.case_id,
        require_ca_role=True,
        target_firm_id=doc.firm_id,
    )

    effective_field_key = (payload.field_key if payload and payload.field_key else None) or field_key
    updated_doc = repo.verify_document_field(
        doc_id=doc_id,
        field_key=effective_field_key,
        ca_identity=actor.actor_name,
        ca_actor_id=actor.actor_id,
        ca_actor_role=actor.role,
    )
    if updated_doc:
        try:
            from ..services.financial_persistence_service import persist_document_json_and_excel
            persist_document_json_and_excel(
                db=db,
                doc=updated_doc,
                actor_label=f"{actor.actor_name} ({actor.role})",
            )
        except Exception:
            db.rollback()

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="EXTRACTED_FIELD_VERIFIED",
        details=f"Verified extracted field '{effective_field_key}' in doc '{doc.filename}' ({doc_id}).",
        pan=doc.client_pan,
    )
    return _db_doc_to_record(updated_doc)


# ==============================================================================
# AUTHENTICATED STEP 05 VAULT & LEGACY ROUTES (STRICT AUTH + OWNERSHIP CHECKS)
# ==============================================================================

def persist_document_with_versioning(
    *,
    db: Session,
    content: bytes,
    firm_id: str,
    client_id: str,
    pan_upper: str,
    customer_name: Optional[str],
    case_id: Optional[str],
    effective_ay: str,
    matched_cat: str,
    raw_filename: str,
    ext: str,
    content_type: str,
    checklist_item_ids: List[str],
    unlock_passwords: List[str],
    actor_label: str,
    reject_duplicates: bool = False,
    manual_document_type: Optional[str] = None,
    integrity_warnings: Optional[List[str]] = None,
) -> DBUploadedDocument:
    """
    Shared Phase 01–08 upload pipeline:
    1) Computes SHA-256 and checks case-level duplicates across 4 levels without overwriting existing files
    2) Assigns sequential version_number for updated/corrected uploads in the same category
    3) Saves original file atomically inside 01_original_documents/
    4) Runs local deterministic extraction + PAN/AY cross-customer consistency checks
    5) Persists document, version, extraction job, and generated artifact rows in SQLite
    """
    from pathlib import Path
    import hashlib
    from ..services.duplicate_detector import (
        check_identity_and_period_consistency,
        evaluate_four_level_duplicates,
    )

    repo = TaxpayerRepository(db)
    original_name = Path(raw_filename or "uploaded_document.pdf").name
    clean_name = sanitize_filename(original_name)
    sha256_hash = hashlib.sha256(content).hexdigest()
    firm_policy = get_firm_retention_policy(db, firm_id)

    existing_case_docs = repo.get_documents_by_client_id(client_id, case_id=case_id)
    existing_dup = repo.find_duplicate_in_case(
        firm_id=firm_id,
        client_id=client_id,
        file_hash_sha256=sha256_hash,
        case_id=case_id,
    )
    if existing_dup and reject_duplicates:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate file already uploaded in this case (document_id={existing_dup.id}, sha256={sha256_hash[:12]}).",
        )

    is_duplicate = existing_dup is not None
    duplicate_of_id = existing_dup.id if existing_dup else None

    if is_duplicate and existing_dup.storage_path and os.path.exists(existing_dup.storage_path):
        # Preserve original immutable file without duplicating or overwriting disk bytes
        storage_meta = {
            "storage_path": existing_dup.storage_path,
            "sha256": sha256_hash,
            "size_bytes": len(content),
            "storage_encrypted": bool(existing_dup.storage_encrypted),
            "retention_until": existing_dup.retention_until,
            "sanitized_filename": clean_name,
        }
        version_number = existing_dup.version_number or 1
        parent_doc_id = existing_dup.parent_document_id
        is_latest_version = False
    else:
        _SINGLE_STATEMENT_VERSIONED_CATS = {"FORM_16", "FORM_26AS", "AIS", "TIS", "AIS_TIS"}
        prev_doc = (
            repo.get_latest_category_document(
                firm_id=firm_id,
                client_id=client_id,
                category=matched_cat,
                case_id=case_id,
            )
            if matched_cat in _SINGLE_STATEMENT_VERSIONED_CATS
            else None
        )
        version_number = (prev_doc.version_number + 1) if prev_doc else 1
        parent_doc_id = prev_doc.id if prev_doc else None
        is_latest_version = True
        try:
            storage_meta = PrivateStorageService.save_private_file(
                data=content,
                firm_id=firm_id,
                client_id=client_id,
                case_id=case_id,
                bucket="01_original_documents",
                filename=clean_name,
                assessment_year=effective_ay,
                document_category=matched_cat,
                firm_policy=firm_policy,
                customer_name=customer_name,
                db=db,
            )
        except StorageIntegrityError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    outcome = extract_document_bytes(
        content=content,
        cat_upper=matched_cat,
        ext=ext,
        filename=clean_name,
        unlock_passwords=unlock_passwords,
        default_page_count=1,
        manual_document_type=manual_document_type,
    )
    extracted_data = outcome["extracted_data"]
    citations_data = outcome["citations"]
    processing_status = outcome["processing_status"]
    extraction_engine = outcome["extraction_engine"]
    evidence_score = outcome["evidence_score"]
    page_count = outcome["page_count"]

    if isinstance(extracted_data, dict):
        from ..services.financial_persistence_service import strict_null_clean
        extracted_data = strict_null_clean(extracted_data)
        dup_eval = evaluate_four_level_duplicates(
            existing_docs=existing_case_docs,
            new_sha256=sha256_hash,
            new_extracted_data=extracted_data,
            new_category=matched_cat,
            new_filename=clean_name,
        )
        id_check = check_identity_and_period_consistency(
            extracted_data=extracted_data,
            client_pan=pan_upper,
            expected_ay=effective_ay,
        )
        extracted_data["_phase8_duplicate_analysis"] = dup_eval
        extracted_data["_phase8_identity_check"] = id_check
        if integrity_warnings:
            extracted_data["_phase8_validation_warnings"] = list(integrity_warnings)

        if dup_eval.get("is_duplicate_or_possible") and not is_duplicate:
            is_duplicate = True
            duplicate_of_id = dup_eval.get("primary_match_doc_id")
            if reject_duplicates:
                raise HTTPException(
                    status_code=409,
                    detail=f"Possible duplicate detected ({dup_eval.get('duplicate_label')}): matches document '{duplicate_of_id}'.",
                )
        if dup_eval.get("supersedes_doc_id") and not parent_doc_id:
            parent_doc_id = dup_eval["supersedes_doc_id"]
        if id_check.get("pan_mismatch") or dup_eval.get("requires_ca_review"):
            extracted_data["document_state"] = DocumentProcessingStatusEnum.REVIEW_REQUIRED.value

    db_doc = repo.save_document(
        pan=pan_upper,
        filename=clean_name,
        original_filename=original_name,
        category=matched_cat,
        page_count=page_count,
        extracted_data=extracted_data,
        citations=citations_data,
        client_id=client_id,
        case_id=case_id,
        assessment_year=effective_ay,
        checklist_item_ids=checklist_item_ids,
        file_size_bytes=len(content),
        file_hash_sha256=sha256_hash,
        file_type=content_type or "application/pdf",
        storage_path=storage_meta["storage_path"],
        processing_status=processing_status,
        ca_review_status=CAReviewStatusEnum.PENDING_REVIEW.value,
        extraction_engine=extraction_engine,
        evidence_score=evidence_score,
        firm_id=firm_id,
        storage_encrypted=bool(storage_meta["storage_encrypted"]),
        retention_until=storage_meta["retention_until"],
        version_number=version_number,
        parent_document_id=parent_doc_id,
        is_latest_version=is_latest_version,
        is_duplicate=is_duplicate,
        duplicate_of_doc_id=duplicate_of_id,
        extracted_json_path=None,
    )
    if isinstance(extracted_data, dict) and extracted_data.get("field_evidence"):
        stamped = stamp_document_id_on_evidence(extracted_data, db_doc.id)
        db_doc.extracted_data_json = json.dumps(stamped, default=str)
        db.commit()
        db.refresh(db_doc)

    persisted_json_path: Optional[str] = None
    try:
        from ..services.financial_persistence_service import persist_document_json_and_excel
        repo.record_document_version_and_job(
            doc=db_doc,
            sanitized_filename=clean_name,
            actor_label=actor_label,
            extracted_json_path=None,
            job_status=processing_status,
            artifact_info=None,
        )
        persisted_artifacts = persist_document_json_and_excel(
            db=db,
            doc=db_doc,
            actor_label=actor_label,
            customer_name=customer_name,
        )
        persisted_json_path = persisted_artifacts["json_artifact"].storage_path
        from ..db.models import DBExtractionJob
        latest_job = (
            db.query(DBExtractionJob)
            .filter(DBExtractionJob.document_id == db_doc.id)
            .order_by(DBExtractionJob.started_at.desc())
            .first()
        )
        if latest_job and persisted_json_path:
            latest_job.extracted_json_path = persisted_json_path
            db.commit()
    except Exception as persist_exc:
        print(f"[Extraction Persistence Warning] doc_id={getattr(db_doc, 'id', 'unknown')}: {persist_exc}")
        db.rollback()

    return db_doc


@router.post("/upload", response_model=DocumentRecord)
async def upload_document(
    file: UploadFile = File(...),
    client_pan: Optional[str] = Form(None),
    client_id: Optional[str] = Form(None),
    case_id: Optional[str] = Form(None),
    assessment_year: Optional[str] = Form(None),
    category: str = Form(DocumentCategoryEnum.OTHER_PROOF.value),
    checklist_item_ids: Optional[str] = Form(None),
    reject_duplicates: bool = Form(False),
    strict_validation: bool = Form(False),
    manual_document_type: Optional[str] = Form(None),
    document_password: Optional[str] = Form(None),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Uploads a document to private storage with mandatory authentication, case & client
    ownership checks, SHA-256 integrity hashing, and deterministic PDF extraction.
    """
    repo = TaxpayerRepository(db)
    db_client = None
    target_firm_id = actor.firm_id
    if client_id:
        db_client = repo.get_client_by_id(client_id, firm_id=actor.firm_id)
        if not db_client:
            other = repo.get_client_by_id(client_id)
            if other:
                target_firm_id = other.firm_id
                assert_client_case_access(actor, target_client_id=other.id, target_firm_id=other.firm_id)
    if not db_client and client_pan:
        db_client = repo.get_client_by_pan(client_pan.upper(), firm_id=actor.firm_id)
        if not db_client:
            other = repo.get_client_by_pan(client_pan.upper())
            if other:
                target_firm_id = other.firm_id
                assert_client_case_access(actor, target_client_id=other.id, target_firm_id=other.firm_id)

    resolved_client = db_client
    if not resolved_client and actor.firm_id == "firm-sharma-01":
        if client_id:
            resolved_client = case_manager.get_client_by_id(client_id)
        if not resolved_client and client_pan:
            resolved_client = case_manager.get_client(client_pan.upper())

    if not resolved_client:
        raise HTTPException(
            status_code=403,
            detail="Client case ownership mismatch or client not found.",
        )

    if client_id and resolved_client.id != client_id:
        raise HTTPException(status_code=403, detail="Client case ownership mismatch.")
    if client_pan and resolved_client.pan != client_pan.upper():
        raise HTTPException(status_code=403, detail="Client PAN/ID ownership mismatch.")

    effective_client_id = resolved_client.id
    pan_upper = resolved_client.pan

    assert_client_case_access(
        actor,
        target_client_id=effective_client_id,
        target_case_id=case_id,
        require_ca_role=False,
        target_firm_id=target_firm_id,
    )

    filename = file.filename or "uploaded_document.pdf"
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    content = await file.read()
    file_size = len(content)
    if file_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds maximum allowed limit of 25MB.")
    if file_size == 0:
        raise HTTPException(status_code=400, detail="Cannot upload empty file.")

    from ..services.duplicate_detector import inspect_file_integrity_and_mime
    integrity = inspect_file_integrity_and_mime(content, filename, ext, file.content_type)
    if integrity.get("hard_reject") or (strict_validation and integrity.get("is_corrupted")):
        raise HTTPException(status_code=400, detail=integrity.get("error") or "Invalid or corrupted file upload.")
    actual_mime = integrity.get("actual_mime") or file.content_type or "application/pdf"

    effective_firm_id = target_firm_id or actor.firm_id or "firm-sharma-01"
    db_tax_case = (
        db.query(DBTaxCase)
        .filter(DBTaxCase.id == case_id, DBTaxCase.firm_id == effective_firm_id)
        .first()
        if case_id
        else None
    )
    effective_ay = (
        assessment_year
        or (db_tax_case.assessment_year if db_tax_case and db_tax_case.assessment_year else None)
        or case_manager.get_client_assessment_year(pan_upper, case_id=case_id)
    )
    matched_cat = category.upper()
    valid_categories = [c.value for c in DocumentCategoryEnum]
    if matched_cat not in valid_categories:
        matched_cat = DocumentCategoryEnum.OTHER_PROOF.value

    parsed_checklist_item_ids: List[str] = []
    if checklist_item_ids:
        try:
            parsed_checklist_item_ids = json.loads(checklist_item_ids)
            if not isinstance(parsed_checklist_item_ids, list):
                parsed_checklist_item_ids = [str(checklist_item_ids)]
        except Exception:
            parsed_checklist_item_ids = [s.strip() for s in checklist_item_ids.split(",") if s.strip()]

    unlock_passwords = _build_client_unlock_passwords(resolved_client, pan_upper)
    if document_password and document_password.strip() and document_password.strip() not in unlock_passwords:
        unlock_passwords.insert(0, document_password.strip())
    db_doc = persist_document_with_versioning(
        db=db,
        content=content,
        firm_id=effective_firm_id,
        client_id=effective_client_id or pan_upper,
        pan_upper=pan_upper,
        customer_name=getattr(resolved_client, "name", None),
        case_id=case_id,
        effective_ay=effective_ay,
        matched_cat=matched_cat,
        raw_filename=filename,
        ext=ext,
        content_type=actual_mime,
        checklist_item_ids=parsed_checklist_item_ids,
        unlock_passwords=unlock_passwords,
        actor_label=f"{actor.actor_name} ({actor.role})",
        reject_duplicates=reject_duplicates,
        manual_document_type=manual_document_type,
        integrity_warnings=integrity.get("warnings"),
    )
    sha256_hash = db_doc.file_hash_sha256 or ""
    extracted_data = json.loads(db_doc.extracted_data_json or "{}")
    processing_status = db_doc.processing_status or DocumentProcessingStatusEnum.PARSED.value
    extraction_engine = db_doc.extraction_engine or "DETERMINISTIC_PDF"

    if extraction_engine in SUPPORTED_ENGINE_NAMES and processing_status == DocumentProcessingStatusEnum.PARSED.value:
        _sync_extracted_to_case_manager(pan_upper, matched_cat, db_doc.filename, db_doc.id, extracted_data)

    try:
        from ..services.canonical_service import CanonicalTaxCaseService
        CanonicalTaxCaseService.ensure_and_sync_canonical_case(
            db=db,
            firm_id=target_firm_id,
            client_id=effective_client_id,
            case_id=case_id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            force_refresh_sources=True,
        )
    except Exception:
        pass

    repo.add_audit_log(
        firm_id=target_firm_id or actor.firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_DUPLICATE_DETECTED" if db_doc.is_duplicate else "DOCUMENT_UPLOADED",
        client_name=getattr(resolved_client, "name", None),
        pan=pan_upper,
        details=(
            f"Stored '{db_doc.filename}' ({matched_cat}, v{db_doc.version_number}) in confined vault "
            f"[Duplicate={db_doc.is_duplicate}, Encrypted={db_doc.storage_encrypted}, SHA-256={sha256_hash[:12]}...]."
        ),
        category="Document Vault",
    )

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_UPLOADED",
        details=(
            f"Uploaded '{db_doc.filename}' ({matched_cat}) for client {effective_client_id}. "
            f"Size: {file_size} bytes. SHA-256: {sha256_hash[:12]}... "
            f"Engine: {extraction_engine}, Status: {processing_status}."
        ),
        pan=pan_upper,
    )

    return _db_doc_to_record(db_doc)


@router.patch("/{doc_id}/status", response_model=DocumentRecord)
def update_document_review_status(
    doc_id: str,
    payload: DocumentStatusUpdateRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Updates CA review status:
    PENDING_REVIEW -> VERIFIED, REJECTED, or WAIVED with mandatory reason.
    Strictly enforces CA role & ownership checks.
    """
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")

    assert_client_case_access(actor, target_client_id=doc.client_id, target_case_id=doc.case_id, require_ca_role=True, target_firm_id=doc.firm_id)

    valid_statuses = [s.value for s in CAReviewStatusEnum]
    new_status = payload.ca_review_status.upper()
    if new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid review status. Must be one of: {valid_statuses}")

    if new_status == CAReviewStatusEnum.WAIVED.value and not (payload.waive_reason or "").strip():
        raise HTTPException(status_code=400, detail="Waive reason is mandatory when waiving a document.")

    updated_doc = repo.update_document_status(
        doc_id=doc_id,
        ca_review_status=new_status,
        review_notes=payload.review_notes,
        waive_reason=payload.waive_reason,
    )
    if updated_doc:
        try:
            from ..services.financial_persistence_service import (
                persist_document_json_and_excel,
                persist_consolidated_json_and_excel,
            )
            from ..services.canonical_service import CanonicalTaxCaseService
            from ..services.filing_lifecycle import invalidate_active_approvals_if_drifted

            persist_document_json_and_excel(
                db=db,
                doc=updated_doc,
                actor_label=f"{actor.actor_name} ({actor.role})",
            )
            repo.invalidate_downstream_approvals_and_artifacts(
                firm_id=updated_doc.firm_id,
                client_id=updated_doc.client_id,
                case_id=updated_doc.case_id,
                reason=f"Document '{updated_doc.filename}' review status -> {new_status}",
            )
            canon_obj = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
                db=db,
                firm_id=updated_doc.firm_id,
                client_id=updated_doc.client_id,
                case_id=updated_doc.case_id,
                actor_id=actor.actor_id,
                actor_name=actor.actor_name,
                actor_role=actor.role,
                force_refresh_sources=True,
            )
            invalidate_active_approvals_if_drifted(
                db=db,
                canon=canon_obj,
                actor_id=actor.actor_id,
                actor_name=actor.actor_name,
                actor_role=actor.role,
                reason=f"Document '{updated_doc.filename}' review status -> {new_status}",
            )
            persist_consolidated_json_and_excel(
                db=db,
                firm_id=updated_doc.firm_id,
                client_id=updated_doc.client_id,
                case_id=updated_doc.case_id,
                actor_label=f"{actor.actor_name} ({actor.role})",
            )
        except Exception:
            db.rollback()

    repo.add_audit_log(
        firm_id=doc.firm_id,
        case_id=doc.case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_REVIEW_UPDATED",
        pan=updated_doc.client_pan,
        details=(
            f"Document '{updated_doc.filename}' ({doc_id}) CA review status updated to {new_status}. "
            f"Notes: {payload.review_notes or 'None'}. Reason: {payload.waive_reason or 'N/A'}"
        ),
        category="Document Vault",
    )

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_REVIEW_UPDATED",
        details=(
            f"Document '{updated_doc.filename}' ({doc_id}) CA review status updated to {new_status}. "
            f"Notes: {payload.review_notes or 'None'}. Reason: {payload.waive_reason or 'N/A'}"
        ),
        pan=updated_doc.client_pan,
    )

    return _db_doc_to_record(updated_doc)


class RevisionResolutionRequest(BaseModel):
    action: str  # ACCEPT_REVISION_SUPERSEDE_PREVIOUS | MARK_AS_DUPLICATE_IGNORE | KEEP_BOTH_SEPARATE_PERIODS
    target_previous_doc_id: Optional[str] = None
    ca_notes: str = Field(..., min_length=3, description="Mandatory CA justification for revision/duplicate decision")


@router.post("/{doc_id}/resolve-revision", response_model=DocumentRecord)
def resolve_document_revision_or_duplicate(
    doc_id: str,
    payload: RevisionResolutionRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Phase 08 CA revision & duplicate resolution:
      - ACCEPT_REVISION_SUPERSEDE_PREVIOUS: approves this version and marks prior doc SUPERSEDED so amounts never double-count
      - MARK_AS_DUPLICATE_IGNORE: rejects duplicate upload while keeping immutable storage & audit history
      - KEEP_BOTH_SEPARATE_PERIODS: marks non-duplicate complementary period (e.g., Q1-Q2 vs Q3-Q4)
    Invalidates affected downstream approvals & reports so recomputation uses the latest reviewed set.
    """
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")

    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=doc.case_id,
        require_ca_role=True,
        target_firm_id=doc.firm_id,
    )

    act = (payload.action or "").strip().upper()
    valid_actions = ("ACCEPT_REVISION_SUPERSEDE_PREVIOUS", "MARK_AS_DUPLICATE_IGNORE", "KEEP_BOTH_SEPARATE_PERIODS")
    if act not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Invalid action '{act}'. Must be one of {valid_actions}")

    prev_id = payload.target_previous_doc_id or doc.parent_document_id or doc.duplicate_of_doc_id
    if act == "ACCEPT_REVISION_SUPERSEDE_PREVIOUS":
        if prev_id and prev_id != doc.id:
            prev_doc = repo.get_document_by_id(prev_id)
            if prev_doc and prev_doc.client_id == doc.client_id:
                prev_doc.processing_status = DocumentProcessingStatusEnum.SUPERSEDED.value
                prev_doc.is_latest_version = False
                prev_doc.ca_review_status = CAReviewStatusEnum.REJECTED.value
                prev_doc.review_notes = f"Superseded by v{doc.version_number} ({doc.id}): {payload.ca_notes}"
        doc.is_latest_version = True
        doc.is_duplicate = False
        doc.processing_status = DocumentProcessingStatusEnum.CA_REVIEWED.value
        doc.ca_review_status = CAReviewStatusEnum.VERIFIED.value
        doc.review_notes = f"Accepted revision (supersedes {prev_id or 'prior'}): {payload.ca_notes}"
    elif act == "MARK_AS_DUPLICATE_IGNORE":
        doc.is_duplicate = True
        doc.is_latest_version = False
        doc.processing_status = DocumentProcessingStatusEnum.DUPLICATE_DETECTED.value
        doc.ca_review_status = CAReviewStatusEnum.REJECTED.value
        doc.review_notes = f"Confirmed duplicate/ignored: {payload.ca_notes}"
    else:
        doc.is_duplicate = False
        doc.is_latest_version = True
        doc.ca_review_status = CAReviewStatusEnum.VERIFIED.value
        doc.review_notes = f"Kept as distinct period/document: {payload.ca_notes}"

    db.commit()
    db.refresh(doc)

    try:
        from ..services.canonical_service import CanonicalTaxCaseService
        from ..services.filing_lifecycle import invalidate_active_approvals_if_drifted

        repo.invalidate_downstream_approvals_and_artifacts(
            firm_id=doc.firm_id,
            client_id=doc.client_id,
            case_id=doc.case_id,
            reason=f"Document revision decision ({act}) on '{doc.filename}'",
        )
        canon_obj = CanonicalTaxCaseService.ensure_and_sync_canonical_case(
            db=db,
            firm_id=doc.firm_id,
            client_id=doc.client_id,
            case_id=doc.case_id,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            force_refresh_sources=True,
        )
        invalidate_active_approvals_if_drifted(
            db=db,
            canon=canon_obj,
            actor_id=actor.actor_id,
            actor_name=actor.actor_name,
            actor_role=actor.role,
            reason=f"Document revision decision ({act}) on '{doc.filename}'",
        )
    except Exception as persist_exc:
        print(f"[Extraction Persistence Warning] doc_id={getattr(db_doc, 'id', 'unknown')}: {persist_exc}")
        db.rollback()

    repo.add_audit_log(
        firm_id=doc.firm_id,
        case_id=doc.case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_REVISION_RESOLVED",
        pan=doc.client_pan,
        details=f"Resolved '{doc.filename}' ({doc.id}) with action={act}, prior={prev_id}. Notes: {payload.ca_notes}",
        category="Document Vault",
    )
    return _db_doc_to_record(doc)


@router.post("/request-missing", response_model=MissingDocDraftNotice)
def request_missing_documents(
    payload: MissingDocRequestPayload,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Generates a draft missing-document request notice for Email & WhatsApp outreach.
    Strictly requires CA role, firm isolation & client/case ownership; does NOT transmit real messages.
    """
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        client_id=payload.client_id,
        pan=payload.client_pan,
        case_id=payload.case_id,
        require_ca_role=True,
    )
    pan_upper = (client.pan if client else (payload.client_pan or "")).upper()
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{payload.client_id or pan_upper}' not found.")

    if not payload.checklist_item_ids:
        raise HTTPException(status_code=400, detail="At least one missing checklist item ID must be specified.")

    client_name = client.name
    client_email = client.email or "client@example.com"
    client_mobile = client.mobile or "+91 98000 00000"

    label_map = {
        "salary-form16": "Form 16 (Part A & B) with Employer Signature",
        "salary-multiple-f16": "Form 16 / Salary Slips from All Employers",
        "hp-interest-cert": "Housing Loan Interest & Principal Repayment Certificate",
        "hp-rent-agreement": "Rent Agreement & Rent Receipt Proofs",
        "bp-pnl-balancesheet": "Audited Profit & Loss Statement and Balance Sheet",
        "bp-44ad-bank-statement": "12-Month Current/Savings Bank Statement for Presumptive Turnover",
        "cg-broker-statement": "Capital Gains Realized P&L Statement (Zerodha/Groww/CAMS/KFintech)",
        "cg-property-deeds": "Registered Purchase Deed, Sale Deed & Cost of Improvement Receipts",
        "os-bank-interest": "Consolidated Interest Certificates (Savings & Term Deposits)",
        "tax-26as-traces": "Form 26AS Annual Tax Statement from TRACES",
        "tax-ais-tis": "AIS & TIS Statement from Income Tax e-Filing Portal",
        "tax-advance-challans": "Advance Tax / Self-Assessment Tax Payment Challans",
        "ded-80c-receipts": "Section 80C Investment Receipts (ELSS, PPF, LIC, Children Tuition Fee)",
        "ded-80d-mediclaim": "Section 80D Health Insurance Premium Receipts & Preventive Checkup",
    }

    missing_items_structured = []
    item_bullets_email = []
    item_bullets_wa = []

    for idx, item_id in enumerate(payload.checklist_item_ids):
        item_title = label_map.get(item_id, item_id.replace("-", " ").title())
        missing_items_structured.append({"id": item_id, "title": item_title})
        item_bullets_email.append(f"  {idx+1}. {item_title}")
        item_bullets_wa.append(f"• *{item_title}*")

    items_text_email = "\n".join(item_bullets_email)
    items_text_wa = "\n".join(item_bullets_wa)
    ay_label = case_manager.get_client_assessment_year(pan_upper, case_id=payload.case_id)

    email_body = f"""Dear {client_name},

Greetings from your Tax Advisory Team at CA Bharat AI.

We are currently compiling your statutory Income Tax Return computation for {ay_label}. During our initial tax discovery and document reconciliation, we identified that the following supporting documents are still pending:

{items_text_email}

{f"Special Note from your CA: {payload.custom_notes}" if payload.custom_notes else ""}

Please upload these documents securely through your dedicated client document vault or reply to this communication at your earliest convenience to avoid filing delays.

Warm regards,
Tax & Regulatory Practice
CA Bharat AI Advisory Services
"""

    whatsapp_body = f"""*CA Bharat AI Tax Advisory*
Hello *{client_name}* (PAN: {pan_upper[:5]}***{pan_upper[-2:]}),

To finalize your {ay_label} Income Tax Return filing, our CA team requires the following pending documents:

{items_text_wa}

{f"📌 Note: {payload.custom_notes}" if payload.custom_notes else ""}

📲 Please upload these directly via your CA Bharat secure client portal link.

Thank you!
_CA Bharat AI Compliance Team_"""

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="MISSING_DOCS_REQUESTED",
        details=(
            f"Generated missing documents request for {client_name} ({pan_upper}). "
            f"Requested items: {payload.checklist_item_ids}. Outreach channels: Email ({client_email}), WhatsApp ({client_mobile})."
        ),
        pan=pan_upper,
    )

    return MissingDocDraftNotice(
        recipient_name=client_name,
        recipient_email=client_email,
        recipient_mobile=client_mobile,
        subject=f"Document Request: Finalizing your ITR Filing for {ay_label} - {pan_upper}",
        email_body=email_body,
        whatsapp_body=whatsapp_body,
        missing_items=missing_items_structured,
        is_simulated_dispatch=True,
        notice_disclaimer="Draft outreach preview only. No external SMS/email transmission performed.",
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


class ManualClassificationRequest(BaseModel):
    document_type: str
    document_password: Optional[str] = None


@router.patch("/{doc_id}/classification", response_model=DocumentRecord)
def override_document_classification(
    doc_id: str,
    payload: ManualClassificationRequest,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Allows CA Partner/Staff to manually set a document's classification when auto-classification is uncertain."""
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")

    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=doc.case_id,
        require_ca_role=True,
        target_firm_id=doc.firm_id,
    )

    from ..parsers.doc_classifier import CANONICAL_TYPE_TO_CATEGORY
    manual_type = payload.document_type.strip().upper()
    if not manual_type:
        raise HTTPException(status_code=400, detail="document_type is required.")
    mapped_cat = CANONICAL_TYPE_TO_CATEGORY.get(manual_type, doc.category or "OTHER_PROOF")

    file_bytes = PrivateStorageService.read_private_file(
        storage_path=doc.storage_path,
        expected_sha256=doc.file_hash_sha256,
        is_encrypted=bool(getattr(doc, "storage_encrypted", False)),
    )
    _, ext = os.path.splitext((doc.filename or "").lower())
    client = case_manager.get_client_by_id(doc.client_id) if doc.client_id else case_manager.get_client(doc.client_pan)
    unlock_passwords = _build_client_unlock_passwords(client, doc.client_pan)
    if payload.document_password and payload.document_password.strip():
        unlock_passwords.insert(0, payload.document_password.strip())

    outcome = extract_document_bytes(
        content=file_bytes,
        cat_upper=mapped_cat,
        ext=ext,
        filename=doc.filename,
        unlock_passwords=unlock_passwords,
        default_page_count=doc.page_count or 1,
        for_reextract=True,
        manual_document_type=manual_type,
    )
    doc.category = mapped_cat
    updated = repo.save_document_extraction(
        doc_id=doc.id,
        extracted_data=stamp_document_id_on_evidence(outcome["extracted_data"], doc.id),
        citations=outcome["citations"],
        extraction_engine=outcome["extraction_engine"],
        processing_status=outcome["processing_status"],
        evidence_score=outcome["evidence_score"],
        page_count=outcome["page_count"],
    )
    if updated:
        try:
            from ..services.financial_persistence_service import persist_document_json_and_excel
            persist_document_json_and_excel(
                db=db,
                doc=updated,
                actor_label=f"{actor.actor_name} ({actor.role})",
            )
        except Exception:
            db.rollback()
    return _db_doc_to_record(updated)


def _serve_document_stage_artifact(
    *,
    doc_id: str,
    artifact_type: str,
    media_type: str,
    actor: ActorContext,
    db: Session,
) -> Response:
    from ..services.financial_persistence_service import persist_document_json_and_excel

    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=doc.case_id,
        require_ca_role=False,
        target_firm_id=doc.firm_id,
    )
    art = repo.get_latest_generated_artifact(
        firm_id=doc.firm_id or actor.firm_id,
        client_id=doc.client_id or doc.client_pan,
        artifact_type=artifact_type,
        case_id=doc.case_id,
        source_document_id=doc.id,
    )
    if not art or not art.storage_path or not os.path.exists(art.storage_path):
        res = persist_document_json_and_excel(
            db=db,
            doc=doc,
            actor_label=f"{actor.actor_name} ({actor.role})",
        )
        art = res["json_artifact"] if artifact_type == "EXTRACTED_JSON" else res["excel_artifact"]

    try:
        raw_bytes = PrivateStorageService.read_private_file(
            storage_path=art.storage_path,
            expected_sha256=art.sha256,
            is_encrypted=False,
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    clean_name = sanitize_filename(art.filename)
    repo.add_audit_log(
        firm_id=doc.firm_id,
        case_id=doc.case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_ARTIFACT_DOWNLOADED",
        pan=doc.client_pan,
        details=f"Downloaded {artifact_type} '{clean_name}' v{art.version_number} for document '{doc_id}'.",
        category="Deliverable Generation",
    )
    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{clean_name}"',
            "X-Content-Type-Options": "nosniff",
            "X-Artifact-ID": art.id,
            "X-Artifact-Version": str(art.version_number),
            "X-File-SHA256": art.sha256,
            "X-Review-Locked": "true" if art.review_locked else "false",
            "Cache-Control": "no-store, private",
        },
    )


@router.get("/{doc_id}/extracted-json")
def download_document_extracted_json(
    doc_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads persisted structured extracted JSON (02_extracted_json/) for an authorized document."""
    return _serve_document_stage_artifact(
        doc_id=doc_id,
        artifact_type="EXTRACTED_JSON",
        media_type="application/json",
        actor=actor,
        db=db,
    )


@router.get("/{doc_id}/extracted-excel")
def download_document_extracted_excel(
    doc_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Downloads persisted 6-sheet extracted Excel workbook (03_extracted_excel/) for an authorized document."""
    return _serve_document_stage_artifact(
        doc_id=doc_id,
        artifact_type="DOCUMENT_EXTRACTED_EXCEL",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        actor=actor,
        db=db,
    )


@router.get("/{doc_id}/download")
def download_document(
    doc_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Authenticated private document download with tenant/client/case ownership check,
    optional Fernet decryption, read-time SHA-256 tamper verification, and access audit log.
    """
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")

    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=doc.case_id,
        require_ca_role=False,
        target_firm_id=doc.firm_id,
    )

    file_bytes: Optional[bytes] = None
    if doc.storage_path:
        try:
            file_bytes = PrivateStorageService.read_private_file(
                storage_path=doc.storage_path,
                expected_sha256=doc.file_hash_sha256,
                is_encrypted=bool(getattr(doc, "storage_encrypted", False)),
            )
        except StorageIntegrityError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    elif doc.id in SEEDED_SAMPLE_FILES and os.path.exists(SEEDED_SAMPLE_FILES[doc.id]):
        with open(SEEDED_SAMPLE_FILES[doc.id], "rb") as sf:
            file_bytes = sf.read()

    if file_bytes is None:
        raise HTTPException(status_code=404, detail="Document binary not found in persistent private storage.")

    clean_filename = sanitize_filename(doc.filename or f"{doc_id}.pdf")
    repo.add_audit_log(
        firm_id=doc.firm_id,
        case_id=doc.case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_ACCESSED",
        pan=doc.client_pan,
        details=f"Downloaded private document '{clean_filename}' ({doc_id}) after SHA-256 verification.",
        category="Document Vault",
    )

    return Response(
        content=file_bytes,
        media_type=doc.file_type or "application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{clean_filename}"',
            "X-Content-Type-Options": "nosniff",
            "X-File-SHA256": doc.file_hash_sha256 or "",
            "Cache-Control": "no-store, private",
        },
    )


@router.delete("/{doc_id}")
def delete_document(
    doc_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Deletes a document record and purges unreferenced physical storage; blocked when legal_hold is active."""
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")

    assert_client_case_access(actor, target_client_id=doc.client_id, target_case_id=doc.case_id, require_ca_role=True, target_firm_id=doc.firm_id)

    if bool(getattr(doc, "legal_hold", False)):
        raise HTTPException(
            status_code=423,
            detail="Document is placed under Legal Hold and cannot be deleted until CA Partner releases the hold.",
        )

    pan = doc.client_pan
    filename = doc.filename
    storage_path = doc.storage_path
    firm_id = doc.firm_id
    case_id = doc.case_id

    success = repo.delete_document(doc_id)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to delete document from database.")

    if storage_path and os.path.exists(storage_path):
        other_refs = (
            db.query(DBUploadedDocument)
            .filter(DBUploadedDocument.storage_path == storage_path)
            .count()
        )
        if other_refs == 0:
            try:
                os.remove(storage_path)
            except Exception:
                pass

    repo.add_audit_log(
        firm_id=firm_id,
        case_id=case_id,
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_DELETED",
        pan=pan,
        details=f"Deleted document '{filename}' (ID: {doc_id}) for PAN {pan}.",
        category="Document Vault",
    )

    case_manager.log_event(
        actor=f"{actor.actor_name} ({actor.role})",
        action="DOCUMENT_DELETED",
        details=f"Deleted document '{filename}' (ID: {doc_id}) for PAN {pan}.",
        pan=pan,
    )

    return {"status": "SUCCESS", "deleted_id": doc_id, "message": f"Document {filename} removed successfully."}


@router.get("/{doc_id}/preview")
def get_document_preview_metadata(
    doc_id: str,
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Returns rich PDF page dimensions, normalized CSV/XLSX tables, and citations for the Left-Panel Workbench viewer."""
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=doc.case_id,
        require_ca_role=False,
        target_firm_id=doc.firm_id,
    )
    _, ext = os.path.splitext((doc.filename or "").lower())
    extracted = {}
    if doc.extracted_data_json:
        try:
            extracted = json.loads(doc.extracted_data_json) or {}
        except Exception:
            extracted = {}
    citations = _normalize_citations(json.loads(doc.citations_json) if doc.citations_json else [], doc.filename)

    pages_meta = []
    render_mode = "UNKNOWN"
    if ext == ".pdf" and doc.storage_path:
        import fitz as _fitz
        try:
            file_bytes = PrivateStorageService.read_private_file(
                storage_path=doc.storage_path,
                expected_sha256=doc.file_hash_sha256,
                is_encrypted=bool(getattr(doc, "storage_encrypted", False)),
            )
        except StorageIntegrityError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail)
        pdf = _fitz.open(stream=file_bytes, filetype="pdf")
        try:
            for idx in range(len(pdf)):
                rect = pdf[idx].rect
                pages_meta.append({
                    "page_number": idx + 1,
                    "width": round(rect.width, 2),
                    "height": round(rect.height, 2),
                })
        finally:
            pdf.close()
        render_mode = "PDF_PAGES"
    elif ext in (".csv", ".xlsx"):
        render_mode = "SPREADSHEET_TABLE"
    elif ext in (".png", ".jpg", ".jpeg"):
        render_mode = "IMAGE"
    elif ext == ".json":
        render_mode = "JSON"

    # Sanitize display rows against Excel/HTML formula surprises
    sheets = extracted.get("sheets")
    rows = extracted.get("rows")
    headers = extracted.get("headers")
    return {
        "doc_id": doc.id,
        "filename": doc.filename,
        "category": doc.category,
        "ext": ext,
        "render_mode": render_mode,
        "page_count": doc.page_count or len(pages_meta) or 1,
        "pages": pages_meta,
        "headers": [sanitize_excel_formula_injection(h) for h in headers] if isinstance(headers, list) else None,
        "rows": [[sanitize_excel_formula_injection(c) for c in r] for r in rows] if isinstance(rows, list) else None,
        "sheets": sheets,
        "citations": citations,
        "warnings": extracted.get("warnings") or [],
        "document_subtype": extracted.get("document_subtype"),
        "normalized_financials": extracted.get("normalized_financials") or {},
    }


@router.get("/{doc_id}/page/{page_num}")
def render_document_page_image(
    doc_id: str,
    page_num: int,
    zoom: float = Query(2.0, ge=0.5, le=4.0),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """Renders an individual PDF page or raw image file cleanly as PNG for Left-Panel side-by-side inspection."""
    repo = TaxpayerRepository(db)
    doc = repo.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    assert_client_case_access(
        actor,
        target_client_id=doc.client_id,
        target_case_id=doc.case_id,
        require_ca_role=False,
        target_firm_id=doc.firm_id,
    )
    if not doc.storage_path:
        raise HTTPException(status_code=404, detail="Stored document bytes unavailable.")
    try:
        file_bytes = PrivateStorageService.read_private_file(
            storage_path=doc.storage_path,
            expected_sha256=doc.file_hash_sha256,
            is_encrypted=bool(getattr(doc, "storage_encrypted", False)),
        )
    except StorageIntegrityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    _, ext = os.path.splitext((doc.filename or "").lower())
    if ext in (".png", ".jpg", ".jpeg"):
        media = "image/png" if ext == ".png" else "image/jpeg"
        return Response(content=file_bytes, media_type=media, headers={"Cache-Control": "no-store, private"})

    if ext != ".pdf":
        raise HTTPException(status_code=400, detail="Page image rendering is only supported for PDF and image files.")

    import fitz as _fitz
    pdf = _fitz.open(stream=file_bytes, filetype="pdf")
    try:
        if page_num < 1 or page_num > len(pdf):
            raise HTTPException(status_code=404, detail=f"Page {page_num} out of bounds (1..{len(pdf)}).")
        pix = pdf[page_num - 1].get_pixmap(matrix=_fitz.Matrix(zoom, zoom))
        return Response(content=pix.tobytes("png"), media_type="image/png", headers={"Cache-Control": "no-store, private"})
    finally:
        pdf.close()


@router.get("/{pan}", response_model=List[DocumentRecord])
def get_client_documents_legacy(
    pan: str,
    case_id: Optional[str] = Query(None, description="Optional tax case ID filter"),
    actor: ActorContext = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
):
    """
    Legacy compatibility endpoint to fetch client documents by PAN.
    Enforces strict authentication, role checks, and client/case ownership validation.
    Prefer `GET /api/documents/client/{client_id}` to avoid PAN in URLs.
    """
    pan_upper = pan.upper()
    client = resolve_authorized_client(
        db=db,
        actor=actor,
        pan=pan_upper,
        case_id=case_id,
        require_ca_role=False,
    )
    repo = TaxpayerRepository(db)
    db_docs = [d for d in repo.get_documents_by_pan(pan_upper, case_id=case_id) if (d.firm_id or "firm-sharma-01") == actor.firm_id]
    return [_db_doc_to_record(d) for d in db_docs]
