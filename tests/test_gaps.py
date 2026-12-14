"""Closing a gap: from "I cannot answer" to "read these pages and I can".

A refusal names the figures it lacks. Until now a person had to work out where
to find them. The gap planner does that work for free -- it searches the text
of the filings already on disk -- and proposes the fewest pages that would
fill the gap, with their cost against the page budget. Nothing is spent until
a person approves.

The rule that matters most is the negative one: when no page on disk mentions
a missing figure, the planner says so and proposes nothing, rather than
spending budget on pages that cannot contain the answer.
"""

from sanad.agents.gaps import missing_from, plan_fill

REFUSAL = ("cannot answer for dib: no agent has read cbuae_minimum_cet1_ratio "
           "(AT-2025-12-31), cbuae_minimum_car (AT-2025-12-31). Read pages that "
           "state them, or ask a question the evidence can support.")


def test_the_missing_figures_are_read_off_the_refusal():
    assert missing_from(REFUSAL) == [("cbuae_minimum_cet1_ratio", "AT-2025-12-31"),
                                     ("cbuae_minimum_car", "AT-2025-12-31")]


def test_the_single_figure_refusal_form_is_read_too():
    text = "cannot answer for x: no agent has read cet1_ratio for AT-2025-12-31. Read"
    assert missing_from(text) == [("cet1_ratio", "AT-2025-12-31")]


DOCS = {
    "dib-annual-report-2025.pdf": {
        12: "Chairman's statement. A strong year for the bank.",
        64: "The bank keeps capital above the regulatory minimum where available.",
        203: ("As per the Central Bank regulation for Basel III, the minimum capital "
              "requirement as at 31 December 2025 is 13.5% inclusive of buffers; "
              "CET1 minimum 10.5%."),
    },
}


def test_the_plan_picks_the_page_that_states_the_figures():
    plan = plan_fill(missing_from(REFUSAL), DOCS, budget_left=55)
    assert [(p.doc, p.page) for p in plan.picks] == [("dib-annual-report-2025.pdf", 203)]
    assert plan.cost == 1
    assert plan.uncovered == []


def test_a_page_with_words_but_no_figures_is_not_proposed():
    plan = plan_fill(missing_from(REFUSAL), DOCS, budget_left=55)
    assert 64 not in [p.page for p in plan.picks]


def test_a_figure_no_page_mentions_is_reported_and_nothing_is_spent_on_it():
    missing = [("total_cet1_capital", "AT-2026-09-30")]
    docs = {"q3.pdf": {10: "Risk-weighted assets indexation excluded from capital adequacy 30 bps."}}
    plan = plan_fill(missing, docs, budget_left=55)
    assert plan.picks == [] and plan.cost == 0
    assert plan.uncovered == ["total_cet1_capital"]


def test_the_plan_never_exceeds_the_budget_left():
    plan = plan_fill(missing_from(REFUSAL), DOCS, budget_left=0)
    assert plan.cost == 0
    assert "budget" in plan.note


def test_fewest_pages_cover_the_most_figures():
    missing = [("total_cet1_capital", "AT-2025-12-31"),
               ("total_tier2_capital", "AT-2025-12-31")]
    docs = {"ar.pdf": {
        5: "Common Equity Tier 1 capital 36,897,720 at 31 December 2025",
        6: "Tier 2 capital 2,106,086 at 31 December 2025",
        7: "2025: Common Equity Tier 1 capital 36,897,720 Tier 2 capital 2,106,086",
    }}
    plan = plan_fill(missing, docs, budget_left=55)
    assert [p.page for p in plan.picks] == [7]


def test_the_more_specific_wording_beats_a_passing_mention():
    docs = {"ar.pdf": {
        28: "The system's capital adequacy ratio remains well above regulatory minimums; NPLs below 4% in 2025.",
        203: "The minimum capital requirement as at 31 December 2025 is 13.5%; CET1 minimum 10.5%.",
    }}
    plan = plan_fill([("cbuae_minimum_car", "AT-2025-12-31")], docs, budget_left=55)
    assert [p.page for p in plan.picks] == [203]


def test_a_page_already_read_is_never_proposed_again():
    docs = {"deck.pdf": {23: "CET1 capital 36,897,720 at 31 December 2025"}}
    plan = plan_fill([("total_cet1_capital", "AT-2025-12-31")], docs, budget_left=55,
                     already_read={("deck.pdf", 23)})
    assert plan.picks == []
    assert plan.uncovered == ["total_cet1_capital"]


def test_a_page_must_mention_the_year_of_the_gap():
    docs = {"fy2025-deck.pdf": {23: "CET1 capital 36,897,720 at 31 December 2025"}}
    plan = plan_fill([("total_cet1_capital", "AT-2026-09-30")], docs, budget_left=55)
    assert plan.picks == []


def test_nothing_is_proposed_when_reading_could_not_complete_the_answer():
    missing = [("total_cet1_capital", "AT-2025-12-31"),
               ("total_tier2_capital", "AT-2025-12-31")]
    docs = {"ar.pdf": {5: "Common Equity Tier 1 capital 36,897,720 at 31 December 2025"}}
    plan = plan_fill(missing, docs, budget_left=55)
    assert plan.picks == [] and plan.cost == 0
    assert plan.uncovered == ["total_tier2_capital"]
    assert [p.page for p in plan.leads] == [5]
    assert "could not complete" in plan.note


# DIB's annual report p203, verbatim in substance: it names CET1 in a list of
# capital layers and, separately, states one total minimum. It does not state
# a CET1 or Tier 1 minimum, and a planner that matched "minimum" anywhere on
# the page proposed reading it for all three.
P203 = ("Tier 1 capital, includes CET1, with additional items that consist of Tier 1 "
        "capital instruments and certain non-controlling interests in subsidiaries; and "
        "Tier 2 capital, which includes collective impairment allowance and qualifying "
        "subordinated liabilities, subject to a maximum limit of 1.25% of credit risk "
        "weighted assets. The Bank was recognized as Domestic Systemically Important Bank "
        "during the year ended 31 December 2018 and is accordingly required to keep a D-SIB "
        "buffer of 0.5% in addition to the CCB of 2.5%. As per the Central Bank regulation "
        "for Basel III, the minimum capital requirement as at 31 December 2025 is 13.5% "
        "inclusive of countercyclical buffer, capital conservation buffer of 2.5% and "
        "D-SIB buffer of 0.5%.")


def test_a_layer_minimum_needs_its_layer_named_next_to_the_word_minimum():
    missing = [("cbuae_minimum_cet1_ratio", "AT-2025-12-31"),
               ("cbuae_minimum_t1_ratio", "AT-2025-12-31"),
               ("cbuae_minimum_car", "AT-2025-12-31")]
    plan = plan_fill(missing, {"dib-ar.pdf": {203: P203}}, budget_left=55)
    assert plan.picks == []
    assert [(p.page, p.keys) for p in plan.leads] == [(203, ["cbuae_minimum_car"])]
    assert plan.uncovered == ["cbuae_minimum_cet1_ratio", "cbuae_minimum_t1_ratio"]
