"""Which question the evidence can answer, decided by trying it.

SANAD had eighty-five registered skills and nothing that chose between them.
`sanad analyse dib` ran one hardcoded corporate leverage question against a
bank, refused for want of `total_debt`, and stopped -- while in the same store
sat every figure needed to rebuild that bank's capital ratio. The skills were
not the problem. The absence of a router was.

The rule these tests hold in place is that **availability is derived by
execution, never asserted.** The router does not carry a map of which company
is a bank. It attempts each analysis against the store and reports what came
back. That is the same rule the skill registry already applies to itself -- a
skill counts as working only if it runs -- and it has the same payoff: the
answer cannot drift from the truth, because there is no second place where the
truth is written down.

Two consequences are tested here. A subject is offered exactly the analyses its
evidence supports. And a question the evidence cannot support is refused with
the ones it can, because a refusal that does not say what to ask instead is
how a user concludes the system is broken.
"""

from decimal import Decimal

import pytest

from sanad.agents.evidence import Fact
from sanad.agents.router import (
    ANALYSES,
    RoutingError,
    answer,
    available,
    offers,
)
from sanad.agents.store import SqliteEvidenceStore

AR = "dib-annual-report-2025.pdf"
DECK = "enbd-fy2025-investor-presentation.pdf"
ALDAR = "aldar-fy2025-results-presentation.pdf"

PAGES = {
    204: ("Common Equity Tier 1 capital 36,897,720 34,035,967 "
          "Additional Tier 1 capital 7,346,000 10,100,750 "
          "Tier 2 capital 2,106,086 2,925,424 "
          "Credit risk weighted assets 272,839,586 234,033,891 "
          "Market risk weighted assets 3,204,327 2,110,429 "
          "Operational risk weighted assets 22,863,353 21,063,244 "
          "Capital adequacy ratio 15.5 18.3"),
    23: ("CET1 ratio 14.4 AT1 1.1 Total capital adequacy ratio 16.6 "
         "CBUAE minimum CET1 11.07 Tier 1 12.57 total 14.57 "
         "Total risk weighted assets 828"),
    13: ("Gross debt 25,187 of which subordinated hybrid notes 5.5 billion. "
         "Free unrestricted cash 14.2 billion. Net debt to adjusted EBITDA 1.0x."),
    21: "EBITDA 11,230 for the year.",
}

THIS, LAST = "AT-2025-12-31", "AT-2024-12-31"


def _f(key, value, unit, page, period, subject, doc, quote):
    return Fact(key=key, value=Decimal(value), unit=unit, period=period,
                subject=subject, doc=doc, page=page, quote=quote,
                agent="filings-reader")


def _dib(s):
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
        s.add(_f(key, value, "AED_000", 204, period, "dib", AR, quote), PAGES)
    s.add(_f("capital_adequacy_ratio", "15.5", "PERCENT", 204, THIS, "dib", AR,
             "Capital adequacy ratio 15.5"), PAGES)
    return s


def _enbd(s):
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
        s.add(_f(key, value, unit, 23, THIS, "enbd", DECK, quote), PAGES)
    return s


def _aldar(s):
    s.add(_f("total_debt", "25187", "AED_MN", 13, THIS, "aldar", ALDAR,
             "Gross debt 25,187"), PAGES)
    s.add(_f("outstanding_subordinated_hybrid_notes", "5.5", "AED_BN", 13, THIS,
             "aldar", ALDAR, "subordinated hybrid notes 5.5 billion"), PAGES)
    s.add(_f("free_unrestricted_cash", "14.2", "AED_BN", 13, THIS, "aldar", ALDAR,
             "Free unrestricted cash 14.2 billion"), PAGES)
    s.add(_f("ebitda", "11230", "AED_MN", 21, "FY2025", "aldar", ALDAR,
             "EBITDA 11,230 for the year"), PAGES)
    s.add(_f("net_debt_to_adj_ebitda", "1.0", "RATIO", 13, "FY2025", "aldar",
             ALDAR, "Net debt to adjusted EBITDA 1.0x"), PAGES)
    return s


