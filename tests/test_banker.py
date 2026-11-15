"""The bank bridge: cited components in, a recomputed capital ratio out.

The corporate bridge asks what a company's leverage is. For a bank that
question has no answer, and asking it anyway was a real defect -- `analyse dib`
went looking for `total_debt` and `free_unrestricted_cash` in a bank's accounts
and refused, correctly but uselessly, while 553 cited facts about that bank sat
in the store.

What these tests pin down is that the bank bridge refuses for the *right*
reason. Two banks are in evidence and neither supports every answer:

- **Dubai Islamic Bank** has all three capital layers and all three
  risk-weighted asset components, for two year-ends. So its published ratios
  can be rebuilt and the two-year move explained -- but no CBUAE minimum has
  been read, so its headroom cannot be stated.
- **Emirates NBD** has the three CBUAE floors and its three ratios, so its
  headroom and its binding constraint can be stated -- but no Tier 2 figure has
  been read, so its total capital ratio cannot be rebuilt from components.

Neither gap is patched with a zero or a plausible default. Each answer is
offered where the evidence carries it and refused by name where it does not,
and the refusal says which figure is missing so a reader knows what to go and
read.
"""

from decimal import Decimal

import pytest

from sanad.agents.analyst import MissingEvidence
from sanad.agents.banker import BankAnalyst
from sanad.agents.evidence import Fact
from sanad.agents.store import SqliteEvidenceStore

AR = "dib-annual-report-2025.pdf"
DECK = "enbd-fy2025-investor-presentation.pdf"

# Page text the citations are checked against. A fact whose quote is not on its
# page is rejected by the store, so these have to carry every quote below.
PAGES = {
    204: ("Common Equity Tier 1 capital 36,897,720 34,035,967 "
          "Additional Tier 1 capital 7,346,000 10,100,750 "
          "Tier 2 capital 2,106,086 2,925,424 "
          "Credit risk weighted assets 272,839,586 234,033,891 "
          "Market risk weighted assets 3,204,327 2,110,429 "
          "Operational risk weighted assets 22,863,353 21,063,244 "
          "Common Equity Tier 1 ratio 12.3 13.2 "
          "Tier 1 capital ratio 14.8 17.2 "
          "Capital adequacy ratio 15.5 18.3"),
    23: ("CET1 ratio 14.4 AT1 1.1 Total capital adequacy ratio 16.6 "
         "CBUAE minimum CET1 11.07 Tier 1 12.57 total 14.57 "
         "Total risk weighted assets 828"),
}

THIS = "AT-2025-12-31"
LAST = "AT-2024-12-31"


def _f(key, value, unit, page, period, subject, doc, quote):
    return Fact(key=key, value=Decimal(value), unit=unit, period=period,
                subject=subject, doc=doc, page=page, quote=quote,
                agent="filings-reader")


def _dib(store):
    """DIB page 204: the full stack, both year-ends."""
    rows = [
        ("total_cet1_capital", "36897720", THIS, "Common Equity Tier 1 capital 36,897,720"),
        ("total_cet1_capital", "34035967", LAST, "34,035,967"),
        ("total_additional_tier1_capital", "7346000", THIS, "Additional Tier 1 capital 7,346,000"),
        ("total_additional_tier1_capital", "10100750", LAST, "10,100,750"),
        ("total_tier2_capital", "2106086", THIS, "Tier 2 capital 2,106,086"),
        ("total_tier2_capital", "2925424", LAST, "2,925,424"),
        ("rwa_credit_risk", "272839586", THIS, "Credit risk weighted assets 272,839,586"),
        ("rwa_credit_risk", "234033891", LAST, "234,033,891"),
        ("rwa_market_risk", "3204327", THIS, "Market risk weighted assets 3,204,327"),
        ("rwa_market_risk", "2110429", LAST, "2,110,429"),
        ("rwa_operational_risk", "22863353", THIS, "Operational risk weighted assets 22,863,353"),
        ("rwa_operational_risk", "21063244", LAST, "21,063,244"),
    ]
    for key, value, period, quote in rows:
        store.add(_f(key, value, "AED_000", 204, period, "dib", AR, quote), PAGES)
    for key, value, period, quote in [
        ("capital_adequacy_ratio", "15.5", THIS, "Capital adequacy ratio 15.5"),
        ("capital_adequacy_ratio", "18.3", LAST, "18.3"),
        ("cet1_ratio", "12.3", THIS, "Common Equity Tier 1 ratio 12.3"),
        ("tier1_capital_ratio", "14.8", THIS, "Tier 1 capital ratio 14.8"),
    ]:
        store.add(_f(key, value, "PERCENT", 204, period, "dib", AR, quote), PAGES)
    return store


