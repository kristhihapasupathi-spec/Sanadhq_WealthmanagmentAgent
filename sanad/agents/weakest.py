"""The Weakest Link: where an answer is most open to being wrong.

A sanad is a chain of transmission, and a chain is judged by its weakest link.
This agent turns that test on SANAD's own answers before anybody else does.

Every weakness is found in the answer itself -- its spread, the dates it passed
over, the standing and number of its sources. No model is asked, and nothing
here knows the name of any company. The order is fixed: a choice that changes
the number matters more than a date, a date more than who wrote the document,
and that more than how many pages it came from.

A break point is stated only against a limit that has been read from a filing.
Where there is none the answer says so; a threshold nobody cited would be this
system's opinion dressed as a rule.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from sanad.agents.coordinator import _WITH_ARTICLE, Authority, authority
from sanad.calc.bank import BankError, break_point
from sanad.labels import when


@dataclass(frozen=True)
class Weakness:
    kind: str       # choice | not-current | standing | one-page
    title: str
    detail: str


@dataclass
class WeakestLink:
    weaknesses: List[Weakness] = field(default_factory=list)
    break_text: str = ""
    has_limit: bool = False

    @property
    def first(self):
        return self.weaknesses[0] if self.weaknesses else None


def find(view) -> WeakestLink:
    """The weaknesses of one answer, worst first, and how far it can move."""
    out: List[Weakness] = []
    inputs = list(getattr(view, "inputs", ()))

    low, high = getattr(view, "spread", (None, None))
    if low is not None and low != high:
        out.append(Weakness(
            "choice", "It rests on a choice",
            f"The answer is {low}x or {high}x depending on how the hybrid notes "
            f"are treated. Both are defensible, so neither should be quoted alone."))

    skipped = list(getattr(view, "passed_over", ()))
    if skipped:
        out.append(Weakness(
            "not-current", "It is not current",
            f"It is as at {when(view.period)}. Later dates are in evidence "
            f"({', '.join(when(p) for p in skipped)}), but no filing read for "
            f"them states every figure this needs."))

    # An answer that knows its own gaps names them; the checker passes them on.
    for kind, title, detail in getattr(view, "caveats", ()):
        out.append(Weakness(kind, title, detail))

    if inputs:
        lowest = min(authority(c.doc) for c in inputs)
        if lowest < Authority.INTERIM:
            out.append(Weakness(
                "standing", "Its source is not audited accounts",
                f"At least one figure comes from {_WITH_ARTICLE[lowest]}, "
                f"which ranks below audited statements."))
        pages = {(c.doc, c.page) for c in inputs}
        if len(pages) == 1:
            out.append(Weakness(
                "one-page", "It rests on one page",
                f"All {len(inputs)} figures come from page {inputs[0].page} of one "
                f"document, so one misprint there would carry through."))

    link = WeakestLink(weaknesses=out)
    room, binds = getattr(view, "room", None), getattr(view, "binds", None)
    if room and binds:
        link.has_limit = True
        h = room[binds]
        try:
            b = break_point(h.ratio, h.minimum)
            link.break_text = (
                f"Risk-weighted assets could grow about {b.rwa_growth_pct}% with capital "
                f"unchanged, or capital could fall about {b.capital_fall_pct}% with "
                f"risk-weighted assets unchanged, before the {h.ratio}% ratio "
                f"reaches the {h.minimum}% minimum.")
        except BankError as exc:
            link.break_text = f"{exc}."
    else:
        link.break_text = ("No limit for this figure has been read from a filing, "
                           "so SANAD does not state a break point.")
    return link
