"""The evidence store is the boundary between the language model and the arithmetic.

A model extracts a figure and says where it found it. These tests enforce that the
claim is checkable: the quoted sentence must actually appear on the page cited, or
the fact never reaches the calculator.
"""

from decimal import Decimal

import pytest

from sanad.agents.evidence import CitationError, EvidenceStore, Fact

DOC = "aldar-fy2025-results-presentation.pdf"

PAGES = {
    26: "Outstanding Debt (AED bn)  Bank debt 11.1  Sukuk 8.5  Total 19.6",
    27: "Debt Maturity Profile (AED bn)   2026   2027   2028",
}


def fact(**over):
    base = dict(
        key="gross_debt",
        value=Decimal("19.6"),
        unit="AED_BN",
        period="FY2025",
        doc=DOC,
        page=26,
        quote="Outstanding Debt (AED bn)",
        agent="filings-reader",
    )
    base.update(over)
    return Fact(**base)


def test_accepts_a_fact_whose_quote_appears_on_the_cited_page():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    assert store.get("gross_debt", "FY2025").value == Decimal("19.6")


def test_rejects_a_fact_whose_quote_is_absent_from_the_cited_page():
    store = EvidenceStore()
    with pytest.raises(CitationError):
        store.add(fact(quote="Net profit of AED 8.8 billion"), PAGES)


def test_rejects_a_quote_that_appears_on_a_different_page_than_the_one_cited():
    store = EvidenceStore()
    with pytest.raises(CitationError):
        store.add(fact(page=26, quote="Debt Maturity Profile (AED bn)"), PAGES)


def test_matches_a_quote_despite_the_whitespace_pdf_extraction_introduces():
    store = EvidenceStore()
    store.add(fact(quote="Outstanding   Debt\n(AED bn)"), PAGES)
    assert store.get("gross_debt", "FY2025") is not None


def test_rejects_a_fact_citing_a_page_the_document_does_not_have():
    store = EvidenceStore()
    with pytest.raises(CitationError):
        store.add(fact(page=99), PAGES)


def test_a_rejected_fact_is_not_stored():
    store = EvidenceStore()
    with pytest.raises(CitationError):
        store.add(fact(quote="invented figure"), PAGES)
    assert store.get("gross_debt", "FY2025") is None


def test_records_two_agents_disagreeing_on_the_same_figure_as_a_conflict():
    store = EvidenceStore()
    store.add(fact(agent="filings-reader"), PAGES)
    store.add(fact(value=Decimal("14.1"), agent="debt-detective"), PAGES)
    conflicts = store.conflicts()
    assert len(conflicts) == 1
    assert conflicts[0].key == "gross_debt"
    assert {c.agent for c in conflicts[0].facts} == {"filings-reader", "debt-detective"}


def test_two_agents_agreeing_is_not_a_conflict():
    store = EvidenceStore()
    store.add(fact(agent="filings-reader"), PAGES)
    store.add(fact(agent="debt-detective"), PAGES)
    assert store.conflicts() == []


# --- units -----------------------------------------------------------------
# Aldar's own presentation states gross debt as 25,187 on one page (AED mn) and
# as a billions figure elsewhere. Two agents reading those pages are agreeing,
# not disagreeing, and a conflict detector that cannot see that is useless.

UNIT_PAGES = {
    1: "Debt1 25,187 16,386",
    2: "Gross debt of AED 25.187bn at 31 December 2025",
}


def unit_fact(**over):
    base = dict(
        key="gross_debt", value=Decimal("25187"), unit="AED_MN", period="FY2025",
        doc=DOC, page=1, quote="Debt1 25,187 16,386", agent="filings-reader",
    )
    base.update(over)
    return Fact(**base)


def test_the_same_amount_in_different_units_is_not_a_conflict():
    store = EvidenceStore()
    store.add(unit_fact(), UNIT_PAGES)
    store.add(unit_fact(
        value=Decimal("25.187"), unit="AED_BN", page=2,
        quote="Gross debt of AED 25.187bn", agent="debt-detective"), UNIT_PAGES)
    assert store.conflicts() == []


def test_genuinely_different_amounts_across_units_are_a_conflict():
    store = EvidenceStore()
    store.add(unit_fact(), UNIT_PAGES)
    store.add(unit_fact(
        value=Decimal("19.6"), unit="AED_BN", page=2,
        quote="Gross debt of AED 25.187bn", agent="debt-detective"), UNIT_PAGES)
    assert len(store.conflicts()) == 1


def test_a_ratio_reported_as_a_percentage_by_one_agent_is_a_conflict_to_resolve():
    store = EvidenceStore()
    store.add(unit_fact(key="ltv", value=Decimal("32"), unit="PERCENT"), UNIT_PAGES)
    store.add(unit_fact(key="ltv", value=Decimal("32"), unit="TIMES",
                        agent="valuer"), UNIT_PAGES)
    assert len(store.conflicts()) == 1


def test_a_conflict_records_the_normalised_amounts_it_compared():
    store = EvidenceStore()
    store.add(unit_fact(), UNIT_PAGES)
    store.add(unit_fact(
        value=Decimal("19.6"), unit="AED_BN", page=2,
        quote="Gross debt of AED 25.187bn", agent="debt-detective"), UNIT_PAGES)
    spread = store.conflicts()[0].amounts
    assert sorted(spread) == [Decimal("19600000000"), Decimal("25187000000")]
