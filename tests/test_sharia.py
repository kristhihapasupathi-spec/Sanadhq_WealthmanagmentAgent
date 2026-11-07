"""Sharia screening tests. Figures invented; thresholds are configuration, not rulings."""

from decimal import Decimal

import pytest

from sanad.calc.sharia import (
    DEFAULT_METHODOLOGIES, Denominator, Methodology, ScreenInputs, Verdict,
    purification_amount, screen_all, screen_one,
)

MARKET_CAP = Methodology(
    name="Market cap 30%", denominator=Denominator.MARKET_CAP,
    debt_threshold=Decimal("0.30"), source="test fixture",
)
TOTAL_ASSETS = Methodology(
    name="Total assets 33%", denominator=Denominator.TOTAL_ASSETS,
    debt_threshold=Decimal("0.33"), source="test fixture",
)


def company(**kw):
    base = dict(
        company="TESTCO", interest_bearing_debt=Decimal(250),
        lease_liabilities=Decimal(100), market_cap=Decimal(1000),
        total_assets=Decimal(1000), business_activity_compliant=True,
    )
    base.update(kw)
    return ScreenInputs(**base)


# --------------------------------------------------------- the basic screen

def test_passes_when_debt_is_under_the_threshold():
    r = screen_one(company(), MARKET_CAP, leases_as_debt=False)
    assert r.verdict is Verdict.PASS
    assert r.debt_test.ratio == Decimal("0.25")
    assert r.debt_test.distance == Decimal("0.05")


def test_fails_when_debt_is_over_the_threshold():
    r = screen_one(company(interest_bearing_debt=Decimal(400)), MARKET_CAP,
                   leases_as_debt=False)
    assert r.verdict is Verdict.FAIL
    assert r.debt_test.distance == Decimal("-0.10")


def test_missing_denominator_gives_unknown_not_pass():
    r = screen_one(company(market_cap=None), MARKET_CAP, leases_as_debt=False)
    assert r.verdict is Verdict.UNKNOWN
    assert r.debt_test.ratio is None
    assert any("not available" in n for n in r.notes)


def test_business_activity_not_assessed_goes_to_review():
    r = screen_one(company(business_activity_compliant=None), MARKET_CAP,
                   leases_as_debt=False)
    assert r.verdict is Verdict.REVIEW
    assert any("qualified reviewer" in n for n in r.notes)


def test_non_compliant_activity_fails_regardless_of_ratios():
    r = screen_one(company(interest_bearing_debt=Decimal(1), business_activity_compliant=False),
                   MARKET_CAP, leases_as_debt=False)
    assert r.verdict is Verdict.FAIL
    assert any("business activity" in n for n in r.notes)


# ------------------------------------------------------------ lease sensitivity

def test_counting_leases_can_flip_the_verdict():
    # 250 debt on a 1000 market cap = 25% (passes a 30% limit).
    # Add 100 of leases -> 35% (fails).
    c = company()
    assert screen_one(c, MARKET_CAP, leases_as_debt=False).verdict is Verdict.PASS
    assert screen_one(c, MARKET_CAP, leases_as_debt=True).verdict is Verdict.FAIL


def test_multi_screen_detects_lease_sensitivity():
    ms = screen_all(company(), [MARKET_CAP])
    assert ms.lease_sensitive is True
    assert ms.verdict_for("Market cap 30%", leases_counted=False) is Verdict.PASS
    assert ms.verdict_for("Market cap 30%", leases_counted=True) is Verdict.FAIL
    assert any("Lease-sensitive" in l for l in ms.summary())


def test_not_lease_sensitive_when_leases_do_not_change_the_answer():
    ms = screen_all(company(interest_bearing_debt=Decimal(50),
                            lease_liabilities=Decimal(10)), [MARKET_CAP])
    assert ms.lease_sensitive is False


# --------------------------------------------------------- methods disagreeing

