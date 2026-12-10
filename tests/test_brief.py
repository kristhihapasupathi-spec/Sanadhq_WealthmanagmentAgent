"""The results-day brief: every agent's view of one company, on one page.

The brief adds no analysis of its own. It asks each desk what the evidence
supports and reports what came back -- answers with their gate verdict,
refusals with what they lack, forecasts scored or pending, disagreements
between documents, the Arabic/English cross-check, and what it all cost. The
rules tested here are the ones that keep a summary from becoming a sales
document: a refusal is reported, not dropped; a pending forecast is not shown
as a hit; and the brief never states a figure the publish gate would block.
"""

from decimal import Decimal

import pytest

from sanad.agents.bilingual import Review, Discrepancy
from sanad.agents.brief import build_brief, render_text
from sanad.agents.budget import Charge
from sanad.agents.evidence import Fact
from sanad.agents.forecasts import Forecast, ForecastStore
from sanad.skills import fixtures as fx

SUBJECT = "a-listed-bank"


@pytest.fixture
def store():
    return fx.routed_store()


def test_the_headline_is_the_first_analysis_the_evidence_supports(store):
    b = build_brief(store, SUBJECT, as_at="2026-12-10")
    assert b.headline is not None
    assert b.headline.analysis == "bank-capital-rebuild"
    assert b.headline.gate == "ALLOWED"


def test_refusals_are_reported_with_what_they_lack(store):
    b = build_brief(store, SUBJECT, as_at="2026-12-10")
    refused = {r.analysis: r.text for r in b.refusals}
    assert "corporate-leverage" in refused
    assert "total_debt" in refused["corporate-leverage"]


def test_the_brief_lists_each_document_read_with_its_pages(store):
    b = build_brief(store, SUBJECT, as_at="2026-12-10")
    assert [(d.doc, d.facts, d.pages) for d in b.documents] == [
        ("pillar-3-disclosure.pdf", 6, [204])]


def test_a_subject_nobody_has_read_gets_no_brief():
    from sanad.agents.store import SqliteEvidenceStore
    with pytest.raises(ValueError, match="no evidence"):
        build_brief(SqliteEvidenceStore(":memory:"), "nobody", as_at="2026-12-10")


def test_pending_forecasts_are_not_shown_as_scored(store):
    log = ForecastStore(":memory:")
    log.freeze(Forecast(subject=SUBJECT, key="net_profit", target_period="FY2026",
                        value=Decimal(100), unit="AED_MN", made_at="2026-12-09",
                        agent="forecaster", basis="trend"), store)
    b = build_brief(store, SUBJECT, as_at="2026-12-10", forecasts=log)
    assert [(f.key, f.status) for f in b.forecasts] == [("net_profit", "pending")]


def test_a_scored_forecast_carries_its_miss_and_the_actual_page(store):
    log = ForecastStore(":memory:")
    log.freeze(Forecast(subject=SUBJECT, key="capital_adequacy_ratio",
                        target_period="AT-2026-12-31", value=Decimal("15.0"),
                        unit="PERCENT", made_at="2026-12-09", agent="forecaster",
                        basis="trend"), store)
    store.add(Fact(key="capital_adequacy_ratio", value=Decimal("15.5"),
                   unit="PERCENT", period="AT-2026-12-31", subject=SUBJECT,
                   doc="pillar-3-2026.pdf", page=9, quote="Capital adequacy ratio 15.5",
                   agent="filings-reader"), {9: "Capital adequacy ratio 15.5"})
    b = build_brief(store, SUBJECT, as_at="2027-02-10", forecasts=log)
    (f,) = b.forecasts
    assert f.status == "scored" and f.pct == Decimal("3.23") and f.page == 9


def test_only_forecasts_for_this_subject_appear(store):
    log = ForecastStore(":memory:")
    log.freeze(Forecast(subject="someone-else", key="revenue", target_period="FY2026",
                        value=Decimal(1), unit="AED_MN", made_at="2026-12-09",
                        agent="forecaster", basis="trend"), store)
    assert build_brief(store, SUBJECT, as_at="2026-12-10", forecasts=log).forecasts == []


def test_cost_counts_only_pages_spent_on_this_subjects_documents(store):
    ledger = [Charge(1, "pillar-3-disclosure.pdf page 204", "2026-11-01T10:00:00"),
              Charge(1, "another-company.pdf page 3", "2026-11-01T10:01:00")]
    b = build_brief(store, SUBJECT, as_at="2026-12-10", ledger=ledger)
    assert b.pages_spent == 1


def test_the_bilingual_review_is_summarised_not_dumped(store):
    review = Review(pages=2, discrepancies=[
        Discrepancy(kind="separator", page=5, arabic="13.168", english="13,168",
                    ratio=Decimal(1000)),
        Discrepancy(kind="arabic_only", page=6, arabic="6202"),
    ])
    b = build_brief(store, SUBJECT, as_at="2026-12-10", bilingual=review)
    assert b.bilingual.pages == 2
    assert b.bilingual.serious == 1
    assert "13.168" in b.bilingual.examples[0]


def test_the_text_brief_names_every_section_and_the_disclaimer(store):
    text = render_text(build_brief(store, SUBJECT, as_at="2026-12-10"))
    for heading in ("HEADLINE", "WHAT THE EVIDENCE CANNOT ANSWER", "READ",
                    "FORECASTS", "DISAGREEMENTS", "COST"):
        assert heading in text
    assert "not investment advice" in text


def test_a_refusal_in_the_brief_keeps_its_first_sentence_only(store):
    text = render_text(build_brief(store, SUBJECT, as_at="2026-12-10"))
    assert "Missing is not zero" not in text


def test_a_refusal_whose_figures_were_never_read_is_marked_not_attempted(store):
    b = build_brief(store, SUBJECT, as_at="2026-12-10")
    flags = {r.analysis: r.never_read for r in b.refusals}
    assert flags["corporate-leverage"] is True      # a bank: no debt/EBITDA ever read
    assert flags["bank-capital-change"] is False    # its figures exist, at one date


def test_never_read_refusals_collapse_to_one_line_in_the_text(store):
    text = render_text(build_brief(store, SUBJECT, as_at="2026-12-10"))
    assert "NOT ATTEMPTED" in text
    assert "total_debt" not in text


def test_the_html_brief_carries_the_same_sections_and_escapes_text(store):
    from sanad.agents.brief import render_html
    page = render_html(build_brief(store, SUBJECT, as_at="2026-12-10"))
    assert page.lstrip().lower().startswith("<!doctype html>")
    for heading in ("Headline", "What the evidence cannot answer", "Forecasts",
                    "Disagreements", "Read", "Cost"):
        assert heading in page
    assert "not investment advice" in page
    assert "<script" not in page.lower()
