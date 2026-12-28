"""Which question this evidence can answer -- decided by trying it.

The registry knows eighty-five skills. Until this module there was nothing
that chose between them: one command asked one hardcoded corporate leverage
question of whatever subject it was given, so pointing it at a bank produced a
refusal for want of `total_debt` while every figure needed to rebuild that
bank's capital ratio sat in the same store, read and cited. The skills were
never the problem. The absence of a router was.

**Availability is derived by execution, never asserted.** There is no table
here mapping a company to a sector, and a test enforces that by refusing to let
any issuer's name appear in this file. The router attempts each analysis
against the store and reports what came back. A subject is a bank here only in
the sense that bank figures have been read about it.

That choice costs almost nothing -- every analysis is Decimal arithmetic over
sqlite lookups, with no model call anywhere on this path -- and it buys the one
property a declared capability table cannot have: it cannot be wrong. The skill
registry already works this way, counting a skill as working only if it runs
against its fixture. This is the same rule applied one level up.

Two things follow, and both are the difference between a tool and an agent.

**The right question gets asked without being named.** `answer(store, subject)`
returns the best answer the evidence supports, so the caller does not have to
know in advance what kind of company it is looking at.

**A refusal says what to ask instead.** An unsupported question is answered
with the figures that are missing *and* the analyses that would work. A refusal
that offers no alternative is indistinguishable, to the person reading it, from
a broken system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Callable, Dict, List, Optional

from sanad.agents.analyst import Analyst, Finding, MissingEvidence
from sanad.agents.banker import BankAnalyst
from sanad.calc.bank import BankError

# What counts as "cannot answer from this evidence". `MissingEvidence` is the
# honest refusal; `BankError` is a figure that is present but impossible, which
# is equally not an answer. Anything else is a defect and must not be swallowed
# into a tidy "unavailable", because a router that hides exceptions is a router
# that reports a system as merely unsupported when it is broken.
UNAVAILABLE = (MissingEvidence, BankError)


# ----------------------------------------------------------------- the views
@dataclass
class LeverageSpread:
    """The corporate answer: the same ratio on each defensible basis.

    `Analyst.leverage_across_bases` returns a dict of findings, which is the
    right shape for the calculation and the wrong shape for a caller that wants
    one claim. This wraps it without recomputing anything.
    """

    subject: str
    findings: Dict[str, Finding]

    @property
    def headline(self) -> Finding:
        return self.findings["as_debt"]

    @property
    def inputs(self):
        return self.headline.inputs

    @property
    def derived_values(self) -> List[Decimal]:
        return [f.value for f in self.findings.values() if f.value is not None]

    @property
    def spread(self) -> tuple:
        values = [f.value for f in self.findings.values() if f.value is not None]
        return (min(values), max(values)) if values else (None, None)

    def sentence(self) -> str:
        low, high = self.spread
        said = (
            f"{self.subject.upper()} net debt to EBITDA is {self.headline.value}x "
            f"on the accounting basis, from {len(self.inputs)} cited figures"
        )
        if low is not None and low != high:
            said += (
                f"; the hybrid notes' treatment moves it from {low}x to {high}x, "
                f"on a choice the company discloses but the headline does not"
            )
        return said + "."


# -------------------------------------------------------- period selection
def _periods(store, subject: str, prefix: str) -> List[str]:
    """Periods in evidence for this subject, most recent first.

    Balance-sheet dates sort correctly as strings because they are written
    `AT-YYYY-MM-DD`, and annual periods because they are written `FYYYYY`. That
    is a property worth keeping whenever a period label is invented.
    """
    seen = {
        f.period for f in store.all()
        if f.subject == subject and f.period.startswith(prefix)
        and not _is_opening_balance(f.period)
    }
    return sorted(seen, reverse=True)


def _is_opening_balance(period: str) -> bool:
    """`AT-YYYY-01-01`: an opening balance, the same moment as the prior 31 Dec.

    Statements of changes in equity open with "balance at 1 January"; the
    reader records that faithfully, but no UAE issuer reports at 1 January,
    so it is never offered as a date of its own.
    """
    return period.startswith("AT-") and period.endswith("-01-01")


def _latest(store, subject: str, prefix: str) -> Optional[str]:
    found = _periods(store, subject, prefix)
    return found[0] if found else None


# -------------------------------------------------------------- the attempts
# What a leverage answer costs in evidence. Spelled out so a refusal can name
# the figures and not just the gap it tripped over first: told only that an
# earnings period is missing, a reader cannot tell whether this is the wrong
# question or merely an unread page.
LEVERAGE_NEEDS = ("total_debt", "outstanding_subordinated_hybrid_notes",
                  "free_unrestricted_cash", "ebitda")


def _corporate_leverage(store, subject: str) -> LeverageSpread:
    debt_period = _latest(store, subject, "AT-")
    ebitda_period = _latest(store, subject, "FY")
    if debt_period is None and ebitda_period is not None:
        debt_period = ebitda_period
    if debt_period is None or ebitda_period is None:
        absent = ("no balance sheet date" if debt_period is None
                  else "no earnings period")
        if debt_period is None and ebitda_period is None:
            absent = "neither a balance sheet date nor an earnings period"
        raise MissingEvidence(
            f"cannot answer for {subject}: a leverage ratio needs "
            f"{', '.join(LEVERAGE_NEEDS)}, and {absent} is in evidence for "
            f"{subject}. These figures will not be assumed."
        )
    analyst = Analyst(store, subject)
    try:
        findings = analyst.leverage_across_bases(
            debt_period=debt_period, ebitda_period=ebitda_period)
    except MissingEvidence as dated_refusal:
        # Some readers label a year-end balance sheet with its fiscal year,
        # not its date. Same moment, different label: the year-end figures are
        # tried, and the answer's citations show which period was used. If
        # that also fails, the refusal about the dated balance sheet stands.
        try:
            findings = analyst.leverage_across_bases(
                debt_period=ebitda_period, ebitda_period=ebitda_period)
        except MissingEvidence:
            raise dated_refusal
    return LeverageSpread(subject=subject, findings=findings)


def _at_most_recent_complete(store, subject: str, attempt_at: Callable):
    """The answer at the most recent balance-sheet date that fully supports it.

    Latest-date-only was the old rule, and reading Emirates NBD's Q3 2026
    statements showed what it costs: those condensed statements carry no
    capital ratios and no CBUAE floors, so the newer date made the FY2025
    answer unreachable. Adding evidence removed an answer.

    Each date is tried, newest first. An answer from an older date carries the
    dates it passed over, so its sentence says the answer is not current and
    why -- an unlabelled old answer would be worse than the refusal it replaces.
    If no date works, the refusal from the newest one is raised, because that
    names what the most current filing is missing.
    """
    dates = _periods(store, subject, "AT-")
    if not dates:
        raise MissingEvidence(
            f"cannot answer for {subject}: no balance sheet date is in evidence."
        )
    passed_over: List[str] = []
    newest_refusal = None
    for period in dates:
        try:
            view = attempt_at(period)
        except UNAVAILABLE as exc:
            newest_refusal = newest_refusal or exc
            passed_over.append(period)
            continue
        view.passed_over = passed_over
        return view
    raise newest_refusal


def _bank_rebuild(store, subject: str):
    analyst = BankAnalyst(store, subject)
    return _at_most_recent_complete(store, subject, analyst.capital_from_components)


def _bank_headroom(store, subject: str):
    analyst = BankAnalyst(store, subject)
    return _at_most_recent_complete(store, subject, analyst.capital_headroom)


def _bank_change(store, subject: str):
    """The two most recent year-ends that both carry a full capital stack.

    Adjacent dates are tried first and the search widens, because a bank that
    publishes a half-year balance sheet without the capital tables would
    otherwise make its own interim date block the comparison that does work.
    """
    dates = _periods(store, subject, "AT-")
    if len(dates) < 2:
        raise MissingEvidence(
            f"cannot explain a change for {subject}: that needs two balance "
            f"sheet dates in evidence and there "
            f"{'is only one' if dates else 'are none'}."
        )
    analyst = BankAnalyst(store, subject)
    first_refusal = None
    for closing in dates:
        for opening in [d for d in dates if d < closing]:
            try:
                return analyst.capital_change(opening, closing)
            except UNAVAILABLE as exc:
                first_refusal = first_refusal or exc
    raise MissingEvidence(
        f"cannot explain a change for {subject}: that needs a full capital "
        f"stack at two balance sheet dates, and no two of the {len(dates)} "
        f"dates in evidence ({', '.join(dates)}) both carry one. "
        f"The newest gap: {first_refusal}"
    )


def _market_multiples(store, subject: str):
    from sanad.agents.valuer import market_multiples
    return market_multiples(store, subject)


def _bank_review(store, subject: str):
    from sanad.agents.bankreview import bank_review
    return bank_review(store, subject)


def _business_health(store, subject: str):
    from sanad.agents.health import business_health
    return business_health(store, subject)


# ---------------------------------------------------------------- the catalogue
@dataclass(frozen=True)
class Analysis:
    """One question, and the code that answers it or refuses."""

    id: str
    question: str
    team: str
    attempt: Callable
    note: str = ""


# Order is priority: the first analysis a subject supports is the one
# `answer` returns when the caller names no question. Rebuilding a published
# ratio comes before explaining its move, because a move explained from
# components nobody has checked is a story told about an unverified number.
ANALYSES: List[Analysis] = [
    Analysis(
        id="corporate-leverage",
        question="How leveraged is this company, on each defensible basis?",
        team="research",
        attempt=_corporate_leverage,
        note="Needs debt, cash and earnings. Meaningless for a bank, whose "
             "deposits are its product rather than its borrowings.",
    ),
    Analysis(
        id="bank-capital-rebuild",
        question="Do this bank's published capital ratios follow from its own components?",
        team="research",
        attempt=_bank_rebuild,
        note="Needs all three capital layers and all three risk-weighted "
             "asset components at one balance sheet date.",
    ),
    Analysis(
        id="bank-capital-headroom",
        question="How much room does this bank have above the regulator's floors?",
        team="research",
        attempt=_bank_headroom,
        note="Needs the three CBUAE minimums as well as the ratios. A floor "
             "nobody has read cannot be assumed met.",
    ),
    Analysis(
        id="bank-capital-change",
        question="Why did this bank's capital ratio move?",
        team="research",
        attempt=_bank_change,
        note="Needs a full capital stack at two balance sheet dates, to split "
             "the move between capital and balance-sheet growth.",
    ),
    Analysis(
        id="bank-review",
        question="How does this bank stand on profitability, capital, asset quality and liquidity?",
        team="research",
        attempt=_bank_review,
        note="Each measure as the bank prints it, or calculated from figures it "
             "prints, or left blank. Limits come from the bank's filing or are "
             "labelled as regulation.",
    ),
    Analysis(
        id="market-multiples",
        question="What does the market pay for this company?",
        team="research",
        attempt=_market_multiples,
        note="Needs a share price or market value. EV to EBITDA also needs "
             "lease liabilities on the same IFRS 16 basis as EBITDA.",
    ),
    # Last on purpose: it answers something for most companies, so placed
    # earlier it would become every subject's default and hide the sharper
    # question its evidence supports.
    Analysis(
        id="business-health",
        question="How healthy is this business, on the standard ratios?",
        team="research",
        attempt=_business_health,
        note="Growth, margins, liquidity, gearing, returns and free cash flow, "
             "each from cited figures or left blank. A bank gets only the "
             "returns; the rest have no meaning for one.",
    ),
]

_BY_ID = {a.id: a for a in ANALYSES}


class RoutingError(Exception):
    """Raised when the question asked is not one this evidence can answer."""


@dataclass
class Offer:
    """One analysis, tried against one subject's evidence."""

    analysis: Analysis
    available: bool
    view: object = None
    refusal: str = ""


