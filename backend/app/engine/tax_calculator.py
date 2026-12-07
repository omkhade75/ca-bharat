"""
Deterministic Direct Tax Calculator & Regime Optimizer
Governed by Finance Act, 2024 and Income-tax Act, 1961
Handles AY 2025-26 & AY 2024-25, Section 115BAC, Surcharge, Rebate 87A, Section 44ADA
Zero-LLM Mathematical Engine
"""

from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Dict, Any, List, Optional
from ..config import settings
from ..registry.statutory_versions import (
    UnsupportedStatutoryPeriodError,
    assert_statutory_period_supported,
    get_statutory_version,
    normalize_assessment_year,
)
from ..models.tax_models import (
    IncomeHeadDetails,
    DeductionsDetail,
    TaxComputationResult,
    RegimeComparisonResult,
    TaxRegimeEnum,
)

class TaxCalculator:
    """Deterministic statutory direct tax calculation engine."""

    @staticmethod
    def _round_sec_288b(amount: float) -> float:
        """Section 288B rounding to the nearest multiple of ₹10 (half-up magnitude)."""
        dec = Decimal(str(amount))
        sign = -1 if dec < 0 else 1
        rounded_abs = (abs(dec) / Decimal("10")).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * Decimal("10")
        out = float(rounded_abs * sign)
        return 0.0 if out == 0 else out

    @staticmethod
    def calculate_basic_tax_slabs_with_trace(income: float, slabs: list) -> tuple[float, List[Dict[str, Any]]]:
        """Calculates slab-based tax and emits deterministic slab-by-slab trace."""
        if income <= 0:
            return 0.0, []
        tax = 0.0
        trace: List[Dict[str, Any]] = []
        for slab in slabs:
            s_min = slab["min"]
            s_max = slab["max"]
            rate = slab["rate"]
            if income > s_min:
                upper = min(income, s_max)
                taxable_in_slab = round(upper - s_min, 2)
                slab_tax = round(taxable_in_slab * rate, 2)
                tax += slab_tax
                trace.append(
                    {
                        "slab_min": s_min,
                        "slab_max": None if s_max == float("inf") else s_max,
                        "rate": rate,
                        "taxable_amount": taxable_in_slab,
                        "tax_amount": slab_tax,
                    }
                )
            else:
                break
        return round(tax, 2), trace

    @staticmethod
    def _calculate_surcharge_with_marginal_relief(
        taxable_income: float,
        tax_after_rebate: float,
        slabs: list,
        surcharge_slabs: list,
        special_cg_tax: float = 0.0,
        slab_tax_income: Optional[float] = None,
    ) -> float:
        """
        Computes surcharge at 50L / 1Cr / 2Cr / 5Cr thresholds with statutory Marginal Relief:
        Tax + Surcharge at income (T + delta) cannot exceed (Tax + Surcharge at T) + delta.
        """
        if taxable_income <= 5000000.0 or tax_after_rebate <= 0:
            return 0.0
        active_slab = None
        prev_rate = 0.0
        for s_slab in surcharge_slabs:
            if taxable_income > s_slab["min"]:
                if active_slab is not None:
                    prev_rate = active_slab["rate"]
                active_slab = s_slab
        if not active_slab:
            return 0.0
        raw_surcharge = round(tax_after_rebate * active_slab["rate"], 2)
        threshold = float(active_slab["min"])
        if slab_tax_income is None:
            tax_at_t, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(threshold, slabs)
        else:
            adj = max(0.0, slab_tax_income - (taxable_income - threshold))
            t_slab, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(adj, slabs)
            tax_at_t = round(t_slab + special_cg_tax, 2)
        total_at_t = round(tax_at_t * (1.0 + prev_rate), 2)
        max_allowed_tax_plus_sur = total_at_t + (taxable_income - threshold)
        if tax_after_rebate + raw_surcharge > max_allowed_tax_plus_sur:
            return round(max(0.0, max_allowed_tax_plus_sur - tax_after_rebate), 2)
        return raw_surcharge

    @staticmethod
    def calculate_basic_tax_slabs(income: float, slabs: list) -> float:
        """Calculates slab-based tax for a given taxable income."""
        tax, _ = TaxCalculator.calculate_basic_tax_slabs_with_trace(income, slabs)
        return tax

    @classmethod
    def compute_new_regime(
        cls,
        income: IncomeHeadDetails,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        assessment_year: str = "2025-26",
    ) -> TaxComputationResult:
        """Computes tax under Section 115BAC New Tax Regime (Finance Act 2024)."""
        gross_income = (
            income.income_salaries
            + income.income_house_property
            + income.income_pgbp
            + income.total_capital_gains
            + income.total_other_sources
        )

        law = assert_statutory_period_supported(assessment_year)
        norm_ay = law.assessment_year

        # Standard deduction for salaried taxpayers under New Regime (versioned by AY/Tax Year)
        std_ded = 0.0
        if income.income_salaries > 0:
            std_ded = min(income.income_salaries, law.new_regime_standard_deduction)

        # In New Regime, most Chapter VI-A deductions (80C, 80D) are disallowable u/s 115BAC(2)
        total_deductions = std_ded
        taxable_income = max(0.0, gross_income - total_deductions)
        # Round to nearest 10 as per Section 288A
        taxable_income = round(taxable_income / 10.0) * 10

        # Separate normal slab-rate taxable income from special-rate capital gains (Sec 111A / 112A / 112)
        special_cg_total = round(income.stcg_111a + income.ltcg_112a + income.ltcg_112, 2)
        slab_taxable_income = max(0.0, taxable_income - special_cg_total)
        stcg_111a_rate = 0.20 if norm_ay in ("2025-26", "2026-27") else 0.15
        ltcg_112a_taxable = max(0.0, income.ltcg_112a - 125000.0) if norm_ay in ("2025-26", "2026-27") else max(0.0, income.ltcg_112a - 100000.0)
        ltcg_112a_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.10
        ltcg_112_rate = 0.125 if norm_ay in ("2025-26", "2026-27") else 0.20
        special_rate_cg_tax = round(
            income.stcg_111a * stcg_111a_rate
            + ltcg_112a_taxable * ltcg_112a_rate
            + income.ltcg_112 * ltcg_112_rate,
            2,
        )

        # Compute basic slab tax using AY-versioned slabs
        slabs = law.new_regime_slabs
        slab_tax, slab_trace = cls.calculate_basic_tax_slabs_with_trace(
            slab_taxable_income if special_cg_total > 0 else taxable_income, slabs
        )
        basic_tax = round(slab_tax + special_rate_cg_tax, 2)

        # Rebate under Section 87A applies strictly to normal slab-rate tax (special-rate 111A/112A excluded)
        rebate_87a = 0.0
        threshold = law.rebate_87a_new_threshold
        if taxable_income <= threshold:
            rebate_87a = min(slab_tax, law.rebate_87a_new_max)
        else:
            diff = taxable_income - threshold
            if slab_tax > diff and diff < law.rebate_87a_new_max * 2.5:
                rebate_87a = max(0.0, slab_tax - diff)

        tax_after_rebate = round(max(0.0, slab_tax - rebate_87a) + special_rate_cg_tax, 2)

        # Surcharge with Marginal Relief (Capped at 25% under New Regime)
        surcharge = cls._calculate_surcharge_with_marginal_relief(
            taxable_income=taxable_income,
            tax_after_rebate=tax_after_rebate,
            slabs=slabs,
            surcharge_slabs=settings.SURCHARGE_SLABS_NEW_REGIME,
            special_cg_tax=special_rate_cg_tax,
            slab_tax_income=slab_taxable_income if special_cg_total > 0 else None,
        )

        # Health & Education Cess @ 4% on (Tax + Surcharge)
        cess = round((tax_after_rebate + surcharge) * law.cess_rate, 2)
        tax_before_rounding = round(tax_after_rebate + surcharge + cess, 2)
        total_liability = round(tax_before_rounding)
        rounded_base_liability = cls._round_sec_288b(tax_before_rounding)

        # Net Tax / Refund (Round to nearest 10 as per Section 288B)
        total_prepaid = round(prepaid_tax + advance_tax, 2)
        net_balance = total_liability - total_prepaid
        net_rounded = cls._round_sec_288b(net_balance)

        is_refund = net_rounded < 0
        refund_amount = abs(net_rounded) if is_refund else 0.0
        tax_due = net_rounded if not is_refund else 0.0
        eff_rate = round((total_liability / gross_income * 100), 2) if gross_income > 0 else 0.0
        interest_note = (
            f"Base tax liability (Sec 288B rounded: ₹{rounded_base_liability:,.0f}; exact before rounding: ₹{tax_before_rounding:,.2f}) "
            f"less prepaid TDS/TCS ₹{total_prepaid:,.0f} yields remaining base tax {'payable' if not is_refund else 'refund'} ₹{abs(net_rounded):,.0f}. "
            "Sections 234A/234B/234C interest, Section 234F late fee, filing date, and additional self-assessment challans are UNRESOLVED and NOT treated as final portal payable balance."
        )

        return TaxComputationResult(
            regime=TaxRegimeEnum.NEW_REGIME_115BAC,
            assessment_year=assessment_year,
            gross_total_income=gross_income,
            total_deductions=total_deductions,
            total_taxable_income=taxable_income,
            basic_tax=basic_tax,
            rebate_87a=rebate_87a,
            tax_after_rebate=tax_after_rebate,
            surcharge=surcharge,
            health_and_education_cess=cess,
            total_tax_liability=float(total_liability),
            tds_tcs_credit=prepaid_tax,
            advance_tax_paid=advance_tax,
            self_assessment_tax_paid=0.0,
            total_prepaid_tax=total_prepaid,
            net_tax_payable_or_refund=float(net_rounded),
            effective_tax_rate=eff_rate,
            is_refund=is_refund,
            refund_amount=float(refund_amount),
            tax_due_amount=float(tax_due),
            tax_before_rounding=float(tax_before_rounding),
            rounded_base_tax_liability=float(rounded_base_liability),
            base_tax_payable_before_interest_fees=float(tax_due),
            statutory_version_id=law.statutory_version_id,
            slab_trace=slab_trace,
            interest_fee_status="UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS",
            unresolved_adjustments_note=interest_note,
        )

    @classmethod
    def compute_old_regime(
        cls,
        income: IncomeHeadDetails,
        deductions: DeductionsDetail,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        assessment_year: str = "2025-26",
    ) -> TaxComputationResult:
        """Computes tax under Old Tax Regime with Chapter VI-A deductions."""
        law = assert_statutory_period_supported(assessment_year)
        gross_income = (
            income.income_salaries
            + income.income_house_property
            + income.income_pgbp
            + income.total_capital_gains
            + income.total_other_sources
        )

        # Standard deduction (₹50,000 for salaried in Old Regime)
        std_ded = min(income.income_salaries, law.old_regime_standard_deduction) if income.income_salaries > 0 else 0.0

        # Chapter VI-A allowable limits
        c_80c = min(deductions.sec_80c, settings.MAX_80C_LIMIT)
        c_80ccd = min(deductions.sec_80ccd_1b_nps, settings.MAX_80CCD_1B_NPS_LIMIT)
        c_80d = min(deductions.sec_80d_health, settings.MAX_80D_SELF_LIMIT + settings.MAX_80D_PARENTS_SENIOR_LIMIT)
        c_80tta = min(income.savings_interest, settings.MAX_80TTA_SAVINGS_LIMIT)

        total_via = c_80c + c_80ccd + c_80d + c_80tta + deductions.sec_80e_education_loan + deductions.sec_80g_donations
        total_deductions = std_ded + deductions.professional_tax + total_via

        taxable_income = max(0.0, gross_income - total_deductions)
        taxable_income = round(taxable_income / 10.0) * 10

        # Slabs
        slabs = law.old_regime_slabs
        basic_tax, slab_trace = cls.calculate_basic_tax_slabs_with_trace(taxable_income, slabs)

        # Rebate 87A (Old Regime threshold: ₹5,00,000; Max rebate: ₹12,500)
        rebate_87a = 0.0
        if taxable_income <= law.rebate_87a_old_threshold:
            rebate_87a = min(basic_tax, law.rebate_87a_old_max)

        tax_after_rebate = max(0.0, basic_tax - rebate_87a)

        # Surcharge with Marginal Relief (Up to 37% in Old Regime for >5 Cr)
        surcharge = cls._calculate_surcharge_with_marginal_relief(
            taxable_income=taxable_income,
            tax_after_rebate=tax_after_rebate,
            slabs=slabs,
            surcharge_slabs=settings.SURCHARGE_SLABS_OLD_REGIME,
        )

        cess = round((tax_after_rebate + surcharge) * law.cess_rate, 2)
        tax_before_rounding = round(tax_after_rebate + surcharge + cess, 2)
        total_liability = round(tax_before_rounding)
        rounded_base_liability = cls._round_sec_288b(tax_before_rounding)

        total_prepaid = round(prepaid_tax + advance_tax, 2)
        net_balance = total_liability - total_prepaid
        net_rounded = cls._round_sec_288b(net_balance)

        is_refund = net_rounded < 0
        refund_amount = abs(net_rounded) if is_refund else 0.0
        tax_due = net_rounded if not is_refund else 0.0
        eff_rate = round((total_liability / gross_income * 100), 2) if gross_income > 0 else 0.0
        interest_note = (
            f"Base tax liability (Sec 288B rounded: ₹{rounded_base_liability:,.0f}; exact before rounding: ₹{tax_before_rounding:,.2f}) "
            f"less prepaid TDS/TCS ₹{total_prepaid:,.0f} yields remaining base tax {'payable' if not is_refund else 'refund'} ₹{abs(net_rounded):,.0f}. "
            "Sections 234A/234B/234C interest, Section 234F late fee, filing date, and additional self-assessment challans are UNRESOLVED and NOT treated as final portal payable balance."
        )

        return TaxComputationResult(
            regime=TaxRegimeEnum.OLD_REGIME,
            assessment_year=assessment_year,
            gross_total_income=gross_income,
            total_deductions=total_deductions,
            total_taxable_income=taxable_income,
            basic_tax=basic_tax,
            rebate_87a=rebate_87a,
            tax_after_rebate=tax_after_rebate,
            surcharge=surcharge,
            health_and_education_cess=cess,
            total_tax_liability=float(total_liability),
            tds_tcs_credit=prepaid_tax,
            advance_tax_paid=advance_tax,
            self_assessment_tax_paid=0.0,
            total_prepaid_tax=total_prepaid,
            net_tax_payable_or_refund=float(net_rounded),
            effective_tax_rate=eff_rate,
            is_refund=is_refund,
            refund_amount=float(refund_amount),
            tax_due_amount=float(tax_due),
            tax_before_rounding=float(tax_before_rounding),
            rounded_base_tax_liability=float(rounded_base_liability),
            base_tax_payable_before_interest_fees=float(tax_due),
            statutory_version_id=law.statutory_version_id,
            slab_trace=slab_trace,
            interest_fee_status="UNRESOLVED_PENDING_FILING_DATE_AND_CHALLANS",
            unresolved_adjustments_note=interest_note,
        )

    @classmethod
    def compare_and_optimize(
        cls,
        client_pan: str,
        client_name: str,
        income: IncomeHeadDetails,
        deductions: Optional[DeductionsDetail] = None,
        prepaid_tax: float = 0.0,
        advance_tax: float = 0.0,
        assessment_year: str = "2025-26",
    ) -> RegimeComparisonResult:
        """Runs side-by-side computation of New vs Old Regime and selects optimal statutory regime."""
        assert_statutory_period_supported(assessment_year)
        if deductions is None:
            deductions = DeductionsDetail()

        new_res = cls.compute_new_regime(
            income=income,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            assessment_year=assessment_year,
        )

        old_res = cls.compute_old_regime(
            income=income,
            deductions=deductions,
            prepaid_tax=prepaid_tax,
            advance_tax=advance_tax,
            assessment_year=assessment_year,
        )

        # Determine optimal regime (lower total liability)
        if new_res.total_tax_liability <= old_res.total_tax_liability:
            rec = TaxRegimeEnum.NEW_REGIME_115BAC
            savings = old_res.total_tax_liability - new_res.total_tax_liability
            reason = (
                f"New Tax Regime (Sec 115BAC) is optimal: saves ₹{savings:,.2f} over Old Regime. "
                f"The enhanced Standard Deduction of ₹{new_res.total_deductions:,.0f} (AY {assessment_year}) "
                f"and wider concessional slabs (5%-20%) yield lower net tax liability than available Old Regime deductions."
            )
        else:
            rec = TaxRegimeEnum.OLD_REGIME
            savings = new_res.total_tax_liability - old_res.total_tax_liability
            reason = (
                f"Old Tax Regime is optimal: Chapter VI-A deductions and allowances (₹{old_res.total_deductions:,.2f}) "
                f"reduce net taxable income to ₹{old_res.total_taxable_income:,.2f}, saving ₹{savings:,.2f} over New Regime."
            )

        # Flag missing information requiring CA verification
        missing_flags = []
        if deductions.sec_80d_health > 0:
            missing_flags.append(
                "Verify Section 80D health insurance premium payment mode (cash ineligible except preventive checkup max ₹5,000)."
            )
        if deductions.sec_80c > 0:
            missing_flags.append(
                "Verify Section 80C investment proofs (ELSS statement, PPF deposit receipt, EPF statement, LIC receipts)."
            )
        if income.savings_interest > 10000.0 and deductions.sec_80tta_ttb_interest == 0:
            missing_flags.append(
                "Savings interest exceeds ₹10,000 limit; confirm eligibility for Section 80TTA deduction under Old Regime."
            )
        if prepaid_tax == 0.0 and advance_tax == 0.0:
            missing_flags.append(
                "No prepaid tax credit recorded; verify 26AS/AIS SFT records to ensure all TDS/TCS entries are claimed."
            )

        breakdown = {
            "income_heads": {
                "salary": income.income_salaries,
                "house_property": income.income_house_property,
                "pgbp": income.income_pgbp,
                "capital_gains": income.total_capital_gains,
                "other_sources": income.total_other_sources,
                "gross_total_income": new_res.gross_total_income,
            },
            "new_regime_steps": {
                "statutory_version_id": new_res.statutory_version_id,
                "standard_deduction": new_res.total_deductions,
                "taxable_income": new_res.total_taxable_income,
                "slab_tax": new_res.basic_tax,
                "slab_trace": new_res.slab_trace,
                "rebate_87a": new_res.rebate_87a,
                "tax_after_rebate": new_res.tax_after_rebate,
                "surcharge": new_res.surcharge,
                "cess_4pct": new_res.health_and_education_cess,
                "tax_before_rounding": new_res.tax_before_rounding,
                "rounded_base_tax_liability": new_res.rounded_base_tax_liability,
                "total_liability": new_res.total_tax_liability,
                "total_prepaid_tax": new_res.total_prepaid_tax,
                "net_tax_payable_or_refund": new_res.net_tax_payable_or_refund,
                "base_tax_payable_before_interest_fees": new_res.base_tax_payable_before_interest_fees,
                "interest_fee_status": new_res.interest_fee_status,
                "unresolved_adjustments_note": new_res.unresolved_adjustments_note,
            },
            "old_regime_steps": {
                "statutory_version_id": old_res.statutory_version_id,
                "standard_deduction": min(income.income_salaries, 50000.0) if income.income_salaries > 0 else 0.0,
                "professional_tax": deductions.professional_tax,
                "chapter_via_deductions": max(
                    0.0,
                    old_res.total_deductions
                    - (50000.0 if income.income_salaries > 0 else 0.0)
                    - deductions.professional_tax,
                ),
                "total_deductions": old_res.total_deductions,
                "taxable_income": old_res.total_taxable_income,
                "slab_tax": old_res.basic_tax,
                "slab_trace": old_res.slab_trace,
                "rebate_87a": old_res.rebate_87a,
                "tax_after_rebate": old_res.tax_after_rebate,
                "surcharge": old_res.surcharge,
                "cess_4pct": old_res.health_and_education_cess,
                "tax_before_rounding": old_res.tax_before_rounding,
                "rounded_base_tax_liability": old_res.rounded_base_tax_liability,
                "total_liability": old_res.total_tax_liability,
                "total_prepaid_tax": old_res.total_prepaid_tax,
                "net_tax_payable_or_refund": old_res.net_tax_payable_or_refund,
                "base_tax_payable_before_interest_fees": old_res.base_tax_payable_before_interest_fees,
                "interest_fee_status": old_res.interest_fee_status,
                "unresolved_adjustments_note": old_res.unresolved_adjustments_note,
            },
        }

        return RegimeComparisonResult(
            client_pan=client_pan,
            client_name=client_name,
            assessment_year=assessment_year,
            new_regime=new_res,
            old_regime=old_res,
            recommended_regime=rec,
            tax_savings=round(savings, 2),
            ca_sign_off_status="PENDING_CA_REVIEW",
            regime_comparison_reason=reason,
            missing_information_flags=missing_flags,
            calculation_breakdown=breakdown,
        )
