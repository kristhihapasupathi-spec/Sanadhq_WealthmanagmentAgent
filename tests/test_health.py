"""The business health sheet: standard ratios, cited or left blank.

Two layers are held in place here. The calculator must return the right number,
and `None` wherever a number would print but mean nothing. The agent must pick
figures honestly: one currency, the finest print of each figure, a full year
never assembled from a part year, and no balance-sheet ratio applied to a bank.
"""

from decimal import Decimal

import pytest

from sanad.agents.analyst import MissingEvidence
from sanad.agents.coordinator import publish_gate
from sanad.agents.evidence import Fact
from sanad.agents.gaps import missing_from
from sanad.agents.health import (CALCULATED, MISSING, NOT_APPLICABLE, UNKNOWN,
                                 business_health)
from sanad.agents.router import ANALYSES, answer, available
from sanad.agents.store import SqliteEvidenceStore
from sanad.calc import health as calc

DOC = "acme-annual-report-2025.pdf"


# ------------------------------------------------------------- the calculator
def test_revenue_growth():
    assert calc.revenue_growth(1100, 1000) == Decimal("10.0")
    assert calc.revenue_growth(900, 1000) == Decimal("-10.0")


def test_growth_from_nothing_or_a_loss_is_unknown():
    assert calc.revenue_growth(100, 0) is None
    assert calc.revenue_growth(100, -50) is None


def test_margin_and_its_meaningless_cases():
    assert calc.margin(150, 1000) == Decimal("15.0")
    assert calc.margin(-20, 1000) == Decimal("-2.0")
    assert calc.margin(150, 0) is None


def test_current_ratio_and_gearing():
    assert calc.current_ratio(300, 200) == Decimal("1.50")
    assert calc.current_ratio(300, 0) is None
    assert calc.debt_to_equity(50, 100) == Decimal("0.50")


def test_gearing_on_negative_equity_is_unknown_not_flattering():
    """-0.5x would read as low debt; the truth is that equity is gone."""
    assert calc.debt_to_equity(50, -100) is None


def test_returns_use_the_average_balance():
    assert calc.return_on(10, 90, 110) == Decimal("10.0")
    assert calc.return_on(10, -90, 50) is None


def test_free_cash_flow_subtracts_capex_however_its_sign_was_printed():
    assert calc.free_cash_flow(500, 120) == Decimal("380")
    assert calc.free_cash_flow(500, -120) == Decimal("380")


# ------------------------------------------------------------------ the agent
def _add(store, subject, key, value, unit, period, page=1):
    quote = f"{key.replace('_', ' ')} {value}"
    store.add(Fact(key=key, value=Decimal(value), unit=unit, period=period,
                   doc=DOC, page=page, quote=quote, agent="filings-reader",
                   subject=subject), {page: quote})


def _company(store, subject="acme", currency="AED_MN"):
    rows = [
        ("total_revenue", "1100", "FY2025"), ("total_revenue", "1000", "FY2024"),
        ("net_income", "110", "FY2025"),
        ("ebitda", "220", "FY2025"),
        ("total_current_assets", "300", "AT-2025-12-31"),
        ("total_current_liabilities", "200", "AT-2025-12-31"),
        ("total_debt", "400", "AT-2025-12-31"),
        ("total_equity", "800", "AT-2025-12-31"), ("total_equity", "700", "AT-2024-12-31"),
        ("total_assets", "2100", "AT-2025-12-31"), ("total_assets", "1900", "AT-2024-12-31"),
        ("net_cash_from_operating_activities", "250", "FY2025"),
        ("purchases_of_property_and_equipment", "-90", "FY2025"),
    ]
    for i, (key, value, period) in enumerate(rows, start=1):
        _add(store, subject, key, value, currency, period, page=i)
    return store


@pytest.fixture
def store():
    return SqliteEvidenceStore(":memory:")


def _row(sheet, rid):
    return next(r for r in sheet.rows if r.id == rid)


def test_a_full_set_of_figures_fills_the_sheet(store):
    sheet = business_health(_company(store), "acme")
    assert sheet.year == "FY2025"
    want = {"revenue-growth": "10.0", "net-profit-margin": "10.0", "ebitda-margin": "20.0",
            "current-ratio": "1.50", "debt-to-equity": "0.50",
            "return-on-equity": "14.7", "return-on-assets": "5.5", "free-cash-flow": "160"}
    for rid, value in want.items():
        row = _row(sheet, rid)
        assert row.status == CALCULATED, (rid, row.reason)
        assert row.value == Decimal(value), rid


