"""Evidence store: the boundary between a language model and the arithmetic.

An agent may only put a figure in here with a document, a page and the sentence it
read it from. The quote is checked against the extracted text of that page. If the
sentence is not there, the fact is refused and never reaches the calculator.

This is the cheap half of guarding against a model inventing a number: a fabricated
figure is usually accompanied by a fabricated quote, and a fabricated quote does not
match the page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, Iterable, List, Mapping, Optional


class CitationError(Exception):
    """Raised when a fact's quote cannot be found on the page it cites."""


def _norm(text: str) -> str:
    """Collapse the whitespace that PDF text extraction scatters through a line."""
    return re.sub(r"\s+", " ", text).strip().casefold()


def verify_citation(fact: "Fact", pages: Mapping[int, str]) -> None:
    """Raise `CitationError` unless the fact's quote is on the page it cites.

    Both stores call this. The rule does not relax because there is a database
    behind it.
    """
    if fact.page not in pages:
        raise CitationError(
            f"{fact.agent} cited page {fact.page} of {fact.doc}, which has no such page"
        )
    if not _norm(fact.quote):
        raise CitationError(f"{fact.agent} gave no quote for {fact.key}")
    if _norm(fact.quote) not in _norm(pages[fact.page]):
        raise CitationError(
            f"{fact.agent} claims {fact.key}={fact.value} from page {fact.page} of "
            f"{fact.doc}, but the quoted text is not on that page: {fact.quote!r}"
        )


@dataclass(frozen=True)
class Fact:
    key: str
    value: Decimal
    unit: str
    period: str
    doc: str
    page: int
    quote: str
    agent: str
    note: str = ""
    # Which company the figure is about. Without it the store treats every
    # issuer as one entity, and the first live multi-issuer run duly offered
    # DIB's CET1 ratio of 12.3% against Emirates NBD's 14.4% as a
    # contradiction to resolve. They are different banks.
    subject: str = ""


# How many base units one of each unit is worth. Anything not listed is
# dimensionless (a percentage, a multiple, a number of years) and is comparable
# only against its own unit.
SCALES: Dict[str, Decimal] = {
    "AED": Decimal(1),
    # Audited statements are usually printed in thousands. Without this the
    # reader has no honest way to report such a table, and a model with no
    # honest option converts -- which is a model doing arithmetic.
    "AED_000": Decimal(10) ** 3,
    "AED_MN": Decimal(10) ** 6,
    "AED_BN": Decimal(10) ** 9,
    "AED_TN": Decimal(10) ** 12,
    # Dollars, for global holdings. Scaled within the currency, never converted:
    # an exchange rate is a market price, not something a filing asserts.
    "USD": Decimal(1),
    "USD_000": Decimal(10) ** 3,
    "USD_MN": Decimal(10) ** 6,
    "USD_BN": Decimal(10) ** 9,
    "USD_TN": Decimal(10) ** 12,
}


def currency_of(unit: str):
    """The currency a money unit is in, or None for a ratio, percentage or count."""
    u = unit.strip().upper()
    return u.split("_")[0] if u in SCALES else None


def units_of(currency: str):
    """Every scale a currency can be printed in, e.g. USD, USD_MN, USD_BN."""
    return tuple(u for u in SCALES if currency_of(u) == currency)


def normalised(fact: "Fact") -> tuple:
    """(dimension, amount in base units).

    Two agents reading 25,187 AED mn on one page and AED 25.187bn on another are
    agreeing. A conflict detector that cannot see that cries wolf on every filing,
    and one that cries wolf is switched off.
    """
    unit = fact.unit.strip().upper()
    if unit in SCALES:
        return (currency_of(unit), fact.value * SCALES[unit])
    return (unit, fact.value)


def implied_range(fact: "Fact") -> tuple:
    """The band a printed figure actually asserts, in base units.

    A press release printing 11.6 AED bn is not claiming 11,600,000,000
    exactly; it is claiming a number that rounds to 11.6, which is anything
    from 11.55bn to 11.65bn. A presentation printing 11,575 AED mn is making
    a much narrower claim. Comparing the two as points invents a disagreement
    out of the press release's rounding.

    The band comes from the printed decimal places, so it is a property of how
    the page was written rather than a tolerance someone picked.
    """
    _, amount = normalised(fact)
    exponent = fact.value.as_tuple().exponent
    if not isinstance(exponent, int):  # NaN or Infinity
        return (amount, amount)
    quantum = Decimal(10) ** exponent
    scale = SCALES.get(fact.unit.strip().upper(), Decimal(1))
    half = quantum * scale / 2
    return (amount - half, amount + half)


def agree(a: "Fact", b: "Fact") -> bool:
    """True when two figures are consistent once rounding is accounted for.

    Agreement is overlap of what each page asserts. A detector that calls a
    rounded restatement a contradiction cries wolf on every filing, and one
    that cries wolf gets switched off -- which is the same as not having one.
    """
    if normalised(a)[0] != normalised(b)[0]:
        return False  # a percentage and a pile of money are not comparable
    low_a, high_a = implied_range(a)
    low_b, high_b = implied_range(b)
    return low_a <= high_b and low_b <= high_a


def disagreeing(facts: Iterable["Fact"]) -> bool:
    """True when some pair of these figures cannot both be right."""
    group = list(facts)
    return any(
        not agree(group[i], group[j])
        for i in range(len(group))
        for j in range(i + 1, len(group))
    )


@dataclass
class Conflict:
    key: str
    period: str
    facts: List[Fact] = field(default_factory=list)
    subject: str = ""

    @property
    def amounts(self) -> List[Decimal]:
        """The distinct normalised amounts that disagree."""
        seen: List[Decimal] = []
        for amount in (normalised(f)[1] for f in self.facts):
            if amount not in seen:
                seen.append(amount)
        return seen

    @property
    def units_only(self) -> bool:
        """True when the facts differ in unit but describe the same quantity."""
        return len({normalised(f) for f in self.facts}) == 1


class EvidenceStore:
    def __init__(self) -> None:
        self._facts: Dict[tuple, List[Fact]] = {}

    def add(self, fact: Fact, pages: Mapping[int, str]) -> Fact:
        verify_citation(fact, pages)
        self._facts.setdefault((fact.subject, fact.key, fact.period), []).append(fact)
        return fact

    def get(self, key: str, period: str, subject: str = "") -> Optional[Fact]:
        got = self._facts.get((subject, key, period))
        return got[0] if got else None

    def all(self) -> Iterable[Fact]:
        for group in self._facts.values():
            yield from group

    def conflicts(self) -> List[Conflict]:
        """Where two agents genuinely disagree, once units are accounted for."""
        out = []
        for (subject, key, period), group in self._facts.items():
            if disagreeing(group):
                out.append(
                    Conflict(key=key, period=period, subject=subject,
                             facts=list(group))
                )
        return out
