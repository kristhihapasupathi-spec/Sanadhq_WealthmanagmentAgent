"""A bank's capital, recomputed from its own components.

Net debt to EBITDA is meaningless for a bank: deposits are not debt and there
is no EBITDA. The question that matters is whether the capital supporting the
risk it has taken is adequate, and how much room is left above the regulator's
floor. These tests pin the arithmetic to figures Dubai Islamic Bank and
Emirates NBD state in their own filings, so a recomputed ratio can be checked
against the one the bank publishes.
"""

from decimal import Decimal

import pytest

from sanad.calc.bank import (
    BankError,
    CapitalStack,
    RiskWeightedAssets,
    binding_constraint,
    capital_ratios,
    decompose_ratio_change,
    headroom,
)

# Dubai Islamic Bank, annual report 2025, page 204. Thousands of dirhams.
DIB_2025_STACK = dict(cet1="36897720", at1="7346000", tier2="2106086")
DIB_2025_RWA = dict(credit="272839586", market="3204327", operational="22863353")
DIB_2024_STACK = dict(cet1="34035967", at1="10100750", tier2="2925424")
DIB_2024_RWA = dict(credit="234033891", market="2110429", operational="21063244")


def stack(**kw):
    return CapitalStack(**{k: Decimal(v) for k, v in kw.items()})


def rwa(**kw):
    return RiskWeightedAssets(**{k: Decimal(v) for k, v in kw.items()})


# ------------------------------------------------------------- the components
def test_rwa_total_is_the_sum_of_its_three_risk_types():
    assert rwa(**DIB_2025_RWA).total == Decimal("298907266")


def test_tier1_is_cet1_plus_at1_and_total_capital_adds_tier2():
    s = stack(**DIB_2025_STACK)
    # Both of these are figures DIB states separately on page 204, so they are
    # a check on the structure and not just on the addition.
    assert s.tier1 == Decimal("44243720")
    assert s.total == Decimal("46349806")


def test_a_missing_component_refuses_rather_than_counting_as_zero():
    with pytest.raises(BankError):
        CapitalStack(cet1=Decimal(1), at1=None, tier2=Decimal(1))


def test_negative_risk_weighted_assets_are_refused():
    with pytest.raises(BankError):
        RiskWeightedAssets(credit=Decimal(-1), market=Decimal(0),
                           operational=Decimal(0))


# ----------------------------------------------------------------- the ratios
def test_recomputed_ratios_match_the_ones_the_bank_publishes():
    """DIB publishes 12.3 / 14.8 / 15.5 for 2025. Rebuild them from components."""
    r = capital_ratios(stack(**DIB_2025_STACK), rwa(**DIB_2025_RWA))
    assert r.cet1_ratio == Decimal("12.34")
    assert r.tier1_ratio == Decimal("14.80")
    assert r.car == Decimal("15.51")


def test_the_prior_year_rebuilds_too():
    """18.3% is the figure DIB reports for 2024; the components must give it."""
    r = capital_ratios(stack(**DIB_2024_STACK), rwa(**DIB_2024_RWA))
    assert r.car == Decimal("18.30")
    assert r.cet1_ratio == Decimal("13.23")


def test_zero_risk_weighted_assets_refuses_instead_of_dividing_by_zero():
    with pytest.raises(BankError):
        capital_ratios(stack(**DIB_2025_STACK),
                       rwa(credit="0", market="0", operational="0"))


# --------------------------------------------------------------- the headroom
def test_headroom_is_reported_in_points_and_in_money():
    """Emirates NBD: 16.6% against the CBUAE's 14.57% floor, on AED 828bn of RWA."""
    h = headroom(Decimal("16.6"), Decimal("14.57"), Decimal("828000000000"))
    assert h.points == Decimal("2.03")
    assert h.amount == Decimal("16808400000")


def test_a_ratio_below_the_floor_gives_negative_headroom():
    h = headroom(Decimal("10.0"), Decimal("14.57"), Decimal("1000"))
    assert h.points == Decimal("-4.57")
    assert h.breached is True


def test_the_binding_constraint_is_the_ratio_with_the_least_room():
    """ENBD has more CET1 room than total-capital room, so total capital binds.

    Reading only the CET1 line would say 3.33 points of room. The ratio that
    actually constrains the bank is the one with 2.03.
    """
    which, room = binding_constraint(
        ratios={"cet1": Decimal("14.4"), "tier1": Decimal("15.5"),
                "car": Decimal("16.6")},
        minimums={"cet1": Decimal("11.07"), "tier1": Decimal("12.57"),
                  "car": Decimal("14.57")},
    )
    assert which == "car"
    assert room == Decimal("2.03")


def test_binding_constraint_refuses_a_ratio_with_no_stated_minimum():
    with pytest.raises(BankError):
        binding_constraint(ratios={"cet1": Decimal("14.4")}, minimums={})


# ------------------------------------------------------- why a ratio moved
def test_a_ratio_change_decomposes_exactly_into_capital_and_rwa_effects():
    """The two effects must add up to the whole move, with nothing left over."""
    d = decompose_ratio_change(
        opening_capital=stack(**DIB_2024_STACK).total,
        opening_rwa=rwa(**DIB_2024_RWA).total,
        closing_capital=stack(**DIB_2025_STACK).total,
        closing_rwa=rwa(**DIB_2025_RWA).total,
    )
    assert d.opening_ratio == Decimal("18.30")
    assert d.closing_ratio == Decimal("15.51")
    assert d.capital_effect + d.rwa_effect == d.total_change
    assert d.total_change == Decimal("-2.79")


def test_dibs_capital_ratio_fell_because_the_balance_sheet_grew():
    """The finding this exists to support, as a test so it cannot be asserted loosely.

    DIB's capital adequacy ratio fell 2.8 points in 2025. Almost all of it is
    risk-weighted assets growing 16%, not capital being lost -- which is a very
    different sentence about a bank, and the one the headline does not say.
    """
    d = decompose_ratio_change(
        opening_capital=stack(**DIB_2024_STACK).total,
        opening_rwa=rwa(**DIB_2024_RWA).total,
        closing_capital=stack(**DIB_2025_STACK).total,
        closing_rwa=rwa(**DIB_2025_RWA).total,
    )
    assert d.rwa_effect < d.capital_effect < 0           # both hurt, RWA far more
    assert d.driver == "risk-weighted asset growth"
    assert d.rwa_effect / d.total_change > Decimal("0.85")


def test_decomposition_refuses_a_zero_opening_rwa():
    with pytest.raises(BankError):
        decompose_ratio_change(opening_capital=Decimal(1), opening_rwa=Decimal(0),
                               closing_capital=Decimal(1), closing_rwa=Decimal(1))
