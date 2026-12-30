"""A bank's capital, rebuilt from the components the bank itself discloses.

Everything else in `sanad.calc` assumes a corporate borrower: debt with a
maturity, cash that offsets it, earnings to service it. None of that describes
a bank. A bank's deposits are its product, not its leverage; it has no EBITDA;
and the figure that constrains what it can do next is not a leverage ratio but
the capital it holds against the risk it has taken, measured against a floor
the central bank sets.

So this module answers a different question, and it answers it the same way the
rest of the project does: **from components, not from the headline.**

Three things follow from that, and each is the reason a line of code is here.

**A published ratio is a claim to be checked, not an input.** Dubai Islamic
Bank reports a 15.5% capital adequacy ratio. That number is also derivable from
the Tier 1 and Tier 2 capital and the three risk-weighted asset figures printed
on the same page. Recomputing it and comparing is free, and it is the only way
to notice when a headline and its own components disagree.

**A ratio alone does not say what binds.** A bank comfortably above its CET1
floor can be close to its total-capital floor, because the floors are not
parallel. `binding_constraint` finds the one with the least room, which is the
only one that constrains the next decision.

**A ratio that moved does not say why.** A capital ratio can fall because
capital shrank or because the balance sheet grew, and those are opposite
sentences about a bank. `decompose_ratio_change` splits the move into exactly
those two effects and names the larger one. The split is arithmetic, so it
cannot be argued with -- which is the point, because a headline that a ratio
"fell 2.8 points" invites the wrong reading of the two.

Missing is not zero here either. A capital stack with an unknown layer is not a
stack with a zero layer, and a floor nobody has read has not been met.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Optional

from sanad.calc.money import D, Number, round_to

# Percentages are carried to two places because that is the precision the
# regulator's own minimums are published at (14.57%, 11.07%), and rounding a
# ratio harder than its floor is how a breach gets rounded away.
PLACES = 2


class BankError(ValueError):
    """Raised when a capital figure cannot be trusted -- absent, or impossible."""


def _required(value, name: str) -> Decimal:
    if value is None:
        raise BankError(
            f"{name} is missing. A capital component nobody has read is not "
            f"zero, and a stack with a hole in it is not a stack."
        )
    amount = D(value)
    if amount < 0:
        raise BankError(f"{name} cannot be negative ({amount})")
    return amount


# ------------------------------------------------------------------ the stack
@dataclass(frozen=True)
class CapitalStack:
    """The three regulatory layers, in the order losses hit them.

    CET1 absorbs first and is the layer a regulator cares most about; AT1 --
    which for an Islamic bank is typically perpetual Tier 1 sukuk -- absorbs
    next; Tier 2 last. They are kept separate rather than summed on arrival
    because each has its own floor.
    """

    cet1: Optional[Decimal]
    at1: Optional[Decimal]
    tier2: Optional[Decimal]

    def __post_init__(self) -> None:
        for name in ("cet1", "at1", "tier2"):
            object.__setattr__(self, name, _required(getattr(self, name), name))

    @property
    def tier1(self) -> Decimal:
        return self.cet1 + self.at1

    @property
    def total(self) -> Decimal:
        return self.tier1 + self.tier2


@dataclass(frozen=True)
class RiskWeightedAssets:
    """The denominator, by the three risk types a Basel disclosure splits it into."""

    credit: Optional[Decimal]
    market: Optional[Decimal]
    operational: Optional[Decimal]

    def __post_init__(self) -> None:
        for name in ("credit", "market", "operational"):
            object.__setattr__(self, name, _required(getattr(self, name), name))

    @property
    def total(self) -> Decimal:
        return self.credit + self.market + self.operational


# ----------------------------------------------------------------- the ratios
@dataclass(frozen=True)
class CapitalRatios:
    """The three published ratios, each recomputed from the stack above."""

    cet1_ratio: Decimal
    tier1_ratio: Decimal
    car: Decimal
    rwa_total: Decimal

    def as_map(self) -> dict:
        return {"cet1": self.cet1_ratio, "tier1": self.tier1_ratio, "car": self.car}


def _pct(numerator: Decimal, denominator: Decimal) -> Decimal:
    if denominator <= 0:
        raise BankError(
            "risk-weighted assets are zero or negative, so no capital ratio "
            "exists. A bank with no risk-weighted assets is not a bank."
        )
    return round_to(numerator / denominator * 100, PLACES)


def capital_ratios(stack: CapitalStack, rwa: RiskWeightedAssets) -> CapitalRatios:
    """CET1, Tier 1 and total capital ratios, from components only."""
    total = rwa.total
    return CapitalRatios(
        cet1_ratio=_pct(stack.cet1, total),
        tier1_ratio=_pct(stack.tier1, total),
        car=_pct(stack.total, total),
        rwa_total=total,
    )


# --------------------------------------------------------------- the headroom
@dataclass(frozen=True)
class Headroom:
    """Distance to a floor, in percentage points and in money."""

    points: Decimal
    amount: Decimal
    ratio: Decimal
    minimum: Decimal

    @property
    def breached(self) -> bool:
        return self.points < 0


def headroom(ratio: Decimal, minimum: Decimal, rwa_total: Decimal) -> Headroom:
    """Room above a regulatory floor.

    Reported in money as well as in points because a point of a large balance
    sheet and a point of a small one are different amounts of comfort, and the
    money figure is the one that answers how much more it can lend.
    """
    ratio, minimum = D(ratio), D(minimum)
    total = _required(rwa_total, "risk-weighted assets")
    points = round_to(ratio - minimum, PLACES)
    return Headroom(points=points,
                    amount=round_to(points / 100 * total, PLACES),
                    ratio=ratio, minimum=minimum)


def binding_constraint(ratios: Mapping[str, Decimal],
                       minimums: Mapping[str, Decimal]) -> tuple:
    """(name, points of room) for the ratio with the least room.

    Every ratio offered must have a stated minimum. Silently skipping the ones
    without would let the binding constraint be whichever floor happened to be
    in evidence, which is an answer that changes as the evidence arrives rather
    than as the bank changes.
    """
    if not ratios:
        raise BankError("no ratios given, so nothing can bind")
    missing = [k for k in ratios if k not in minimums]
    if missing:
        raise BankError(
            f"no stated minimum for {', '.join(sorted(missing))}. A floor that "
            f"has not been read cannot be assumed met."
        )
    room = {k: round_to(D(v) - D(minimums[k]), PLACES) for k, v in ratios.items()}
    name = min(room, key=lambda k: room[k])
    return name, room[name]


# --------------------------------------------------------------- why it moved
@dataclass(frozen=True)
class RatioChange:
    """A capital ratio's move, split into the only two things that cause it."""

    opening_ratio: Decimal
    closing_ratio: Decimal
    capital_effect: Decimal
    rwa_effect: Decimal
    driver: str

    @property
    def total_change(self) -> Decimal:
        return self.capital_effect + self.rwa_effect


