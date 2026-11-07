"""Portfolio tests — the signature capability. All figures invented for testing."""

from datetime import date
from decimal import Decimal

import pytest

from sanad.calc.debt import DebtKind, Obligation, RateBasis
from sanad.calc.portfolio import (
    FundHoldings, Holding, Portfolio, PortfolioError,
    describe_portfolio_wall, hidden_concentration, look_through, portfolio_debt_wall,
)

AS_AT = date(2026, 9, 30)


def loan(name, amount, months, rate="0.05", basis=RateBasis.FLOATING):
    y, m = divmod((AS_AT.month - 1) + months, 12)
    return Obligation(name, amount, rate=Decimal(rate), basis=basis,
                      maturity=date(AS_AT.year + y, m + 1, 28))


# ------------------------------------------------------------------ validation

def test_fund_holding_needs_a_fund_id():
    with pytest.raises(PortfolioError, match="needs a fund_id"):
        Holding("Some ETF", 1000, kind="etf")


def test_security_needs_an_issuer():
    with pytest.raises(PortfolioError, match="needs an issuer"):
        Holding("ALDAR", 1000, kind="share")


def test_fund_weights_cannot_exceed_one():
    with pytest.raises(PortfolioError, match="above 1"):
        FundHoldings("F", AS_AT, {"A": Decimal("0.7"), "B": Decimal("0.5")})


# --------------------------------------------------------------- look-through

def test_direct_and_fund_exposure_combine():
    p = Portfolio("Test", [
        Holding("ALDAR shares", 100_000, issuer="ALDAR", kind="share"),
        Holding("UAE equity ETF", 200_000, kind="etf", fund_id="ETF1"),
    ])
    funds = {"ETF1": FundHoldings("ETF1", AS_AT, {
        "ALDAR": Decimal("0.15"), "EMAAR": Decimal("0.20"), "FAB": Decimal("0.25"),
    }, unmatched_weight=Decimal("0.40"))}

    lt = look_through(p, funds, AS_AT)
    aldar = lt.exposures["ALDAR"]
    assert aldar.direct == Decimal(100_000)
    assert aldar.via_funds == Decimal(30_000)        # 15% of 200,000
    assert aldar.total == Decimal(130_000)
    assert aldar.is_hidden is True                    # held both ways
    assert lt.exposures["EMAAR"].is_hidden is False   # fund only
    assert lt.unmatched_value == Decimal(80_000)      # 40% of the ETF


def test_cash_is_not_an_exposure_but_counts_in_total():
    p = Portfolio("Test", [Holding("ALDAR", 50_000, issuer="ALDAR")], cash=50_000)
    lt = look_through(p, {}, AS_AT)
    assert lt.total_value == Decimal(100_000)
    assert lt.share_of("ALDAR") == Decimal("0.5")


def test_unknown_fund_is_counted_as_unmatched_not_dropped():
    p = Portfolio("Test", [Holding("Mystery fund", 10_000, kind="fund", fund_id="NOPE")])
    lt = look_through(p, {}, AS_AT)
    assert lt.unmatched_value == Decimal(10_000)
    assert lt.exposures == {}


def test_stale_factsheet_is_flagged_but_still_used():
    old = FundHoldings("ETF1", date(2025, 1, 31), {"ALDAR": Decimal("0.5")})
    p = Portfolio("Test", [Holding("ETF", 1000, kind="etf", fund_id="ETF1")])
    lt = look_through(p, {"ETF1": old}, AS_AT, stale_after_days=120)
    assert lt.stale_funds == ["ETF1"]
    assert lt.exposures["ALDAR"].via_funds == Decimal(500)


def test_two_funds_holding_the_same_issuer_both_credited():
    p = Portfolio("Test", [
        Holding("ETF A", 100_000, kind="etf", fund_id="A"),
        Holding("ETF B", 100_000, kind="etf", fund_id="B"),
    ])
    funds = {
        "A": FundHoldings("A", AS_AT, {"EMAAR": Decimal("0.10")}, Decimal("0.90")),
        "B": FundHoldings("B", AS_AT, {"EMAAR": Decimal("0.20")}, Decimal("0.80")),
    }
    lt = look_through(p, funds, AS_AT)
    assert lt.exposures["EMAAR"].via_funds == Decimal(30_000)
    assert len(lt.exposures["EMAAR"].fund_sources) == 2


# ------------------------------------------------------- hidden concentration

def test_hidden_concentration_caught_only_by_looking_through():
    p = Portfolio("Fatima", [
        Holding("ALDAR shares", 90_000, issuer="ALDAR", kind="share"),
        Holding("UAE equity ETF", 100_000, kind="etf", fund_id="ETF1"),
        Holding("FAB shares", 10_000, issuer="FAB", kind="share"),
    ])
    funds = {"ETF1": FundHoldings("ETF1", AS_AT, {"ALDAR": Decimal("0.30")},
                                  unmatched_weight=Decimal("0.70"))}
    # Direct ALDAR alone is 45% of 200k. With the ETF's 30k it is 60%.
    breaches = hidden_concentration(p, funds, single_issuer_limit="0.50", as_at=AS_AT)
    assert len(breaches) == 1
    b = breaches[0]
    assert b.issuer == "ALDAR"
    assert b.exposure == Decimal(120_000)
    assert b.share == Decimal("0.6")
    assert b.hidden is True
    assert "held directly" in b.sources and "UAE equity ETF" in b.sources


