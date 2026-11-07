"""The join: cited evidence in, a calculated answer out, pages attached.

Until now the two halves of SANAD did not touch. Agents verified facts into a
store; `fin.calc` did arithmetic on fixtures. This is the bridge, and it has
one job beyond plumbing: an answer must carry the page of every figure it
rests on, so a reader can check it without trusting anything.

Three rules are tested here because each of them is a way the bridge could
quietly lie:

**It may not invent an input.** A missing figure raises, naming what is
missing. Substituting zero would turn absent evidence into a confident answer,
which is the single most dangerous thing this system could do.

**It does no arithmetic of its own.** Every number comes out of `fin.calc`.
The bridge selects and labels; it does not compute.

**It records which basis it used.** Aldar's AED 5.5bn of subordinated hybrid
notes are 100% debt for accounting and get 50% equity credit from the rating
agencies -- both stated on the record. The leverage ratio therefore has more
than one defensible value, and an answer that does not say which one it used
is not an answer.
"""

from decimal import Decimal

import pytest

from sanad.agents.analyst import Analyst, Finding, MissingEvidence
from sanad.agents.evidence import Fact
from sanad.agents.store import SqliteEvidenceStore

PAGES = {
    13: ("Gross debt 25,187 of which subordinated hybrid notes 5.5 billion. "
         "Free unrestricted cash 14.2 billion. Net debt to adjusted EBITDA 1.0x."),
    21: "EBITDA 11,230 for the year.",
    19: "The hybrid notes are 100% debt for accounting and receive 50% equity credit.",
}

DECK = "deck-presentation.pdf"
CALL = "earnings-call-transcript.pdf"


def _fact(key, value, unit, page, period="AT-2025-12-31", doc=DECK, quote=None):
    return Fact(
        key=key, value=Decimal(value), unit=unit, period=period, subject="aldar",
        doc=doc, page=page, quote=quote or "Gross debt 25,187",
        agent="filings-reader",
    )


def _store():
    """The real Aldar figures, trimmed to what a leverage answer needs."""
    s = SqliteEvidenceStore(":memory:")
    s.add(_fact("total_debt", "25187", "AED_MN", 13), PAGES)
    s.add(_fact("outstanding_subordinated_hybrid_notes", "5.5", "AED_BN", 13,
                quote="subordinated hybrid notes 5.5 billion"), PAGES)
    s.add(_fact("free_unrestricted_cash", "14.2", "AED_BN", 13,
                quote="Free unrestricted cash 14.2 billion"), PAGES)
    s.add(_fact("ebitda", "11230", "AED_MN", 21, period="FY2025",
                quote="EBITDA 11,230 for the year"), PAGES)
    return s


def _analyst():
    return Analyst(_store(), subject="aldar")


# ---------------------------------------------- it may not invent an input

def test_a_missing_figure_raises_and_names_what_is_missing():
    store = SqliteEvidenceStore(":memory:")
    store.add(_fact("total_debt", "25187", "AED_MN", 13), PAGES)

    with pytest.raises(MissingEvidence, match="free_unrestricted_cash"):
        Analyst(store, subject="aldar").leverage(
            debt_period="AT-2025-12-31", ebitda_period="FY2025"
        )


def test_a_missing_figure_is_never_treated_as_zero():
    """The failure this exists to prevent: absent evidence becoming an answer."""
    store = SqliteEvidenceStore(":memory:")
    store.add(_fact("total_debt", "25187", "AED_MN", 13), PAGES)
    store.add(_fact("free_unrestricted_cash", "14.2", "AED_BN", 13,
                    quote="Free unrestricted cash 14.2 billion"), PAGES)

    with pytest.raises(MissingEvidence):
        Analyst(store, subject="aldar").leverage(
            debt_period="AT-2025-12-31", ebitda_period="FY2025"
        )


def test_it_will_not_read_another_company_s_figures():
    store = _store()
    with pytest.raises(MissingEvidence):
        Analyst(store, subject="emaar").leverage(
            debt_period="AT-2025-12-31", ebitda_period="FY2025"
        )


# ------------------------------------------- the answer carries its sources

def test_every_input_is_cited_with_document_and_page():
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")

    cited = {c.key: c for c in f.inputs}
    assert set(cited) >= {"total_debt", "free_unrestricted_cash", "ebitda"}
    assert all(c.page for c in f.inputs)
    assert all(c.doc for c in f.inputs)
    assert all(c.quote for c in f.inputs)


