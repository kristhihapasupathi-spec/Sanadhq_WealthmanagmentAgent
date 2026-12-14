"""Closing a gap: from "I cannot answer" to "read these pages and I can".

A refusal names the figures it lacks. This module reads those names off the
refusal, searches the text of the filings already on disk for pages that
mention them, and proposes the fewest pages that would fill the gap -- with
what they would cost against the page budget. It costs nothing to run: page
text is extracted locally, and no model is called.

It proposes; it does not spend. Reading pages costs quota, so the CLI asks a
person first. And when no page on disk mentions a missing figure, it says
that plainly and proposes nothing, because reading pages that cannot hold the
answer is how a budget gets spent with nothing to show for it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import AbstractSet, Dict, List, Mapping, Optional, Sequence, Tuple

from sanad.agents.scout import _FIGURE

# "total_cet1_capital (AT-2025-12-31)" from _require, and
# "cet1_ratio for AT-2025-12-31" from cite.
_LISTED = re.compile(r"\b([a-z0-9]+(?:_[a-z0-9]+)+) \(((?:AT-\d{4}-\d{2}-\d{2})|FY\d{4})\)")
_SINGLE = re.compile(r"\bread ([a-z0-9]+(?:_[a-z0-9]+)+) for ((?:AT-\d{4}-\d{2}-\d{2})|FY\d{4})")

# How each figure is written on a page, lower case. A filing's own wording
# varies, so each key gets the phrasings seen in UAE filings; anything not
# listed falls back to its own words.
TERMS: Dict[str, Sequence[str]] = {
    "total_cet1_capital": ("common equity tier 1", "cet1", "cet 1", "cet-1"),
    "total_additional_tier1_capital": ("additional tier 1", "at1", "at 1"),
    "total_tier2_capital": ("tier 2",),
    "rwa_credit_risk": ("credit risk weighted", "credit risk-weighted", "credit risk"),
    "rwa_market_risk": ("market risk",),
    "rwa_operational_risk": ("operational risk",),
    "rwa_total": ("risk weighted assets", "risk-weighted assets"),
    "cet1_ratio": ("cet1 ratio", "cet 1 ratio", "cet-1", "common equity tier 1 ratio"),
    "at1_ratio": ("at1", "additional tier 1"),
    "capital_adequacy_ratio": ("capital adequacy ratio",),
    "total_capital_adequacy_ratio": ("capital adequacy ratio", "car"),
    # A layer's minimum must be named next to the word: "includes CET1" in one
    # sentence and "minimum capital requirement" in another is not a CET1
    # minimum. `a~b` means both, within a short distance of each other.
    "cbuae_minimum_cet1_ratio": ("minimum~cet1", "minimum~cet 1", "minimum~common equity tier 1"),
    "cbuae_minimum_t1_ratio": ("minimum~tier 1 ratio", "minimum~tier 1 capital ratio", "minimum~t1"),
    "cbuae_minimum_car": ("minimum capital requirement", "minimum~capital adequacy",
                          "minimum~total capital"),
    "total_debt": ("total debt", "gross debt", "borrowings"),
    "outstanding_subordinated_hybrid_notes": ("hybrid",),
    "free_unrestricted_cash": ("unrestricted cash", "free cash"),
    "ebitda": ("ebitda",),
}


def missing_from(refusal: str) -> List[Tuple[str, str]]:
    """The (figure, period) pairs a refusal says nobody has read, in order."""
    out: List[Tuple[str, str]] = []
    for pattern in (_LISTED, _SINGLE):
        for key, period in pattern.findall(refusal):
            if (key, period) not in out:
                out.append((key, period))
    return out


def _year(period: str) -> Optional[str]:
    m = re.search(r"(\d{4})", period)
    return m.group(1) if m else None


_NEAR = 60     # characters: "CET1 minimum of 10.5%" fits, two sentences do not


def _mentions(low: str, term: str) -> bool:
    """`term` on the page; for `a~b`, a and b within _NEAR characters."""
    if "~" not in term:
        return term in low
    a, b = term.split("~", 1)
    starts_a = [m.start() for m in re.finditer(re.escape(a), low)]
    starts_b = [m.start() for m in re.finditer(re.escape(b), low)]
    return any(abs(i - j) <= _NEAR for i in starts_a for j in starts_b)


def _terms(key: str) -> Sequence[str]:
    return TERMS.get(key, (" ".join(key.split("_")),))


@dataclass
class Pick:
    doc: str
    page: int
    keys: List[str]


@dataclass
class FillPlan:
    missing: List[Tuple[str, str]]
    picks: List[Pick] = field(default_factory=list)
    # Pages that mention some of the figures, kept for a person to look at
    # when reading them could not complete the answer and so is not proposed.
    leads: List[Pick] = field(default_factory=list)
    uncovered: List[str] = field(default_factory=list)
    budget_left: int = 0
    note: str = ""

    @property
    def cost(self) -> int:
        return len(self.picks)


def plan_fill(missing: Sequence[Tuple[str, str]],
              docs: Mapping[str, Mapping[int, str]],
              budget_left: int, max_pages: int = 3,
              already_read: AbstractSet[Tuple[str, int]] = frozenset()) -> FillPlan:
    """The fewest pages on disk that mention the missing figures.

    A page counts for a figure only if it names the figure *and* carries
    figures of its own: a page that talks about the regulatory minimum without
    stating one is narrative, not a source.
    """
    keys = [k for k, _ in missing]
    years = {k: _year(p) for k, p in missing}
    holds: Dict[Tuple[str, int], set] = {}
    weight: Dict[Tuple[str, int], int] = {}
    for doc, pages in docs.items():
        for n, text in pages.items():
            # Re-reading a page cannot produce a figure the first read did not:
            # the reader takes every figure on the page it is sent.
            if (doc, n) in already_read:
                continue
            low = " ".join(text.split()).lower()
            if not _FIGURE.search(low):
                continue
            found, specific = set(), 0
            for k in keys:
                if years[k] and years[k] not in low:
                    continue        # a page about another year cannot hold this date
                hits = [t for t in _terms(k) if _mentions(low, t)]
                if hits:
                    found.add(k)
                    specific += max(len(t) for t in hits)
            if found:
                holds[(doc, n)] = found
                weight[(doc, n)] = specific

    plan = FillPlan(missing=list(missing), budget_left=budget_left)
    wanted = set(keys)
    cap = min(max_pages, budget_left)
    # Greedy cover: each step takes the page that fills the most remaining
    # figures, earlier pages first on a tie.
    while wanted and len(plan.picks) < cap:
        # Most figures first; then the most specific wording, so "minimum
        # capital requirement" beats a passing "regulatory minimums"; then
        # the earlier page.
        best = max(holds.items(),
                   key=lambda kv: (len(kv[1] & wanted), weight[kv[0]], -kv[0][1]),
                   default=None)
        if best is None or not (best[1] & wanted):
            break
        (doc, n), found = best
        plan.picks.append(Pick(doc=doc, page=n, keys=sorted(found & wanted)))
        wanted -= found
        del holds[(doc, n)]

    plan.uncovered = [k for k in keys if k in wanted]
    if plan.uncovered and plan.picks:
        # Spending pages that leave the answer still impossible is waste: the
        # analysis needs every figure. Keep them as leads, propose nothing.
        plan.leads, plan.picks = plan.picks, []
        plan.note = ("reading the pages that mention some of these could not complete "
                     "the answer, because the rest are on no page on disk; nothing proposed")
        return plan
    if budget_left <= 0:
        plan.note = "no page budget left; nothing can be read until the cap is raised"
    elif plan.uncovered and not plan.picks:
        plan.note = ("no page in the filings on disk mentions these figures; "
                     "they need a document that has not been downloaded")
    return plan