def _enbd(store):
    """ENBD page 23: ratios and the regulator's floors, but no Tier 2."""
    for key, value, unit, quote in [
        ("cet1_ratio", "14.4", "PERCENT", "CET1 ratio 14.4"),
        ("at1_ratio", "1.1", "PERCENT", "AT1 1.1"),
        ("total_capital_adequacy_ratio", "16.6", "PERCENT",
         "Total capital adequacy ratio 16.6"),
        ("cbuae_minimum_cet1_ratio", "11.07", "PERCENT", "CBUAE minimum CET1 11.07"),
        ("cbuae_minimum_t1_ratio", "12.57", "PERCENT", "Tier 1 12.57"),
        ("cbuae_minimum_car", "14.57", "PERCENT", "total 14.57"),
        ("rwa_total", "828", "AED_BN", "Total risk weighted assets 828"),
    ]:
        store.add(_f(key, value, unit, 23, THIS, "enbd", DECK, quote), PAGES)
    return store


@pytest.fixture
def store():
    s = SqliteEvidenceStore(":memory:")
    return _enbd(_dib(s))


# ------------------------------------------------- rebuilding what it reports
def test_the_published_ratios_are_rebuilt_from_the_components(store):
    view = BankAnalyst(store, "dib").capital_from_components(THIS)
    assert view.ratios.cet1_ratio == Decimal("12.34")
    assert view.ratios.tier1_ratio == Decimal("14.80")
    assert view.ratios.car == Decimal("15.51")


def test_the_rebuilt_ratio_is_checked_against_the_one_the_bank_prints(store):
    """15.51 recomputed against 15.5 printed: agreement, to the printed precision."""
    view = BankAnalyst(store, "dib").capital_from_components(THIS)
    assert view.reported_car == Decimal("15.5")
    assert view.agrees is True


def test_a_rebuilt_ratio_that_contradicts_the_printed_one_says_so():
    """Mutating the printed ratio must flip the verdict, or the check is cosmetic.

    Built on its own store rather than by adding a second fact to the shared
    one: the store answers `get` with the earliest matching fact, so a later
    contradicting row would never have been the one under test. A mutation test
    that silently reads the unmutated value proves nothing.
    """
    s = _dib(SqliteEvidenceStore(":memory:"))
    s2 = SqliteEvidenceStore(":memory:")
    for f in s.all():
        if not (f.key == "capital_adequacy_ratio" and f.period == THIS):
            s2.add(f, PAGES)
    s2.add(_f("capital_adequacy_ratio", "19.9", "PERCENT", 204, THIS, "dib",
              AR, "Capital adequacy ratio 15.5"), PAGES)
    view = BankAnalyst(s2, "dib").capital_from_components(THIS)
    assert view.reported_car == Decimal("19.9")
    assert view.agrees is False


def test_every_figure_underneath_carries_its_page(store):
    view = BankAnalyst(store, "dib").capital_from_components(THIS)
    assert len(view.inputs) == 6               # three capital layers, three RWA
    assert all(c.page == 204 for c in view.inputs)
    assert all(c.quote for c in view.inputs)


def test_a_bank_with_no_tier2_in_evidence_refuses_to_rebuild_its_ratio(store):
    """ENBD's Tier 2 has not been read. The answer is a refusal, not a guess."""
    with pytest.raises(MissingEvidence) as e:
        BankAnalyst(store, "enbd").capital_from_components(THIS)
    assert "total_tier2_capital" in str(e.value)
    assert "will not be assumed" in str(e.value)


def test_the_corporate_question_is_not_asked_of_a_bank(store):
    """Nothing in the bank path reaches for total_debt or free cash."""
    with pytest.raises(MissingEvidence) as e:
        BankAnalyst(store, "enbd").capital_from_components(THIS)
    assert "total_debt" not in str(e.value)


# ------------------------------------------------------- room above the floor
def test_headroom_is_measured_against_the_floors_the_regulator_sets(store):
    view = BankAnalyst(store, "enbd").capital_headroom(THIS)
    assert view.room["cet1"].points == Decimal("3.33")
    assert view.room["car"].points == Decimal("2.03")
    assert view.room["car"].breached is False


def test_the_tier1_ratio_is_built_from_cet1_plus_at1_when_not_printed(store):
    """ENBD prints CET1 and AT1 separately but no Tier 1 line; it is the sum."""
    view = BankAnalyst(store, "enbd").capital_headroom(THIS)
    assert view.ratios["tier1"] == Decimal("15.5")
    assert view.room["tier1"].points == Decimal("2.93")


