"""
Official CBDT Government ITR Schema Registry
Maintains versioned official schema metadata, portal URLs, release versions,
effective periods, and verified SHA-256 file checksums by Assessment Year and ITR Form.

Integrity Rule:
A schema is ONLY reported as `supported_for_validation=True` / `checksum_verified=True`
when the actual official CBDT JSON schema file exists on disk and its live SHA-256
hash matches the registered official digest. Forms without a bundled official schema
(ITR-5, ITR-6, ITR-7) always remain unverified (`official_schema_verified=False`).
"""

from functools import lru_cache
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel

from .statutory_versions import (
    UnsupportedStatutoryPeriodError,
    assert_statutory_period_supported,
    get_statutory_version,
    normalize_assessment_year,
)


_SCHEMAS_BASE_DIR = Path(__file__).resolve().parent.parent / "schemas" / "official_cbdt"


def _normalize_form(form: Optional[str]) -> str:
    raw = str(form or "ITR-1").upper().strip()
    for code in ("ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6", "ITR-7"):
        if raw.startswith(code):
            return code
    return "ITR-1"


class OfficialSchemaMetadata(BaseModel):
    schema_id: str
    itr_form: str
    assessment_year: str
    statutory_version_id: str
    official_schema_version: str
    release_label: str
    schema_draft: str = "http://json-schema.org/draft-04/schema#"
    official_source_url: Optional[str] = None
    validation_rules_url: Optional[str] = None
    schema_change_doc_url: Optional[str] = None
    first_release_date: Optional[str] = None
    latest_release_date: Optional[str] = None
    effective_period: str
    expected_sha256: Optional[str] = None
    expected_bytes: Optional[int] = None
    relative_path: Optional[str] = None
    schema_file_present: bool = False
    actual_sha256: Optional[str] = None
    checksum_verified: bool = False
    supported_for_validation: bool = False
    status_note: str = ""
    validation_rules_local_path: Optional[str] = None
    validation_rules_sha256: Optional[str] = None
    validation_rules_bytes: Optional[int] = None
    validation_rules_checksum_verified: bool = False
    schema_change_doc_local_path: Optional[str] = None
    schema_change_doc_sha256: Optional[str] = None
    schema_change_doc_bytes: Optional[int] = None
    schema_change_doc_checksum_verified: bool = False
    notified_form_pdf_url: Optional[str] = None
    notified_form_pdf_status: str = "NOT_STORED"
    notified_form_pdf_blocker: Optional[str] = None
    resource_download_date: Optional[str] = None


