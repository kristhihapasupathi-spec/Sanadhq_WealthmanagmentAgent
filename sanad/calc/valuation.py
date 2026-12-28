"""The IFRS 16 consistency check.

Implements: ifrs16-consistency-check ⭐

The error this prevents is specific and common: pairing an EBITDA figure that is *after*
IFRS 16 (so lease costs have been stripped out of operating expenses and sit in
depreciation and interest instead) with an enterprise value that does *not* include
lease liabilities as debt. The multiple that comes out is flattering and wrong.

FTI Consulting's guidance is to treat lease liabilities as debt when computing
enterprise value, and to keep cash flows and the discount rate on one basis in a DCF.
This module enforces that rather than trusting an analyst to remember it.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from sanad.calc.money import D, Number, round_to, safe_div


class LeaseBasis(str, Enum):
    """Which side of IFRS 16 a figure sits on."""

    POST_IFRS16 = "post_ifrs16"   # lease costs out of opex; liability on balance sheet
    PRE_IFRS16 = "pre_ifrs16"     # leases expensed as rent (EBITDAaL / legacy)


class ConsistencyError(ValueError):
    """Raised when a valuation mixes lease bases. Deliberately an exception.

    A warning would get ignored. The skill's ladder says the fully automated rung
    *blocks* the valuation, so the code blocks it.
    """


@dataclass
class EnterpriseValue:
    equity_value: Decimal
    net_debt_excluding_leases: Decimal
    lease_liabilities: Decimal
    minorities: Decimal = Decimal(0)
    associates: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        for f in ("equity_value", "net_debt_excluding_leases", "lease_liabilities",
                  "minorities", "associates"):
            setattr(self, f, D(getattr(self, f)))

    def on(self, basis: LeaseBasis) -> Decimal:
        """Enterprise value on the given basis.

        Post-IFRS 16 includes lease liabilities in debt; pre-IFRS 16 excludes them,
        because the lease cost is still sitting in EBITDA on that basis.
        """
        ev = (self.equity_value + self.net_debt_excluding_leases
              + self.minorities - self.associates)
        if basis is LeaseBasis.POST_IFRS16:
            ev += self.lease_liabilities
        return ev


@dataclass
class EbitdaFigure:
    value: Decimal
    basis: LeaseBasis
    lease_expense_addback: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        self.value = D(self.value)
        self.lease_expense_addback = D(self.lease_expense_addback)

    def on(self, basis: LeaseBasis) -> Decimal:
        """Restate EBITDA onto the requested basis.

        Going from pre- to post-IFRS 16 adds the rent expense back (it has moved to
        depreciation and interest). Going the other way takes it out again.
        """
        if basis is self.basis:
            return self.value
        if self.lease_expense_addback == 0:
            raise ConsistencyError(
                f"Cannot restate EBITDA from {self.basis.value} to {basis.value}: "
                "lease_expense_addback is zero, so the adjustment is unknown"
            )
        if basis is LeaseBasis.POST_IFRS16:
            return self.value + self.lease_expense_addback
        return self.value - self.lease_expense_addback


@dataclass
class MultipleResult:
    multiple: Decimal | None
    basis: LeaseBasis
    enterprise_value: Decimal
    ebitda: Decimal
    note: str


def ev_ebitda(ev: EnterpriseValue, ebitda: EbitdaFigure,
              basis: LeaseBasis | None = None) -> MultipleResult:
    """Skill `ev-ebitda-peers`, with the consistency check built in.

    Both sides are put on one basis before dividing. There is no code path that produces
    a mixed-basis multiple.
    """
    target = basis or ebitda.basis
    e = ev.on(target)
    d = ebitda.on(target)
    return MultipleResult(
        multiple=safe_div(e, d),
        basis=target,
        enterprise_value=e,
        ebitda=d,
        note=f"Both sides on {target.value}; lease liabilities "
             f"{'included in' if target is LeaseBasis.POST_IFRS16 else 'excluded from'} EV",
    )


def check_consistency(ev_includes_leases: bool, ebitda_basis: LeaseBasis) -> None:
    """The gate itself. Raises when the pairing is wrong.

    Post-IFRS 16 EBITDA requires leases in EV. Pre-IFRS 16 EBITDA requires them out.
    """
    if ebitda_basis is LeaseBasis.POST_IFRS16 and not ev_includes_leases:
        raise ConsistencyError(
            "Post-IFRS 16 EBITDA paired with an enterprise value that excludes lease "
            "liabilities. The multiple would be understated. Include leases in EV, or "
            "restate EBITDA to the pre-IFRS 16 basis."
        )
    if ebitda_basis is LeaseBasis.PRE_IFRS16 and ev_includes_leases:
        raise ConsistencyError(
            "Pre-IFRS 16 EBITDA (lease costs still in opex) paired with an enterprise "
            "value that includes lease liabilities. The leases are counted twice. "
            "Exclude leases from EV, or restate EBITDA to the post-IFRS 16 basis."
        )


@dataclass
class DcfBasisCheck:
    cash_flows_basis: LeaseBasis
    discount_rate_basis: LeaseBasis
    terminal_value_basis: LeaseBasis

    def validate(self) -> None:
        """A DCF must keep cash flows, discount rate and terminal value on one basis."""
        bases = {self.cash_flows_basis, self.discount_rate_basis, self.terminal_value_basis}
        if len(bases) > 1:
            raise ConsistencyError(
                "DCF mixes lease bases: cash flows "
                f"{self.cash_flows_basis.value}, discount rate "
                f"{self.discount_rate_basis.value}, terminal value "
                f"{self.terminal_value_basis.value}. Put all three on one basis."
            )


# ------------------------------------------------------------- cost of capital


@dataclass
class CostOfCapital:
    """Skill `uae-cost-of-capital`.

    The dirham is pegged to the US dollar, so the US Treasury yield is used as the
    risk-free rate with a country risk premium added, rather than inventing a local
    risk-free rate. Every input is recorded with its source so the number can be audited.
    """

    risk_free_rate: Decimal
    country_risk_premium: Decimal
    equity_risk_premium: Decimal
    beta: Decimal
    cost_of_debt: Decimal
    equity_weight: Decimal
    tax_rate: Decimal = Decimal("0.09")   # UAE corporate tax
    sources: dict[str, str] | None = None

    def __post_init__(self) -> None:
        for f in ("risk_free_rate", "country_risk_premium", "equity_risk_premium",
                  "beta", "cost_of_debt", "equity_weight", "tax_rate"):
            setattr(self, f, D(getattr(self, f)))
        if not (Decimal(0) <= self.equity_weight <= Decimal(1)):
            raise ValueError("equity_weight must be between 0 and 1")

    @property
    def cost_of_equity(self) -> Decimal:
        return self.risk_free_rate + self.country_risk_premium + self.beta * self.equity_risk_premium

    @property
    def wacc(self) -> Decimal:
        debt_weight = Decimal(1) - self.equity_weight
        after_tax_debt = self.cost_of_debt * (Decimal(1) - self.tax_rate)
        return self.equity_weight * self.cost_of_equity + debt_weight * after_tax_debt


# ------------------------------------------------------------------ bank valuation


def justified_price_to_book(roe: Number, cost_of_equity: Number,
                            growth: Number = 0) -> Decimal | None:
    """Skill `bank-valuation`: (ROE - g) / (COE - g).

    A DCF on a bank is meaningless — its borrowings are its raw material, not its
    funding structure. Returns None when the cost of equity does not exceed growth,
    where the formula breaks down.
    """
    r, k, g = D(roe), D(cost_of_equity), D(growth)
    if k <= g:
        return None
    return (r - g) / (k - g)


# ------------------------------------------------------------------ multiples
#
# Implements: valuation-multiples. Each function returns None where the answer
# would print a number with no meaning: a price over a loss, a market value over
# negative book. A multiple is rounded once, here, to two places, so the figure a
# reader sees is the figure the publish gate is told was derived.

MULTIPLE_PLACES = 2


def _times(value: Decimal | None) -> Decimal | None:
    return None if value is None else round_to(value, MULTIPLE_PLACES)


def price_to_earnings(price: Number, earnings_per_share: Number) -> Decimal | None:
    """Share price / earnings per share. Unknown on a loss or zero earnings."""
    if D(earnings_per_share) <= 0:
        return None
    return _times(safe_div(price, earnings_per_share))


def price_to_book(market_value: Number, book_equity: Number) -> Decimal | None:
    """Market value of equity / book equity. Unknown when book equity is not positive."""
    if D(book_equity) <= 0:
        return None
    return _times(safe_div(market_value, book_equity))


def ev_to_ebitda(enterprise_value: Number, ebitda: Number) -> Decimal | None:
    """Enterprise value / EBITDA, both already on one lease basis (see `ev_ebitda`)."""
    if D(ebitda) <= 0:
        return None
    return _times(safe_div(enterprise_value, ebitda))


def dividend_yield(dividend_per_share: Number, price: Number) -> Decimal | None:
    """Dividend per share / price, as a percentage to one decimal place."""
    if D(price) <= 0:
        return None
    return round_to(D(dividend_per_share) / D(price) * 100, 1)


def median(values) -> Decimal | None:
    """The middle of a peer set, or None for an empty one. Not an average:
    one outlier peer should not move the benchmark."""
    vals = sorted(D(v) for v in values if v is not None)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def implied_value(metric: Number, multiple: Number) -> Decimal | None:
    """What a company is worth at a peer multiple: metric × multiple.
    Unknown when the metric is a loss, because a multiple of a loss is not a value."""
    if D(metric) <= 0:
        return None
    return D(metric) * D(multiple)


# ------------------------------------------------------------------ discounted cash flow
#
# Implements: operating-dcf. The assumptions are a person's, never the code's:
# growth, discount rate and terminal growth arrive as arguments and travel with
# the result, so a reader always sees which choices produced the value. Cash flows
# are discounted at the end of each year; the terminal value is a Gordon growth
# perpetuity on the last projected year.


class DcfError(ValueError):
    """Raised when a DCF would produce a number with no meaning."""


@dataclass(frozen=True)
class DcfAssumptions:
    """One scenario: yearly growth rates, a discount rate and a terminal growth rate.
    All are rates (0.05 is 5%)."""

    growth: tuple
    discount_rate: Decimal
    terminal_growth: Decimal
    name: str = "base"

    def __post_init__(self) -> None:
        object.__setattr__(self, "growth", tuple(D(g) for g in self.growth))
        object.__setattr__(self, "discount_rate", D(self.discount_rate))
        object.__setattr__(self, "terminal_growth", D(self.terminal_growth))
        if not 1 <= len(self.growth) <= 10:
            raise DcfError("a DCF needs between 1 and 10 projected years")
        if any(g <= -1 for g in self.growth):
            raise DcfError("a growth rate of -100% or less leaves nothing to value")
        if not Decimal(0) < self.discount_rate < Decimal(1):
            raise DcfError("the discount rate must be between 0% and 100%")
        if self.terminal_growth >= self.discount_rate:
            raise DcfError(
                f"terminal growth ({self.terminal_growth * 100}%) must be below the discount "
                f"rate ({self.discount_rate * 100}%): otherwise the terminal value is infinite")


def scenarios(base: DcfAssumptions, growth_shift: Number, rate_shift: Number) -> tuple:
    """Downside, base and upside from one set of assumptions and two shifts.

    The upside grows `growth_shift` faster each year and is discounted
    `rate_shift` lower; the downside the reverse. The shifts are a person's
    choice, like the base: the code only applies them, the same way to every year.
    """
    gs, rs = D(growth_shift), D(rate_shift)
    def moved(sign: int, name: str) -> DcfAssumptions:
        return DcfAssumptions(tuple(g + sign * gs for g in base.growth),
                              base.discount_rate - sign * rs, base.terminal_growth, name)
    return (moved(-1, "downside"), DcfAssumptions(base.growth, base.discount_rate,
                                                  base.terminal_growth, "base"), moved(1, "upside"))


@dataclass(frozen=True)
class DcfResult:
    assumptions: DcfAssumptions
    base_cash_flow: Decimal
    cash_flows: tuple          # projected free cash flow, year 1..n
    present_values: tuple      # each discounted to today
    terminal_value: Decimal    # at the end of year n
    terminal_present_value: Decimal
    enterprise_value: Decimal
    net_debt: Decimal
    equity_value: Decimal

    @property
    def terminal_share_pct(self) -> Decimal:
        """How much of the value sits in the terminal value. Above about 75%, the
        answer is mostly the terminal assumption, and a reader should know."""
        return round_to(self.terminal_present_value / self.enterprise_value * 100, 1)


def dcf(base_cash_flow: Number, assumptions: DcfAssumptions, net_debt: Number = 0) -> DcfResult:
    """Value a business from its latest free cash flow and a person's assumptions."""
    base = D(base_cash_flow)
    if base <= 0:
        raise DcfError(
            "the latest free cash flow is zero or negative; growing it forward gives "
            "no meaningful value, so no DCF is produced")
    r, g_t = assumptions.discount_rate, assumptions.terminal_growth
    flows, pvs, cf, factor = [], [], base, Decimal(1)
    for g in assumptions.growth:
        cf = cf * (1 + g)
        factor = factor / (1 + r)
        flows.append(cf)
        pvs.append(cf * factor)
    terminal = cf * (1 + g_t) / (r - g_t)
    terminal_pv = terminal * factor
    ev = sum(pvs, Decimal(0)) + terminal_pv
    nd = D(net_debt)
    return DcfResult(assumptions=assumptions, base_cash_flow=base, cash_flows=tuple(flows),
                     present_values=tuple(pvs), terminal_value=terminal,
                     terminal_present_value=terminal_pv, enterprise_value=ev,
                     net_debt=nd, equity_value=ev - nd)


def sensitivity(base_cash_flow: Number, assumptions: DcfAssumptions, discount_rates,
                terminal_growths, net_debt: Number = 0) -> list:
    """Equity value across discount rates (rows) and terminal growth rates (columns).
    A cell where terminal growth reaches the discount rate is None, not infinity."""
    grid = []
    for r in discount_rates:
        row = []
        for g in terminal_growths:
            try:
                a = DcfAssumptions(assumptions.growth, r, g, assumptions.name)
                row.append(dcf(base_cash_flow, a, net_debt).equity_value)
            except DcfError:
                row.append(None)
        grid.append((D(r), row))
    return grid
