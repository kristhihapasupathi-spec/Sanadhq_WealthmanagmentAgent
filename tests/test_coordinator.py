"""The Coordinator: what happens when two agents disagree.

This is the part a judge asks about. One agent reading a results presentation and
another reading the audited annual report will not always agree, and the system
has to resolve that by a stated rule rather than by whichever agent ran last.

The rule here is the one an analyst uses: audited statements outrank management
presentations, and a tie is escalated rather than guessed.
"""

from decimal import Decimal

import pytest

from sanad.agents.coordinator import (
    Authority,
    authority,
    evidence_sufficiency,
    publish_gate,
    recompute,
    route_challenge,
    unsupported_numbers,
)
from sanad.agents.evidence import Conflict, EvidenceStore, Fact

PAGES = {
    13: "Debt1 25,187 16,386",
    220: "Borrowings note 24: total borrowings 25,500",
}


def fact(**over):
    base = dict(
        key="gross_debt", value=Decimal("25187"), unit="AED_MN", period="FY2025",
        doc="aldar-fy2025-results-presentation.pdf", page=13,
        quote="Debt1 25,187 16,386", agent="filings-reader",
    )
    base.update(over)
    return Fact(**base)


def audited(**over):
    base = dict(
        value=Decimal("25500"), doc="aldar-annual-report-2025-full.pdf", page=220,
        quote="total borrowings 25,500", agent="debt-detective",
    )
    base.update(over)
    return fact(**base)


# --- which document outranks which ----------------------------------------

def test_an_audited_annual_report_outranks_a_results_presentation():
    assert authority("aldar-annual-report-2025-full.pdf") > authority(
        "aldar-fy2025-results-presentation.pdf")


def test_a_presentation_outranks_a_press_release():
    assert authority("aldar-fy2025-results-presentation.pdf") > authority(
        "aldar-q4fy25-press-release.pdf")


def test_a_press_release_outranks_a_spoken_earnings_call():
    assert authority("aldar-q4fy25-press-release.pdf") > authority(
        "aldar-fy2025-earnings-call.pdf")


def test_an_unrecognised_document_is_ranked_lowest():
    assert authority("something-someone-emailed.pdf") is Authority.UNKNOWN


# --- routing a challenge ---------------------------------------------------

def test_the_audited_figure_wins_a_disagreement():
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), audited()]))
    assert r.winner.value == Decimal("25500")
    assert r.winner.agent == "debt-detective"


def test_the_losing_figure_is_kept_not_discarded():
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), audited()]))
    assert [f.value for f in r.losers] == [Decimal("25187")]


def test_the_resolution_names_the_rule_it_applied():
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), audited()]))
    assert r.rule == "document authority"
    assert not r.escalated


def test_the_resolution_explains_itself_in_a_sentence_an_analyst_can_check():
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), audited()]))
    assert "annual-report" in r.reason
    assert "page 220" in r.reason


def test_two_documents_of_equal_authority_are_escalated_not_guessed():
    other = fact(value=Decimal("19600"),
                 doc="emaar-fy2025-results-presentation.pdf", page=13,
                 agent="valuer")
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), other]))
    assert r.escalated
    assert r.winner is None
    assert r.rule == "equal authority"


def test_an_escalation_says_what_a_human_has_to_decide():
    other = fact(value=Decimal("19600"),
                 doc="emaar-fy2025-results-presentation.pdf", agent="valuer")
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), other]))
    assert "25187" in r.reason and "19600" in r.reason


def test_a_conflict_needs_at_least_two_facts_to_route():
    with pytest.raises(ValueError):
        route_challenge(Conflict("gross_debt", "FY2025", [fact()]))


# --- the publish gate ------------------------------------------------------

def test_a_claim_whose_figures_are_all_in_evidence_may_be_published():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    v = publish_gate("Gross debt stands at 25,187 AED mn.", store)
    assert v.allowed


def test_a_claim_carrying_a_figure_nobody_read_is_blocked():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    v = publish_gate("Gross debt stands at 25,187 AED mn and leases add 4,100.", store)
    assert not v.allowed
    assert "4100" in " ".join(v.reasons)


def test_an_unresolved_disagreement_blocks_publication():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    store.add(fact(value=Decimal("19600"), agent="valuer"), PAGES)
    v = publish_gate("Gross debt stands at 25,187 AED mn.", store)
    assert not v.allowed
    assert any("disagree" in r for r in v.reasons)


def test_a_page_reference_is_not_treated_as_an_unsupported_figure():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    v = publish_gate("Gross debt stands at 25,187 AED mn (page 13).", store)
    assert v.allowed


def test_a_year_is_not_treated_as_an_unsupported_figure():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    v = publish_gate("At 31 December 2025, gross debt stood at 25,187 AED mn.", store)
    assert v.allowed


def test_a_figure_written_in_billions_matches_a_fact_recorded_in_millions():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    assert unsupported_numbers("Gross debt is AED 25.187bn.", store) == []


def test_a_claim_with_no_figures_at_all_is_allowed():
    assert publish_gate("Leverage looks comfortable.", EvidenceStore()).allowed


def test_the_detector_lists_every_unsupported_figure_it_found():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    found = unsupported_numbers("Debt 25,187 and leases 4,100 and cash 9,900.", store)
    assert found == [Decimal("4100"), Decimal("9900")]


