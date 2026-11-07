"""Debt calculator tests. Figures are invented for testing, not real company data."""

from datetime import date
from decimal import Decimal

import pytest

from sanad.calc.debt import (
    BUCKETS, Covenant, DebtError, DebtKind, Obligation, RateBasis,
    bank_funding_metrics, bucket_for, covenant_headroom, describe_wall,
    interest_cover, maturity_wall, net_debt, rate_stress_test,
)
from sanad.calc.money import pct

AS_AT = date(2026, 9, 30)


def loan(name, amount, months, rate="0.05", basis=RateBasis.FIXED, kind=DebtKind.BANK_LOAN):
    """Helper: an obligation maturing `months` from the reporting date."""
    y, m = divmod((AS_AT.month - 1) + months, 12)
    return Obligation(name, amount, kind=kind, rate=Decimal(rate), basis=basis,
                      maturity=date(AS_AT.year + y, m + 1, 28))


# ------------------------------------------------------------------ validation

def test_dated_debt_needs_a_maturity():
    with pytest.raises(DebtError, match="needs a maturity"):
        Obligation("Loan", 100)


def test_perpetual_cannot_also_have_a_maturity():
    with pytest.raises(DebtError, match="cannot also have a maturity"):
        Obligation("Sukuk", 100, perpetual=True, maturity=date(2030, 1, 1))


def test_negative_amount_rejected():
    with pytest.raises(DebtError, match="cannot be negative"):
        Obligation("Loan", -5, maturity=date(2030, 1, 1))


@pytest.mark.parametrize("months,expected", [
    (0, "0-12m"), (12, "0-12m"), (13, "1-2y"), (24, "1-2y"),
    (25, "2-5y"), (60, "2-5y"), (61, "5y+"), (-3, "0-12m"),
])
def test_bucket_boundaries(months, expected):
    assert bucket_for(months) == expected


# ---------------------------------------------------------------- maturity wall

def test_maturity_wall_buckets_and_totals():
    obligations = [
        loan("Term loan A", 300, 6),
        loan("Sukuk 2028", 500, 20, kind=DebtKind.SUKUK),
        loan("Term loan B", 200, 40),
        loan("Long bond", 100, 90, kind=DebtKind.BOND),
        Obligation("Lease", 150, kind=DebtKind.LEASE, maturity=date(2029, 6, 30)),
    ]
    w = maturity_wall(obligations, AS_AT)
    assert w.buckets["0-12m"] == Decimal(300)
    assert w.buckets["1-2y"] == Decimal(500)
    assert w.buckets["2-5y"] == Decimal(350)   # 200 loan + 150 lease
    assert w.buckets["5y+"] == Decimal(100)
    assert w.total == Decimal(1250)   # 300+500+200+100+150
    assert w.share("0-12m") == Decimal(300) / Decimal(1250)


def test_excluding_leases_changes_the_wall():
    obligations = [loan("Loan", 300, 6),
                   Obligation("Lease", 150, kind=DebtKind.LEASE, maturity=date(2029, 6, 30))]
    assert maturity_wall(obligations, AS_AT).total == Decimal(450)
    assert maturity_wall(obligations, AS_AT, include_leases=False).total == Decimal(300)


def test_perpetuals_are_reported_separately_not_bucketed():
    obligations = [loan("Loan", 400, 6),
                   Obligation("AT1 sukuk", 1000, perpetual=True, payments_cancellable=True)]
    w = maturity_wall(obligations, AS_AT)
    assert w.perpetual == Decimal(1000)
    assert sum(w.buckets.values()) == Decimal(400)
    assert w.due_within(24) == Decimal(400)   # the AT1 is not a near-term maturity


def test_due_within_sums_the_right_buckets():
    obligations = [loan("A", 100, 6), loan("B", 200, 18), loan("C", 400, 40)]
    w = maturity_wall(obligations, AS_AT)
    assert w.due_within(12) == Decimal(100)
    assert w.due_within(24) == Decimal(300)
    assert w.due_within(60) == Decimal(700)


def test_describe_wall_lines():
    w = maturity_wall([loan("A", 500, 6), loan("B", 500, 40)], AS_AT)
    lines = describe_wall(w)
    assert any("0-12m: 500" in l and "50.0%" in l for l in lines)


# -------------------------------------------------------------------- net debt

def test_net_debt_on_both_bases():
    obligations = [
        loan("Loan", 1000, 24),
        Obligation("Lease", 400, kind=DebtKind.LEASE, maturity=date(2031, 1, 31)),
    ]
    nd = net_debt(obligations, cash=250)
    assert nd.excluding_leases == Decimal(750)
    assert nd.including_leases == Decimal(1150)
    assert nd.on("with_leases") == Decimal(1150)
    assert nd.on("without_leases") == Decimal(750)


def test_at1_is_excluded_from_both_net_debt_bases():
    obligations = [
        loan("Loan", 1000, 24),
        Obligation("AT1", 500, perpetual=True, payments_cancellable=True),
    ]
    nd = net_debt(obligations, cash=0)
    assert nd.at1_like == Decimal(500)
    assert nd.excluding_leases == Decimal(1000)   # AT1 not counted as debt


