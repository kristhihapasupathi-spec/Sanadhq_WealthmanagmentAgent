"""The Scout: decide which pages are worth the quota, before spending it.

A hundred pages of budget against six hundred pages of filings means the
choice of pages matters more than the reading of them. The Scout makes that
choice with no model call at all -- it is text matching, so it is free, and
being free is the point: planning must not consume the budget it is planning.

It does not claim to understand the pages. It claims only to rank them, and
to say why it ranked each one, so a human can disagree before the money goes.
"""

import pytest

from sanad.agents.scout import DEBT_TERMS, Candidate, plan_investigation, score_page

DEBT_PAGE = (
    "Debt maturity profile. Gross debt of AED 25,187 million as at 31 December "
    "2025, including AED 5.5 billion of subordinated hybrid notes. Net debt to "
    "EBITDA of 1.0x. Average maturity 5.0 years. Lease liabilities 4,100."
)
PROSE_PAGE = (
    "Our people are our greatest asset. During the year we celebrated our "
    "commitment to the communities in which we operate, and our teams "
    "continued to embody the values that define us."
)
COVER_PAGE = "Annual Report 2025"


def test_a_debt_page_outscores_a_page_of_prose():
    assert score_page(DEBT_PAGE).score > score_page(PROSE_PAGE).score


def test_a_page_with_no_terms_and_no_figures_scores_zero():
    assert score_page(COVER_PAGE).score == 0


def test_the_score_says_which_terms_it_matched():
    """A ranking a human cannot argue with is a ranking they cannot trust."""
    hit = score_page(DEBT_PAGE)
    assert "gross debt" in hit.terms
    assert "lease liabilit" in hit.terms
    assert hit.figures >= 4


def test_a_page_of_figures_with_no_financial_terms_is_not_promoted():
    """Page numbers, dates and phone numbers are not a debt schedule."""
    noise = "1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20"
    assert score_page(noise).score == 0


def test_an_investigation_returns_the_best_pages_within_the_budget():
    pages = {1: COVER_PAGE, 2: PROSE_PAGE, 3: DEBT_PAGE, 4: DEBT_PAGE, 5: PROSE_PAGE}
    plan = plan_investigation(pages, budget=2)
    assert plan.pages == [3, 4]


def test_it_never_plans_more_pages_than_the_budget_allows():
    pages = {n: DEBT_PAGE for n in range(1, 30)}
    plan = plan_investigation(pages, budget=5)
    assert len(plan.pages) == 5


def test_it_plans_fewer_pages_when_fewer_are_worth_reading():
    """Spending the whole budget on blank pages is not thrift, it is waste."""
    pages = {1: DEBT_PAGE, 2: COVER_PAGE, 3: PROSE_PAGE, 4: COVER_PAGE}
    plan = plan_investigation(pages, budget=10)
    assert plan.pages == [1]
    assert plan.skipped == 3


def test_the_plan_is_in_page_order_not_score_order():
    """A reader walking a document forwards is easier for a human to follow."""
    pages = {9: DEBT_PAGE, 2: DEBT_PAGE + " more debt covenant headroom", 5: DEBT_PAGE}
    plan = plan_investigation(pages, budget=3)
    assert plan.pages == [2, 5, 9]


def test_the_plan_explains_each_page_it_chose():
    pages = {1: DEBT_PAGE, 2: PROSE_PAGE}
    plan = plan_investigation(pages, budget=1)
    assert len(plan.reasons) == 1
    why = plan.reasons[0]
    assert why.page == 1
    assert why.terms
    assert "debt" in " ".join(why.terms)


def test_a_zero_budget_plans_nothing_rather_than_raising():
    plan = plan_investigation({1: DEBT_PAGE}, budget=0)
    assert plan.pages == []


def test_the_term_list_is_not_empty_and_is_lowercase():
    """The scoring is case-folded; a capitalised term would never match."""
    assert DEBT_TERMS
    assert all(t == t.lower() for t in DEBT_TERMS)


def test_a_candidate_sorts_by_score_descending():
    high, low = score_page(DEBT_PAGE), score_page(PROSE_PAGE)
    assert sorted([low, high], reverse=True)[0] is high


def test_it_refuses_a_negative_budget():
    with pytest.raises(ValueError):
        plan_investigation({1: DEBT_PAGE}, budget=-1)


# ------------------------------------------------------------ Arabic filings
# The Scout was English-only, and that was not a cosmetic gap. SANAD's
# signature claim is that it cross-checks the Arabic and English versions of
# the same filing against each other. Every term in DEBT_TERMS was English, so
# every page of an Arabic filing scored zero, the planner selected none of
# them, and the Reader was never sent one. The cross-check could pass its
# fixture forever and never once run on a real pair -- which is exactly what
# had happened: Emirates NBD's Arabic and English Q3 statements both sat on
# disk, and only the English half was ever in the store.
#
# The Arabic strings below are taken from that filing, not from a dictionary.

AR_DEBT_PAGE = (
    "ديون صادرة وصكوك مستحقة وأموال مقترضة أخرى. "
    "سندات متوسطة الأجل 45,120 مليون درهم. "
    "الشق الأول من رأس المال 7,346 مليون درهم. "
    "إجمالي المطلوبات 612,480 مليون درهم."
)
AR_PROSE_PAGE = (
    "نحن ملتزمون بخدمة عملائنا وبالمساهمة في المجتمعات التي نعمل بها، "
    "ونفخر بفريقنا وبالقيم التي نتبناها في عملنا اليومي."
)


def test_an_arabic_debt_page_is_worth_reading():
    """The defect this fixes: it scored zero, so it was never read."""
    assert score_page(AR_DEBT_PAGE).score > 0


def test_an_arabic_debt_page_outscores_arabic_prose():
    assert score_page(AR_DEBT_PAGE).score > score_page(AR_PROSE_PAGE).score


def test_the_scout_says_which_arabic_terms_it_matched():
    """Same contract as the English path: a ranking has to state its reasons."""
    hit = score_page(AR_DEBT_PAGE)
    assert hit.terms, "an Arabic page was scored without naming a single term"


def test_an_arabic_filing_yields_a_plan_the_reader_can_act_on():
    """A bilingual pair is only cross-checkable if both halves get planned."""
    pages = {1: AR_PROSE_PAGE, 2: AR_DEBT_PAGE, 3: AR_PROSE_PAGE}
    plan = plan_investigation(pages, budget=5)
    assert plan.pages == [2], f"expected the Arabic debt page, got {plan.pages}"