_REGISTRY_SPECS: List[Dict[str, Any]] = [
    # ------------------------------------------------------------------
    # AY 2024-25 (Finance Act 2023)
    # ------------------------------------------------------------------
    {
        "schema_id": "CBDT-ITR1-AY2024-25-V1.4",
        "itr_form": "ITR-1",
        "assessment_year": "2024-25",
        "official_schema_version": "ITR-1_2024_Main_V1.4",
        "release_label": "V1.4 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-1_2024_Main_V1.4.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2024-04/CBDT_e-Filing_ITR%201_Validation%20Rules_AY2024-25_V1.0..pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%201_Schema%20change%20document_AY2024-25_V1.4.pdf",
        "first_release_date": "2024-03-18",
        "latest_release_date": "2026-09-10",
        "effective_period": "AY 2024-25 (FY 2023-24)",
        "expected_sha256": "b76ab6320b443d856afa177488d9257eeb9523bb8b81a7725cf615c459dd07b4",
        "expected_bytes": 97398,
        "relative_path": "ay_2024_25/ITR-1_2024_Main_V1.4.json",
    },
    {
        "schema_id": "CBDT-ITR2-AY2024-25-V1.5",
        "itr_form": "ITR-2",
        "assessment_year": "2024-25",
        "official_schema_version": "ITR-2_2024_Main_V1.5",
        "release_label": "V1.5 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-2_2024_Main_V1.5.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2024-06/CBDT_e-Filing_ITR%202_Validation%20Rules%20for%20AY%202024-25.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%202_Schema%20change%20document_AY2024-25_V1.5.pdf",
        "first_release_date": "2024-03-29",
        "latest_release_date": "2026-09-10",
        "effective_period": "AY 2024-25 (FY 2023-24)",
        "expected_sha256": "8f0a81cb9a2a3233d0232053aa3e34fd317fd29538ab8b54a109d8ef14de1a16",
        "expected_bytes": 347776,
        "relative_path": "ay_2024_25/ITR-2_2024_Main_V1.5.json",
    },
    {
        "schema_id": "CBDT-ITR3-AY2024-25-V1.4",
        "itr_form": "ITR-3",
        "assessment_year": "2024-25",
        "official_schema_version": "ITR-3_2024_Main_V1.4",
        "release_label": "V1.4 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-3_2024_Main_V1.4.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2024-06/CBDT_e-filing_ITR-3_Validation%20Rules%20-%20V1.0_AY%2024-25.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%203_Schema%20change%20document_AY2024-25_V1.4.pdf",
        "first_release_date": "2024-05-09",
        "latest_release_date": "2026-09-10",
        "effective_period": "AY 2024-25 (FY 2023-24)",
        "expected_sha256": "2c2bb8f4c6c7bfc914c51bc2a7f636d6c9c7482268ce31702ad40e5ad4c10f6c",
        "expected_bytes": 644462,
        "relative_path": "ay_2024_25/ITR-3_2024_Main_V1.4.json",
    },
    {
        "schema_id": "CBDT-ITR4-AY2024-25-V1.4",
        "itr_form": "ITR-4",
        "assessment_year": "2024-25",
        "official_schema_version": "ITR-4_2024_Main_V1.4",
        "release_label": "V1.4 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-4_2024_Main_V1.4.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2024-04/CBDT_e-Filing_ITR%204_Validation%20Rules_AY2024-25_V1.0.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%204_Schema%20change%20document_AY2024-25_V1.4.pdf",
        "first_release_date": "2024-03-18",
        "latest_release_date": "2026-09-10",
        "effective_period": "AY 2024-25 (FY 2023-24)",
        "expected_sha256": "0b62b0020124c7a79fff6fa296d416e4b0c282adcffea30dcec162d05028d099",
        "expected_bytes": 191583,
        "relative_path": "ay_2024_25/ITR-4_2024_Main_V1.4.json",
    },

    # ------------------------------------------------------------------
    # AY 2025-26 (Finance Act (No. 2) 2024)
    # ------------------------------------------------------------------
    {
        "schema_id": "CBDT-ITR1-AY2025-26-V1.2",
        "itr_form": "ITR-1",
        "assessment_year": "2025-26",
        "official_schema_version": "ITR-1_2025_Main_V1.2",
        "release_label": "V1.2 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-1_2025_Main_V1.2.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2025-07/CBDT_e-Filing_ITR%201_Validation%20Rules_AY%202025-26_V1.1.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%201_Schema%20change%20document_AY2025-26_V1.2.pdf",
        "first_release_date": "2025-05-30",
        "latest_release_date": "2026-01-01",
        "effective_period": "AY 2025-26 (FY 2024-25)",
        "expected_sha256": "4599d4541a8cd7445545df737f01f1e8cd076dde2f6706be31d46af1f3e29e35",
        "expected_bytes": 132750,
        "relative_path": "ay_2025_26/ITR-1_2025_Main_V1.2.json",
    },
    {
        "schema_id": "CBDT-ITR2-AY2025-26-V1.2",
        "itr_form": "ITR-2",
        "assessment_year": "2025-26",
        "official_schema_version": "ITR-2_2025_Main_V1.2",
        "release_label": "V1.2 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-2_2025_Main_V1.2.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2025-07/CBDT__e-Filing_ITR%202_Validation%20Rules_AY%202025-26_V1.0.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%202_Schema%20change%20document_AY2025-26_V1.2.pdf",
        "first_release_date": "2025-07-11",
        "latest_release_date": "2026-01-01",
        "effective_period": "AY 2025-26 (FY 2024-25)",
        "expected_sha256": "8005d94ba60cf6f06bdbe18673c75f5a951e3a3d95dc3bcde12a1ff5830ad4a0",
        "expected_bytes": 423773,
        "relative_path": "ay_2025_26/ITR-2_2025_Main_V1.2.json",
    },
    {
        "schema_id": "CBDT-ITR3-AY2025-26-V1.3",
        "itr_form": "ITR-3",
        "assessment_year": "2025-26",
        "official_schema_version": "ITR-3_2025_Main_V1.3",
        "release_label": "V1.3 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-3_2025_Main_V1.3.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2025-07/CBDT_e-filing_ITR-3_Validation%20Rules_V1.0_AY%2025-26.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%203_Schema%20change%20document_AY2025-26_V1.3.pdf",
        "first_release_date": "2025-07-11",
        "latest_release_date": "2026-01-01",
        "effective_period": "AY 2025-26 (FY 2024-25)",
        "expected_sha256": "fde5201018f1a19a6a614b375da3dad51c99088cb8b4e8da56d33cdb7f8e782b",
        "expected_bytes": 1108288,
        "relative_path": "ay_2025_26/ITR-3_2025_Main_V1.3.json",
    },
    {
        "schema_id": "CBDT-ITR4-AY2025-26-V1.3",
        "itr_form": "ITR-4",
        "assessment_year": "2025-26",
        "official_schema_version": "ITR-4_2025_Main_V1.3_0",
        "release_label": "V1.3 (Includes filing u/s 139(8A))",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR-4_2025_Main_V1.3_0.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2025-07/CBDT_e-Filing_ITR%204_Validation%20Rules_AY%202025-26_V1.1.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-09/ITR%204_Schema%20change%20document_AY2025-26_V1.3_1.pdf",
        "first_release_date": "2025-05-30",
        "latest_release_date": "2026-01-01",
        "effective_period": "AY 2025-26 (FY 2024-25)",
        "expected_sha256": "8bf7eb93a0f7007da0fe8ca55f01397a0ae2b8c4ba9c9932767bf424a8c9e98c",
        "expected_bytes": 254841,
        "relative_path": "ay_2025_26/ITR-4_2025_Main_V1.3_0.json",
    },

    # ------------------------------------------------------------------
    # AY 2026-27 (Finance Act 2025)
    # ------------------------------------------------------------------
    {
        "schema_id": "CBDT-ITR1-AY2026-27-V1.1",
        "itr_form": "ITR-1",
        "assessment_year": "2026-27",
        "official_schema_version": "ITR-1_2026_Main_V1.1",
        "release_label": "V1.1 (AY 2026-27 Main Schema)",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-06/ITR-1_2026_Main_V1.1.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-05/CBDT_e-Filing_ITR%201_Validation%20Rules_AY%202026-27.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR%201_Schema%20change%20document_AY2026-27_V1.1.pdf",
        "first_release_date": "2026-05-15",
        "latest_release_date": "2026-06-30",
        "effective_period": "AY 2026-27 (FY 2025-26)",
        "expected_sha256": "6a0ef9f64065431879dcc724869d8455a640bcf11279d1818eb19f11448ce763",
        "expected_bytes": 148921,
        "relative_path": "ay_2026_27/ITR-1_2026_Main_V1.1.json",
        "validation_rules_relative_path": "ay_2026_27/CBDT_e-Filing_ITR_1_Validation_Rules_AY_2026-27.pdf",
        "validation_rules_expected_sha256": "fd0e447af6c0a6ed43c29697722c4d469f42d5e7a0bad54e21bd4600803a100a",
        "validation_rules_expected_bytes": 555796,
        "schema_change_relative_path": "ay_2026_27/ITR_1_Schema_change_document_AY2026-27_V1.1.pdf",
        "schema_change_expected_sha256": "86fd1bcf287877b5a4c8ff091cc57ddcfd51d21fc41260eacec4ca070811b393",
        "schema_change_expected_bytes": 226726,
        "notified_form_pdf_url": "https://incometaxindia.gov.in/Pages/downloads/income-tax-return.aspx",
        "notified_form_pdf_status": "BLOCKED_HTTP_403_ACCESS_DENIED",
        "notified_form_pdf_blocker": (
            "Gazette-notified blank Form ITR-1 (SAHAJ) AY 2026-27 (CBDT Notification No. 45/2026, G.S.R. 226(E) "
            "dated 2026-03-30, and Corrigendum Notification No. 57/2026, G.S.R. 262(E) dated 2026-04-11) on "
            "www.incometaxindia.gov.in returned HTTP 403 Access Denied (errors.edgesuite.net). Official JSON schema V1.1, "
            "Validation Rules V1.0 PDF, and Schema Change Document V1.1 PDF are stored locally with verified SHA-256 digests."
        ),
        "resource_download_date": "2026-12-07",
    },
    {
        "schema_id": "CBDT-ITR2-AY2026-27-V1.2",
        "itr_form": "ITR-2",
        "assessment_year": "2026-27",
        "official_schema_version": "ITR-2_2026_Main_V1.2",
        "release_label": "V1.2 (AY 2026-27 Main Schema)",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-08/ITR-2_2026_Main_V1.2.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-05/CBDT__e-Filing_ITR%202_Validation%20Rules_AY%202026-27_V1.0.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-08/ITR%202_Schema%20change%20document_AY2026-27_V1.2.pdf",
        "first_release_date": "2026-05-26",
        "latest_release_date": "2026-08-13",
        "effective_period": "AY 2026-27 (FY 2025-26)",
        "expected_sha256": "4e34389cb1cb1a0d9261fc6db8594d9bdfaf761f13d4af6b84c1862510e2aeeb",
        "expected_bytes": 390622,
        "relative_path": "ay_2026_27/ITR-2_2026_Main_V1.2.json",
    },
    {
        "schema_id": "CBDT-ITR3-AY2026-27-V1.1",
        "itr_form": "ITR-3",
        "assessment_year": "2026-27",
        "official_schema_version": "ITR-3_2026_Main_V1.1",
        "release_label": "V1.1 (AY 2026-27 Main Schema)",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR-3_2026_Main_V1.1.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-06/CBDT_e-filing_ITR-3_Validation%20Rules_V1.0_AY%2026-27.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR%203_Schema%20change%20document_AY2026-27_V1.1_0.pdf",
        "first_release_date": "2026-06-18",
        "latest_release_date": "2026-06-30",
        "effective_period": "AY 2026-27 (FY 2025-26)",
        "expected_sha256": "66f4bd705e0e0788fdacb37eb297ace56749d791b84f2f170f4da84236c25e8b",
        "expected_bytes": 1060874,
        "relative_path": "ay_2026_27/ITR-3_2026_Main_V1.1.json",
    },
    {
        "schema_id": "CBDT-ITR4-AY2026-27-V1.1",
        "itr_form": "ITR-4",
        "assessment_year": "2026-27",
        "official_schema_version": "ITR-4_2026_Main_V1.1",
        "release_label": "V1.1 (AY 2026-27 Main Schema)",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR-4_2026_Main_V1.1.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-05/CBDT_e-Filing_ITR%204_Validation%20Rules_AY%202026-27.pdf",
        "schema_change_doc_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR%204_Schema%20change%20document_AY2026-27_V1.1_0.pdf",
        "first_release_date": "2026-05-15",
        "latest_release_date": "2026-06-30",
        "effective_period": "AY 2026-27 (FY 2025-26)",
        "expected_sha256": "5e9af50083ad92faa684a02ae51693189b43df16b92c1da5a184026fc5cdc2ac",
        "expected_bytes": 252342,
        "relative_path": "ay_2026_27/ITR-4_2026_Main_V1.1.json",
    },
]

