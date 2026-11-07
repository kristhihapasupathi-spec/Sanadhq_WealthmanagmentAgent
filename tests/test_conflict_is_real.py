"""Two ways the conflict detector cried wolf on real filings, and the fixes.

The first live multi-issuer run put 1,193 verified facts in one store and
asked for disagreements. It found 26 -- and the first one offered DIB's CET1
ratio of 12.3% against Emirates NBD's 14.4% as a contradiction to resolve.

They are different banks.

The second kind was subtler. Aldar's results presentation prints gross profit
of 11,575 AED mn; its press release prints 11.6 AED bn. Normalised, that is
11,575,000,000 against 11,600,000,000, so the detector called it a conflict.
It is a press release rounding to one decimal place. A figure printed to one
decimal in billions does not assert a point, it asserts a range -- and 11,575
is inside the range 11.6 asserts.

Both bugs produce noise, and a detector that produces noise gets switched off,
which is the same as not having one.
"""

from decimal import Decimal

from sanad.agents.evidence import (
    Fact,
    agree,
    implied_range,
    normalised,
)
from sanad.agents.store import SqliteEvidenceStore

PAGES = {1: "Gross profit 11,575 and 11.6 billion and 12.3% and 53 and 3.4"}


def _f(value, unit, subject="aldar", key="gross_profit", period="FY2025",
       doc="deck.pdf", agent="filings-reader"):
    return Fact(key=key, value=Decimal(value), unit=unit, period=period,
                subject=subject, doc=doc, page=1, quote="Gross profit 11,575",
                agent=agent)


# ----------------------------------------------- the company must be known

def test_a_fact_records_which_company_it_is_about():
    assert _f("11575", "AED_MN").subject == "aldar"


def test_two_companies_reporting_different_numbers_are_not_in_conflict():
    """The bug: DIB's CET1 of 12.3% 'disagreeing' with ENBD's 14.4%."""
    store = SqliteEvidenceStore(":memory:")
    store.add(_f("12.3", "PERCENT", subject="dib", key="cet1_ratio"), PAGES)
    store.add(_f("14.4", "PERCENT", subject="enbd", key="cet1_ratio"), PAGES)

    assert store.conflicts() == []


def test_one_company_reporting_two_different_numbers_is_a_conflict():
    store = SqliteEvidenceStore(":memory:")
    store.add(_f("12.3", "PERCENT", subject="dib", key="cet1_ratio",
                 doc="a-annual-report.pdf"), PAGES)
    store.add(_f("14.4", "PERCENT", subject="dib", key="cet1_ratio",
                 doc="b-presentation.pdf"), PAGES)

    conflicts = store.conflicts()
    assert len(conflicts) == 1
    assert conflicts[0].subject == "dib"


def test_the_same_figure_for_two_companies_is_stored_twice_not_deduplicated():
    """Two banks can have the same ratio. That is a coincidence, not a repeat."""
    store = SqliteEvidenceStore(":memory:")
    store.add(_f("12.3", "PERCENT", subject="dib", key="cet1_ratio"), PAGES)
    store.add(_f("12.3", "PERCENT", subject="enbd", key="cet1_ratio"), PAGES)
    assert store.count() == 2


def test_a_figure_is_fetched_for_the_company_asked_for():
    store = SqliteEvidenceStore(":memory:")
    store.add(_f("11575", "AED_MN", subject="aldar"), PAGES)
    store.add(_f("99999", "AED_MN", subject="dib"), PAGES)

    assert store.get("gross_profit", "FY2025", subject="aldar").value == Decimal("11575")
    assert store.get("gross_profit", "FY2025", subject="dib").value == Decimal("99999")


# --------------------------------------------- rounding is not disagreement

def test_a_figure_printed_to_one_decimal_asserts_a_range():
    """11.6 bn means 'between 11.55 and 11.65 bn', not exactly 11.6."""
    low, high = implied_range(_f("11.6", "AED_BN"))
    assert low == Decimal("11550000000")
    assert high == Decimal("11650000000")


def test_a_whole_number_of_millions_asserts_a_narrow_range():
    low, high = implied_range(_f("11575", "AED_MN"))
    assert low == Decimal("11574500000")
    assert high == Decimal("11575500000")


def test_a_rounded_press_release_agrees_with_a_precise_presentation():
    """The real pair: 11,575 AED mn and 11.6 AED bn are the same figure."""
    assert agree(_f("11575", "AED_MN"), _f("11.6", "AED_BN"))