# --- recomputing a figure from its parts -----------------------------------
# Aldar's page 13 prints debt and cash but not net debt. Deriving it is fine;
# presenting the derived figure as something the filing said is not.

def test_derives_a_figure_from_two_cited_facts():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"),
                   quote="Debt1 25,187 16,386"), PAGES)
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    assert r.recomputed == Decimal("3852000000")


def test_a_derived_figure_names_the_pages_it_came_from():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"),
                   quote="Debt1 25,187 16,386"), PAGES)
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    assert "page 13" in r.detail


def test_a_derived_figure_is_not_treated_as_something_the_filing_stated():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"),
                   quote="Debt1 25,187 16,386"), PAGES)
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    assert r.derived is True
    assert r.reported is None
    assert r.agrees is None


def test_reports_disagreement_when_the_filing_states_a_different_total():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"),
                   quote="Debt1 25,187 16,386"), PAGES)
    store.add(fact(key="net_debt", value=Decimal("9000"),
                   quote="Debt1 25,187 16,386"), PAGES)
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    assert r.agrees is False


def test_confirms_the_filing_when_the_parts_add_up():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"),
                   quote="Debt1 25,187 16,386"), PAGES)
    store.add(fact(key="net_debt", value=Decimal("3852"),
                   quote="Debt1 25,187 16,386"), PAGES)
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    assert r.agrees is True


def test_cannot_recompute_when_a_component_was_never_read():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    r = recompute(store, "FY2025", "net_debt",
                  formula=[("total_debt", 1), ("cash", -1)])
    assert r.recomputed is None
    assert "cash" in r.detail


# --- is there enough evidence to answer at all? ----------------------------

def test_reports_that_every_figure_a_question_needs_is_in_evidence():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    store.add(fact(key="cash", value=Decimal("21335"),
                   quote="Debt1 25,187 16,386"), PAGES)
    s = evidence_sufficiency(["total_debt", "cash"], "FY2025", store)
    assert s.ready and s.missing == []


def test_names_the_figures_still_missing():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    s = evidence_sufficiency(["total_debt", "cash", "ebitda"], "FY2025", store)
    assert not s.ready
    assert s.missing == ["cash", "ebitda"]


def test_states_what_share_of_the_needed_evidence_it_holds():
    store = EvidenceStore()
    store.add(fact(key="total_debt"), PAGES)
    s = evidence_sufficiency(["total_debt", "cash", "ebitda", "revenue"], "FY2025", store)
    assert s.coverage == 0.25


def test_a_figure_read_for_another_period_does_not_count():
    store = EvidenceStore()
    store.add(fact(key="total_debt", period="FY2024"), PAGES)
    s = evidence_sufficiency(["total_debt"], "FY2025", store)
    assert s.missing == ["total_debt"]


def test_the_reason_names_the_document_kind_in_readable_english():
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), audited()]))
    assert "is an audited annual report" in r.reason


def test_an_escalation_names_the_rank_both_sources_share():
    other = fact(value=Decimal("19600"),
                 doc="emaar-fy2025-results-presentation.pdf", agent="valuer")
    r = route_challenge(Conflict("gross_debt", "FY2025", [fact(), other]))
    assert "management presentation" in r.reason


# --- what is not a financial claim -----------------------------------------
# The detector's whole value is that it fires only on figures. It already
# excludes page references, month names and years. Two shapes leaked through,
# and both arrived with the bank analyses: an ISO balance-sheet date, and the
# count of citations a claim says it rests on. Neither asserts anything about a
# company's finances, and a gate that blocks a true sentence is a gate somebody
# switches off.

def test_an_iso_balance_sheet_date_is_not_treated_as_an_unsupported_figure():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    v = publish_gate("At AT-2025-12-31, gross debt stood at 25,187 AED mn.", store)
    assert v.allowed, v.reasons


def test_a_count_of_cited_figures_is_not_treated_as_an_unsupported_figure():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    v = publish_gate("Gross debt is 25,187 AED mn, from 6 cited figures.", store)
    assert v.allowed, v.reasons


def test_a_real_figure_standing_beside_a_date_is_still_checked():
    """The exclusion has to be narrow, or a date becomes a place to hide a figure."""
    store = EvidenceStore()
    store.add(fact(), PAGES)
    found = unsupported_numbers("At AT-2025-12-31 leases stood at 4,100.", store)
    assert found == [Decimal("4100")]


def test_a_real_figure_standing_beside_a_citation_count_is_still_checked():
    store = EvidenceStore()
    store.add(fact(), PAGES)
    found = unsupported_numbers(
        "From 6 cited figures, impairments were 7,431,992.", store)
    assert found == [Decimal("7431992")]


def test_a_us_10k_and_an_fs_file_rank_as_audited_annual_reports():
    assert authority("apple-10k-fy2025.pdf") == Authority.ANNUAL_REPORT
    assert authority("gfh-fs-2025.pdf") == Authority.ANNUAL_REPORT


def test_quarter_and_half_year_markers_count_with_underscore_separators():
    # "\b" treats "_" as a word character, which once ranked Q3 statements as audited.
    assert authority("emirates_nbd_financial_statements_q3_2026_english.pdf") == Authority.INTERIM
    assert authority("cbd-fs-h1-2026.pdf") == Authority.INTERIM


def test_fs_and_10k_are_not_matched_inside_other_words():
    assert authority("offsets.pdf") == Authority.UNKNOWN
    assert authority("110k-units.pdf") == Authority.UNKNOWN
