"""The hold-out test: hide the latest year, predict it, check it honestly.

Held in place: the forecaster never sees the year it is predicting; the miss is
measured against the cited actual and against "same as last year"; losses and
too-short histories are skipped and counted, not forced into a score; and the
test never writes to the live forecast log.
"""

from decimal import Decimal

from sanad.agents.backtest import holdout
from sanad.agents.evidence import Fact
from sanad.agents.store import SqliteEvidenceStore

DOC = "acme-annual-report-2025.pdf"


def _add(store, key, value, period, subject="acme", unit="AED_MN", page=7):
    quote = f"{key.replace('_', ' ')} {period} {value}"
    store.add(Fact(key=key, value=Decimal(value), unit=unit, period=period,
                   doc=DOC, page=page, quote=quote, agent="filings-reader",
                   subject=subject), {page: quote})


def _series(store, key, values, subject="acme", unit="AED_MN"):
    for year, v in zip((2023, 2024, 2025), values):
        _add(store, key, v, f"FY{year}", subject=subject, unit=unit)


def test_predicts_the_hidden_year_from_the_two_before():
    s = SqliteEvidenceStore()
    _series(s, "total_revenue", ["1000", "1100", "1200"])
    r = holdout(s)
    assert r.tested == 1
    t = r.trials[0]
    # 10% growth carried forward from 1100 is 1210; the filed figure is 1200.
    assert t.target == "FY2025" and t.predicted == Decimal("1210")
    assert t.trend_miss == Decimal("0.83")
    assert t.same_miss == Decimal("8.33")
    assert t.beat_baseline


def test_the_actual_carries_its_page():
    s = SqliteEvidenceStore()
    _series(s, "total_revenue", ["1000", "1100", "1200"])
    t = holdout(s).trials[0]
    assert (t.actual.doc, t.actual.page, t.actual.value) == (DOC, 7, Decimal("1200"))


def test_a_trend_that_fails_is_reported_as_failing():
    s = SqliteEvidenceStore()
    _series(s, "total_revenue", ["100", "200", "210"])  # growth stalls
    t = holdout(s).trials[0]
    assert t.predicted == Decimal("400")
    assert t.trend_miss > t.same_miss and not t.beat_baseline


def test_losses_are_skipped_and_counted_not_scored():
    s = SqliteEvidenceStore()
    _series(s, "net_income", ["100", "50", "-20"])
    r = holdout(s)
    assert r.tested == 0
    assert sum(r.skipped.values()) == 1


def test_two_years_are_not_enough_and_ratios_are_not_tested():
    s = SqliteEvidenceStore()
    _add(s, "total_revenue", "1000", "FY2024")
    _add(s, "total_revenue", "1100", "FY2025")
    _series(s, "net_profit_margin", ["10", "11", "12"], unit="PCT")
    assert holdout(s).tested == 0


def test_summary_figures():
    s = SqliteEvidenceStore()
    _series(s, "total_revenue", ["1000", "1100", "1200"])
    _series(s, "total_assets", ["100", "200", "210"])
    r = holdout(s)
    assert r.tested == 2 and r.within() == 1 and r.within("same") == 2 and r.beat == 1
    assert "Hold-out test on 2 cited figures" in r.sentence()


def test_never_touches_the_forecast_log(tmp_path):
    from sanad.agents.forecasts import ForecastStore
    log = ForecastStore(tmp_path / "forecasts.db")
    s = SqliteEvidenceStore()
    _series(s, "total_revenue", ["1000", "1100", "1200"])
    holdout(s)
    assert log.all() == []