def test_the_sentence_names_the_pages_it_rests_on():
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")
    sentence = f.sentence()
    # Format-agnostic: what matters is that both page numbers are stated and
    # the reader is told they are pages, not which punctuation is used.
    assert "page" in sentence
    assert "13" in sentence
    assert "21" in sentence
    assert DECK in sentence


def test_the_answer_is_marked_derived_not_quoted():
    """No filing prints this ratio on the accounting basis. Saying so matters."""
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")
    assert f.derived is True


def test_a_finding_is_not_written_back_to_the_store_as_a_fact():
    store = _store()
    before = store.count()
    Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025"
    )
    assert store.count() == before


# -------------------------------------------------- the basis must be stated

def test_the_accounting_basis_counts_the_hybrid_as_debt():
    """25,187 - 14,200 = 10,987 over 11,230 = 0.98x."""
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025",
                            hybrids="as_debt")
    assert round(f.value, 2) == Decimal("0.98")
    assert "accounting" in f.basis.lower() or "as debt" in f.basis.lower()


def test_excluding_the_hybrid_roughly_halves_the_ratio():
    """19,687 - 14,200 = 5,487 over 11,230 = 0.49x."""
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025",
                            hybrids="excluded")
    assert round(f.value, 2) == Decimal("0.49")


def test_the_rating_agency_basis_sits_between_the_two():
    """50% equity credit: 22,437 - 14,200 = 8,237 over 11,230 = 0.73x."""
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025",
                            hybrids="equity_credit_50")
    assert round(f.value, 2) == Decimal("0.73")


def test_every_basis_says_which_one_it_is():
    bases = {
        b: _analyst().leverage(debt_period="AT-2025-12-31",
                               ebitda_period="FY2025", hybrids=b).basis
        for b in ("as_debt", "excluded", "equity_credit_50")
    }
    assert len(set(bases.values())) == 3
    assert all(bases.values())


def test_an_unknown_hybrid_treatment_is_refused():
    with pytest.raises(ValueError, match="hybrid"):
        _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025",
                            hybrids="whatever_suits")


def test_the_spread_across_bases_is_reported_as_the_finding():
    """The point of the exercise: how much the treatment moves the answer."""
    a = _analyst()
    spread = a.leverage_across_bases(debt_period="AT-2025-12-31",
                                     ebitda_period="FY2025")
    assert set(spread) == {"as_debt", "equity_credit_50", "excluded"}
    assert all(isinstance(f, Finding) for f in spread.values())
    assert spread["as_debt"].value > spread["excluded"].value


# ------------------------------------- checking the company's own published ratio

def test_it_checks_the_recomputed_ratio_against_the_one_the_filing_printed():
    store = _store()
    store.add(_fact("net_debt_to_adj_ebitda", "1.0", "TIMES", 13, period="FY2025",
                    quote="Net debt to adjusted EBITDA 1.0x"), PAGES)

    f = Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025",
        reported_key="net_debt_to_adj_ebitda",
    )
    assert f.reported == Decimal("1.0")
    assert f.agrees is True


def test_a_recomputation_that_misses_the_published_ratio_says_so():
    store = _store()
    store.add(_fact("net_debt_to_adj_ebitda", "2.5", "TIMES", 13, period="FY2025",
                    quote="Net debt to adjusted EBITDA 1.0x"), PAGES)

    f = Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025",
        reported_key="net_debt_to_adj_ebitda",
    )
    assert f.agrees is False


def test_no_published_ratio_leaves_the_comparison_unknown_not_false():
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025",
                            reported_key="net_debt_to_adj_ebitda")
    assert f.reported is None
    assert f.agrees is None


# --------------- a derived figure may publish; an unread one may not
#
# The gate blocks figures no agent read. A leverage ratio is not printed in
# any filing, so a correct analytical claim was blocked along with a tampered
# one -- the gate could not tell "nobody read this" from "this system worked
# it out from figures somebody read".
#
# A Finding is exactly that provenance. Declaring it lets the claim through
# while an undeclared figure stays blocked, which is the distinction the whole
# derived/quoted split exists to make.

def test_a_declared_derived_figure_may_appear_in_a_published_claim():
    from sanad.agents.coordinator import publish_gate

    store = _store()
    f = Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025"
    )
    claim = f"Aldar net debt to EBITDA is {f.value}x on the accounting basis."

    verdict = publish_gate(claim, store, subject="aldar", derived=[f.value])
    assert verdict.allowed, verdict.reasons


