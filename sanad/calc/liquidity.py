"""Liquidity, income scheduling and fund costs.

Implements: liquidity-days-to-exit · income-ladder-match · fee-drag ·
            etf-tracking-difference · bond-analytics · spread-vs-government-curve

Everything here that depends on a market price says which price and date it used, so a
figure can never silently rest on stale or unlicensed data.
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sanad.calc.money import D, Number, round_to, safe_div


class LiquidityError(ValueError):
    pass


# ------------------------------------------------------------- days to exit

@dataclass
class ExitEstimate:
    position_value: Decimal
    adv: Decimal                      # average daily traded value
    participation: Decimal            # share of daily volume we are willing to be
    days: Decimal | None
    price_date: date | None

    @property
    def note(self) -> str:
        if self.days is None:
            return "No traded-volume data — days to exit unknown"
        return (f"{round_to(self.days,1)} days at "
                f"{round_to(self.participation*100,0)}% of average daily volume"
                + (f" (volume as at {self.price_date})" if self.price_date else ""))


def days_to_exit(position_value: Number, average_daily_value: Number | None,
                 participation: Number = "0.20",
                 price_date: date | None = None) -> ExitEstimate:
    """Skill `liquidity-days-to-exit`.

    Returns None days when there is no volume data — an unknown exit is not a fast one.
    """
    adv = D(average_daily_value) if average_daily_value is not None else Decimal(0)
    part = D(participation)
    days = safe_div(D(position_value), adv * part) if adv > 0 else None
    return ExitEstimate(D(position_value), adv, part, days, price_date)


def liquid_value(holdings: list[tuple[str, Number, Number | None]],
                 within_days: int = 30,
                 participation: Number = "0.20") -> Decimal:
    """How much of a portfolio could be turned into cash inside `within_days`."""
    total = Decimal(0)
    for _, value, adv in holdings:
        est = days_to_exit(value, adv, participation)
        if est.days is not None and est.days <= within_days:
            total += D(value)
    return total


# --------------------------------------------------------------- income ladder

@dataclass
class LadderRow:
    on: date
    inflow: Decimal
    outflow: Decimal
    balance: Decimal
    source: str


@dataclass
class IncomeLadder:
    rows: list[LadderRow]
    opening_cash: Decimal
    total_inflows: Decimal
    total_outflows: Decimal
    worst_balance: Decimal
    shortfall_date: date | None

    def describe(self) -> list[str]:
        out = [f"Opening cash {self.opening_cash:,.0f}"]
        for r in self.rows:
            move = f"+{r.inflow:,.0f}" if r.inflow else f"-{r.outflow:,.0f}"
            out.append(f"  {r.on}  {move:>14}  balance {r.balance:>14,.0f}  {r.source}")
        if self.shortfall_date:
            out.append(f"SHORTFALL from {self.shortfall_date}: {self.worst_balance:,.0f}")
        else:
            out.append(f"Lowest balance {self.worst_balance:,.0f} — no shortfall")
        return out


def income_ladder(opening_cash: Number,
                  inflows: list[tuple[date, Number, str]],
                  outflows: list[tuple[date, Number, str]]) -> IncomeLadder:
    """Skill `income-ladder-match`: lay scheduled income against planned withdrawals.

    Inflows are coupons, profit payments and maturities; outflows are the client's
    planned needs. The ladder reports the first date the balance goes negative.
    """
    events: list[tuple[date, Decimal, Decimal, str]] = []
    for d, amt, src in inflows:  events.append((d, D(amt), Decimal(0), src))
    for d, amt, src in outflows: events.append((d, Decimal(0), D(amt), src))
    events.sort(key=lambda e: e[0])

    balance = D(opening_cash)
    worst = balance
    shortfall: date | None = None
    rows: list[LadderRow] = []
    for d, inf, outf, src in events:
        balance += inf - outf
        rows.append(LadderRow(d, inf, outf, balance, src))
        if balance < worst:
            worst = balance
        if balance < 0 and shortfall is None:
            shortfall = d
    return IncomeLadder(
        rows, D(opening_cash),
        sum((e[1] for e in events), Decimal(0)),
        sum((e[2] for e in events), Decimal(0)),
        worst, shortfall)


# ------------------------------------------------------------------- fees

@dataclass
class FeeProjection:
    annual_rate: Decimal
    years: int
    cumulative_cost: Decimal
    share_of_value: Decimal | None


def fee_drag(value: Number, total_expense_ratio: Number, years: int,
             entry_fee: Number = 0, exit_fee: Number = 0) -> FeeProjection:
    """Skill `fee-drag`: what the fees cost over the client's horizon.

    Charged on a value that compounds at zero — deliberately conservative and simple to
    audit. A return assumption would make the figure look smaller and harder to check.
    """
    v, ter = D(value), D(total_expense_ratio)
    running = v * ter * Decimal(years)
    total = running + v * D(entry_fee) + v * D(exit_fee)
    return FeeProjection(ter, years, total, safe_div(total, v))


def tracking_difference(fund_returns: list[Number],
                        benchmark_returns: list[Number],
                        total_expense_ratio: Number | None = None) -> dict:
    """Skill `etf-tracking-difference`: the gap, and how much of it the fee explains."""
    if len(fund_returns) != len(benchmark_returns):
        raise LiquidityError("Fund and benchmark return series must be the same length")
    if not fund_returns:
        return {"periods": 0, "difference": None, "explained_by_fee": None}
    diffs = [D(f) - D(b) for f, b in zip(fund_returns, benchmark_returns)]
    avg = sum(diffs, Decimal(0)) / Decimal(len(diffs))
    fee = D(total_expense_ratio) if total_expense_ratio is not None else None
    return {
        "periods": len(diffs),
        "difference": avg,
        "explained_by_fee": None if fee is None else -fee,
        "unexplained": None if fee is None else avg + fee,
        "per_period": diffs,
    }


# -------------------------------------------------------------- bond maths

@dataclass
class BondResult:
    price: Decimal
    ytm: Decimal | None
    duration: Decimal | None
    cashflows: list[tuple[int, Decimal]]
    price_date: date | None
    basis: str


def bond_analytics(face: Number, coupon_rate: Number, years_to_maturity: Number,
                   price: Number | None = None, frequency: int = 2,
                   price_date: date | None = None) -> BondResult:
    """Skill `bond-analytics`: yield and duration from the instrument's own terms.

    With no price, the yield is the coupon rate at par and that is stated as the basis —
    the figure is never presented as a market yield it is not.
    """
    f, c = D(face), D(coupon_rate)
    n = int(D(years_to_maturity) * frequency)
    if n <= 0:
        raise LiquidityError("Maturity must be at least one coupon period away")
    cpn = f * c / Decimal(frequency)
    flows = [(i, cpn + (f if i == n else Decimal(0))) for i in range(1, n + 1)]

    if price is None:
        return BondResult(f, c, _macaulay(flows, c / Decimal(frequency), frequency),
                          flows, None, "at par — no market price used")

    p = D(price)
    y = _solve_ytm(flows, p, frequency)
    return BondResult(p, y, _macaulay(flows, y / Decimal(frequency), frequency) if y else None,
                      flows, price_date, "from market price")


def _pv(flows, rate_per_period) -> Decimal:
    return sum((cf / (Decimal(1) + rate_per_period) ** i for i, cf in flows), Decimal(0))


def _solve_ytm(flows, price, frequency, lo="0.0", hi="1.0") -> Decimal | None:
    """Bisection — slower than Newton but cannot diverge, which matters more here."""
    lo, hi = D(lo), D(hi)
    if _pv(flows, hi / Decimal(frequency)) > price:
        return None                       # no solution in range
    for _ in range(80):
        mid = (lo + hi) / 2
        if _pv(flows, mid / Decimal(frequency)) > price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _macaulay(flows, rate_per_period, frequency) -> Decimal | None:
    pv = _pv(flows, rate_per_period)
    if pv == 0:
        return None
    weighted = sum((Decimal(i) * cf / (Decimal(1) + rate_per_period) ** i
                    for i, cf in flows), Decimal(0))
    return weighted / pv / Decimal(frequency)


# --------------------------------------------------- government yield curve

@dataclass
class Curve:
    """The dirham benchmark, built from T-Bond and T-Sukuk auction results."""

    points: list[tuple[Decimal, Decimal]]       # (years, yield)
    as_at: date

    def __post_init__(self) -> None:
        self.points = sorted((D(y), D(r)) for y, r in self.points)
        if not self.points:
            raise LiquidityError("A curve needs at least one auction point")

    def at(self, years: Number) -> Decimal:
        """Linear interpolation; flat beyond either end rather than extrapolated."""
        t = D(years)
        xs = [p[0] for p in self.points]
        if t <= xs[0]:  return self.points[0][1]
        if t >= xs[-1]: return self.points[-1][1]
        i = bisect_left(xs, t)
        x0, y0 = self.points[i-1]
        x1, y1 = self.points[i]
        return y0 + (y1 - y0) * (t - x0) / (x1 - x0)


def spread_to_curve(instrument_yield: Number, years: Number, curve: Curve) -> dict:
    """Skill `spread-vs-government-curve`: yield over the matching government point."""
    base = curve.at(years)
    spread = D(instrument_yield) - base
    return {
        "instrument_yield": D(instrument_yield),
        "government_yield": base,
        "spread": spread,
        "spread_bp": round_to(spread * Decimal(10_000), 0),
        "curve_date": curve.as_at,
    }
