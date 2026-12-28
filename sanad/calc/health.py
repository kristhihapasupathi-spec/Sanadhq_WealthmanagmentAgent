"""Business health ratios: the standard sheet an analyst checks first.

Implements: ratio-pack (revenue growth · net profit margin · EBITDA margin ·
            current ratio · debt to equity · return on equity · return on
            assets · free cash flow)

Every function takes figures already in one currency and one scale, and
returns `None` when the answer would be meaningless rather than small. A
margin on zero revenue, growth from a loss, a return on negative equity: each
of those has a printable value and no meaning, and a reader cannot tell the
difference from the number alone. Unknown is reported as unknown.

Percentages come back as percentages (12.3, not 0.123), rounded to one decimal
place; multiples come back rounded to two. The rounding happens here, once, so
the figure a reader sees is the figure the publish gate is told was derived.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sanad.calc.money import D, Number, round_to, safe_div

PCT_PLACES = 1
TIMES_PLACES = 2


def _pct(rate: Optional[Decimal]) -> Optional[Decimal]:
    return None if rate is None else round_to(rate * 100, PCT_PLACES)


def _times(value: Optional[Decimal]) -> Optional[Decimal]:
    return None if value is None else round_to(value, TIMES_PLACES)


def average(opening: Number, closing: Number) -> Decimal:
    """The simple average of two balance-sheet figures."""
    return (D(opening) + D(closing)) / 2


def growth(current: Number, previous: Number) -> Optional[Decimal]:
    """(current − previous) / previous, as a percentage, for any line.

    Growth from zero or from a negative base has no meaning, so it is unknown.
    """
    prev = D(previous)
    if prev <= 0:
        return None
    return _pct(safe_div(D(current) - prev, prev))


def revenue_growth(current: Number, previous: Number) -> Optional[Decimal]:
    """Revenue growth: `growth` applied to revenue, named for the ratio sheet."""
    return growth(current, previous)


def cagr(first: Number, last: Number, years: int) -> Optional[Decimal]:
    """Compound annual growth from `first` to `last` over `years`, as a percentage.

    (last / first) ^ (1 / years) − 1. A loss at either end, or no years
    between them, has no compound rate, so it is unknown rather than a
    number that looks like one.
    """
    a, b = D(first), D(last)
    if a <= 0 or b <= 0 or years <= 0:
        return None
    return _pct((b / a) ** (Decimal(1) / Decimal(years)) - 1)


def margin(part: Number, revenue: Number) -> Optional[Decimal]:
    """part / revenue × 100. Used for net profit and EBITDA margins.

    A business with no revenue has no margin, so zero or negative revenue is
    unknown rather than an infinite or negative percentage.
    """
    rev = D(revenue)
    if rev <= 0:
        return None
    return _pct(safe_div(part, rev))


def current_ratio(current_assets: Number, current_liabilities: Number) -> Optional[Decimal]:
    """Current assets / current liabilities, as a multiple."""
    if D(current_liabilities) <= 0:
        return None
    return _times(safe_div(current_assets, current_liabilities))


def debt_to_equity(total_debt: Number, total_equity: Number) -> Optional[Decimal]:
    """Total debt / total equity, as a multiple.

    With negative equity the ratio flips sign and reads as healthy, which is
    the opposite of the truth, so it is unknown.
    """
    if D(total_equity) <= 0:
        return None
    return _times(safe_div(total_debt, total_equity))


def return_on(profit: Number, opening: Number, closing: Number) -> Optional[Decimal]:
    """Profit / average of opening and closing balance, as a percentage.

    The same formula gives return on equity (with equity) and return on
    assets (with total assets). A non-positive average base is unknown.
    """
    base = average(opening, closing)
    if base <= 0:
        return None
    return _pct(safe_div(profit, base))


def free_cash_flow(operating_cash_flow: Number, capital_expenditure: Number) -> Decimal:
    """Operating cash flow − capital expenditure, in the inputs' own unit.

    Cash flow statements print capital spending as an outflow, sometimes with
    a minus sign and sometimes in brackets that a reader records as positive.
    Either way it is money spent, so its size is subtracted.
    """
    return D(operating_cash_flow) - abs(D(capital_expenditure))