def decompose_ratio_change(opening_capital: Decimal, opening_rwa: Decimal,
                           closing_capital: Decimal, closing_rwa: Decimal
                           ) -> RatioChange:
    """Split a ratio move into a capital effect and a balance-sheet effect.

    Capital first, at the opening denominator; then the denominator, at the
    closing numerator. Done in that order the two effects are exact and sum to
    the whole move, with no unexplained residual to wave at.
    """
    c0 = _required(opening_capital, "opening capital")
    r0 = _required(opening_rwa, "opening risk-weighted assets")
    c1 = _required(closing_capital, "closing capital")
    r1 = _required(closing_rwa, "closing risk-weighted assets")

    opening = _pct(c0, r0)
    closing = _pct(c1, r1)
    at_old_rwa = _pct(c1, r0)

    capital_effect = round_to(at_old_rwa - opening, PLACES)
    rwa_effect = round_to(closing - at_old_rwa, PLACES)

    # The parts must still describe the whole. Rounding each leg can in
    # principle drift a hundredth away from the headline move; more than that
    # means the decomposition is wrong, and a decomposition that does not
    # reconcile is worse than none.
    drift = abs((closing - opening) - (capital_effect + rwa_effect))
    if drift > Decimal("0.01"):
        raise BankError(
            f"decomposition does not reconcile: {capital_effect} + {rwa_effect} "
            f"does not account for {closing - opening}"
        )

    if abs(rwa_effect) >= abs(capital_effect):
        driver = ("risk-weighted asset growth" if rwa_effect < 0
                  else "risk-weighted asset reduction")
    else:
        driver = "capital depletion" if capital_effect < 0 else "capital accumulation"

    return RatioChange(opening_ratio=opening, closing_ratio=closing,
                       capital_effect=capital_effect, rwa_effect=rwa_effect,
                       driver=driver)


# ----------------------------------------------------------- how far it can move
@dataclass(frozen=True)
class BreakPoint:
    """How far one side of a ratio can move, alone, before it meets its floor."""

    ratio: Decimal
    minimum: Decimal
    rwa_growth_pct: Decimal      # growth in risk-weighted assets, capital unchanged
    capital_fall_pct: Decimal    # fall in capital, risk-weighted assets unchanged


def break_point(ratio: Decimal, minimum: Decimal) -> BreakPoint:
    """The move that takes a ratio exactly to its floor.

    ratio = capital / RWA, so with capital held still RWA can grow by
    ratio/minimum - 1, and with RWA held still capital can fall by
    1 - minimum/ratio. A ratio already at or under its floor has no such
    distance, and reporting a negative one as "room" would mislead.
    """
    ratio, minimum = _required(ratio, "a ratio"), _required(minimum, "a minimum")
    if ratio <= minimum:
        raise BankError(f"{ratio}% is already at or below the {minimum}% floor")
    return BreakPoint(
        ratio=ratio, minimum=minimum,
        rwa_growth_pct=round_to((ratio / minimum - 1) * 100, 1),
        capital_fall_pct=round_to((1 - minimum / ratio) * 100, 1),
    )


def points_over(ratio: Number, minimum: Number) -> Decimal:
    """Percentage points a ratio sits above (positive) or below (negative) its floor."""
    return round_to(D(ratio) - D(minimum), 2)


def loan_to_deposit(loans: Number, deposits: Number) -> Optional[Decimal]:
    """Loans (or Islamic financing) / customer deposits, as a percentage to one place.

    Above 100% a bank lends more than its depositors fund, and leans on
    wholesale money for the rest. Unknown when deposits are not positive.
    """
    if D(deposits) <= 0:
        return None
    return round_to(D(loans) / D(deposits) * 100, 1)


def cost_of_risk(impairment_charge: Number, opening_loans: Number,
                 closing_loans: Number) -> Optional[Decimal]:
    """A year's impairment charge / average loans, as a percentage to two places.

    The average of the opening and closing book is used, because a charge
    accrues across the year while the book moves. Unknown on an empty book.
    """
    average = (D(opening_loans) + D(closing_loans)) / 2
    if average <= 0:
        return None
    return round_to(D(impairment_charge) / average * 100, 2)
