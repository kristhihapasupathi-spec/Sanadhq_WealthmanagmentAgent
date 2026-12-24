"""The Coordinator: resolving disagreement, and refusing to publish.

Two agents reading two documents will not always agree. A multi-agent system is
only worth building if it handles that by a stated rule, rather than by whichever
agent happened to run last.

The rule here is the one an analyst uses. Audited statements outrank management
presentations; a presentation outranks a press release; a press release outranks
what someone said aloud on an earnings call. Where two documents of equal standing
disagree, the system escalates instead of guessing -- and says what the human has
to decide.

The publish gate is the other half. A claim may leave the system only if every
figure in it is in evidence and nothing it depends on is still disputed. The gate
blocks; it does not warn. A warning gets ignored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import IntEnum
from typing import List, Optional, Protocol, Sequence

from sanad.agents.evidence import (
    SCALES,
    Conflict,
    units_of,
    Fact,
    implied_range,
    normalised,
)


class Authority(IntEnum):
    """How much weight a document carries. Higher wins."""

    UNKNOWN = 0
    TRANSCRIPT = 1       # spoken, unaudited, often approximate
    PRESS_RELEASE = 2    # management's own summary
    PRESENTATION = 3     # management-prepared, selective
    INTERIM = 4          # reviewed, not audited
    ANNUAL_REPORT = 5    # audited, with notes


# Checked in order: the first pattern that matches decides.
_PATTERNS: Sequence[tuple] = (
    (re.compile(r"annual[-_ ]?report|\bar\d{2,4}\b"), Authority.ANNUAL_REPORT),
    (re.compile(r"transcript|earnings[-_ ]?call"), Authority.TRANSCRIPT),
    (re.compile(r"press[-_ ]?release"), Authority.PRESS_RELEASE),
    (re.compile(r"presentation|slides"), Authority.PRESENTATION),
    # Separators in file names include "_", which \b treats as part of a word,
    # so "statements_q3_2026" needs explicit boundaries to read as interim.
    (re.compile(r"interim|half[-_ ]?year|(?<![a-z0-9])(?:h1|q[1-3])(?![a-z0-9])"), Authority.INTERIM),
    # A US 10-K is the audited annual report; "fs" is a financial-statements file.
    (re.compile(r"financial[-_ ]?statements|consolidated|(?<![a-z0-9])10[-_ ]?k(?![a-z0-9])"
                r"|(?<![a-z0-9])fs(?![a-z0-9])"), Authority.ANNUAL_REPORT),
)


# How each rank reads in a sentence a human has to check.
_WITH_ARTICLE = {
    Authority.ANNUAL_REPORT: "an audited annual report",
    Authority.INTERIM: "a reviewed interim statement",
    Authority.PRESENTATION: "a management presentation",
    Authority.PRESS_RELEASE: "a press release",
    Authority.TRANSCRIPT: "an earnings call transcript",
    Authority.UNKNOWN: "an unrecognised document",
}
_BARE = {
    Authority.ANNUAL_REPORT: "audited annual report",
    Authority.INTERIM: "reviewed interim statement",
    Authority.PRESENTATION: "management presentation",
    Authority.PRESS_RELEASE: "press release",
    Authority.TRANSCRIPT: "earnings call transcript",
    Authority.UNKNOWN: "unrecognised document",
}


def authority(doc: str) -> Authority:
    """Rank a document from its name. Unrecognised ranks lowest, never highest."""
    name = doc.lower()
    for pattern, rank in _PATTERNS:
        if pattern.search(name):
            return rank
    return Authority.UNKNOWN


@dataclass
class Resolution:
    key: str
    period: str
    winner: Optional[Fact]
    losers: List[Fact]
    rule: str
    reason: str
    escalated: bool = False


def route_challenge(conflict: Conflict) -> Resolution:
    """Decide which of two disagreeing figures stands, or escalate."""
    if len(conflict.facts) < 2:
        raise ValueError(
            f"{conflict.key} ({conflict.period}): a challenge needs at least two "
            f"facts to route, got {len(conflict.facts)}"
        )

    ranked = sorted(conflict.facts, key=lambda f: authority(f.doc), reverse=True)
    top_rank = authority(ranked[0].doc)
    contenders = [f for f in ranked if authority(f.doc) == top_rank]

    # Contenders of equal standing that agree are not in dispute with each other.
    if len({normalised(f) for f in contenders}) == 1:
        winner = contenders[0]
        losers = [f for f in conflict.facts if f is not winner]
        beaten = ", ".join(
            f"{f.value} {f.unit} from {f.doc} (page {f.page})" for f in losers
        ) or "no other source"
        return Resolution(
            key=conflict.key,
            period=conflict.period,
            winner=winner,
            losers=losers,
            rule="document authority",
            reason=(
                f"{conflict.key} ({conflict.period}) resolved to {winner.value} "
                f"{winner.unit}: {winner.doc} (page {winner.page}) is "
                f"{_WITH_ARTICLE[top_rank]} and outranks {beaten}."
            ),
        )

    spread = ", ".join(f"{f.value} {f.unit} ({f.doc}, page {f.page})" for f in contenders)
    return Resolution(
        key=conflict.key,
        period=conflict.period,
        winner=None,
        losers=[],
        rule="equal authority",
        reason=(
            f"{conflict.key} ({conflict.period}) cannot be resolved automatically: "
            f"{spread}. Both sources are the same rank "
            f"({_BARE[top_rank]}), so a human must choose."
        ),
        escalated=True,
    )


# ------------------------------------------------------------- publish gate

class _Store(Protocol):
    def all(self): ...
    def conflicts(self) -> List[Conflict]: ...


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_PAGE_REF = re.compile(r"(?:\bpp?\.|\bpages?\b|\bpg\b)\s*$", re.I)
_MONTH = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
)
_MONTH_BEFORE = re.compile(rf"(?:{_MONTH})\s*$", re.I)
_MONTH_AFTER = re.compile(rf"^\s*(?:{_MONTH})", re.I)
# A balance sheet date, as the store writes periods: AT-2025-12-31. The year was
# already excluded as a year; the month and the day were not.
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# "6 cited figures" counts the citations under a claim. It is provenance, not a
# figure about the company.
_COUNT_AFTER = re.compile(r"^\s*cited\s+figures?\b", re.I)
# Tried against a bare number in prose, which carries no unit of its own.
_AED_UNITS = ("AED", "AED_000", "AED_MN", "AED_BN")


def _candidate_figures(text: str) -> List[Decimal]:
    """Numbers in a claim that are meant as financial figures.

    Page references, years and date components are not claims about a company's
    finances, and flagging them would make the detector noise.

    Two shapes used to leak through, and both of them arrived with the bank
    analyses. A period written `AT-2025-12-31` had its year excluded and its
    month and day flagged as unread figures. And a claim that said what it
    rested on -- "from 6 cited figures" -- had the count flagged. Neither
    asserts anything about a company's finances, and a gate that blocks a true
    sentence is a gate that gets switched off.

    Both exclusions are kept deliberately narrow, because a date is otherwise
    an attractive place to hide a figure: only digits inside a full ISO date,
    and only a count immediately followed by the words it counts.
    """
    out: List[Decimal] = []
    inside_a_date = [m.span() for m in _ISO_DATE.finditer(text)]
    for m in _NUMBER.finditer(text):
        raw = m.group(0).rstrip(",")
        before, after = text[: m.start()], text[m.end() :]
        if any(lo <= m.start() < hi for lo, hi in inside_a_date):
            continue
        if _COUNT_AFTER.match(after):
            continue
        if _PAGE_REF.search(before):
            continue
        if _MONTH_BEFORE.search(before) or _MONTH_AFTER.match(after):
            continue
        try:
            value = Decimal(raw.replace(",", ""))
        except InvalidOperation:
            continue
        # "-0.16x" asserts a negative figure. Without the sign the claim was
        # checked as 0.16, which blocked a true net-cash answer and would have
        # let a flipped sign through. Only a minus that starts a token counts:
        # the hyphen in "2-3" or "AT-2025" is not a sign.
        if (m.start() > 0 and text[m.start() - 1] == "-"
                and (m.start() < 2 or not text[m.start() - 2].isalnum())):
            value = -value
        is_bare_integer = "," not in raw and "." not in raw
        if is_bare_integer and Decimal(1900) <= value <= Decimal(2100):
            continue
        if value not in out:
            out.append(value)
    return out


def _is_supported(value: Decimal, facts: Sequence[Fact]) -> bool:
    """Whether some fact in evidence backs a figure asserted in a claim.

    Exact equality is too strict: evidence of 11,575 AED mn would not support
    "AED 11.6 billion", although a press release would write exactly that.

    Mere overlap is too loose, and dangerously so. Among 1,218 facts are
    figures printed to one significant digit -- "18 AED bn" asserts anything
    from 17.5bn to 18.5bn -- so overlap alone lets a claim of "17.9 AED bn"
    through although nobody read 17.9. On the real store that accepted a
    deliberately altered figure, which is the exact failure this gate exists
    to prevent.

    The rule is containment: the evidence's asserted range must sit inside the
    claim's. That makes the claim a legitimate rounding of the evidence, and
    makes a claim more precise than its evidence unsupported -- you may round
    11,575 to "11.6 billion", but you may not turn "18 billion" into 17.9.

    The claim's unit is not stated in prose, so each scale of the evidence's
    own currency is tried -- never another currency.
    """
    for f in facts:
        if f.value == value:
            return True
        dimension, _ = normalised(f)
        money_units = units_of(dimension)
        if not money_units:
            continue
        fact_low, fact_high = implied_range(f)
        for unit in money_units:
            claimed = Fact(
                key=f.key, value=value, unit=unit, period=f.period, doc=f.doc,
                page=f.page, quote=f.quote, agent=f.agent, subject=f.subject,
            )
            claim_low, claim_high = implied_range(claimed)
            if claim_low <= fact_low and fact_high <= claim_high:
                return True
    return False


def unsupported_numbers(
    text: str, store: _Store, subject: Optional[str] = None
) -> List[Decimal]:
    """Figures asserted in a claim that no agent ever read from a filing.

    `subject` narrows the evidence to one company. Without it, a claim about
    Aldar can be supported by a figure read from Emirates NBD's deck, which is
    not support at all -- it is a coincidence of arithmetic.
    """
    facts = list(store.all())
    if subject is not None:
        facts = [f for f in facts if f.subject == subject]
    return [
        v for v in _candidate_figures(text) if not _is_supported(v, facts)
    ]


@dataclass
class Recomputation:
    key: str
    period: str
    recomputed: Optional[Decimal]
    reported: Optional[Decimal]
    agrees: Optional[bool]
    derived: bool
    detail: str


def recompute(
    store: _Store,
    period: str,
    key: str,
    formula: Sequence[tuple],
    tolerance: Decimal = Decimal("0.001"),
    subject: Optional[str] = None,
) -> Recomputation:
    """Derive a figure from cited components, and check it against any reported one.

    Aldar's page 13 prints debt and cash but never prints net debt. Deriving it is
    legitimate; presenting the derived figure as something the filing stated is not.
    So the result is marked `derived`, carries the pages its components came from,
    and is never written back to the evidence store as a quoted fact.
    """
    facts = {(f.key, f.period): f for f in store.all()
             if subject is None or f.subject == subject}
    missing = [k for k, _ in formula if (k, period) not in facts]
    if missing:
        return Recomputation(
            key=key, period=period, recomputed=None, reported=None, agrees=None,
            derived=True,
            detail=(
                f"cannot derive {key} ({period}): no agent has read "
                f"{', '.join(missing)}"
            ),
        )

    total = Decimal(0)
    sources = []
    for component, sign in formula:
        f = facts[(component, period)]
        total += normalised(f)[1] * Decimal(sign)
        sources.append(f"{component} from {f.doc} page {f.page}")

    reported_fact = facts.get((key, period))
    reported = normalised(reported_fact)[1] if reported_fact else None
    agrees = None
    if reported is not None:
        scale = max(abs(reported), abs(total), Decimal(1))
        agrees = abs(reported - total) / scale <= tolerance

    return Recomputation(
        key=key, period=period, recomputed=total, reported=reported, agrees=agrees,
        derived=True,
        detail=f"{key} ({period}) derived from " + "; ".join(sources),
    )


@dataclass
class Sufficiency:
    ready: bool
    present: List[str]
    missing: List[str]
    coverage: float


def evidence_sufficiency(
    required: Sequence[str], period: str, store: _Store,
    subject: Optional[str] = None,
) -> Sufficiency:
    """Whether the evidence on hand can answer the question at all.

    An agent that answers anyway, from whatever it happens to hold, is the failure
    mode this exists to prevent.
    """
    # `subject` keeps one company's figures from answering for another's.
    held = {(f.key, f.period) for f in store.all()
            if subject is None or f.subject == subject}
    present = [k for k in required if (k, period) in held]
    missing = [k for k in required if (k, period) not in held]
    return Sufficiency(
        ready=not missing,
        present=present,
        missing=missing,
        coverage=(len(present) / len(required)) if required else 1.0,
    )


@dataclass
class Verdict:
    allowed: bool
    reasons: List[str] = field(default_factory=list)


def publish_gate(
    claim: str,
    store: _Store,
    subject: Optional[str] = None,
    derived: Sequence[Decimal] = (),
    inputs: Optional[Sequence] = None,
) -> Verdict:
    """Block a claim that asserts an unread figure, or rests on a live dispute.

    `subject` names the company the claim is about, so another issuer's figures
    cannot vouch for it.

    `derived` declares figures this system calculated from cited evidence. No
    filing prints a leverage ratio, so without this the gate blocked a correct
    analytical claim along with a tampered one -- it could not tell "nobody
    read this" from "this system worked it out from figures somebody read". A
    declared figure travels with its derivation; an undeclared one does not,
    and declaring one does not license another.
    """
    reasons: List[str] = []
    accounted = {Decimal(str(d)) for d in derived}

    for value in unsupported_numbers(claim, store, subject=subject):
        if value in accounted:
            continue
        reasons.append(
            f"the figure {value} appears in the claim but is not in evidence: "
            f"no agent read it from a filing"
        )

    # Only this company's disputes can undermine a claim about it. Without the
    # filter, one open dispute about any issuer blocked every answer about all
    # of them.
    # And when the claim names the figures it rests on, only disputes about
    # those figures can undermine it: a quarrel over deferred taxes says
    # nothing about a leverage ratio that never used them. Without inputs the
    # old, stricter rule holds -- any open dispute about the company blocks.
    used_keys = None if inputs is None else {i.key for i in inputs}
    claimed = _candidate_figures(claim)
    for c in store.conflicts():
        if subject is not None and c.subject != subject:
            continue
        if used_keys is not None and c.key not in used_keys:
            continue
        amounts = ", ".join(str(a) for a in c.amounts)
        agents = ", ".join(sorted({f.agent for f in c.facts}))
        r = route_challenge(c)
        if r.escalated:
            reasons.append(
                f"agents disagree on {c.key} ({c.period}): {amounts} "
                f"-- from {agents}, in documents of equal standing. A person "
                f"must choose before this is published."
            )
            continue
        # Settled by document authority. The dispute no longer blocks, but a
        # claim may not use the figure that lost.
        used = [v for v in claimed
                if _is_supported(v, r.losers) and not _is_supported(v, [r.winner])]
        if used:
            reasons.append(
                f"the claim uses {', '.join(str(v) for v in used)} for {c.key} "
                f"({c.period}), the figure that lost: {r.reason}"
            )

    return Verdict(allowed=not reasons, reasons=reasons)


# ------------------------------------------------- when to stop reading

@dataclass
class Decision:
    """Whether to keep reading, and what the answer rested on."""

    stop: bool
    complete: bool
    reason: str
    budget_left: int
    missing: List[str] = field(default_factory=list)


def stop_or_continue(
    budget,
    missing: Sequence[str],
    facts_last_pass: int,
    pages_left: int,
) -> Decision:
    """Decide whether reading more is worth it.

    Three things end a run, and they are not equivalent:

    - the question is answered, which is *complete*;
    - the quota is gone, which is *stopping short* and must say so;
    - a pass produced nothing, so further passes will too.

    The distinction matters because a report built on a run that ran out of
    money must say which figures it never found. An agent that stops early
    and presents its answer as finished is the failure this guards against.
    """
    if pages_left < 0:
        raise ValueError(f"pages_left cannot be negative, got {pages_left}")

    gaps = list(missing)
    left = budget.remaining()

    # Answered. Having quota left over is not a reason to spend it.
    if not gaps:
        return Decision(
            stop=True,
            complete=True,
            reason=(
                f"stopping: the evidence answers the question, with {left} "
                f"page(s) of budget unspent. Reading further would cost "
                f"quota and add nothing that was asked for."
            ),
            budget_left=left,
            missing=[],
        )

    named = ", ".join(gaps)

    if left < 1:
        return Decision(
            stop=True,
            complete=False,
            reason=(
                f"stopping: the page budget is exhausted ({budget.spent()} of "
                f"{budget.limit} spent) while {len(gaps)} figure(s) are still "
                f"missing -- {named}. This answer is incomplete, and any report "
                f"built on it must say so."
            ),
            budget_left=0,
            missing=gaps,
        )

    if pages_left < 1:
        return Decision(
            stop=True,
            complete=False,
            reason=(
                f"stopping: no pages left worth reading, but {named} was never "
                f"found. The figure is not in the documents on hand -- another "
                f"filing is needed, not another pass."
            ),
            budget_left=left,
            missing=gaps,
        )

    if facts_last_pass < 1:
        return Decision(
            stop=True,
            complete=False,
            reason=(
                f"stopping: the last pass produced no new facts, so further "
                f"pages are unlikely to produce any either. Still missing: "
                f"{named}. {left} page(s) of budget kept back rather than spent "
                f"on diminishing returns."
            ),
            budget_left=left,
            missing=gaps,
        )

    return Decision(
        stop=False,
        complete=False,
        reason=(
            f"continuing: {len(gaps)} figure(s) still missing ({named}), "
            f"{left} page(s) of budget left and {pages_left} page(s) still "
            f"worth reading. The last pass produced {facts_last_pass} fact(s)."
        ),
        budget_left=left,
        missing=gaps,
    )
