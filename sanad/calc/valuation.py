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

from sanad.calc.money import D, Number, safe_div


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
