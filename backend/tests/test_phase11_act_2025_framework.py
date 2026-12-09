"""Phase 11 Targeted Verification: Separate Income-tax Act, 2025 (TY 2026-27) Framework & 1961 Isolation."""

from app.engine.income_tax_act_2025 import INCOME_TAX_ACT_2025_SECTION_MAP, IncomeTaxAct2025Engine
from app.engine.tax_calculator import TaxCalculator
from app.models.tax_models import IncomeHeadDetails
from app.registry.statutory_versions import UnsupportedStatutoryPeriodError, get_statutory_version


def test_income_tax_act_2025_ty_2026_27_isolation_and_sec202():
    # 1. Verify 1961 Act AY 2026-27 and 2025 Act TY 2026-27 remain strictly separated
    ay26 = get_statutory_version("2026-27", period_type="ASSESSMENT_YEAR")
    ty26 = get_statutory_version("2026-27", period_type="TAX_YEAR")
    assert ay26.statutory_version_id == "1961_AY2026_27" and ay26.rules_engine_supported is True
    assert ty26.statutory_version_id == "2025_TY2026_27" and ty26.schemas_supported is False

    # 1961 engine MUST still fail closed if called with Tax Year 2026-27
    try:
        TaxCalculator.compute_new_regime(IncomeHeadDetails(income_salaries=1000000.0), assessment_year="Tax Year 2026-27")
        assert False, "1961 engine must not execute Tax Year 2026-27 directly"
    except UnsupportedStatutoryPeriodError:
        pass

    # 2. Separate Income-tax Act, 2025 Framework Status & Authoritative Section Map
    st = IncomeTaxAct2025Engine.get_framework_status()
    assert st["statutory_version_id"] == "2025_TY2026_27"
    assert st["official_return_schemas_released"] is False
    assert st["portal_json_filing_blocked"] is True
    assert INCOME_TAX_ACT_2025_SECTION_MAP["new_regime_slabs"]["act_2025"] == "Section 202"
    assert INCOME_TAX_ACT_2025_SECTION_MAP["rebate_resident"]["act_2025"] == "Section 156"
    assert INCOME_TAX_ACT_2025_SECTION_MAP["domestic_company_22pct"]["act_2025"] == "Section 200"

    # 3. Sec 202 Salaried Taxpayer earning Rs 12,75,000 -> Rs 75k std ded (Sec 19) -> TI Rs 12,00,000 -> Zero tax via Sec 156 rebate!
    res_zero = IncomeTaxAct2025Engine.compute_tax_year_2026_27_individual_sec202(
        income=IncomeHeadDetails(income_salaries=1275000.0),
    )
    assert res_zero["total_taxable_income"] == 1200000.0
    assert res_zero["rebate_sec_156"] == 60000.0
    assert res_zero["total_tax_liability"] == 0.0
    assert res_zero["portal_filing_blocked"] is True

    # 4. Sec 202 Salaried Taxpayer earning Rs 25,75,000 -> TI Rs 25,00,000
    # Slabs: 0-4L:0, 4-8L:20k, 8-12L:40k, 12-16L:60k, 16-20L:80k, 20-24L:100k, 24-25L:30k -> 3,30,000 + 4% = 3,43,200
    res_25 = IncomeTaxAct2025Engine.compute_tax_year_2026_27_individual_sec202(
        income=IncomeHeadDetails(income_salaries=2575000.0),
    )
    assert res_25["slab_tax"] == 330000.0
    assert res_25["total_tax_liability"] == 343200.0

    # 5. Corporate Sec 200 (22% + 10% + 4% = 25.168%)
    corp = IncomeTaxAct2025Engine.compute_tax_year_2026_27_corporate_sec200(taxable_profit=10000000.0)
    assert corp["total_tax_liability"] == 2516800.0
    assert corp["mat_sec_206_waived"] is True