def test_every_calculated_ratio_carries_its_pages(store):
    sheet = business_health(_company(store), "acme")
    for row in sheet.calculated:
        assert row.inputs and all(c.doc == DOC and c.page for c in row.inputs)


def test_the_sheet_passes_the_publish_gate(store):
    s = _company(store)
    sheet = business_health(s, "acme")
    gate = publish_gate(sheet.sentence(), s, subject="acme",
                        derived=sheet.derived_values, inputs=sheet.inputs)
    assert gate.allowed, gate.reasons


def test_a_missing_figure_leaves_one_line_blank_and_names_it(store):
    s = store
    _company(s)
    other = SqliteEvidenceStore(":memory:")
    for f in s.all():
        if f.key != "total_current_assets":
            other.add(f, {f.page: f.quote})
    sheet = business_health(other, "acme")
    row = _row(sheet, "current-ratio")
    assert row.status == MISSING and row.value is None
    assert "total current assets" in row.reason
    assert _row(sheet, "net-profit-margin").status == CALCULATED
    assert "current ratio" in sheet.sentence()
    assert any(k == "incomplete" for k, _, _ in sheet.caveats)


def test_a_bank_gets_only_the_returns(store):
    s = _company(store)
    _add(s, "acme", "total_cet1_capital", "90", "AED_MN", "AT-2025-12-31", page=40)
    sheet = business_health(s, "acme")
    assert sheet.is_bank
    for row in sheet.rows:
        if row.id in ("return-on-equity", "return-on-assets"):
            assert row.status == CALCULATED
        else:
            assert row.status == NOT_APPLICABLE and "bank" in row.reason


def test_currencies_are_never_mixed(store):
    _company(store)
    _add(store, "acme", "total_revenue", "300", "USD_MN", "FY2024", page=50)
    other = SqliteEvidenceStore(":memory:")
    for f in store.all():
        if not (f.key == "total_revenue" and f.period == "FY2024" and f.unit == "AED_MN"):
            other.add(f, {f.page: f.quote})
    row = _row(business_health(other, "acme"), "revenue-growth")
    assert row.status == UNKNOWN and "currencies" in row.reason


def test_the_finer_print_of_a_figure_is_used(store):
    """25.2 AED bn and 25,187 AED mn are one figure; rounding must not move a ratio."""
    _company(store)
    _add(store, "acme", "total_revenue", "1.1", "AED_BN", "FY2025", page=60)
    row = _row(business_health(store, "acme"), "revenue-growth")
    assert row.inputs[0].unit == "AED_MN"


def test_an_opening_balance_is_not_taken_as_the_year_end(store):
    _company(store)
    _add(store, "acme", "total_assets", "5", "AED_MN", "AT-2025-01-01", page=70)
    row = _row(business_health(store, "acme"), "return-on-assets")
    assert {c.period for c in row.inputs} == {"FY2025", "AT-2024-12-31", "AT-2025-12-31"}


def test_the_companys_own_margin_is_checked(store):
    _company(store)
    _add(store, "acme", "net_profit_margin", "14.0", "PERCENT", "FY2025", page=80)
    sheet = business_health(store, "acme")
    row = _row(sheet, "net-profit-margin")
    assert row.reported == Decimal("14.0") and row.agrees is False
    assert any(k == "disagrees" for k, _, _ in sheet.caveats)


def test_no_full_year_is_refused_naming_what_to_read(store):
    _add(store, "bank", "net_profit", "50", "AED_MN", "9M-2026")
    _add(store, "bank", "total_assets", "900", "AED_MN", "AT-2025-12-31", page=2)
    with pytest.raises(MissingEvidence) as refused:
        business_health(store, "bank")
    assert ("net_income", "FY2025") in missing_from(str(refused.value))


def test_a_part_year_never_becomes_the_year_named():
    """Nine months of 2026 do not make 2026 a finished year to ask for."""
    s = SqliteEvidenceStore(":memory:")
    _add(s, "bank", "net_profit", "50", "AED_MN", "9M-2026")
    _add(s, "bank", "total_assets", "900", "AED_MN", "AT-2026-09-30", page=2)
    _add(s, "bank", "total_assets", "850", "AED_MN", "AT-2025-12-31", page=3)
    with pytest.raises(MissingEvidence) as refused:
        business_health(s, "bank")
    assert "FY2026" not in str(refused.value)


# ------------------------------------------------------------------ the router
def test_the_sheet_is_offered_last_so_sharper_questions_stay_first():
    assert ANALYSES[-1].id == "business-health"


def test_the_router_offers_and_answers_the_sheet(store):
    s = _company(store)
    assert "business-health" in {a.id for a in available(s, "acme")}
    view = answer(s, "acme", "business-health")
    assert view.calculated
