"""A graded set of real questions, scored against the real evidence.

The test suite proves the arithmetic. It says nothing about whether the system
answers a question a person would actually ask, and those are different claims:
one is coverage, the other is quality. A project that can only make the first
one and presents it as the second is the reason "we have 500 tests" persuades
nobody who has seen a system with 500 tests and no judgement.

**A correct refusal scores.** This is the whole design. A system that answers
everything is not better than one that declines what its evidence cannot carry
-- it is worse, because an invented answer is indistinguishable from a known
one at the point where somebody acts on it. So a case may expect a refusal that
names a specific missing figure, and such a case *fails* if an answer came back
instead. There is no way to score well here by guessing.

**The two are counted separately.** Fourteen easy refusals must not be able to
carry four real answers into a flattering headline. `score` reports
answers and refusals as their own fractions, and a reader can see which is
which before believing either.

What a case may assert, all optional except the outcome:

- `claim_contains` -- strings that must appear in the published claim, which is
  how a specific figure is pinned without duplicating the arithmetic here.
- `cites_at_least` -- the floor on how many cited figures sit underneath it.
- `gate` -- the publish gate's real verdict, ALLOWED or BLOCKED.
- `refusal_names` -- for a refusal, the figures it must name. A refusal that
  does not say what is missing is not a useful refusal.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

from sanad.agents.coordinator import publish_gate
from sanad.agents.router import RoutingError, answer

GOLDEN = Path(__file__).resolve().parent.parent / "evals" / "golden.json"

OUTCOMES = ("answer", "refusal")


class EvalError(Exception):
    """Raised when a case is malformed. A bad case must not silently pass."""


@dataclass(frozen=True)
class Case:
    """One graded question."""

    id: str
    subject: str
    analysis: str
    outcome: str
    question: str
    claim_contains: Sequence[str] = field(default_factory=tuple)
    cites_at_least: Optional[int] = None
    gate: Optional[str] = None
    refusal_names: Sequence[str] = field(default_factory=tuple)
    why: str = ""

    def __post_init__(self) -> None:
        if self.outcome not in OUTCOMES:
            raise EvalError(
                f"{self.id}: outcome must be one of {OUTCOMES}, not "
                f"{self.outcome!r}. A case with no expected outcome grades "
                f"nothing."
            )
        if self.outcome == "refusal" and not self.refusal_names:
            raise EvalError(
                f"{self.id}: a refusal case must say what the refusal should "
                f"name. Otherwise any error at all would score."
            )
        if self.gate is not None and self.gate not in ("ALLOWED", "BLOCKED"):
            raise EvalError(f"{self.id}: gate must be ALLOWED or BLOCKED")


@dataclass
class Result:
    """How one case went."""

    case: Case
    passed: bool
    outcome: str
    detail: str = ""
    gate: Optional[str] = None
    claim: str = ""


def load_cases(path=GOLDEN) -> List[Case]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = [Case(**c) for c in raw["cases"]]
    seen = set()
    for c in cases:
        if c.id in seen:
            raise EvalError(f"duplicate case id {c.id!r}")
        seen.add(c.id)
    return cases


def run_case(store, case: Case) -> Result:
    """Grade one case against a store.

    A `RoutingError` naming an analysis this system does not perform is a broken
    case, not a refusal, and is raised rather than scored -- otherwise a typo in
    the golden file would look like the system behaving correctly.
    """
    from sanad.agents.router import _BY_ID

    if case.analysis not in _BY_ID:
        raise EvalError(
            f"{case.id}: {case.analysis!r} is not an analysis this system "
            f"performs"
        )

    try:
        view = answer(store, case.subject, case.analysis)
    except RoutingError as exc:
        return _grade_refusal(case, str(exc))
    return _grade_answer(case, store, view)


def _grade_refusal(case: Case, message: str) -> Result:
    if case.outcome != "answer":
        absent = [n for n in case.refusal_names if n not in message]
        if absent:
            return Result(case, False, "refusal",
                          detail=f"refused, but without naming "
                                 f"{', '.join(absent)}: {message[:160]}")
        return Result(case, True, "refusal", detail=message.splitlines()[0][:160])
    return Result(case, False, "refusal",
                  detail=f"expected an answer, was refused: {message[:160]}")


def _grade_answer(case: Case, store, view) -> Result:
    claim = view.sentence()
    verdict = publish_gate(claim, store, subject=case.subject,
                           derived=view.derived_values,
                           inputs=getattr(view, "inputs", None))
    gate = "ALLOWED" if verdict.allowed else "BLOCKED"

    if case.outcome == "refusal":
        return Result(
            case, False, "answer", gate=gate, claim=claim,
            detail=f"answered what it should have refused for want of "
                   f"{', '.join(case.refusal_names)}: {claim[:120]}",
        )

    problems: List[str] = []
    for needle in case.claim_contains:
        if needle not in claim:
            problems.append(f"claim does not contain {needle!r}")
    if case.cites_at_least is not None:
        found = len(getattr(view, "inputs", ()))
        if found < case.cites_at_least:
            problems.append(f"only {found} cited figures, wanted "
                            f"{case.cites_at_least}")
    if case.gate is not None and gate != case.gate:
        problems.append(f"publish gate {gate}, wanted {case.gate}: "
                        f"{'; '.join(verdict.reasons)[:120]}")

    return Result(case, not problems, "answer", gate=gate, claim=claim,
                  detail="; ".join(problems) or claim[:160])


def score(results: Sequence[Result]) -> dict:
    """Pass rates, with answers and refusals kept apart.

    Reported separately on purpose. A single headline would let a set weighted
    towards refusals -- which is what the current evidence supports -- read as
    though the system answers well, and that sentence would be true of the
    number and false of the system.
    """
    def tally(kind: str) -> dict:
        group = [r for r in results if r.case.outcome == kind]
        return {"passed": sum(1 for r in group if r.passed), "total": len(group)}

    return {
        "answers": tally("answer"),
        "refusals": tally("refusal"),
        "passed": sum(1 for r in results if r.passed),
        "total": len(results),
        "failed": [r.case.id for r in results if not r.passed],
    }