def test_perpetual_without_cancellable_payments_is_still_debt():
    obligations = [Obligation("Perp bond", 500, perpetual=True, payments_cancellable=False)]
    nd = net_debt(obligations, cash=0)
    assert nd.at1_like == Decimal(0)
    assert nd.gross_excluding_leases == Decimal(500)


def test_unknown_basis_rejected():
    with pytest.raises(DebtError, match="Unknown lease basis"):
        net_debt([], 0).on("whatever")


# -------------------------------------------------------------- interest cover

def test_interest_cover_and_missing_denominator():
    assert interest_cover(300, 100) == Decimal(3)
    assert interest_cover(300, 0) is None    # unknown, not infinity


# --------------------------------------------------------------- rate stress

def test_shock_hits_floating_debt_only():
    fixed = loan("Fixed", 1000, 60, rate="0.05", basis=RateBasis.FIXED)
    floating = loan("Floating", 1000, 60, rate="0.05", basis=RateBasis.FLOATING)
    r = rate_stress_test([fixed, floating], ebit=300, as_at=AS_AT, shocks_bp=(0, 200))
    assert r.points[0].finance_cost == Decimal(100)      # 2 x 1000 x 5%
    # only the floating leg reprices: 50 + (1000 x 7%)
    assert r.points[1].finance_cost == Decimal(120)


def test_near_term_fixed_debt_reprices_because_it_must_refinance():
    near = loan("Matures in 18m", 1000, 18, rate="0.05", basis=RateBasis.FIXED)
    far = loan("Matures in 48m", 1000, 48, rate="0.05", basis=RateBasis.FIXED)
    r = rate_stress_test([near, far], ebit=300, as_at=AS_AT, shocks_bp=(0, 200),
                         refinance_within_months=24)
    assert r.points[1].finance_cost == Decimal(120)   # near leg at 7%, far leg at 5%
    assert "Matures in 18m" in r.drivers
    assert "Matures in 48m" not in r.drivers


def test_stress_identifies_the_shock_that_breaks_cover():
    obligations = [loan("Loan", 2000, 12, rate="0.05", basis=RateBasis.FLOATING)]
    # base cost 100, cover 2.5 -> fine. At +200bp cost 140, cover 1.79 -> breaks a 2.0 floor.
    r = rate_stress_test(obligations, ebit=250, as_at=AS_AT,
                         shocks_bp=(0, 100, 200, 300), minimum_cover=2)
    assert r.points[0].breaches is False
    assert r.breaks_at == 200


def test_zero_shock_is_always_included():
    r = rate_stress_test([loan("A", 100, 12)], ebit=50, as_at=AS_AT, shocks_bp=(300,))
    assert [p.shock_bp for p in r.points] == [0, 300]


def test_stress_can_exclude_leases():
    obligations = [
        loan("Loan", 1000, 12, rate="0.05", basis=RateBasis.FLOATING),
        Obligation("Lease", 1000, kind=DebtKind.LEASE, rate=Decimal("0.05"),
                   basis=RateBasis.FLOATING, maturity=date(2028, 1, 1)),
    ]
    with_leases = rate_stress_test(obligations, 300, AS_AT, shocks_bp=(0,))
    without = rate_stress_test(obligations, 300, AS_AT, shocks_bp=(0,), include_leases=False)
    assert with_leases.points[0].finance_cost == Decimal(100)
    assert without.points[0].finance_cost == Decimal(50)


# ------------------------------------------------------------------- covenants

def test_covenant_headroom_both_directions():
    covenants = [
        Covenant("Min interest cover", "interest_cover", Decimal(2), "min"),
        Covenant("Max net debt / EBITDA", "net_debt_to_ebitda", Decimal(4), "max"),
    ]
    out = covenant_headroom(covenants, {"interest_cover": Decimal("1.8"),
                                        "net_debt_to_ebitda": Decimal("3.5")})
    assert out[0]["status"] == "breach"
    assert out[0]["headroom"] == Decimal("-0.2")
    assert out[1]["status"] == "ok"
    assert out[1]["headroom"] == Decimal("0.5")


def test_missing_actual_gives_unknown_not_breach():
    out = covenant_headroom(
        [Covenant("Min cover", "interest_cover", Decimal(2), "min")],
        {"interest_cover": None},
    )
    assert out[0]["status"] == "unknown"


def test_bad_direction_rejected():
    with pytest.raises(DebtError, match="direction"):
        Covenant("Bad", "interest_cover", 2, "above")


# ----------------------------------------------------------------- bank metrics

def test_bank_metrics_use_funding_not_gearing():
    obligations = [Obligation("AT1 sukuk", 1_000, perpetual=True, payments_cancellable=True)]
    m = bank_funding_metrics(
        gross_financing=23_300, customer_deposits=27_500, obligations=obligations,
        cet1=4_000, tier1=5_000, total_capital=6_000,
        risk_weighted_assets=30_000, non_performing=1_200,
    )
    assert m.loan_to_deposit == Decimal(23_300) / Decimal(27_500)
    assert m.cet1_ratio == Decimal(4_000) / Decimal(30_000)
    assert m.npf_ratio == Decimal(1_200) / Decimal(23_300)
    assert m.at1_outstanding == Decimal(1_000)


def test_bank_metrics_missing_inputs_are_none_not_zero():
    m = bank_funding_metrics(100, 200, [], cet1=10)   # no risk-weighted assets given
    assert m.cet1_ratio is None
    assert m.npf_ratio is None
