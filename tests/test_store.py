"""The persistent evidence store.

Sixteen skills in the catalogue wait on this: anything that compares what was
believed last week with what is believed now needs the belief to survive the
process that formed it. The citation rule does not relax because there is a
database behind it.
"""

from decimal import Decimal

import pytest

from sanad.agents.evidence import CitationError, Fact
from sanad.agents.store import SqliteEvidenceStore

DOC = "aldar-fy2025-results-presentation.pdf"
PAGES = {
    13: "Debt1 25,187 16,386   Cash 21,335 15,136",
    22: "Sukuk: AED 8.5bn   Bank: AED 8.1bn",
}


def fact(**over):
    base = dict(
        key="gross_debt", value=Decimal("25187"), unit="AED_MN", period="FY2025",
        doc=DOC, page=13, quote="Debt1 25,187 16,386", agent="filings-reader",
    )
    base.update(over)
    return Fact(**base)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "evidence.db"


def test_a_fact_survives_the_process_that_stored_it(path):
    SqliteEvidenceStore(path).add(fact(), PAGES)
    assert SqliteEvidenceStore(path).get("gross_debt", "FY2025").value == Decimal("25187")


def test_keeps_the_quote_and_page_so_the_citation_stays_checkable(path):
    SqliteEvidenceStore(path).add(fact(), PAGES)
    got = SqliteEvidenceStore(path).get("gross_debt", "FY2025")
    assert got.page == 13
    assert got.quote == "Debt1 25,187 16,386"
    assert got.doc == DOC


def test_still_refuses_a_quote_that_is_not_on_the_cited_page(path):
    with pytest.raises(CitationError):
        SqliteEvidenceStore(path).add(fact(quote="Net profit AED 8.8bn"), PAGES)


def test_a_refused_fact_is_not_written_to_the_database(path):
    store = SqliteEvidenceStore(path)
    with pytest.raises(CitationError):
        store.add(fact(quote="invented"), PAGES)
    assert SqliteEvidenceStore(path).get("gross_debt", "FY2025") is None


def test_storing_the_same_fact_twice_does_not_duplicate_it(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(), PAGES)
    store.add(fact(), PAGES)
    assert len(list(store.all())) == 1


def test_a_rerun_of_the_reader_does_not_inflate_the_fact_count(path):
    for _ in range(3):
        store = SqliteEvidenceStore(path)
        store.add(fact(), PAGES)
        store.add(fact(key="cash", value=Decimal("21335"), quote="Cash 21,335 15,136"), PAGES)
    assert len(list(SqliteEvidenceStore(path).all())) == 2


def test_two_agents_disagreeing_across_runs_is_still_a_conflict(path):
    SqliteEvidenceStore(path).add(fact(), PAGES)
    SqliteEvidenceStore(path).add(
        fact(value=Decimal("19600"), agent="debt-detective"), PAGES)
    conflicts = SqliteEvidenceStore(path).conflicts()
    assert len(conflicts) == 1
    assert {f.agent for f in conflicts[0].facts} == {"filings-reader", "debt-detective"}


def test_the_same_amount_in_different_units_is_not_a_conflict_in_the_database(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(), PAGES)
    store.add(fact(value=Decimal("25.187"), unit="AED_BN", page=22,
                   quote="Sukuk: AED 8.5bn", agent="debt-detective"), PAGES)
    assert store.conflicts() == []


def test_records_when_a_fact_was_stored(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(), PAGES)
    assert store.history("gross_debt", "FY2025")[0].stored_at


def test_history_returns_every_recorded_value_oldest_first(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(), PAGES)
    store.add(fact(value=Decimal("19600"), agent="debt-detective"), PAGES)
    assert [e.fact.value for e in store.history("gross_debt", "FY2025")] == [
        Decimal("25187"), Decimal("19600")]


def test_a_restated_figure_is_visible_as_a_change_in_history(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(doc="aldar-ar2024.pdf", page=13), PAGES)
    store.add(fact(value=Decimal("25500")), PAGES)
    assert store.restated("gross_debt", "FY2025") is True


def test_a_figure_confirmed_by_a_second_source_is_not_a_restatement(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(), PAGES)
    store.add(fact(agent="debt-detective", doc="aldar-press-release.pdf"), PAGES)
    assert store.restated("gross_debt", "FY2025") is False


def test_counts_what_it_holds(path):
    store = SqliteEvidenceStore(path)
    store.add(fact(), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"), quote="Cash 21,335 15,136"), PAGES)
    assert store.count() == 2


def test_an_in_memory_store_needs_no_file():
    store = SqliteEvidenceStore(":memory:")
    store.add(fact(), PAGES)
    assert store.count() == 1