@pytest.fixture
def store():
    s = SqliteEvidenceStore(":memory:")
    return _aldar(_enbd(_dib(s)))


# ------------------------------------------------------ nothing is hardcoded
def test_the_router_holds_no_list_of_which_company_is_a_bank():
    """Sector cannot be asserted anywhere: it is a consequence of the evidence.

    If a name appeared in the routing table, adding a company would mean
    editing code, and a company absent from the table would silently get the
    wrong question -- which is the defect this module exists to remove.
    """
    import inspect

    import sanad.agents.router as router

    source = inspect.getsource(router)
    for name in ("dib", "enbd", "aldar", "emaar"):
        assert name not in source.lower().replace("sanad", "")


def test_every_registered_analysis_declares_a_question_and_a_team():
    assert ANALYSES
    for a in ANALYSES:
        assert a.question and a.question[0].isupper()
        assert a.team
        assert callable(a.attempt)


# --------------------------------------------- what each subject can support
def test_a_bank_with_a_full_stack_is_offered_the_capital_analyses(store):
    ids = {a.id for a in available(store, "dib")}
    assert "bank-capital-rebuild" in ids
    assert "bank-capital-change" in ids


def test_the_corporate_leverage_question_is_not_offered_for_that_bank(store):
    """It was the only question the CLI could ask, and it is wrong for a bank."""
    ids = {a.id for a in available(store, "dib")}
    assert "corporate-leverage" not in ids


def test_a_bank_with_floors_but_no_tier2_is_offered_only_headroom(store):
    capital = {a.id for a in available(store, "enbd") if a.id.startswith("bank-capital")}
    assert capital == {"bank-capital-headroom"}


def test_a_developer_is_offered_the_leverage_question(store):
    ids = {a.id for a in available(store, "aldar")}
    assert "corporate-leverage" in ids
    assert not any(i.startswith("bank-") for i in ids)


def test_a_subject_nobody_has_read_is_offered_nothing(store):
    assert available(store, "emaar") == []


# ------------------------------------------------------ availability is tried
def test_an_offer_that_is_unavailable_carries_the_figures_it_lacks(store):
    by_id = {o.analysis.id: o for o in offers(store, "enbd")}
    lacking = by_id["bank-capital-rebuild"]
    assert lacking.available is False
    assert "total_tier2_capital" in lacking.refusal


def test_an_available_offer_carries_the_answer_it_already_computed(store):
    """Availability is established by running it, so the answer is a by-product."""
    by_id = {o.analysis.id: o for o in offers(store, "dib")}
    ready = by_id["bank-capital-rebuild"]
    assert ready.available is True
    assert ready.view is not None
    assert "15.51" in ready.view.sentence()


def test_removing_one_figure_removes_the_analysis_from_the_offer():
    """The mutation that proves availability is derived and not declared."""
    whole = SqliteEvidenceStore(":memory:")
    _dib(whole)
    assert "bank-capital-rebuild" in {a.id for a in available(whole, "dib")}

    partial = SqliteEvidenceStore(":memory:")
    for f in whole.all():
        if f.key != "total_tier2_capital":
            partial.add(f, PAGES)
    assert "bank-capital-rebuild" not in {a.id for a in available(partial, "dib")}


# -------------------------------------------------------------- the refusal
def test_asking_an_unsupported_question_names_the_ones_that_work(store):
    with pytest.raises(RoutingError) as e:
        answer(store, "dib", "corporate-leverage")
    message = str(e.value)
    assert "bank-capital-rebuild" in message
    assert "total_debt" in message


def test_asking_for_an_analysis_that_does_not_exist_says_so(store):
    with pytest.raises(RoutingError) as e:
        answer(store, "dib", "crystal-ball")
    assert "crystal-ball" in str(e.value)


def test_a_subject_with_no_evidence_refuses_without_naming_an_alternative(store):
    with pytest.raises(RoutingError) as e:
        answer(store, "emaar", "corporate-leverage")
    assert "no evidence" in str(e.value).lower()


