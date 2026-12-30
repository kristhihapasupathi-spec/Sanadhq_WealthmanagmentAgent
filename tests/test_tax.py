"""Tax classification: three answers, sources on every rule, and no guessing."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sanad.calc import tax
from sanad.calc.tax import (DIVIDENDS, EXEMPT, GAINS, INTEREST, TAXABLE, UNCERTAIN, Investor, TaxHolding,
                            classify_holding, summarise)

UAE = tax.PROFILES["uae-non-us"]
USP = tax.PROFILES["us-person-in-uae"]
UNKNOWN = tax.PROFILES["unknown"]


def H(kind="share", domicile="US", pays=(DIVIDENDS, GAINS), income=None, value=100_000, **kw):
    return TaxHolding("h", Decimal(value), kind, domicile, pays, None if income is None else Decimal(income), **kw)


def statuses(h, inv):
    return {(t.income, t.jurisdiction): t.status for t in classify_holding(h, inv).treatments}


def test_uae_shares_for_a_uae_resident_are_exempt():
    r = classify_holding(H(domicile="AE"), UAE)
    assert r.status == EXEMPT and all(t.sources for t in r.treatments)


def test_us_dividends_withheld_at_30_percent_without_a_treaty():
    r = classify_holding(H(income=1000), UAE)
    assert statuses(H(), UAE)[(DIVIDENDS, "US")] == TAXABLE
    assert r.withheld == Decimal("300.00") and r.status == TAXABLE
    assert any("no income tax treaty" in s.title for t in r.treatments for s in t.sources)


def test_us_capital_gains_of_a_nonresident_are_exempt_with_the_183_day_caveat():
    t = [t for t in classify_holding(H(), UAE).treatments if t.income == GAINS and t.jurisdiction == "US"][0]
    assert t.status == EXEMPT and "183 days" in t.rule


def test_us_person_is_taxable_everywhere():
    assert classify_holding(H(domicile="AE"), USP).status == TAXABLE


def test_unknown_status_is_uncertain_and_names_what_is_missing():
    r = classify_holding(H(domicile="AE"), UNKNOWN)
    assert r.status == UNCERTAIN
    assert any("tax residence" in m for t in r.treatments for m in t.missing)


def test_missing_domicile_or_a_token_is_uncertain():
    assert classify_holding(H(domicile=None), UAE).status == UNCERTAIN
    assert classify_holding(H(kind="token", domicile="AE"), UAE).status == UNCERTAIN


def test_foreign_fund_is_uncertain_not_assumed_exempt():
    assert classify_holding(H(kind="etf", domicile="IE"), UAE).status == UNCERTAIN


def test_portfolio_interest_and_deposits_exempt_other_us_interest_uncertain():
    assert statuses(H("bond", pays=(INTEREST,), us_treasury_or_portfolio_debt=True), UAE)[(INTEREST, "US")] == EXEMPT
    assert statuses(H("bond", pays=(INTEREST,)), UAE)[(INTEREST, "US")] == UNCERTAIN


def test_business_investor_is_in_corporate_tax_scope():
    biz = Investor("AE", False, True, "")
    t = classify_holding(H(domicile="AE"), biz).treatments[0]
    assert t.status == TAXABLE and t.rate == Decimal("0.09")


def test_withholding_is_never_estimated_without_an_income_figure():
    s = summarise([H()], UAE)
    assert s.withheld == 0 and s.withheld_unknown == ["h"]


def test_estate_flag_above_60k_usd_and_not_for_treasuries():
    big = H(value=400_000)  # about USD 108,900
    assert summarise([big], UAE).estate_flag
    tbill = H("bond", pays=(INTEREST,), value=400_000, us_treasury_or_portfolio_debt=True)
    assert summarise([tbill], UAE).estate_flag is None
    assert summarise([H(value=100_000)], UAE).estate_flag is None


def test_summary_adds_up():
    hs = tax.sample_portfolios()["Sample global portfolio (fictional)"]
    s = summarise(hs, UAE)
    assert s.total == sum(h.value for h in hs)
    assert s.by_status[UNCERTAIN] > 0 and s.by_status[TAXABLE] > 0 and s.by_status[EXEMPT] > 0


def test_rules_are_flagged_for_review_after_a_year():
    assert summarise([H()], UAE, today=date(2028, 1, 31)).stale_rules
    assert not summarise([H()], UAE, today=tax.CHECKED).stale_rules


def test_every_result_says_it_is_not_tax_advice():
    assert "Not tax advice" in summarise([H()], UAE).notice