def test_the_other_real_rounding_pairs_agree():
    assert agree(_f("3438", "AED_MN"), _f("3.4", "AED_BN"))
    assert agree(_f("3482", "AED_MN"), _f("3.5", "AED_BN"))
    assert agree(_f("11230", "AED_MN"), _f("11.2", "AED_BN"))


def test_an_exact_scale_match_still_agrees():
    assert agree(_f("11100", "AED_MN"), _f("11.1", "AED_BN"))


def test_a_genuine_difference_is_still_a_disagreement():
    """25,187 and 25,500 are 313 million apart. No rounding explains that."""
    assert not agree(_f("25187", "AED_MN"), _f("25500", "AED_MN"))


def test_a_difference_wider_than_the_rounding_is_a_disagreement():
    assert not agree(_f("12000", "AED_MN"), _f("11.6", "AED_BN"))


def test_different_dimensions_never_agree():
    """A percentage and a pile of money are not the same quantity."""
    assert not agree(_f("11.6", "PERCENT"), _f("11.6", "AED_BN"))


def test_percentages_respect_their_own_printed_precision():
    assert agree(_f("12.3", "PERCENT"), _f("12.34", "PERCENT"))
    assert not agree(_f("12.3", "PERCENT"), _f("12.9", "PERCENT"))


def test_rounding_tolerance_does_not_leak_into_the_store_as_agreement():
    """A rounded restatement must not be flagged, and must still be kept."""
    store = SqliteEvidenceStore(":memory:")
    store.add(_f("11575", "AED_MN", doc="deck-presentation.pdf"), PAGES)
    store.add(_f("11.6", "AED_BN", doc="press-release.pdf"), PAGES)

    assert store.conflicts() == []
    assert store.count() == 2  # both kept; neither was discarded as a duplicate


def test_normalised_still_reports_the_point_value():
    """The range is for comparison. The stored amount is what the page said."""
    assert normalised(_f("11.6", "AED_BN")) == ("AED", Decimal("11600000000"))


# ------------------------------- the gate must not block a rounded restatement

def _store_with(*facts):
    store = SqliteEvidenceStore(":memory:")
    for f in facts:
        store.add(f, PAGES)
    return store


def test_the_gate_accepts_a_claim_rounded_the_way_a_press_release_rounds():
    """Evidence says 11,575 AED mn. 'AED 11.6 billion' is the same figure."""
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("11575", "AED_MN"))
    verdict = publish_gate("Gross profit was AED 11.6 billion.", store)
    assert verdict.allowed, verdict.reasons


def test_the_gate_still_blocks_a_figure_that_rounding_cannot_explain():
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("11575", "AED_MN"))
    verdict = publish_gate("Gross profit was AED 14.2 billion.", store)
    assert not verdict.allowed


def test_the_gate_accepts_the_exact_figure_as_before():
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("11575", "AED_MN"))
    assert publish_gate("Gross profit was 11,575 AED mn.", store).allowed


def test_an_overly_precise_claim_is_not_supported_by_a_rounded_fact():
    """Evidence of '11.6 bn' does not license asserting 11,575,432,000."""
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("11.6", "AED_BN"))
    verdict = publish_gate("Gross profit was 11,512,000,000.", store)
    assert not verdict.allowed


# ------------- every pair the live run absorbed, as a regression guard
#
# These are the real figures from the 1,193-fact multi-issuer run. Each pair
# is the same number printed at different precision in two documents. If a
# later change to the precision rule splits any of them, the detector has
# started crying wolf again and this test says which pair broke.