def test_the_same_claim_is_blocked_when_the_derivation_is_not_declared():
    """Without provenance it is just a number that appears in no filing."""
    from sanad.agents.coordinator import publish_gate

    store = _store()
    f = Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025"
    )
    claim = f"Aldar net debt to EBITDA is {f.value}x on the accounting basis."

    assert not publish_gate(claim, store, subject="aldar").allowed


def test_declaring_one_derived_figure_does_not_license_another():
    from sanad.agents.coordinator import publish_gate

    store = _store()
    f = Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025"
    )
    claim = (f"Net debt to EBITDA is {f.value}x, and free cash is "
             f"AED 17.9 billion.")

    verdict = publish_gate(claim, store, subject="aldar", derived=[f.value])
    assert not verdict.allowed
    assert any("17.9" in r for r in verdict.reasons)


def test_a_finding_offers_its_derived_values_for_the_gate():
    f = _analyst().leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025")
    assert f.value in f.derived_values


def test_the_sentence_reads_as_a_sentence():
    """It goes in front of a human, so it must not end in a double full stop."""
    store = _store()
    store.add(_fact("net_debt_to_adj_ebitda", "1.0", "TIMES", 13, period="FY2025",
                    quote="Net debt to adjusted EBITDA 1.0x"), PAGES)
    sentence = Analyst(store, subject="aldar").leverage(
        debt_period="AT-2025-12-31", ebitda_period="FY2025",
        reported_key="net_debt_to_adj_ebitda",
    ).sentence()

    assert ".." not in sentence
    assert sentence.endswith(".")
    assert len(sentence) < 400, "a claim this long will not be read"


# ------------------- net debt alone, where no EBITDA is in evidence
#
# A page can state debt, hybrids and cash without stating EBITDA. Refusing to
# answer at all would be wrong: net debt on each hybrid basis is a finding by
# itself, and it is the one a creditor cares about.

def _store_without_ebitda():
    s = SqliteEvidenceStore(":memory:")
    s.add(_fact("total_debt", "25187", "AED_MN", 13), PAGES)
    s.add(_fact("outstanding_subordinated_hybrid_notes", "5.5", "AED_BN", 13,
                quote="subordinated hybrid notes 5.5 billion"), PAGES)
    s.add(_fact("free_unrestricted_cash", "14.2", "AED_BN", 13,
                quote="Free unrestricted cash 14.2 billion"), PAGES)
    return s


def test_net_debt_can_be_answered_without_an_ebitda_figure():
    a = Analyst(_store_without_ebitda(), subject="aldar")
    f = a.net_debt_on("as_debt", period="AT-2025-12-31")
    assert f.value == Decimal("10987000000")
    assert f.unit == "AED"


def test_net_debt_excluding_the_hybrid_is_lower_by_the_hybrid():
    a = Analyst(_store_without_ebitda(), subject="aldar")
    full = a.net_debt_on("as_debt", period="AT-2025-12-31").value
    bare = a.net_debt_on("excluded", period="AT-2025-12-31").value
    assert full - bare == Decimal("5500000000")


def test_net_debt_across_bases_gives_the_creditor_and_agency_views():
    a = Analyst(_store_without_ebitda(), subject="aldar")
    spread = a.net_debt_across_bases(period="AT-2025-12-31")
    assert set(spread) == {"as_debt", "equity_credit_50", "excluded"}
    assert spread["as_debt"].value > spread["equity_credit_50"].value
    assert spread["equity_credit_50"].value > spread["excluded"].value


def test_a_net_debt_answer_still_cites_every_input():
    f = Analyst(_store_without_ebitda(), subject="aldar").net_debt_on(
        "as_debt", period="AT-2025-12-31"
    )
    assert {c.key for c in f.inputs} == {
        "total_debt", "outstanding_subordinated_hybrid_notes",
        "free_unrestricted_cash",
    }
    assert all(c.page == 13 for c in f.inputs)


def test_net_debt_still_refuses_to_invent_a_missing_input():
    s = SqliteEvidenceStore(":memory:")
    s.add(_fact("total_debt", "25187", "AED_MN", 13), PAGES)
    with pytest.raises(MissingEvidence, match="free_unrestricted_cash"):
        Analyst(s, subject="aldar").net_debt_on("as_debt", period="AT-2025-12-31")


def test_leverage_still_works_and_matches_the_net_debt_figure():
    """One implementation, two presentations: the ratio must use the same net debt."""
    a = _analyst()
    nd = a.net_debt_on("as_debt", period="AT-2025-12-31").value
    lev = a.leverage(debt_period="AT-2025-12-31", ebitda_period="FY2025").value
    assert round(nd / Decimal("11230000000"), 2) == lev
