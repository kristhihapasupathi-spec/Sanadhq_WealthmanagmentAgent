"""The Forecast Desk: commit to a number before the outcome, then score it.

A forecast is worth exactly as much as the guarantee that nobody edited it
after the result came in. So the log is append-only *in the database* -- an
UPDATE or DELETE is refused by SQLite itself, not by a polite Python method a
later change could route around. A revision is a new forecast with a later
date, and both are scored.

Three other rules are tested here:
- a figure already in evidence cannot be "forecast" -- that is copying, not
  predicting;
- a forecast is scored only against a cited actual, and an unreported actual
  is "pending", never a guess;
- a backtest at date D sees only forecasts that existed at D.
"""

import sqlite3
from decimal import Decimal

import pytest

from sanad.agents.evidence import Fact
from sanad.agents.forecasts import (
    Forecast, ForecastError, ForecastStore, NotYetKnown, forecast_from_trend,
)
from sanad.agents.store import SqliteEvidenceStore
from sanad.calc.forecast import scenarios, trend, forecast_error

DOC = "acme-annual-report.pdf"
PAGES = {
    10: "Revenue 1,000 for 2023. Revenue 1,100 for 2024.",
    11: "Revenue 1,155 for 2025.",
}


def _rev(period, value, page, quote):
    return Fact(key="revenue", value=Decimal(value), unit="AED_MN",
                period=period, doc=DOC, page=page, quote=quote,
                agent="filings-reader", subject="acme")


@pytest.fixture
def evidence():
    s = SqliteEvidenceStore(":memory:")
    s.add(_rev("FY2023", "1000", 10, "Revenue 1,000"), PAGES)
    s.add(_rev("FY2024", "1100", 10, "Revenue 1,100"), PAGES)
    return s


@pytest.fixture
def log():
    return ForecastStore(":memory:")


def _fc(value="1210", made_at="2025-03-01", agent="forecaster"):
    return Forecast(subject="acme", key="revenue", target_period="FY2025",
                    value=Decimal(value), unit="AED_MN", made_at=made_at,
                    agent=agent, basis="10% trend growth")


# ------------------------------------------------------------- arithmetic
def test_trend_extrapolates_the_last_growth_rate():
    t = trend([("FY2023", Decimal(1000)), ("FY2024", Decimal(1100))])
    assert t.growth == Decimal("0.1")
    assert t.next_value == Decimal("1210.0")


def test_trend_needs_two_observations():
    with pytest.raises(ValueError, match="two"):
        trend([("FY2024", Decimal(1100))])


def test_scenarios_bracket_the_base():
    s = scenarios(Decimal(1210), Decimal("0.05"))
    assert s.low == Decimal("1149.50") and s.high == Decimal("1270.50")


def test_error_is_signed_and_relative_to_the_actual():
    e = forecast_error(Decimal(1210), Decimal(1155))
    assert e.miss == Decimal(55)
    assert e.pct == Decimal("4.76")


# ---------------------------------------------------------- freezing
def test_a_frozen_forecast_cannot_be_updated_even_with_raw_sql(log):
    log.freeze(_fc(), evidence=SqliteEvidenceStore(":memory:"))
    with pytest.raises(sqlite3.DatabaseError, match="frozen"):
        log._db.execute("UPDATE forecasts SET value = '1155'")


def test_a_frozen_forecast_cannot_be_deleted(log):
    log.freeze(_fc(), evidence=SqliteEvidenceStore(":memory:"))
    with pytest.raises(sqlite3.DatabaseError, match="frozen"):
        log._db.execute("DELETE FROM forecasts")


def test_a_figure_already_in_evidence_cannot_be_forecast(log, evidence):
    known = Forecast(subject="acme", key="revenue", target_period="FY2024",
                     value=Decimal(1100), unit="AED_MN", made_at="2025-03-01",
                     agent="forecaster", basis="hindsight")
    with pytest.raises(ForecastError, match="already in evidence"):
        log.freeze(known, evidence=evidence)