def _has_evidence(store, subject: str) -> bool:
    return any(f.subject == subject for f in store.all())


def offers(store, subject: str) -> List[Offer]:
    """Every analysis, tried. The answer comes back with the verdict.

    Running each one to find out whether it runs means a successful attempt has
    already produced its answer, so nothing is computed twice.
    """
    out: List[Offer] = []
    for analysis in ANALYSES:
        try:
            view = analysis.attempt(store, subject)
        except UNAVAILABLE as exc:
            out.append(Offer(analysis=analysis, available=False, refusal=str(exc)))
        else:
            out.append(Offer(analysis=analysis, available=True, view=view))
    return out


def available(store, subject: str) -> List[Analysis]:
    """The analyses this subject's evidence actually supports."""
    return [o.analysis for o in offers(store, subject) if o.available]


def answer(store, subject: str, analysis_id: Optional[str] = None):
    """The best answer the evidence supports, or a refusal that names the rest."""
    if not _has_evidence(store, subject):
        raise RoutingError(
            f"there is no evidence about {subject!r} in the store. Read a "
            f"filing for it first -- nothing about it will be assumed."
        )
    if analysis_id is not None and analysis_id not in _BY_ID:
        raise RoutingError(
            f"{analysis_id!r} is not an analysis this system performs. "
            f"Those it does: {', '.join(sorted(_BY_ID))}."
        )

    tried = offers(store, subject)
    ready = [o for o in tried if o.available]
    names = ", ".join(o.analysis.id for o in ready) or "none"

    if analysis_id is None:
        if not ready:
            raise RoutingError(
                f"the evidence about {subject} does not yet support any "
                f"analysis. What each one lacks:\n" + "\n".join(
                    f"  {o.analysis.id}: {o.refusal}" for o in tried
                )
            )
        return ready[0].view

    wanted = next(o for o in tried if o.analysis.id == analysis_id)
    if wanted.available:
        return wanted.view
    raise RoutingError(
        f"{analysis_id} cannot be answered for {subject}. {wanted.refusal}\n"
        f"What this evidence does support: {names}."
    )
