"""Forecast arithmetic: a trend, a range around it, and how far off it was.

Deliberately simple. The Forecast Desk's value is not a clever model -- it is
that the number is committed before the outcome and scored afterwards against a
cited actual. A naive trend that is honestly scored is worth more than a
sophisticated one nobody checks, and it gives every later method a baseline to
beat.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence, Tuple

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Trend:
    last_period: str
    last_value: Decimal
    growth: Decimal          # as a fraction: 0.1 is ten per cent
    next_value: Decimal


@dataclass(frozen=True)
class Range:
    low: Decimal
    base: Decimal
    high: Decimal


@dataclass(frozen=True)
class Error:
    miss: Decimal            # forecast minus actual; positive means too high
    pct: Decimal             # size of the miss as a percentage of the actual


def trend(history: Sequence[Tuple[str, Decimal]]) -> Trend:
    """Carry the most recent growth rate forward one period."""
    if len(history) < 2:
        raise ValueError("a trend needs at least two observations")
    ordered = sorted(history)
    (_, prev), (last_period, last) = ordered[-2], ordered[-1]
    if prev == 0:
        raise ValueError("growth from zero is undefined")
    growth = (last - prev) / prev
    return Trend(last_period=last_period, last_value=last, growth=growth,
                 next_value=last * (1 + growth))


def scenarios(base: Decimal, spread: Decimal) -> Range:
    """Low, base and high, a stated fraction either side of the base."""
    if spread < 0:
        raise ValueError("a spread cannot be negative")
    return Range(low=(base * (1 - spread)).quantize(CENT),
                 base=base,
                 high=(base * (1 + spread)).quantize(CENT))


def forecast_error(forecast: Decimal, actual: Decimal) -> Error:
    if actual == 0:
        raise ValueError("a percentage miss against zero is undefined")
    miss = forecast - actual
    return Error(miss=miss, pct=(abs(miss) / abs(actual) * 100).quantize(CENT))