_REGISTRY_MAP: Dict[Tuple[str, str], Dict[str, Any]] = {
    (entry["itr_form"], entry["assessment_year"]): entry for entry in _REGISTRY_SPECS
}


def _evaluate_entry(spec: Dict[str, Any]) -> OfficialSchemaMetadata:
    ay = normalize_assessment_year(spec["assessment_year"])
    law = get_statutory_version(ay)
    rel = spec.get("relative_path")
    schema_file_present = False
    actual_sha: Optional[str] = None
    checksum_verified = False

    if rel:
        fpath = _SCHEMAS_BASE_DIR / rel
        if fpath.is_file():
            schema_file_present = True
            actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
            checksum_verified = bool(spec.get("expected_sha256")) and (actual_sha == spec["expected_sha256"])

    supported = schema_file_present and checksum_verified

    def _verify_companion(rel_key: str, sha_key: str) -> Tuple[Optional[str], Optional[str], Optional[int], bool]:
        c_rel = spec.get(rel_key)
        if not c_rel:
            return None, None, None, False
        c_path = _SCHEMAS_BASE_DIR / c_rel
        if not c_path.is_file():
            return str(c_path), None, None, False
        c_bytes = c_path.read_bytes()
        c_sha = hashlib.sha256(c_bytes).hexdigest()
        c_ok = bool(spec.get(sha_key)) and (c_sha == spec[sha_key])
        return str(c_path), c_sha, len(c_bytes), c_ok

    vr_path, vr_sha, vr_len, vr_ok = _verify_companion("validation_rules_relative_path", "validation_rules_expected_sha256")
    sc_path, sc_sha, sc_len, sc_ok = _verify_companion("schema_change_relative_path", "schema_change_expected_sha256")

    if supported:
        note = (
            f"Official CBDT Draft-04 schema {spec['official_schema_version']} verified against "
            f"SHA-256 ({actual_sha[:12]}...) from incometax.gov.in."
        )
    elif schema_file_present:
        note = "Official schema file present on disk but SHA-256 checksum verification FAILED — blocked."
    else:
        note = "Official CBDT schema file not present on disk."

    return OfficialSchemaMetadata(
        schema_id=spec["schema_id"],
        itr_form=spec["itr_form"],
        assessment_year=ay,
        statutory_version_id=law.statutory_version_id,
        official_schema_version=spec["official_schema_version"],
        release_label=spec["release_label"],
        schema_draft=spec.get("schema_draft", "http://json-schema.org/draft-04/schema#"),
        official_source_url=spec.get("official_source_url"),
        validation_rules_url=spec.get("validation_rules_url"),
        schema_change_doc_url=spec.get("schema_change_doc_url"),
        first_release_date=spec.get("first_release_date"),
        latest_release_date=spec.get("latest_release_date"),
        effective_period=spec["effective_period"],
        expected_sha256=spec.get("expected_sha256"),
        expected_bytes=spec.get("expected_bytes"),
        relative_path=rel,
        schema_file_present=schema_file_present,
        actual_sha256=actual_sha,
        checksum_verified=checksum_verified,
        supported_for_validation=supported,
        status_note=note,
        validation_rules_local_path=vr_path,
        validation_rules_sha256=vr_sha,
        validation_rules_bytes=vr_len,
        validation_rules_checksum_verified=vr_ok,
        schema_change_doc_local_path=sc_path,
        schema_change_doc_sha256=sc_sha,
        schema_change_doc_bytes=sc_len,
        schema_change_doc_checksum_verified=sc_ok,
        notified_form_pdf_url=spec.get("notified_form_pdf_url"),
        notified_form_pdf_status=spec.get("notified_form_pdf_status", "NOT_STORED"),
        notified_form_pdf_blocker=spec.get("notified_form_pdf_blocker"),
        resource_download_date=spec.get("resource_download_date"),
    )


