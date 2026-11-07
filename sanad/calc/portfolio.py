"""Portfolio-level analysis — the signature capability.

Implements:
  portfolio-debt-wall ⭐ · fund-look-through ⭐ · hidden-concentration-check ⭐

The competitor research found refinancing screens that work one company at a time, and
fund trackers that list holdings. Nothing found adds a portfolio's debt maturities up
across its holdings, or combines direct holdings with fund look-through to find the same
issuer held twice. That is what this module does.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sanad.calc.debt import BUCKETS, Obligation, StressResult, interest_cover, maturity_wall, rate_stress_test
from sanad.calc.money import D, Number, bp, round_to, safe_div


class PortfolioError(ValueError):
    pass


@dataclass
class Holding:
    """One position. `issuer` is the company id for a share or a bond; None for a fund."""

    instrument: str
    value: Decimal
    issuer: str | None = None
    kind: str = "share"          # share | sukuk | bond | etf | fund | cash
    fund_id: str | None = None   # set for etf/fund, points at a FundHoldings record

    def __post_init__(self) -> None:
        self.value = D(self.value)
        if self.value < 0:
            raise PortfolioError(f"{self.instrument}: value cannot be negative")
        if self.kind in ("etf", "fund") and not self.fund_id:
            raise PortfolioError(f"{self.instrument}: a fund holding needs a fund_id")
        if self.kind in ("share", "sukuk", "bond") and not self.issuer:
            raise PortfolioError(f"{self.instrument}: a security needs an issuer")


@dataclass
class FundHoldings:
    """What a fund holds, from its factsheet. Weights are fractions of the fund."""

    fund_id: str
    as_at: date
    weights: dict[str, Decimal]       # issuer id -> weight
    unmatched_weight: Decimal = Decimal(0)   # holdings not matched to the registry

    def __post_init__(self) -> None:
        self.weights = {k: D(v) for k, v in self.weights.items()}
        self.unmatched_weight = D(self.unmatched_weight)
        covered = sum(self.weights.values(), Decimal(0)) + self.unmatched_weight
        if covered > Decimal("1.0001"):
            raise PortfolioError(f"{self.fund_id}: weights total {covered}, above 1")


@dataclass
class Portfolio:
    name: str
    holdings: list[Holding]
    cash: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        self.cash = D(self.cash)

    @property
    def total_value(self) -> Decimal:
        return sum((h.value for h in self.holdings), Decimal(0)) + self.cash

    def weight_of(self, holding: Holding) -> Decimal | None:
        return safe_div(holding.value, self.total_value)


# ------------------------------------------------------------------- look-through


@dataclass
class Exposure:
    """True exposure to one issuer: held directly, through funds, or both."""

    issuer: str
    direct: Decimal = Decimal(0)
    via_funds: Decimal = Decimal(0)
    fund_sources: list[str] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return self.direct + self.via_funds

    @property
    def is_hidden(self) -> bool:
        """Held both directly and inside a fund — the overlap people miss."""
        return self.direct > 0 and self.via_funds > 0


@dataclass
class LookThrough:
    exposures: dict[str, Exposure]
    unmatched_value: Decimal
    stale_funds: list[str]
    total_value: Decimal

    def share_of(self, issuer: str) -> Decimal | None:
        e = self.exposures.get(issuer)
        return None if e is None else safe_div(e.total, self.total_value)

    def ranked(self) -> list[Exposure]:
        return sorted(self.exposures.values(), key=lambda e: e.total, reverse=True)


def look_through(
    portfolio: Portfolio,
    funds: dict[str, FundHoldings],
    as_at: date | None = None,
    stale_after_days: int = 120,
) -> LookThrough:
    """Skill `fund-look-through`: resolve every fund to the issuers behind it.

    A fund whose factsheet is older than `stale_after_days` is still resolved, but named
    in `stale_funds` so the report can say the exposure may have moved.
    """
    exposures: dict[str, Exposure] = {}
    unmatched = Decimal(0)
    stale: list[str] = []

    def bucket(issuer: str) -> Exposure:
        return exposures.setdefault(issuer, Exposure(issuer))

    for h in portfolio.holdings:
        if h.kind in ("etf", "fund"):
            fund = funds.get(h.fund_id or "")
            if fund is None:
                unmatched += h.value
                continue
            if as_at and (as_at - fund.as_at).days > stale_after_days:
                stale.append(fund.fund_id)
            for issuer, weight in fund.weights.items():
                e = bucket(issuer)
                e.via_funds += h.value * weight
                if h.instrument not in e.fund_sources:
                    e.fund_sources.append(h.instrument)
            unmatched += h.value * fund.unmatched_weight
        elif h.kind == "cash":
            continue
        elif h.issuer:
            bucket(h.issuer).direct += h.value
        else:
            unmatched += h.value

    return LookThrough(exposures, unmatched, stale, portfolio.total_value)


# ------------------------------------------------------------- concentration (R4)


@dataclass
class ConcentrationBreach:
    issuer: str
    exposure: Decimal
    share: Decimal
    limit: Decimal
    hidden: bool
    sources: list[str]


def hidden_concentration(
    portfolio: Portfolio,
    funds: dict[str, FundHoldings],
    single_issuer_limit: Number,
    as_at: date | None = None,
) -> list[ConcentrationBreach]:
    """Skill `hidden-concentration-check`: client rule R4, with funds looked through.

    Counting one line per holding misses a company owned directly *and* inside an ETF.
    This sums both and tests the combined figure against the client's limit.
    """
    limit = D(single_issuer_limit)
    lt = look_through(portfolio, funds, as_at)
    breaches: list[ConcentrationBreach] = []

    for e in lt.ranked():
        share = safe_div(e.total, lt.total_value)
        if share is None or share <= limit:
            continue
        sources = (["held directly"] if e.direct > 0 else []) + list(e.fund_sources)
        breaches.append(
            ConcentrationBreach(e.issuer, e.total, share, limit, e.is_hidden, sources)
        )
    return breaches


# ------------------------------------------------------------- portfolio debt wall


@dataclass
class PortfolioWall:
    """Maturities of every holding's debt, weighted by position size."""

    as_at: date
    buckets: dict[str, Decimal]          # portfolio-weighted share of value in each bucket
    exposure_24m: Decimal                # share of portfolio needing refinance within 24m
    breaking_holdings: list[dict]        # holdings whose cover breaks under the stress
    covered_value: Decimal               # portfolio value we had debt data for
    total_value: Decimal
    shock_bp: int

    @property
    def coverage(self) -> Decimal | None:
        """How much of the portfolio this analysis actually covers."""
        return safe_div(self.covered_value, self.total_value)


