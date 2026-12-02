"""
Deterministic Rule-Based ITR Selection Engine
Governed by Rule 12 of the Income-tax Rules, 1962, Finance Act 2024/2025 & CBDT Instructions
Supports AY 2024-25, AY 2025-26, and AY 2026-27 (including Sec 44AE and LTCG u/s 112A up to Rs 1.25L).
Never infers form eligibility solely from schema availability.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from ..registry.statutory_versions import assert_statutory_period_supported, normalize_assessment_year

RULES_VERSION = "AY2026-27.V2"
STATUTORY_AUTHORITY = (
    "Rule 12 of Income-tax Rules, 1962 read with Section 139(1) of the Income-tax Act, 1961 "
    "and CBDT AY 2024-25 to AY 2026-27 Return Filing Instructions."
)


class IneligibleFormReason(BaseModel):
    form: str
    status: str  # "Ineligible" or "Alternative Applicable"
    reason: str


class ITRSelectionResult(BaseModel):
    rules_version: str = RULES_VERSION
    statutory_authority: str = STATUTORY_AUTHORITY
    taxpayer_entity: str
    residential_status: str
    recommended_form: str
    form_code: str  # "ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6", "ITR-7"
    selection_rationale: str
    satisfied_conditions: List[str]
    ineligible_forms: List[IneligibleFormReason]
    ca_review_flags: List[str]
    is_ca_confirmed: bool = False
    confirmed_by: Optional[str] = None
    confirmed_at: Optional[str] = None
    confirmation_notes: Optional[str] = None


def _fy_label_for_ay(norm_ay: str) -> str:
    try:
        start_y = int(norm_ay.split("-")[0]) - 1
        return f"FY {start_y}-{str(start_y + 1)[-2:]}"
    except Exception:
        return "FY 2025-26"


class ITRSelectionEngine:
    """
    Statutory rule-based decision tree for selecting the appropriate Indian Income Tax Return form.
    Never infers eligibility from schema validation alone.
    """

    @classmethod
    def evaluate(
        cls,
        entity_type: str,
        residential_status: str,
        incomes: Dict[str, Any],
        disclosures: Optional[Dict[str, Any]] = None,
        assessment_year: str = "2025-26",
        period_type: Optional[str] = None,
        statutory_version_id: Optional[str] = None,
    ) -> ITRSelectionResult:
        disclosures = disclosures or {}
        law = assert_statutory_period_supported(
            assessment_year,
            period_type=period_type,
            statutory_version_id=statutory_version_id,
        )
        norm_ay = law.assessment_year
        fy_label = _fy_label_for_ay(norm_ay)
        rules_ver = f"AY{norm_ay}.V2"

        norm_entity = (entity_type or "INDIVIDUAL").upper().strip()
        raw_res = (residential_status or "RESIDENT").upper().strip()
        if "NOT_ORDINARILY" in raw_res or raw_res in ("RNOR", "NOR"):
            norm_res = "RESIDENT_NOT_ORDINARILY_RESIDENT"
            is_ror = False
        elif "NON_RESIDENT" in raw_res or raw_res == "NRI":
            norm_res = "NON_RESIDENT"
            is_ror = False
        elif raw_res in ("RESIDENT", "ROR", "RES"):
            norm_res = "RESIDENT" if raw_res != "ROR" else "ROR"
            is_ror = True
        else:
            norm_res = raw_res
            is_ror = False

        # Extract income head values
        salary = float(incomes.get("salary", 0.0) or 0.0)
        hp_props_list = incomes.get("house_properties")
        hp_income_raw = float(incomes.get("house_property", 0.0) or 0.0)
        if hp_income_raw == 0.0 and isinstance(hp_props_list, list):
            hp_income_raw = sum(float((p or {}).get("net_income", 0.0) or 0.0) for p in hp_props_list if isinstance(p, dict))
        hp_income = hp_income_raw
        hp_count = int(
            incomes.get("house_property_count")
            or disclosures.get("house_property_count")
            or (len(hp_props_list) if isinstance(hp_props_list, list) else (1 if hp_income != 0 else 0))
        )
        hp_limit = 2 if norm_ay == "2026-27" else 1
        hp_has_bf_loss = bool(incomes.get("hp_has_brought_forward_loss", False))

        pgbp_income = float(
            incomes.get("business_profession", 0.0)
            or incomes.get("pgbp", 0.0)
            or incomes.get("presumptive_business_income", 0.0)
            or 0.0
        )
        presumptive_election = (
            str(incomes.get("presumptive_election") or disclosures.get("presumptive_election") or "").upper().strip() or None
        )  # 44AD | 44ADA | 44AE
        goods_carriages = incomes.get("goods_carriages") or disclosures.get("goods_carriages") or []
        goods_carriages_count = int(
            incomes.get("goods_carriages_count")
            or disclosures.get("goods_carriages_count")
            or (len(goods_carriages) if isinstance(goods_carriages, list) else 0)
            or 0
        )
        has_business = bool(
            incomes.get("has_business_profession", False)
            or pgbp_income > 0
            or presumptive_election in ("44AD", "44ADA", "44AE")
            or goods_carriages_count > 0
            or norm_entity in ["COMPANY", "LLP", "PARTNERSHIP_FIRM"]
        )
        gross_turnover = float(incomes.get("turnover", 0.0) or incomes.get("business_turnover", 0.0) or 0.0)
        gross_prof_receipts = float(incomes.get("professional_receipts", 0.0) or 0.0)
        digital_receipts = float(incomes.get("digital_receipts", 0.0) or 0.0)
        cash_receipts_raw = incomes.get("cash_receipts")
        cash_receipts = float(cash_receipts_raw) if cash_receipts_raw is not None else None

        # Capital gains breakdown (supports LTCG 112A up to 1.25L in ITR-1 & ITR-4 for AY 2025-26+)
        stcg = float(incomes.get("capital_gains_stcg", 0.0) or 0.0)
        ltcg_112a_explicit = float(incomes.get("capital_gains_ltcg_112a", 0.0) or 0.0)
        ltcg_112 = float(incomes.get("capital_gains_ltcg_112", 0.0) or 0.0)
        ltcg_generic = float(incomes.get("capital_gains_ltcg", 0.0) or 0.0)
        effective_ltcg = max(ltcg_generic, ltcg_112a_explicit + ltcg_112)
        total_cg = max(float(incomes.get("capital_gains", 0.0) or 0.0), stcg + effective_ltcg)
        has_capital_gains = bool(total_cg > 0 or incomes.get("has_capital_gains", False))

        other_sources = float(incomes.get("other_sources", 0.0) or 0.0)
        has_lottery_gambling = bool(incomes.get("has_lottery_or_gambling", False) or float(incomes.get("lottery_or_racehorse_income", 0.0) or 0.0) > 0)
        agricultural_income = float(incomes.get("agricultural_income", 0.0) or 0.0)
        has_crypto_vda = bool(
            disclosures.get("has_crypto_or_vda", False)
            or float(incomes.get("vda_crypto_income", 0.0) or 0.0) > 0
        )

        # Disclosures / Special status conditions
        is_director = bool(disclosures.get("is_director_in_company", False))
        has_unlisted_shares = bool(disclosures.get("holds_unlisted_equity", False))
        has_foreign_assets = bool(
            disclosures.get("has_foreign_assets_or_income", False)
            or disclosures.get("has_foreign_assets", False)
        )
        has_relief_90_91 = bool(disclosures.get("claims_relief_90_91", False))
        is_partner_in_firm = bool(disclosures.get("is_partner_in_firm", False))
        has_bf_cf_loss = bool(
            hp_has_bf_loss
            or disclosures.get("has_brought_forward_loss", False)
            or disclosures.get("has_carry_forward_loss", False)
        )
        has_deferred_esop = bool(disclosures.get("has_deferred_esop_tax", False))

        # Determine whether CG is strictly LTCG u/s 112A <= 1.25L (permitted in ITR-1 & ITR-4 from AY 2025-26+)
        supports_112a_in_simple_forms = norm_ay in ("2025-26", "2026-27")
        pure_112a_only = (
            supports_112a_in_simple_forms
            and ltcg_112a_explicit > 0.0
            and stcg == 0.0
            and ltcg_112 == 0.0
            and abs(total_cg - ltcg_112a_explicit) <= 1.0
        )
        eligible_112a_simple = bool(
            pure_112a_only
            and ltcg_112a_explicit <= 125000.0
            and not has_bf_cf_loss
        )

        # Gross Total Income & GTI excluding exempt-slab 112A <= 1.25L (Rule 117 / Rule 267 ceiling check)
        gti = salary + hp_income + pgbp_income + total_cg + other_sources
        gti_excl_112a = gti - (ltcg_112a_explicit if eligible_112a_simple else 0.0)

        satisfied: List[str] = []
        ineligible: List[IneligibleFormReason] = []
        ca_flags: List[str] = []

        # Helper for Presumptive Eligibility checks (Sec 44AD / 44ADA / 44AE)
        def _evaluate_presumptive_disqualifiers() -> List[str]:
            reasons: List[str] = []
            if not is_ror:
                reasons.append(f"Residential status '{norm_res}' is ineligible for ITR-4; only Resident & Ordinarily Resident (ROR) qualifies.")
            if gti_excl_112a > 5000000.0:
                reasons.append(f"Total income excluding eligible LTCG u/s 112A (₹{gti_excl_112a:,.2f}) exceeds ₹50,00,000 limit for ITR-4.")
            if has_capital_gains and not eligible_112a_simple:
                if pure_112a_only and ltcg_112a_explicit > 125000.0:
                    reasons.append(f"LTCG u/s 112A (₹{ltcg_112a_explicit:,.2f}) exceeds ₹1,25,000 ceiling permitted in ITR-4.")
                elif pure_112a_only and has_bf_cf_loss:
                    reasons.append("Taxpayer with brought-forward/carried-forward capital losses cannot file ITR-4.")
                else:
                    reasons.append("Short-term or non-112A capital gains cannot be reported in ITR-4 (Sugam).")
            if hp_count > hp_limit:
                reasons.append(f"Holds {hp_count} house properties; AY {norm_ay} ITR-4 permits at most {hp_limit}.")
            if has_bf_cf_loss:
                reasons.append("Has brought-forward or carried-forward losses disqualifying ITR-4.")
            if agricultural_income > 5000.0:
                reasons.append(f"Agricultural income (₹{agricultural_income:,.2f}) exceeds ₹5,000 ceiling for ITR-4.")
            if is_director or has_unlisted_shares or has_foreign_assets or has_crypto_vda or has_lottery_gambling or has_relief_90_91 or has_deferred_esop:
                reasons.append("Special disclosures (directorship, unlisted shares, foreign assets/relief, VDA/crypto, lottery, or deferred ESOP) disqualify ITR-4.")
            if norm_entity != "PARTNERSHIP_FIRM" and is_partner_in_firm:
                reasons.append("Partner in a partnership firm is disqualified from ITR-4 and must file ITR-3.")
            if presumptive_election not in ("44AD", "44ADA", "44AE"):
                reasons.append("Taxpayer maintains regular books of accounts / does not elect presumptive taxation u/s 44AD/44ADA/44AE.")
            elif presumptive_election == "44AD":
                if gross_turnover > 30000000.0:
                    reasons.append(f"Turnover ₹{gross_turnover:,.2f} exceeds enhanced Section 44AD ceiling of ₹3 Crore.")
                elif gross_turnover > 20000000.0:
                    if cash_receipts is None:
                        reasons.append("Turnover exceeds ₹2 Crore; explicit proof that cash receipts <= 5% is required for the ₹3 Crore Sec 44AD ceiling.")
                    elif (cash_receipts / gross_turnover) > 0.05:
                        reasons.append(f"Cash receipts exceed 5% ({cash_receipts / gross_turnover * 100:.1f}%) with turnover > ₹2 Crore, disqualifying Sec 44AD.")
            elif presumptive_election == "44ADA":
                eff_prof = max(gross_prof_receipts, gross_turnover)
                if eff_prof > 7500000.0:
                    reasons.append(f"Gross receipts ₹{eff_prof:,.2f} exceed Section 44ADA ceiling of ₹75 Lakh.")
                elif eff_prof > 5000000.0:
                    if cash_receipts is None:
                        reasons.append("Professional receipts exceed ₹50 Lakh; explicit confirmation that cash receipts <= 5% is required for the ₹75 Lakh Sec 44ADA ceiling.")
                    elif (cash_receipts / eff_prof) > 0.05:
                        reasons.append(f"Cash receipts exceed 5% ({cash_receipts / eff_prof * 100:.1f}%) with receipts > ₹50 Lakh, disqualifying Sec 44ADA.")
            elif presumptive_election == "44AE":
                if goods_carriages_count > 10:
                    reasons.append(f"Owns {goods_carriages_count} goods carriages (> 10 maximum allowed under Section 44AE); ineligible for ITR-4.")
                elif goods_carriages_count == 0:
                    ca_flags.append("Sec 44AE Check: Confirm total goods carriages owned during the year did not exceed 10 vehicles.")
                if isinstance(goods_carriages, list):
                    for idx, v in enumerate(goods_carriages[:10], start=1):
                        tons = float(v.get("tonnage_mt") or 0.0)
                        months = int(v.get("months") or 12)
                        decl = float(v.get("presumptive_income") or 0.0)
                        min_v = (1000.0 * max(1.0, tons) * months) if tons > 12.0 else (7500.0 * months)
                        if decl > 0 and decl + 1.0 < min_v:
                            reasons.append(f"Sec 44AE Vehicle #{idx} declared income ₹{decl:,.0f} is below statutory minimum ₹{min_v:,.0f}.")
            return reasons

        # ----------------------------------------------------------------------
        # 1. NON-INDIVIDUAL / NON-HUF CORPORATE & ENTITY ROUTING
        # ----------------------------------------------------------------------
        if norm_entity == "COMPANY":
            satisfied.append("Assessee entity is a Body Corporate registered under the Companies Act (Section 2(31)(iii)).")
            satisfied.append("Statutory electronic filing required under Section 139(1) with mandatory Digital Signature Certificate (DSC).")
            ineligible.append(IneligibleFormReason(form="ITR-1", status="Ineligible", reason="ITR-1 is strictly reserved for natural individuals."))
            ineligible.append(IneligibleFormReason(form="ITR-2", status="Ineligible", reason="ITR-2 is restricted to Individuals and HUFs."))
            ineligible.append(IneligibleFormReason(form="ITR-3", status="Ineligible", reason="ITR-3 is restricted to Individuals and HUFs."))
            ineligible.append(IneligibleFormReason(form="ITR-4", status="Ineligible", reason="ITR-4 excludes corporate entities."))
            ineligible.append(IneligibleFormReason(form="ITR-5", status="Ineligible", reason="ITR-5 is reserved for Firms, LLPs, AOPs, and BOIs."))
            ineligible.append(IneligibleFormReason(form="ITR-7", status="Alternative Applicable", reason="Applicable only if company is claiming Section 11 charitable/religious exemption."))
            ca_flags.append("Confirm whether company claims Section 11 charitable exemption (requires ITR-7) or standard corporate tax (ITR-6).")
            ca_flags.append("Verify mandatory MCA financial statements, Form 3CA/3CD tax audit report, and Transfer Pricing Form 3CEB if international transactions exist.")

            return ITRSelectionResult(
                rules_version=rules_ver,
                taxpayer_entity="Company (Domestic / Foreign)",
                residential_status=norm_res,
                recommended_form="ITR-6",
                form_code="ITR-6",
                selection_rationale="Statutory corporate entity filing under Section 139(1) of the Income-tax Act, 1961.",
                satisfied_conditions=satisfied,
                ineligible_forms=ineligible,
                ca_review_flags=ca_flags,
            )

        if norm_entity == "TRUST":
            satisfied.append("Assessee is a Charitable or Religious Trust / Section 8 Non-Profit assessed under Section 11, 12, or 10(23C).")
            ineligible.append(IneligibleFormReason(form="ITR-1 to ITR-6", status="Ineligible", reason="Entities claiming exemption u/s 11, 12, or 139(4A)-(4D) must furnish return in ITR-7."))
            ca_flags.append("Verify Section 12AB/10(23C) final registration order number and Form 10B/10BB audit report filing.")

            return ITRSelectionResult(
                rules_version=rules_ver,
                taxpayer_entity="Trust / Non-Profit / Institution",
                residential_status=norm_res,
                recommended_form="ITR-7",
                form_code="ITR-7",
                selection_rationale="Entity required to furnish return u/s 139(4A), 139(4B), 139(4C), or 139(4D).",
                satisfied_conditions=satisfied,
                ineligible_forms=ineligible,
                ca_review_flags=ca_flags,
            )

        if norm_entity in ["PARTNERSHIP_FIRM", "LLP", "OTHER"]:
            if norm_entity == "LLP":
                satisfied.append("Body corporate constituted under the Limited Liability Partnership Act, 2008.")
            elif norm_entity == "PARTNERSHIP_FIRM":
                satisfied.append("Partnership firm constituted under Indian Partnership Act, 1932 assessed u/s 184.")
            else:
                satisfied.append(f"Entity assessed as {norm_entity} under Section 2(31)(v)/(vi)/(vii).")

            if norm_entity == "PARTNERSHIP_FIRM":
                firm_disq = _evaluate_presumptive_disqualifiers()
                if presumptive_election in ["44AD", "44ADA", "44AE"] and not firm_disq:
                    satisfied.append(f"Resident Partnership Firm (non-LLP) electing presumptive taxation u/s {presumptive_election} with total income <= ₹50 Lakhs.")
                    ineligible.append(IneligibleFormReason(form="ITR-1", status="Ineligible", reason="ITR-1 is restricted to natural individuals."))
                    ineligible.append(IneligibleFormReason(form="ITR-2/ITR-3", status="Ineligible", reason="Reserved for Individuals and HUFs."))
                    ineligible.append(IneligibleFormReason(form="ITR-5", status="Alternative Applicable", reason="ITR-5 is applicable if regular books are maintained or audit applies."))
                    return ITRSelectionResult(
                        rules_version=rules_ver,
                        taxpayer_entity="Partnership Firm (Presumptive)",
                        residential_status=norm_res,
                        recommended_form="ITR-4 (Sugam)",
                        form_code="ITR-4",
                        selection_rationale=f"Resident partnership firm electing presumptive taxation u/s {presumptive_election} within AY {norm_ay} thresholds.",
                        satisfied_conditions=satisfied,
                        ineligible_forms=ineligible,
                        ca_review_flags=ca_flags + ["Confirm partners' remuneration/interest complies with Section 40(b) ceiling."],
                    )
                if firm_disq:
                    ineligible.append(IneligibleFormReason(form="ITR-4", status="Ineligible", reason="; ".join(firm_disq)))

            ineligible.append(IneligibleFormReason(form="ITR-1 to ITR-4", status="Ineligible", reason="ITR-1 through ITR-4 are restricted to eligible Resident Individuals, HUFs, or qualifying Sec 44AD/44ADA/44AE non-LLP Firms."))
            ineligible.append(IneligibleFormReason(form="ITR-6", status="Ineligible", reason="Reserved for incorporated companies."))
            ca_flags.append("Confirm Section 44AB tax audit requirement and Form 3CB/3CD filing status.")
            ca_flags.append("Verify partner profit sharing ratio, interest on capital @ max 12% u/s 40(b), and working partner remuneration.")

            return ITRSelectionResult(
                rules_version=rules_ver,
                taxpayer_entity="Partnership Firm / LLP / AOP / BOI",
                residential_status=norm_res,
                recommended_form="ITR-5",
                form_code="ITR-5",
                selection_rationale="Partnership Firm / LLP assessed under Section 2(31)(iv) of the Income-tax Act, 1961.",
                satisfied_conditions=satisfied,
                ineligible_forms=ineligible,
                ca_review_flags=ca_flags,
            )

        # ----------------------------------------------------------------------
        # 2. HUF (HINDU UNDIVIDED FAMILY)
        # ----------------------------------------------------------------------
        if norm_entity == "HUF":
            satisfied.append("Assessee is a Hindu Undivided Family assessed through Karta under Section 2(31)(ii).")
            ineligible.append(IneligibleFormReason(form="ITR-1", status="Ineligible", reason="Rule 12 explicitly bars HUF entities from filing ITR-1 (Sahaj)."))
            ineligible.append(IneligibleFormReason(form="ITR-5/6/7", status="Ineligible", reason="Reserved for corporate, firm, and trust entities."))

            if has_business:
                huf_disq = _evaluate_presumptive_disqualifiers()
                if presumptive_election in ["44AD", "44ADA", "44AE"] and not huf_disq:
                    satisfied.append(f"Resident HUF carries on presumptive business u/s {presumptive_election} with total income <= ₹50,00,000.")
                    return ITRSelectionResult(
                        rules_version=rules_ver,
                        taxpayer_entity="Hindu Undivided Family (HUF)",
                        residential_status=norm_res,
                        recommended_form="ITR-4 (Sugam)",
                        form_code="ITR-4",
                        selection_rationale=f"Resident HUF carrying on presumptive business/profession u/s {presumptive_election} within AY {norm_ay} Sugam rules.",
                        satisfied_conditions=satisfied,
                        ineligible_forms=[IneligibleFormReason(form="ITR-3", status="Alternative Applicable", reason="ITR-3 is mandatory only if regular accounts or Section 44AB audit is required.")],
                        ca_review_flags=ca_flags + ["Confirm Karta PAN and coparcener consent for presumptive income declaration."],
                    )
                if huf_disq:
                    ineligible.append(IneligibleFormReason(form="ITR-4", status="Ineligible", reason="; ".join(huf_disq)))
                satisfied.append("HUF has business or profession income requiring detailed accounting / audit or exceeding ITR-4 thresholds.")
                return ITRSelectionResult(
                    rules_version=rules_ver,
                    taxpayer_entity="Hindu Undivided Family (HUF)",
                    residential_status=norm_res,
                    recommended_form="ITR-3",
                    form_code="ITR-3",
                    selection_rationale="HUF with proprietary business/profession income under Section 28.",
                    satisfied_conditions=satisfied,
                    ineligible_forms=[IneligibleFormReason(form="ITR-2", status="Ineligible", reason="ITR-2 excludes entities with business/profession income.")],
                    ca_review_flags=ca_flags + ["Verify HUF deed, bank accounts, and coparceners' capital contributions."],
                )

            satisfied.append("HUF has no income under the head Profits & Gains of Business or Profession.")
            return ITRSelectionResult(
                rules_version=rules_ver,
                taxpayer_entity="Hindu Undivided Family (HUF)",
                residential_status=norm_res,
                recommended_form="ITR-2",
                form_code="ITR-2",
                selection_rationale="HUF with investment, property, or capital gains income without business operations.",
                satisfied_conditions=satisfied,
                ineligible_forms=[IneligibleFormReason(form="ITR-1", status="Ineligible", reason="HUF is barred from ITR-1.")],
                ca_review_flags=ca_flags + ["Confirm no business or professional receipts were credited to HUF bank accounts."],
            )

        # ----------------------------------------------------------------------
        # 3. INDIVIDUAL TAXPAYER EVALUATION (Statutory Rule 12 Decision Tree)
        # ----------------------------------------------------------------------
        satisfied.append("Assessee is an Individual assessed under Section 2(31)(i).")

        # Evaluate ITR-1 Disqualification Triggers
        disqualifications_itr1: List[str] = []
        if not is_ror:
            disqualifications_itr1.append(f"Residential status is '{norm_res}'; ITR-1 is restricted strictly to Resident & Ordinarily Resident (ROR) individuals.")
        if gti_excl_112a > 5000000.0:
            disqualifications_itr1.append(f"Total Income (₹{gti_excl_112a:,.2f}) exceeds the statutory ceiling of ₹50,00,000 u/s Rule 12.")
        if has_business:
            disqualifications_itr1.append("Has income from Business or Profession (PGBP); ITR-1 strictly prohibits business income.")
        if has_capital_gains and not eligible_112a_simple:
            if pure_112a_only and ltcg_112a_explicit > 125000.0:
                disqualifications_itr1.append(f"Has LTCG u/s 112A (₹{ltcg_112a_explicit:,.2f}) exceeding ₹1,25,000 Capital Gains ceiling in ITR-1.")
            elif pure_112a_only and has_bf_cf_loss:
                disqualifications_itr1.append("Has Capital Gains with brought-forward/carried-forward loss; ITR-1 is disallowed.")
            else:
                disqualifications_itr1.append(f"Has Capital Gains (₹{total_cg:,.2f}); non-112A or unclassified Capital Gains require Schedule CG in ITR-2.")
        if hp_count > hp_limit:
            disqualifications_itr1.append(f"Holds {hp_count} house properties; AY {norm_ay} ITR-1 permits at most {hp_limit} house property(ies).")
        if has_bf_cf_loss:
            disqualifications_itr1.append("Has brought-forward or carried-forward loss; requires Schedule CFL in ITR-2.")
        if agricultural_income > 5000.0:
            disqualifications_itr1.append(f"Agricultural income (₹{agricultural_income:,.2f}) exceeds ₹5,000 threshold.")
        if is_director:
            disqualifications_itr1.append("Taxpayer is a Director in an Indian or Foreign company; requires disclosures in ITR-2/3.")
        if has_unlisted_shares:
            disqualifications_itr1.append("Held unlisted equity shares during previous year; requires Schedule unlisted equity.")
        if has_foreign_assets:
            disqualifications_itr1.append("Holds foreign assets or foreign income; requires Schedule FA and Schedule FSI.")
        if has_crypto_vda:
            disqualifications_itr1.append("Has income from Virtual Digital Assets (VDA / Crypto) u/s 115BBH; requires Schedule VDA.")
        if has_lottery_gambling:
            disqualifications_itr1.append("Has winnings from lottery, betting, or online gaming u/s 115BB/115BBJ.")
        if has_relief_90_91:
            disqualifications_itr1.append("Claims foreign tax relief u/s 89, 90, 90A, or 91; requires Schedule TR.")
        if is_partner_in_firm:
            disqualifications_itr1.append("Is a partner in a partnership firm; requires Schedule IF in ITR-3.")
        if has_deferred_esop:
            disqualifications_itr1.append("Has deferred tax on ESOP from eligible startup; disqualified from ITR-1.")

        # Dynamic FY-accurate statutory check flags
        if not disclosures.get("confirmed_no_directorship"):
            ca_flags.append(f"Statutory Check: Confirm taxpayer held no Directorship in any company during {fy_label}.")
        if not disclosures.get("confirmed_no_unlisted_equity"):
            ca_flags.append(f"Statutory Check: Confirm taxpayer held no unlisted equity shares at any time during {fy_label}.")
        if not disclosures.get("confirmed_no_foreign_assets"):
            ca_flags.append("Schedule FA Check: Confirm taxpayer has no foreign bank accounts, financial interests, or foreign immovable property.")

        # --- Branch 3A: Business Income Exists ---
        if has_business:
            disqualifications_itr4 = _evaluate_presumptive_disqualifiers()
            is_presumptive = presumptive_election in ["44AD", "44ADA", "44AE"]

            if is_presumptive and len(disqualifications_itr4) == 0:
                satisfied.append(f"Individual elects presumptive taxation u/s {presumptive_election}.")
                satisfied.append("Total Income excluding eligible LTCG 112A is within ₹50,00,000 threshold for Sugam.")
                if eligible_112a_simple:
                    satisfied.append(f"Declared LTCG u/s 112A (₹{ltcg_112a_explicit:,.2f}) is within ₹1,25,000 limit permitted in AY {norm_ay} ITR-4.")
                else:
                    satisfied.append("No disqualifying capital gains, foreign assets, or company directorships declared.")
                ineligible.append(IneligibleFormReason(form="ITR-1", status="Ineligible", reason="; ".join(disqualifications_itr1)))
                ineligible.append(IneligibleFormReason(form="ITR-2", status="Ineligible", reason="ITR-2 prohibits income from business or profession."))
                ineligible.append(IneligibleFormReason(form="ITR-3", status="Alternative Applicable", reason="Can be filed if taxpayer prefers regular books and balance sheet filing over presumptive Sugam."))

                return ITRSelectionResult(
                    rules_version=rules_ver,
                    taxpayer_entity="Individual (Resident)",
                    residential_status=norm_res,
                    recommended_form="ITR-4 (Sugam)",
                    form_code="ITR-4",
                    selection_rationale=(
                        f"Resident individual electing presumptive taxation u/s {presumptive_election} with total income "
                        f"within ₹50 Lakhs and no disqualifying capital gains, directorships, or foreign assets."
                    ),
                    satisfied_conditions=satisfied,
                    ineligible_forms=ineligible,
                    ca_review_flags=ca_flags + ["Verify gross turnover/receipts/goods carriages against Form 26AS and GST returns."],
                )

            # Otherwise, Business requires ITR-3
            satisfied.append("Has income from business, profession, or partnership firm requiring Schedule PGBP, BS, and PL.")
            for reason in disqualifications_itr1:
                ineligible.append(IneligibleFormReason(form="ITR-1", status="Ineligible", reason=reason))
            ineligible.append(IneligibleFormReason(form="ITR-2", status="Ineligible", reason="ITR-2 is strictly prohibited for any individual with business or professional income."))
            if disqualifications_itr4:
                ineligible.append(IneligibleFormReason(form="ITR-4", status="Ineligible", reason="; ".join(disqualifications_itr4)))

            return ITRSelectionResult(
                rules_version=rules_ver,
                taxpayer_entity="Individual (Business / Professional)",
                residential_status=norm_res,
                recommended_form="ITR-3",
                form_code="ITR-3",
                selection_rationale="Individual with business or professional income requiring Schedule PGBP and financial accounts.",
                satisfied_conditions=satisfied,
                ineligible_forms=ineligible,
                ca_review_flags=ca_flags + ["Check applicability of Section 44AB tax audit and Form 3CD requirement."],
            )

        # --- Branch 3B: Non-Business Individual (Evaluate ITR-1 vs ITR-2) ---
        if len(disqualifications_itr1) == 0:
            satisfied.append("Resident & Ordinarily Resident (ROR) individual.")
            satisfied.append(f"Total Income (₹{gti_excl_112a:,.2f}) is within the statutory ceiling of ₹50,00,000.")
            satisfied.append(f"Income limited to Salary (₹{salary:,.2f}), up to {hp_limit} house property(ies), and other sources (interest/dividends).")
            if eligible_112a_simple:
                satisfied.append(f"Includes LTCG u/s 112A of ₹{ltcg_112a_explicit:,.2f} (<= ₹1,25,000 without brought-forward losses, permitted in AY {norm_ay} ITR-1).")
            satisfied.append(f"Agricultural income (₹{agricultural_income:,.2f}) does not exceed ₹5,000.")
            satisfied.append("No business income, disqualifying capital gains, unlisted equity, or foreign assets.")

            ineligible.append(IneligibleFormReason(
                form="ITR-2",
                status="Alternative Applicable",
                reason="ITR-2 can legally be filed, but ITR-1 (Sahaj) is the simpler, designated statutory return form for eligible resident individuals."
            ))
            ineligible.append(IneligibleFormReason(
                form="ITR-3",
                status="Ineligible",
                reason="Taxpayer has no income from business or profession."
            ))
            ineligible.append(IneligibleFormReason(
                form="ITR-4",
                status="Ineligible",
                reason="Taxpayer has no presumptive business/professional income u/s 44AD/44ADA/44AE."
            ))
            ineligible.append(IneligibleFormReason(
                form="ITR-5 / ITR-6 / ITR-7",
                status="Ineligible",
                reason="Reserved for corporate, partnership, and trust entities."
            ))

            return ITRSelectionResult(
                rules_version=rules_ver,
                taxpayer_entity="Individual (Resident - Salaried)",
                residential_status=norm_res,
                recommended_form="ITR-1 (Sahaj)",
                form_code="ITR-1",
                selection_rationale=(
                    f"Resident individual with Total Income ₹{gti_excl_112a:,.2f} (<= ₹50L) under AY {norm_ay} Rule 12 criteria."
                ),
                satisfied_conditions=satisfied,
                ineligible_forms=ineligible,
                ca_review_flags=ca_flags,
            )

        # Otherwise, Non-Business Individual must file ITR-2
        satisfied.append("Individual with income from salaries, house property, capital gains, or foreign assets.")
        satisfied.append("No income under the head Profits and Gains of Business or Profession (PGBP).")
        for reason in disqualifications_itr1:
            satisfied.append(f"Statutory ITR-2 trigger: {reason}")
            ineligible.append(IneligibleFormReason(form="ITR-1", status="Ineligible", reason=reason))

        ineligible.append(IneligibleFormReason(form="ITR-3", status="Ineligible", reason="Taxpayer has no business or profession income."))
        ineligible.append(IneligibleFormReason(form="ITR-4", status="Ineligible", reason="No presumptive business income declared u/s 44AD/44ADA/44AE."))
        ineligible.append(IneligibleFormReason(form="ITR-5 / ITR-6 / ITR-7", status="Ineligible", reason="Reserved for corporate and firm entities."))

        return ITRSelectionResult(
            rules_version=rules_ver,
            taxpayer_entity="Individual (Investor / Multiple Properties / High Net Worth / Capital Gains)",
            residential_status=norm_res,
            recommended_form="ITR-2",
            form_code="ITR-2",
            selection_rationale=(
                "Individual with non-business income exceeding ITR-1 thresholds or triggering statutory ITR-2 requirements "
                f"({disqualifications_itr1[0] if disqualifications_itr1 else 'Capital Gains/High Income'})."
            ),
            satisfied_conditions=satisfied,
            ineligible_forms=ineligible,
            ca_review_flags=ca_flags,
        )