def test_no_breach_when_within_limit():
    p = Portfolio("Test", [
        Holding("A", 100_000, issuer="A"), Holding("B", 100_000, issuer="B"),
        Holding("C", 100_000, issuer="C"), Holding("D", 100_000, issuer="D"),
    ])
    assert hidden_concentration(p, {}, single_issuer_limit="0.30") == []


def test_breach_exactly_at_the_limit_is_not_a_breach():
    p = Portfolio("Test", [Holding("A", 50_000, issuer="A"), Holding("B", 50_000, issuer="B")])
    assert hidden_concentration(p, {}, single_issuer_limit="0.50") == []


# ----------------------------------------------------- portfolio debt wall ⭐

def test_portfolio_wall_weights_each_issuer_by_position_size():
    p = Portfolio("Test", [
        Holding("UPP", 750_000, issuer="UPP", kind="share"),
        Holding("FAB", 250_000, issuer="FAB", kind="share"),
    ])
    obligations = {
        # UPP: everything due inside a year
        "UPP": [loan("UPP sukuk", 1000, 10)],
        # FAB: everything due beyond five years
        "FAB": [loan("FAB note", 1000, 90)],
    }
    wall = portfolio_debt_wall(p, obligations, {"UPP": 500, "FAB": 500}, AS_AT)
    # 75% of the portfolio has all its debt in 0-12m, 25% has all of it in 5y+
    assert wall.buckets["0-12m"] == Decimal("0.75")
    assert wall.buckets["5y+"] == Decimal("0.25")
    assert wall.exposure_24m == Decimal("0.75")
    assert wall.coverage == Decimal(1)


def test_portfolio_wall_reports_coverage_when_debt_data_is_missing():
    p = Portfolio("Test", [
        Holding("UPP", 500_000, issuer="UPP"),
        Holding("UNKNOWN", 500_000, issuer="UNKNOWN"),
    ])
    wall = portfolio_debt_wall(p, {"UPP": [loan("L", 1000, 6)]}, {"UPP": 500}, AS_AT)
    assert wall.coverage == Decimal("0.5")
    assert "50.0% of portfolio value" in " ".join(describe_portfolio_wall(wall))


def test_portfolio_wall_lists_holdings_that_break_cover():
    p = Portfolio("Test", [
        Holding("RISKY", 500_000, issuer="RISKY"),
        Holding("SAFE", 500_000, issuer="SAFE"),
    ])
    obligations = {
        # 2000 floating at 5% = 100 cost; EBIT 250 -> cover 2.5. At +200bp -> 140, cover 1.79.
        "RISKY": [loan("Risky loan", 2000, 12, basis=RateBasis.FLOATING)],
        # 1000 fixed at 5% maturing in 8 years = 50 cost; EBIT 500 -> cover 10, stays safe.
        "SAFE": [loan("Safe loan", 1000, 96, basis=RateBasis.FIXED)],
    }
    wall = portfolio_debt_wall(p, obligations, {"RISKY": 250, "SAFE": 500}, AS_AT,
                               shock_bp=200, minimum_cover=2)
    assert [b["issuer"] for b in wall.breaking_holdings] == ["RISKY"]
    assert wall.breaking_holdings[0]["cover_stressed"] < Decimal(2)


def test_portfolio_wall_includes_exposure_held_through_a_fund():
    p = Portfolio("Test", [Holding("ETF", 1_000_000, kind="etf", fund_id="E")])
    funds = {"E": FundHoldings("E", AS_AT, {"UPP": Decimal("0.40")},
                               unmatched_weight=Decimal("0.60"))}
    wall = portfolio_debt_wall(p, {"UPP": [loan("L", 1000, 6)]}, {"UPP": 500},
                               AS_AT, funds=funds)
    # 40% of the portfolio is UPP, and all its debt is near-term
    assert wall.buckets["0-12m"] == Decimal("0.40")
    assert wall.coverage == Decimal("0.40")


def test_issuer_without_ebit_still_counts_in_the_wall_but_not_the_stress():
    p = Portfolio("Test", [Holding("X", 100_000, issuer="X")])
    wall = portfolio_debt_wall(p, {"X": [loan("L", 1000, 6)]}, {}, AS_AT)
    assert wall.buckets["0-12m"] == Decimal(1)
    assert wall.breaking_holdings == []


def test_empty_portfolio_does_not_crash():
    wall = portfolio_debt_wall(Portfolio("Empty", [], cash=1000), {}, {}, AS_AT)
    assert wall.exposure_24m == Decimal(0)
    assert wall.coverage == Decimal(0)