def portfolio_debt_wall(
    portfolio: Portfolio,
    issuer_obligations: dict[str, list[Obligation]],
    issuer_ebit: dict[str, Number],
    as_at: date,
    funds: dict[str, FundHoldings] | None = None,
    shock_bp: int = 200,
    minimum_cover: Number = 2,
    refinance_within_months: int = 24,
) -> PortfolioWall:
    """Skill `portfolio-debt-wall` ⭐ — no tool found in research does this.

    For every issuer the client is exposed to (directly or through a fund), take its
    maturity wall, weight it by the client's exposure, and add them up. Then stress the
    rate and list which holdings break their minimum interest cover.

    `coverage` reports honestly how much of the portfolio had debt data behind it —
    an aggregate built on half the portfolio should not be presented as the whole.
    """
    lt = look_through(portfolio, funds or {}, as_at)
    buckets = {label: Decimal(0) for label, _ in BUCKETS}
    breaking: list[dict] = []
    due_24m = Decimal(0)
    covered = Decimal(0)

    for e in lt.ranked():
        obligations = issuer_obligations.get(e.issuer)
        if not obligations:
            continue
        covered += e.total
        weight = safe_div(e.total, lt.total_value) or Decimal(0)

        wall = maturity_wall(obligations, as_at)
        if wall.total == 0:
            continue
        # Express each bucket as a share of that issuer's borrowings, then weight it by
        # how much of the portfolio the issuer represents.
        for label, _ in BUCKETS:
            bucket_share = safe_div(wall.buckets[label], wall.total) or Decimal(0)
            buckets[label] += weight * bucket_share

        near = safe_div(wall.due_within(refinance_within_months), wall.total) or Decimal(0)
        due_24m += weight * near

        ebit = issuer_ebit.get(e.issuer)
        if ebit is None:
            continue
        stress = rate_stress_test(
            obligations, ebit, as_at,
            shocks_bp=(0, shock_bp),
            minimum_cover=minimum_cover,
            refinance_within_months=refinance_within_months,
        )
        stressed = stress.points[-1]
        if stressed.breaches:
            breaking.append({
                "issuer": e.issuer,
                "exposure": e.total,
                "share": safe_div(e.total, lt.total_value),
                "cover_base": stress.points[0].interest_cover,
                "cover_stressed": stressed.interest_cover,
                "minimum": D(minimum_cover),
                "hidden": e.is_hidden,
            })

    return PortfolioWall(
        as_at=as_at,
        buckets=buckets,
        exposure_24m=due_24m,
        breaking_holdings=breaking,
        covered_value=covered,
        total_value=lt.total_value,
        shock_bp=shock_bp,
    )


def describe_portfolio_wall(wall: PortfolioWall) -> list[str]:
    """Report lines, with the coverage caveat stated rather than buried."""
    lines = []
    for label, _ in BUCKETS:
        lines.append(f"{label}: {round_to(wall.buckets[label] * 100, 1)}% of portfolio value")
    lines.append(
        f"Refinancing within 24 months: {round_to(wall.exposure_24m * 100, 1)}% of portfolio"
    )
    if wall.breaking_holdings:
        names = ", ".join(b["issuer"] for b in wall.breaking_holdings)
        lines.append(f"Breaks minimum cover at +{wall.shock_bp}bp: {names}")
    else:
        lines.append(f"No holding breaks minimum cover at +{wall.shock_bp}bp")
    cov = wall.coverage
    if cov is not None and cov < 1:
        lines.append(
            f"Based on {round_to(cov * 100, 1)}% of portfolio value — "
            "the rest had no debt data"
        )
    return lines