def test_the_binding_constraint_is_named_rather_than_left_to_the_reader(store):
    """More CET1 room than total-capital room, so total capital is what binds."""
    view = BankAnalyst(store, "enbd").capital_headroom(THIS)
    assert view.binds == "car"
    assert view.binding_room == Decimal("2.03")


def test_headroom_is_also_stated_in_money(store):
    """2.03 points of AED 828bn of risk-weighted assets, in dirhams."""
    view = BankAnalyst(store, "enbd").capital_headroom(THIS)
    assert view.room["car"].amount == Decimal("16808400000")


def test_a_bank_with_no_floor_in_evidence_refuses_to_state_headroom(store):
    """No CBUAE minimum has been read for DIB, so it has no stated room."""
    with pytest.raises(MissingEvidence) as e:
        BankAnalyst(store, "dib").capital_headroom(THIS)
    assert "cbuae_minimum" in str(e.value)


# --------------------------------------------------------- explaining a move
def test_the_two_year_move_is_split_into_capital_and_balance_sheet(store):
    view = BankAnalyst(store, "dib").capital_change(LAST, THIS)
    assert view.change.opening_ratio == Decimal("18.30")
    assert view.change.closing_ratio == Decimal("15.51")
    assert view.change.capital_effect + view.change.rwa_effect == Decimal("-2.79")


def test_the_driver_of_dibs_fall_is_named_as_balance_sheet_growth(store):
    """The finding: the ratio fell because the bank grew, not because it lost capital."""
    view = BankAnalyst(store, "dib").capital_change(LAST, THIS)
    assert view.change.driver == "risk-weighted asset growth"
    assert view.change.rwa_effect == Decimal("-2.51")
    assert view.change.capital_effect == Decimal("-0.28")


def test_explaining_a_move_cites_both_year_ends(store):
    view = BankAnalyst(store, "dib").capital_change(LAST, THIS)
    periods = {c.period for c in view.inputs}
    assert periods == {LAST, THIS}
    assert len(view.inputs) == 12


def test_a_move_with_only_one_year_in_evidence_is_refused(store):
    with pytest.raises(MissingEvidence):
        BankAnalyst(store, "dib").capital_change("AT-2023-12-31", THIS)


# ------------------------------------------------------- the published claim
def test_the_claim_sentence_carries_the_basis_and_the_pages(store):
    view = BankAnalyst(store, "dib").capital_from_components(THIS)
    said = view.sentence()
    assert "15.51" in said
    assert "page 204" in said
    assert AR in said


def test_a_ratio_is_never_presented_as_a_figure_a_filing_stated(store):
    """The recomputed ratio is derived, and has to travel marked as derived."""
    view = BankAnalyst(store, "dib").capital_from_components(THIS)
    assert Decimal("15.51") in view.derived_values


# ---------------------------------------------------------- past the gate
@pytest.mark.parametrize("answer, args", [
    ("capital_from_components", (THIS,)),
    ("capital_change", (LAST, THIS)),
])
def test_every_claim_this_bridge_makes_passes_the_publish_gate(store, answer, args):
    """A correct analytical claim must not be blocked as an invention.

    The gate reads unsigned numbers out of a claim and asks whether each one
    was either read from a filing or declared as derived. A decomposition that
    declares -2.51 while printing "-2.51 points" hands the gate a figure it
    cannot match, so the gate blocks a true sentence -- and a guard that fires
    on correct output is a guard somebody switches off.
    """
    from sanad.agents.coordinator import publish_gate

    view = getattr(BankAnalyst(store, "dib"), answer)(*args)
    verdict = publish_gate(view.sentence(), store, subject="dib",
                           derived=view.derived_values)
    assert verdict.allowed, verdict.reasons


def test_the_headroom_claim_passes_the_publish_gate(store):
    from sanad.agents.coordinator import publish_gate

    view = BankAnalyst(store, "enbd").capital_headroom(THIS)
    verdict = publish_gate(view.sentence(), store, subject="enbd",
                           derived=view.derived_values)
    assert verdict.allowed, verdict.reasons


def test_the_gate_still_blocks_a_figure_this_bridge_did_not_derive(store):
    """The mutation: declaring real figures must not license an invented one."""
    from sanad.agents.coordinator import publish_gate

    view = BankAnalyst(store, "dib").capital_from_components(THIS)
    tampered = view.sentence() + " Impairments were 7,431,992 for the year."
    verdict = publish_gate(tampered, store, subject="dib",
                           derived=view.derived_values)
    assert verdict.allowed is False
    assert any("7431992" in r or "7,431,992" in r for r in verdict.reasons)