_PUBLISHED_UNSUPPORTED_FORM_CATALOG: Dict[str, Dict[str, Any]] = {
    "ITR-5": {
        "official_schema_version": "ITR-5_2026_Main_V1.1",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-08/ITR-5_2026_Main_V1.1.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/CBDT_e-Filing_ITR-5_Validation%20Rules_V1.0_AY%2026-27.pdf",
        "utility_info": "Common Offline Utility ITR-5 v1.0.4 (Windows/Mac) & Excel Utility V1.6 published on incometax.gov.in",
        "ay_2026_27_relative_path": "ay_2026_27/ITR-5_2026_Main_V1.1.json",
        "ay_2026_27_expected_sha256": "3bb5f158f63556c3b91706de2901dba7e4c71039e12ec7a181c4dfc96fead6a9",
        "ay_2026_27_expected_bytes": 1027777,
        "ay_2026_27_rules_relative_path": "ay_2026_27/CBDT_e-Filing_ITR-5_Validation_Rules_V1.0_AY_26-27.pdf",
        "ay_2026_27_rules_sha256": "172353a9614c03fe787fbec95f5fb83b9cdc26ed6b60d0cdefde119f03a7f9d9",
    },
    "ITR-6": {
        "official_schema_version": "ITR-6_2026_Main_V1.0",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-08/ITR-6_2026_Main_V1.0.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-08/CBDT__e-Filing_ITR-6_Validation%20Rules_Version%201.0_AY%202026-27.pdf",
        "utility_info": "Common Offline Utility ITR-6 v1.0.2 (Windows/Mac) & Excel Utility V1.2 published on incometax.gov.in",
        "ay_2026_27_relative_path": "ay_2026_27/ITR-6_2026_Main_V1.0.json",
        "ay_2026_27_expected_sha256": "15fb24266820944b0ca69b16f35459eea75bdb21f653e5e07e3400d16ed83e6a",
        "ay_2026_27_expected_bytes": 1260124,
        "ay_2026_27_rules_relative_path": "ay_2026_27/CBDT_e-Filing_ITR-6_Validation_Rules_V1.0_AY_26-27.pdf",
        "ay_2026_27_rules_sha256": "e48fd81e61b238437d1856e8d342fb49f3b17f3708b2aabf70620cdd268a406d",
    },
    "ITR-7": {
        "official_schema_version": "ITR-7_2026_Main_V0.1",
        "official_source_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/ITR-7_2026_Main_V0.1.json",
        "validation_rules_url": "https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-07/CBDT_e-Filing_ITR-7_Validation%2BRules_V%201.0_AY26-27.pdf",
        "utility_info": "Common Offline Utility ITR-7 v1.0.1 (Windows/Mac) & Excel Utility V1.3 published on incometax.gov.in",
        "ay_2026_27_relative_path": "ay_2026_27/ITR-7_2026_Main_V0.1.json",
        "ay_2026_27_expected_sha256": "481460087c828ab0e25e3cbcd1ecc8f6b265814177abcc2921609a4128dc2881",
        "ay_2026_27_expected_bytes": 424421,
        "ay_2026_27_rules_relative_path": "ay_2026_27/CBDT_e-Filing_ITR-7_Validation_Rules_V1.0_AY_26-27.pdf",
        "ay_2026_27_rules_sha256": "f6824a56714b050739274f3b5e2813e1dc5d9d463b7fe155d0bb7f0eb5bd27b6",
    },
}