REAL_ROUNDED_PAIRS = [
    # Aldar: results presentation against its own Q4 press release
    (("11230", "AED_MN"), ("11.2", "AED_BN"), "ebitda FY2025"),
    (("3438", "AED_MN"), ("3.4", "AED_BN"), "ebitda Q4-2025"),
    (("11575", "AED_MN"), ("11.6", "AED_BN"), "gross_profit FY2025"),
    (("3482", "AED_MN"), ("3.5", "AED_BN"), "gross_profit Q4-2025"),
    (("6504", "AED_MN"), ("6.5", "AED_BN"), "net_profit_after_tax FY2024"),
    (("8834", "AED_MN"), ("8.8", "AED_BN"), "net_profit_after_tax FY2025"),
    (("2868", "AED_MN"), ("2.9", "AED_BN"), "net_profit_after_tax Q4-2025"),
    (("9964", "AED_MN"), ("10.0", "AED_BN"), "net_profit_before_tax FY2025"),
    (("33818", "AED_MN"), ("33.8", "AED_BN"), "revenue FY2025"),
    (("10265", "AED_MN"), ("10.3", "AED_BN"), "revenue Q4-2025"),
    (("109574", "AED_MN"), ("109.6", "AED_BN"), "total_assets 2025-12-31"),
    # DIB: one deck printing the same figures on two slides
    (("24154", "AED_MN"), ("24", "AED_BN"), "sukuk FY2024"),
    (("21397", "AED_MN"), ("21", "AED_BN"), "sukuk H1-2025"),
    (("344687", "AED_MN"), ("345", "AED_BN"), "total_assets FY2024"),
    (("373479", "AED_MN"), ("373", "AED_BN"), "total_assets H1-2025"),
    # Emirates NBD: both figures on one page
    (("2286", "AED_MN"), ("2.3", "AED_BN"), "gmt_income FY2025"),
]


def test_every_rounded_pair_the_live_run_found_is_treated_as_agreement():
    broken = [
        label
        for (va, ua), (vb, ub), label in REAL_ROUNDED_PAIRS
        if not agree(_f(va, ua), _f(vb, ub))
    ]
    assert broken == [], f"the detector started crying wolf on: {broken}"


def test_the_coarsest_real_rounding_still_agrees():
    """21,397 AED mn printed as '21 AED bn' is 1.9% out, and still correct."""
    assert agree(_f("21397", "AED_MN"), _f("21", "AED_BN"))


def test_a_figure_outside_even_coarse_rounding_is_still_caught():
    """'21 bn' asserts 20.5-21.5bn. 22,400mn is outside it."""
    assert not agree(_f("22400", "AED_MN"), _f("21", "AED_BN"))


# ------------- a coarse fact must not license a more precise claim
#
# Widening comparison to allow for rounding opened a hole the other way. The
# store holds 1,218 facts; among them are figures printed to one significant
# digit, such as "18 AED bn", which asserts anything from 17.5 to 18.5bn.
# Overlap alone then lets a claim of "17.9 AED bn" through, although no agent
# read 17.9 anywhere. On the real store this accepted a deliberately altered
# figure, which is the exact failure the gate exists to prevent.
#
# The rule that closes it: a claim is supported when the evidence's asserted
# range sits INSIDE the claim's. That makes a claim a legitimate rounding of
# the evidence, and makes a claim more precise than its evidence unsupported.

def test_a_coarse_fact_does_not_support_a_more_precise_claim():
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("18", "AED_BN"))
    verdict = publish_gate("Cash stood at AED 17.9 billion.", store)
    assert not verdict.allowed, "a figure nobody read was accepted"


def test_a_claim_may_still_round_its_evidence():
    """The direction that must keep working: 11,575 mn reported as 11.6 bn."""
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("11575", "AED_MN"))
    assert publish_gate("Gross profit was AED 11.6 billion.", store).allowed


def test_a_claim_identical_to_its_evidence_is_supported():
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("11575", "AED_MN"))
    assert publish_gate("Gross profit was 11,575 AED mn.", store).allowed


def test_a_claim_quoting_a_coarse_fact_exactly_is_supported():
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("18", "AED_BN"))
    assert publish_gate("Cash stood at AED 18 billion.", store).allowed


def test_the_gate_only_considers_the_company_being_discussed():
    """DIB's figures must not support a claim about Aldar."""
    from sanad.agents.coordinator import publish_gate

    store = _store_with(
        _f("25187", "AED_MN", subject="aldar", key="total_debt"),
        _f("373479", "AED_MN", subject="dib", key="total_assets"),
    )
    verdict = publish_gate("Aldar holds total assets of 373,479 AED mn.",
                           store, subject="aldar")
    assert not verdict.allowed


def test_without_a_named_company_the_gate_considers_all_evidence():
    """Backwards compatible: the subject is an optional narrowing."""
    from sanad.agents.coordinator import publish_gate

    store = _store_with(_f("25187", "AED_MN", subject="aldar", key="total_debt"))
    assert publish_gate("Debt of 25,187 AED mn.", store).allowed