def test_a_revision_is_a_new_forecast_and_both_are_kept(log, evidence):
    log.freeze(_fc("1210", "2025-03-01"), evidence=evidence)
    log.freeze(_fc("1180", "2025-09-01"), evidence=evidence)
    assert [f.value for f in log.all()] == [Decimal(1210), Decimal(1180)]


# ------------------------------------------------------------ scoring
def test_an_unreported_actual_is_pending_not_guessed(log, evidence):
    f = log.freeze(_fc(), evidence=evidence)
    with pytest.raises(NotYetKnown, match="FY2025"):
        log.score(f, evidence)


def test_a_forecast_is_scored_against_the_cited_actual(log, evidence):
    f = log.freeze(_fc(), evidence=evidence)
    evidence.add(_rev("FY2025", "1155", 11, "Revenue 1,155"), PAGES)
    s = log.score(f, evidence)
    assert s.error.pct == Decimal("4.76")
    assert s.actual.page == 11


def test_track_record_counts_pending_separately(log, evidence):
    log.freeze(_fc(), evidence=evidence)
    other = Forecast(subject="acme", key="revenue", target_period="FY2026",
                     value=Decimal(1300), unit="AED_MN", made_at="2025-03-01",
                     agent="forecaster", basis="trend")
    log.freeze(other, evidence=evidence)
    evidence.add(_rev("FY2025", "1155", 11, "Revenue 1,155"), PAGES)
    r = log.track_record("forecaster", evidence)
    assert (r.scored, r.pending) == (1, 1)
    assert r.mean_abs_pct == Decimal("4.76")


def test_track_record_refuses_when_nothing_is_scored_yet(log, evidence):
    log.freeze(_fc(), evidence=evidence)
    with pytest.raises(NotYetKnown):
        log.track_record("forecaster", evidence)


def test_a_backtest_sees_only_what_existed_at_its_date(log, evidence):
    log.freeze(_fc("1210", "2025-03-01"), evidence=evidence)
    log.freeze(_fc("1180", "2025-09-01"), evidence=evidence)
    assert [f.value for f in log.as_known_at("2025-06-30")] == [Decimal(1210)]


# --------------------------------------------- from evidence, not from a model
def test_a_trend_forecast_is_built_only_from_cited_history(evidence):
    f = forecast_from_trend(evidence, "acme", "revenue", made_at="2025-03-01")
    assert f.target_period == "FY2025"
    assert f.value == Decimal("1210.0")
    assert "FY2023" in f.basis and "FY2024" in f.basis


def test_a_trend_forecast_refuses_without_two_cited_years():
    s = SqliteEvidenceStore(":memory:")
    s.add(_rev("FY2024", "1100", 10, "Revenue 1,100"), PAGES)
    with pytest.raises(NotYetKnown, match="two"):
        forecast_from_trend(s, "acme", "revenue", made_at="2025-03-01")


# ------------------------------------- one year read from several documents
def test_agreeing_copies_of_a_year_count_as_one_figure(evidence):
    pages = {**PAGES, 20: "Revenue AED 1.1 billion in 2024"}
    evidence.add(Fact(key="revenue", value=Decimal("1.1"), unit="AED_BN",
                      period="FY2024", doc="acme-deck.pdf", page=20,
                      quote="Revenue AED 1.1 billion", agent="filings-reader",
                      subject="acme"), pages)
    f = forecast_from_trend(evidence, "acme", "revenue", made_at="2025-03-01")
    assert f.value == Decimal("1210.0")


def test_disagreeing_copies_of_a_year_are_refused(evidence):
    pages = {**PAGES, 20: "Revenue 1,300 in 2024"}
    evidence.add(Fact(key="revenue", value=Decimal("1300"), unit="AED_MN",
                      period="FY2024", doc="acme-deck.pdf", page=20,
                      quote="Revenue 1,300", agent="filings-reader",
                      subject="acme"), pages)
    with pytest.raises(ForecastError, match="disagree"):
        forecast_from_trend(evidence, "acme", "revenue", made_at="2025-03-01")
