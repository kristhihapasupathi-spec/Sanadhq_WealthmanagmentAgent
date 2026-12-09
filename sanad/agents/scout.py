"""Choosing what to read, before paying to read it.

The Filings Reader costs one model call per page. Against six hundred pages of
filings and a hundred-page budget, which pages get read matters more than how
well they get read. Something has to decide -- and if that something were
itself a model, planning would consume the budget it was planning.

So the Scout is deterministic text matching. It is free, it runs over every
page of every document in a second, and it is wrong in predictable ways a
human can correct. It does not understand a page; it ranks pages and states
its reasons, which is a weaker and more honest claim.

Two rules keep the ranking from being noise:

**Terms and figures must both be present.** A page of numbers with no
financial vocabulary is a contents listing or a page of dates. A page of
financial vocabulary with no numbers is the narrative section of an annual
report. Only the intersection is a table worth reading.

**An unspent budget is not a failure.** When only three pages in a document
are worth reading, the plan is three pages, not the whole hundred.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Mapping, Sequence

# Stems rather than whole words, so "lease liabilities" and "lease liability"
# both match one entry. Lowercase: the scoring case-folds.
DEBT_TERMS: Sequence[str] = (
    "gross debt",
    "net debt",
    "total debt",
    "total borrowings",
    "borrowings",
    "debt maturity",
    "maturity profile",
    "lease liabilit",
    "sukuk",
    "bond",
    "term loan",
    "revolving credit",
    "undrawn",
    "covenant",
    "interest cover",
    "finance cost",
    "weighted average cost of debt",
    "average maturity",
    "ebitda",
    "loan to value",
    "ltv",
    "gearing",
    "hybrid",
    "perpetual",
    "tier 1",
    "at1",
    "capital adequacy",
    "liquidity coverage",
    "cash and cash equivalents",
    "refinanc",
    "fixed rate",
    "floating rate",
    "hedg",
)

# The same vocabulary in Arabic.
#
# This list is not decoration and it is not a nice-to-have. Every term above
# is English, so before this existed every page of an Arabic filing scored
# zero: no terms matched, the intersection rule returned 0, and the planner
# never selected a single Arabic page. The Reader was therefore never sent
# one, and `bilingual-cross-check` -- the signature skill, the one claim a
# UAE reader cares about most -- could pass its fixture forever while being
# structurally incapable of running on a real pair. It had not run on one.
# Emirates NBD's Arabic and English Q3 statements sat side by side on disk
# and only the English half was ever in the evidence store.
#
# The terms were read off that filing and counted in it, not taken from a
# dictionary: `الشق الأول` is here because Emirates NBD writes Tier 1 that
# way sixteen times, while `الشريحة الأولى` -- the textbook translation --
# appears nowhere in it. Stems again, so `مقترضة` catches the inflections.
# Arabic filings number in Western digits, so `_FIGURE` needs no change.
DEBT_TERMS_AR: Sequence[str] = (
    "صكوك",            # sukuk
    "سندات",           # bonds / notes
    "ديون",            # debts
    "قروض",            # loans
    "مقترضة",          # borrowed
    "مطلوبات",         # liabilities
    "الشق الأول",      # Tier 1
    "كفاية رأس المال",  # capital adequacy
    "رأس المال",       # capital
    "حقوق الملكية",    # equity
    "وما يعادله",      # and equivalents (cash and cash equivalents)
    "التدفقات النقدية",  # cash flows
    "تحوط",            # hedging
    "استحقاق",         # maturity
    "فائدة",           # interest
    "تمويل",           # financing
    "دائمة",           # perpetual
    "ودائع",           # deposits
    "مستحق",           # due / payable
    "انخفاض القيمة",   # impairment
    "مخصص",            # provision
    "أدوات",           # instruments
)

# One list, so neither language can be scored by a rule the other is not.
ALL_TERMS: Sequence[str] = tuple(DEBT_TERMS) + tuple(DEBT_TERMS_AR)

# A figure is a number with a decimal point, a thousands separator, a percent
# or a multiple suffix. A bare small integer is a page number, not a figure.
_FIGURE = re.compile(r"\d[\d,]*\.\d+|\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?\s*(?:%|x\b)")


@dataclass(frozen=True)
class Candidate:
    """One page, its score, and why it got that score."""

    page: int
    score: int
    terms: List[str] = field(default_factory=list)
    figures: int = 0

    def __lt__(self, other: "Candidate") -> bool:
        # Ties break towards the earlier page: in a filing the summary table
        # usually precedes the detailed note, and it is the cheaper read.
        return (self.score, -self.page) < (other.score, -other.page)


def score_page(text: str, page: int = 0) -> Candidate:
    """Rank one page's worth as a source of debt facts."""
    low = " ".join(text.split()).lower()
    hits = [t for t in ALL_TERMS if t in low]
    figures = len(_FIGURE.findall(low))

    # The intersection rule: either half alone is not a table.
    if not hits or not figures:
        return Candidate(page=page, score=0, terms=hits, figures=figures)

    # Term variety counts more than figure count: a page naming six different
    # debt concepts is a debt schedule, while fifty figures and one term is a
    # segment revenue table that happens to mention EBITDA.
    score = len(hits) * 10 + min(figures, 40)
    return Candidate(page=page, score=score, terms=hits, figures=figures)


@dataclass
class Plan:
    """Which pages to read, in reading order, and why."""

    pages: List[int]
    reasons: List[Candidate]
    skipped: int
    considered: int

    @property
    def spend(self) -> int:
        return len(self.pages)


def plan_investigation(pages: Mapping[int, str], budget: int) -> Plan:
    """Pick the pages worth the budget. Costs nothing to run."""
    if budget < 0:
        raise ValueError(f"an investigation budget cannot be negative, got {budget}")

    scored = [score_page(text, page=n) for n, text in pages.items()]
    worth_reading = [c for c in scored if c.score > 0]
    chosen = sorted(worth_reading, reverse=True)[:budget]

    # Report in page order: a reader walking a document forwards is easier for
    # a human to check than one jumping by score.
    chosen.sort(key=lambda c: c.page)
    return Plan(
        pages=[c.page for c in chosen],
        reasons=chosen,
        skipped=len(scored) - len(chosen),
        considered=len(scored),
    )
