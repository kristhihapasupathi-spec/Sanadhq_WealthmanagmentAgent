"""IFRS 16 consistency and valuation tests. Figures invented for testing."""

from decimal import Decimal

import pytest

from sanad.calc.valuation import (
    ConsistencyError, CostOfCapital, DcfBasisCheck, EbitdaFigure, EnterpriseValue,
    LeaseBasis, check_consistency, ev_ebitda, justified_price_to_book,
)

POST = LeaseBasis.POST_IFRS16
PRE = LeaseBasis.PRE_IFRS16


def ev():
    return EnterpriseValue(
        equity_value=Decimal(8_000),
        net_debt_excluding_leases=Decimal(2_000),
        lease_liabilities=Decimal(1_000),
    )


# ------------------------------------------------------- enterprise value bases

def test_lease_liabilities_only_count_on_the_post_ifrs16_basis():
    assert ev().on(PRE) == Decimal(10_000)
    assert ev().on(POST) == Decimal(11_000)


def test_minorities_add_and_associates_deduct():
    e = EnterpriseValue(Decimal(1000), Decimal(0), Decimal(0),
                        minorities=Decimal(200), associates=Decimal(50))
    assert e.on(PRE) == Decimal(1150)


# --------------------------------------------------------------- the gate

def test_post_ifrs16_ebitda_with_leases_out_of_ev_is_blocked():
    with pytest.raises(ConsistencyError, match="understated"):
        check_consistency(ev_includes_leases=False, ebitda_basis=POST)


def test_pre_ifrs16_ebitda_with_leases_in_ev_is_blocked():
    with pytest.raises(ConsistencyError, match="counted twice"):
        check_consistency(ev_includes_leases=True, ebitda_basis=PRE)


def test_matching_bases_pass_the_gate():
    check_consistency(ev_includes_leases=True, ebitda_basis=POST)
    check_consistency(ev_includes_leases=False, ebitda_basis=PRE)


# ----------------------------------------------------- the multiple itself

def test_multiple_puts_both_sides_on_one_basis():
    # Post-IFRS 16 EBITDA of 1,100 against an EV that includes leases: 11,000 / 1,100 = 10x
    result = ev_ebitda(ev(), EbitdaFigure(Decimal(1_100), POST))
    assert result.multiple == Decimal(10)
    assert result.basis is POST
    assert "included in" in result.note


def test_restating_ebitda_moves_both_sides_together():
    # The same company on the pre-IFRS 16 basis: EBITDA 1,100 - 100 rent = 1,000,
    # EV 10,000 (leases out). Still 10x — the basis changes, the answer should not.
    ebitda = EbitdaFigure(Decimal(1_100), POST, lease_expense_addback=Decimal(100))
    result = ev_ebitda(ev(), ebitda, basis=PRE)
    assert result.ebitda == Decimal(1_000)
    assert result.enterprise_value == Decimal(10_000)
    assert result.multiple == Decimal(10)


def test_the_error_the_check_exists_to_prevent():
    """Mixing bases flatters the multiple — this shows by how much."""
    correct = ev_ebitda(ev(), EbitdaFigure(Decimal(1_100), POST)).multiple
    wrong = Decimal(10_000) / Decimal(1_100)        # leases left out of EV by mistake
    assert correct == Decimal(10)
    assert wrong < correct                          # looks cheaper than it is
    assert round(wrong, 2) == Decimal("9.09")


def test_restating_without_a_known_addback_is_refused():
    with pytest.raises(ConsistencyError, match="lease_expense_addback is zero"):
        EbitdaFigure(Decimal(1_000), POST).on(PRE)


def test_zero_ebitda_gives_no_multiple_rather_than_a_crash():
    assert ev_ebitda(ev(), EbitdaFigure(Decimal(0), POST)).multiple is None


# ------------------------------------------------------------------- DCF

def test_dcf_mixing_bases_is_blocked():
    with pytest.raises(ConsistencyError, match="mixes lease bases"):
        DcfBasisCheck(POST, PRE, POST).validate()


def test_dcf_on_one_basis_passes():
    DcfBasisCheck(POST, POST, POST).validate()
    DcfBasisCheck(PRE, PRE, PRE).validate()


# ------------------------------------------------------------ cost of capital

def test_cost_of_equity_and_wacc():
    c = CostOfCapital(
        risk_free_rate=Decimal("0.045"),       # US Treasury — dirham is pegged to the dollar
        country_risk_premium=Decimal("0.01"),
        equity_risk_premium=Decimal("0.055"),
        beta=Decimal("1.0"),
        cost_of_debt=Decimal("0.05"),
        equity_weight=Decimal("0.60"),
    )
    assert c.cost_of_equity == Decimal("0.110")
    # 0.6 x 11% + 0.4 x 5% x (1 - 9%) = 6.6% + 1.82% = 8.42%
    assert c.wacc == Decimal("0.0842")


def test_uae_tax_rate_defaults_to_nine_percent():
    c = CostOfCapital(Decimal("0.04"), Decimal(0), Decimal("0.05"), Decimal(1),
                      Decimal("0.05"), Decimal("0.5"))
    assert c.tax_rate == Decimal("0.09")


def test_equity_weight_must_be_a_fraction():
    with pytest.raises(ValueError, match="between 0 and 1"):
        CostOfCapital(Decimal("0.04"), Decimal(0), Decimal("0.05"), Decimal(1),
                      Decimal("0.05"), Decimal("1.5"))


# ----------------------------------------------------------- bank valuation

def test_justified_price_to_book():
    # ROE 15%, cost of equity 11%, growth 3% -> (0.15-0.03)/(0.11-0.03) = 1.5x
    assert justified_price_to_book("0.15", "0.11", "0.03") == Decimal("1.5")


def test_price_to_book_is_one_when_roe_equals_cost_of_equity():
    assert justified_price_to_book("0.11", "0.11", "0.03") == Decimal(1)


def test_price_to_book_undefined_when_growth_meets_cost_of_equity():
    assert justified_price_to_book("0.15", "0.05", "0.05") is None
    assert justified_price_to_book("0.15", "0.04", "0.06") is None