def test_denominator_choice_can_change_the_verdict():
    # Same company: 320 debt. Against a 900 market cap = 35.6% (fails a 30% limit).
    # Against 1000 total assets = 32% (passes a 33% limit).
    c = company(interest_bearing_debt=Decimal(320), market_cap=Decimal(900),
                total_assets=Decimal(1000))
    assert screen_one(c, MARKET_CAP, leases_as_debt=False).verdict is Verdict.FAIL
    assert screen_one(c, TOTAL_ASSETS, leases_as_debt=False).verdict is Verdict.PASS

    ms = screen_all(c, [MARKET_CAP, TOTAL_ASSETS])
    assert ms.methods_disagree is True
    assert any("disagree" in l for l in ms.summary())


def test_screen_all_runs_every_method_both_ways():
    ms = screen_all(company(), [MARKET_CAP, TOTAL_ASSETS])
    assert len(ms.results) == 4
    assert {r.leases_counted for r in ms.results} == {True, False}


def test_default_methodologies_are_marked_unverified():
    # The defaults must not present themselves as settled rulings.
    assert all("UNVERIFIED" in m.source for m in DEFAULT_METHODOLOGIES)
    assert len(DEFAULT_METHODOLOGIES) == 3


def test_default_run_covers_three_methods_twice_each():
    assert len(screen_all(company()).results) == 6


# ------------------------------------------------------------ early warning

def test_near_threshold_raises_an_early_warning():
    # 280 / 1000 = 28%, two points under a 30% limit.
    r = screen_one(company(interest_bearing_debt=Decimal(280)), MARKET_CAP,
                   leases_as_debt=False)
    assert r.verdict is Verdict.PASS
    assert r.near_threshold is True
    assert any("early warning" in n for n in r.notes)


def test_comfortably_inside_the_limit_gives_no_warning():
    r = screen_one(company(interest_bearing_debt=Decimal(100)), MARKET_CAP,
                   leases_as_debt=False)
    assert r.near_threshold is False
    assert not any("early warning" in n for n in r.notes)


# --------------------------------------------------------------- extra tests

def test_non_compliant_income_ratio_is_tested_when_available():
    r = screen_one(company(revenue=Decimal(1000), non_compliant_income=Decimal(80)),
                   MARKET_CAP, leases_as_debt=False)
    income_test = [t for t in r.tests if "non-compliant" in t.name][0]
    assert income_test.ratio == Decimal("0.08")
    assert income_test.passed is False      # above the 5% default
    assert r.verdict is Verdict.FAIL


def test_receivables_test_only_runs_when_the_method_defines_one():
    method = Methodology("With receivables", Denominator.MARKET_CAP, Decimal("0.30"),
                         "test fixture", receivables_threshold=Decimal("0.45"))
    r = screen_one(company(receivables=Decimal(500)), method, leases_as_debt=False)
    assert any("receivables" in t.name for t in r.tests)
    assert [t for t in r.tests if "receivables" in t.name][0].passed is False   # 50%


def test_needs_review_flag_covers_unknown_and_review():
    assert screen_all(company(market_cap=None), [MARKET_CAP]).needs_review is True
    assert screen_all(company(business_activity_compliant=None),
                      [MARKET_CAP]).needs_review is True
    assert screen_all(company(interest_bearing_debt=Decimal(10),
                              lease_liabilities=Decimal(1)),
                      [MARKET_CAP]).needs_review is False


# -------------------------------------------------------------- purification

def test_purification_prorated_by_period_held():
    # 1,000,000 of non-compliant income over 10,000,000 shares = 0.10 per share.
    # 5,000 shares held for 6 months -> 0.10 x 5000 x 0.5 = 250.
    amount = purification_amount(1_000_000, 10_000_000, 5_000, months_held=6)
    assert amount == Decimal(250)


def test_purification_full_year():
    assert purification_amount(1_000_000, 10_000_000, 5_000, months_held=12) == Decimal(500)


def test_purification_unknown_when_shares_outstanding_missing():
    assert purification_amount(1_000_000, 0, 5_000) is None