# -------------------------------------------------------------- the answer
def test_answering_without_naming_a_question_picks_what_the_evidence_supports(store):
    """The default for a bank is a bank question, with no flag from the user."""
    view = answer(store, "dib")
    assert "DIB" in view.sentence()
    assert "capital adequacy ratio" in view.sentence()


def test_the_same_call_for_a_developer_gives_the_leverage_spread(store):
    view = answer(store, "aldar")
    assert "aldar" in view.sentence().lower()


def test_a_named_supported_question_is_the_one_answered(store):
    view = answer(store, "dib", "bank-capital-change")
    assert "risk-weighted asset growth" in view.sentence()


# ------------------------------------------- newer evidence must not erase an answer
# Reading Emirates NBD's Q3 2026 statements moved its latest balance-sheet date
# to 30 September 2026. Those condensed statements state no capital ratios and
# no CBUAE floors, so a router that only ever looked at the latest date started
# refusing a question the FY2025 deck answers in full. Adding evidence removed
# an answer. The rule now: answer at the most recent date the evidence fully
# supports, and say so -- naming the later date and why it was passed over.

LATER = "AT-2026-09-30"
Q3 = "enbd-q3-2026-financial-statements.pdf"


def _enbd_later_balance_sheet_only(s):
    pages = dict(PAGES)
    pages[5] = "Total assets 1,112,406,000"
    s.add(_f("total_assets", "1112406000", "AED_000", 5, LATER, "enbd", Q3,
             "Total assets 1,112,406,000"), pages)
    return s


@pytest.fixture
def store_with_later_partial_date():
    s = SqliteEvidenceStore(":memory:")
    return _enbd_later_balance_sheet_only(_aldar(_enbd(_dib(s))))


def test_a_later_incomplete_date_does_not_erase_the_headroom_answer(
        store_with_later_partial_date):
    view = answer(store_with_later_partial_date, "enbd", "bank-capital-headroom")
    assert view.period == THIS
    assert view.binds == "car"


def test_the_answer_names_the_later_date_it_passed_over(
        store_with_later_partial_date):
    view = answer(store_with_later_partial_date, "enbd", "bank-capital-headroom")
    said = view.sentence()
    assert "most recent date with complete disclosure" in said
    assert "30 Sep 2026" in said


def test_an_answer_at_the_latest_date_carries_no_such_note(store):
    said = answer(store, "enbd", "bank-capital-headroom").sentence()
    assert "most recent date with complete disclosure" not in said


def test_the_later_date_still_refuses_when_nothing_earlier_is_complete():
    s = SqliteEvidenceStore(":memory:")
    _enbd_later_balance_sheet_only(s)
    with pytest.raises(RoutingError, match="cbuae_minimum"):
        answer(s, "enbd", "bank-capital-headroom")


def test_two_dates_with_only_one_full_stack_refuses_a_change_and_says_why(
        store_with_later_partial_date):
    with pytest.raises(RoutingError, match="two balance sheet dates"):
        answer(store_with_later_partial_date, "enbd", "bank-capital-change")


# ------------------------------------------ opening balances are not report dates
# A statement of changes in equity opens with "balance at 1 January 2026". The
# reader rightly records that as AT-2026-01-01, but it is the same moment as
# the 31 December before it, and no UAE issuer reports at 1 January. Treated
# as a date of its own it became "the newest gap" in refusals and would send a
# gap-filling search after figures for a date nobody publishes.

def test_an_opening_balance_date_is_not_offered_as_a_reporting_date():
    from sanad.agents.router import _periods
    s = SqliteEvidenceStore(":memory:")
    pages = dict(PAGES)
    pages[7] = "Balance at 1 January 2026 36,897,720"
    s.add(_f("total_cet1_capital", "36897720", "AED_000", 7, "AT-2026-01-01",
             "dib", AR, "Balance at 1 January 2026 36,897,720"), pages)
    _dib(s)
    assert "AT-2026-01-01" not in _periods(s, "dib", "AT-")
    assert _periods(s, "dib", "AT-")[0] == THIS
