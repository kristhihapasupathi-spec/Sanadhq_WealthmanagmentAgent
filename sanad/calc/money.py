"""Money, units and basis points.

Every figure in SANAD is a Decimal, never a float: a rounding error in a debt schedule is
a wrong answer, not a cosmetic problem. Filings report in thousands or millions, so the
unit travels with the number until it is normalised.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Union

Number = Union[int, str, Decimal, float]

UNIT_FACTOR = {
    "units": Decimal(1),
    "thousands": Decimal(1_000),
    "millions": Decimal(1_000_000),
    "billions": Decimal(1_000_000_000),
}


class MoneyError(ValueError):
    """Raised when a figure cannot be trusted — bad unit, bad number, mixed currency."""


def D(value: Number) -> Decimal:
    """Convert to Decimal. Floats go via str so 0.1 stays 0.1."""
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise MoneyError(f"Not a number: {value!r}") from exc


def to_units(value: Number, unit: str = "units") -> Decimal:
    """Normalise a reported figure to absolute units.

    >>> to_units(1.2, "millions")
    Decimal('1200000.0')
    """
    key = unit.strip().lower()
    if key not in UNIT_FACTOR:
        raise MoneyError(f"Unknown unit {unit!r}; expected one of {sorted(UNIT_FACTOR)}")
    return D(value) * UNIT_FACTOR[key]


def bp(basis_points: Number) -> Decimal:
    """Basis points as a rate. 200bp -> Decimal('0.02')."""
    return D(basis_points) / Decimal(10_000)


def pct(value: Number) -> Decimal:
    """A percentage as a rate. 4.5 -> Decimal('0.045')."""
    return D(value) / Decimal(100)


def as_pct(rate: Number, places: int = 2) -> Decimal:
    """A rate back to a percentage, rounded for display. 0.045 -> Decimal('4.50')."""
    return round_to(D(rate) * Decimal(100), places)


def round_to(value: Number, places: int = 2) -> Decimal:
    quant = Decimal(1).scaleb(-places)
    return D(value).quantize(quant, rounding=ROUND_HALF_UP)


def in_millions(amount: Number, places: int = 1) -> Decimal:
    """A base-unit amount shown in millions of the same currency, rounded once."""
    return round_to(D(amount) / Decimal(10) ** 6, places)


def add(*amounts: Number) -> Decimal:
    """The sum of figures already in the same unit. Used to derive a figure a
    filing does not print (EBITDA from its parts) -- the derivation is declared
    by the caller, the arithmetic happens here."""
    return sum((D(a) for a in amounts), Decimal(0))


def safe_div(numerator: Number, denominator: Number) -> Decimal | None:
    """Divide, or return None when the denominator is zero or missing.

    A ratio with no denominator is not zero and not infinity — it is unknown, and SANAD
    reports it as unknown rather than inventing a number.
    """
    den = D(denominator)
    if den == 0:
        return None
    return D(numerator) / den


@dataclass(frozen=True)
class Figure:
    """A number with its unit, currency and source — the shape facts take in the Brain."""

    value: Decimal
    unit: str = "units"
    currency: str = "AED"
    page: int | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", D(self.value))
        if self.unit.strip().lower() not in UNIT_FACTOR:
            raise MoneyError(f"Unknown unit {self.unit!r}")

    @property
    def units(self) -> Decimal:
        """The value normalised to absolute units."""
        return to_units(self.value, self.unit)

    def cite(self) -> str:
        parts = [f"{self.units:,.0f} {self.currency}"]
        if self.page is not None:
            parts.append(f"(p.{self.page})")
        return " ".join(parts)


def total(figures: list[Figure], currency: str | None = None) -> Decimal:
    """Sum figures, refusing to add different currencies together."""
    if not figures:
        return Decimal(0)
    currencies = {f.currency for f in figures}
    if len(currencies) > 1:
        raise MoneyError(f"Cannot total mixed currencies: {sorted(currencies)}")
    if currency and currencies != {currency}:
        raise MoneyError(f"Expected {currency}, found {sorted(currencies)}")
    return sum((f.units for f in figures), Decimal(0))