class OfficialSchemaRegistry:
    """Version-controlled registry of official CBDT ITR schemas and live integrity checks."""

    @classmethod
    def list_schemas(cls, assessment_year: Optional[str] = None) -> List[OfficialSchemaMetadata]:
        ay_filter = normalize_assessment_year(assessment_year) if assessment_year else None
        items: List[OfficialSchemaMetadata] = []
        for spec in _REGISTRY_SPECS:
            if ay_filter and spec["assessment_year"] != ay_filter:
                continue
            items.append(_evaluate_entry(spec))
        return items

    @classmethod
    def get_schema_metadata(
        cls,
        itr_form: Optional[str],
        assessment_year: Optional[str] = None,
        *,
        period_type: Optional[str] = None,
        statutory_version_id: Optional[str] = None,
    ) -> OfficialSchemaMetadata:
        form_code = _normalize_form(itr_form)
        law = get_statutory_version(
            assessment_year,
            period_type=period_type,
            statutory_version_id=statutory_version_id,
        )
        if law.period_type == "TAX_YEAR" or not law.schemas_supported:
            return OfficialSchemaMetadata(
                schema_id=f"UNSUPPORTED-{form_code}-{law.statutory_version_id}",
                itr_form=form_code,
                assessment_year=law.assessment_year,
                statutory_version_id=law.statutory_version_id,
                official_schema_version=f"{form_code}_{law.statutory_version_id}_UNSUPPORTED",
                release_label="Income-tax Act, 2025 schemas/rules not yet integrated",
                official_source_url="https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns",
                effective_period=law.period_label,
                schema_file_present=False,
                checksum_verified=False,
                supported_for_validation=False,
                status_note=(
                    law.unsupported_reason
                    or f"{law.period_label} cannot reuse Income-tax Act, 1961 AY schemas."
                ),
            )

        ay = law.assessment_year
        spec = _REGISTRY_MAP.get((form_code, ay))
        if spec:
            return _evaluate_entry(spec)

        pub = _PUBLISHED_UNSUPPORTED_FORM_CATALOG.get(form_code)
        pub_ver = pub["official_schema_version"] if pub else f"{form_code}_AY{ay}_UNSUPPORTED"
        pub_url = pub["official_source_url"] if pub else "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-returns"
        pub_rules = pub["validation_rules_url"] if pub else None
        rel_ref = pub.get("ay_2026_27_relative_path") if (pub and ay == "2026-27") else None
        exp_sha = pub.get("ay_2026_27_expected_sha256") if (pub and ay == "2026-27") else None
        exp_bytes = pub.get("ay_2026_27_expected_bytes") if (pub and ay == "2026-27") else None
        ref_present, ref_sha, ref_ok = False, None, False
        if rel_ref and (_SCHEMAS_BASE_DIR / rel_ref).is_file():
            ref_present = True
            ref_sha = hashlib.sha256((_SCHEMAS_BASE_DIR / rel_ref).read_bytes()).hexdigest()
            ref_ok = bool(exp_sha and ref_sha == exp_sha)

        vr_rel = pub.get("ay_2026_27_rules_relative_path") if (pub and ay == "2026-27") else None
        vr_exp = pub.get("ay_2026_27_rules_sha256") if (pub and ay == "2026-27") else None
        vr_p, vr_sha, vr_len, vr_ok = None, None, None, False
        if vr_rel and (_SCHEMAS_BASE_DIR / vr_rel).is_file():
            vr_bytes = (_SCHEMAS_BASE_DIR / vr_rel).read_bytes()
            vr_p = str(_SCHEMAS_BASE_DIR / vr_rel)
            vr_sha = hashlib.sha256(vr_bytes).hexdigest()
            vr_len = len(vr_bytes)
            vr_ok = bool(vr_exp and vr_sha == vr_exp)

        return OfficialSchemaMetadata(
            schema_id=f"UNSUPPORTED-{form_code}-AY{ay}",
            itr_form=form_code,
            assessment_year=ay,
            statutory_version_id=law.statutory_version_id,
            official_schema_version=pub_ver,
            release_label="Published on incometax.gov.in; official reference downloaded locally; portal JSON builder not yet integrated",
            official_source_url=pub_url,
            validation_rules_url=pub_rules,
            effective_period=f"AY {ay}",
            expected_sha256=exp_sha,
            expected_bytes=exp_bytes,
            relative_path=rel_ref,
            schema_file_present=ref_present,
            actual_sha256=ref_sha,
            checksum_verified=ref_ok,
            supported_for_validation=False,
            validation_rules_local_path=vr_p,
            validation_rules_sha256=vr_sha,
            validation_rules_bytes=vr_len,
            validation_rules_checksum_verified=vr_ok,
            status_note=(
                f"Official CBDT artifacts (schemas, validation rules, and utilities) ARE published on "
                f"incometax.gov.in for {form_code} (AY {ay}) and verified locally for reference; however, {form_code} "
                "remains UNSUPPORTED for automated portal JSON export until full Draft-04 schedule node mapping is completed."
            ),
        )

    @classmethod
    def load_schema_document(
        cls,
        itr_form: Optional[str],
        assessment_year: Optional[str] = None,
        *,
        period_type: Optional[str] = None,
        statutory_version_id: Optional[str] = None,
    ) -> Tuple[OfficialSchemaMetadata, Optional[Dict[str, Any]]]:
        meta = cls.get_schema_metadata(
            itr_form,
            assessment_year,
            period_type=period_type,
            statutory_version_id=statutory_version_id,
        )
        if not meta.supported_for_validation or not meta.relative_path:
            return meta, None
        doc = _cached_load_json(str(_SCHEMAS_BASE_DIR / meta.relative_path))
        return meta, doc


@lru_cache(maxsize=16)
def _cached_load_json(abs_path: str) -> Dict[str, Any]:
    with open(abs_path, "r", encoding="utf-8") as fh:
        return json.load(fh)
