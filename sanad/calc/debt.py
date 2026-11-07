"""Debt, leases and refinancing — the calculator behind the Debt & Sukuk Detective.

Implements the maths for these skills (see the Skills tab of the prototype):
  maturity-wall · lease-liability-analysis · rate-stress-test · covenant-headroom
  bank-funding-metrics · at1-perpetual-flag

Nothing here calls a language model. The agent reads the notes and produces Obligation
records; this module does the arithmetic so the numbers are reproducible and testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum

from sanad.calc.money import D, Number, bp, round_to, safe_div

# Buckets used throughout SANAD, in months from the reporting date.
BUCKETS: list[tuple[str, int | None]] = [
    ("0-12m", 12),
    ("1-2y", 24),
    ("2-5y", 60),
    ("5y+", None),
]


class DebtKind(str, Enum):
    BANK_LOAN = "bank_loan"
    SUKUK = "sukuk"
    BOND = "bond"
    LEASE = "lease"
    OTHER = "other"


class RateBasis(str, Enum):
    FIXED = "fixed"
    FLOATING = "floating"


class DebtError(ValueError):
    pass


@dataclass
class Obligation:
    """One borrowing, exactly as disclosed.

    `maturity` is None for a perpetual instrument. Perpetual and AT1 instruments are
    never bucketed by maturity — they are reported separately, because treating them as
    dated debt understates the risk and overstates the near-term wall.
    """

    name: str
    amount: Decimal
    kind: DebtKind = DebtKind.BANK_LOAN
    rate: Decimal = Decimal(0)           # annual rate as a decimal, e.g. 0.045
    basis: RateBasis = RateBasis.FIXED
    maturity: date | None = None
    perpetual: bool = False
    first_call: date | None = None
    payments_cancellable: bool = False   # AT1 / perpetual sukuk feature
    secured: bool = False
    currency: str = "AED"
    page: int | None = None

    def __post_init__(self) -> None:
        self.amount = D(self.amount)
        self.rate = D(self.rate)
        if self.amount < 0:
            raise DebtError(f"{self.name}: amount cannot be negative")
        if not self.perpetual and self.maturity is None:
            raise DebtError(f"{self.name}: dated debt needs a maturity, or mark it perpetual")
        if self.perpetual and self.maturity is not None:
            raise DebtError(f"{self.name}: perpetual debt cannot also have a maturity")

    @property
    def is_lease(self) -> bool:
        return self.kind is DebtKind.LEASE

    @property
    def is_at1_like(self) -> bool:
        """Perpetual and able to skip payments — treat as capital, not as debt."""
        return self.perpetual and self.payments_cancellable

    def months_to_maturity(self, as_at: date) -> int | None:
        if self.maturity is None:
            return None
        return (self.maturity.year - as_at.year) * 12 + (self.maturity.month - as_at.month)

    def annual_cost(self, shock: Decimal = Decimal(0), refinance_within: int = 0,
                    as_at: date | None = None) -> Decimal:
        """Finance cost for a year, optionally under a rate shock.

        The shock applies to floating-rate debt, and to fixed-rate debt that matures
        inside `refinance_within` months — because that money has to be borrowed again
        at the new rate.
        """
        rate = self.rate
        if shock:
            if self.basis is RateBasis.FLOATING:
                rate += shock
            elif refinance_within and as_at is not None:
                months = self.months_to_maturity(as_at)
                if months is not None and months <= refinance_within:
                    rate += shock
        return self.amount * rate


# --------------------------------------------------------------------------- schedule


@dataclass
class MaturitySchedule:
    as_at: date
    buckets: dict[str, Decimal]
    perpetual: Decimal
    total: Decimal
    by_obligation: list[tuple[str, str, Decimal]] = field(default_factory=list)

    def share(self, bucket: str) -> Decimal | None:
        """That bucket as a share of total borrowings."""
        return safe_div(self.buckets.get(bucket, Decimal(0)), self.total)

    def due_within(self, months: int) -> Decimal:
        """Everything maturing within N months. Perpetuals are excluded by design."""
        out = Decimal(0)
        for label, upper in BUCKETS:
            if upper is not None and upper <= months:
                out += self.buckets[label]
        return out


def bucket_for(months: int | None) -> str:
    """Which bucket a maturity falls in. Anything already past due sits in 0-12m."""
    if months is None:
        raise DebtError("Perpetual debt is not bucketed by maturity")
    for label, upper in BUCKETS:
        if upper is not None and months <= upper:
            return label
    return BUCKETS[-1][0]


def maturity_wall(obligations: list[Obligation], as_at: date,
                  include_leases: bool = True) -> MaturitySchedule:
    """Skill `maturity-wall`: bucket every obligation by when it falls due.

    Leases are included by default and can be excluded, so net debt and the wall can be
    reported on both bases without recomputing from scratch.
    """
    buckets = {label: Decimal(0) for label, _ in BUCKETS}
    perpetual = Decimal(0)
    rows: list[tuple[str, str, Decimal]] = []

    for o in obligations:
        if o.is_lease and not include_leases:
            continue
        if o.perpetual:
            perpetual += o.amount
            rows.append((o.name, "perpetual", o.amount))
            continue
        label = bucket_for(o.months_to_maturity(as_at))
        buckets[label] += o.amount
        rows.append((o.name, label, o.amount))

    dated = sum(buckets.values(), Decimal(0))
    return MaturitySchedule(as_at, buckets, perpetual, dated + perpetual, rows)


# ------------------------------------------------------------------------- net debt


@dataclass
class NetDebt:
    """Net debt on both lease bases, so no downstream ratio has to guess."""

    gross_excluding_leases: Decimal
    lease_liabilities: Decimal
    cash: Decimal
    at1_like: Decimal

    @property
    def gross_including_leases(self) -> Decimal:
        return self.gross_excluding_leases + self.lease_liabilities

    @property
    def excluding_leases(self) -> Decimal:
        return self.gross_excluding_leases - self.cash

    @property
    def including_leases(self) -> Decimal:
        return self.gross_including_leases - self.cash

    def on(self, basis: str) -> Decimal:
        """basis is 'with_leases' or 'without_leases' — spelled out, never a bare flag."""
        if basis == "with_leases":
            return self.including_leases
        if basis == "without_leases":
            return self.excluding_leases
        raise DebtError(f"Unknown lease basis {basis!r}")


def net_debt(obligations: list[Obligation], cash: Number) -> NetDebt:
    """Skill `lease-liability-analysis`: split borrowings so both bases are available.

    AT1-like instruments are separated out: they are perpetual and their payments can be
    cancelled, so counting them as debt overstates leverage.
    """
    leases = sum((o.amount for o in obligations if o.is_lease), Decimal(0))
    at1 = sum((o.amount for o in obligations if o.is_at1_like), Decimal(0))
    other = sum(
        (o.amount for o in obligations if not o.is_lease and not o.is_at1_like),
        Decimal(0),
    )
    return NetDebt(other, leases, D(cash), at1)


# -------------------------------------------------------------------- interest cover


def interest_cover(ebit: Number, finance_cost: Number) -> Decimal | None:
    """EBIT divided by finance cost. None when there is no finance cost to cover."""
    return safe_div(ebit, finance_cost)


# -------------------------------------------------------------------- rate stress


@dataclass
class StressPoint:
    shock_bp: int
    finance_cost: Decimal
    interest_cover: Decimal | None
    breaches: bool


@dataclass
class StressResult:
    as_at: date
    minimum_cover: Decimal
    refinance_within_months: int
    points: list[StressPoint]
    drivers: list[str]

    @property
    def breaks_at(self) -> int | None:
        """The smallest shock at which cover falls below the minimum, if any."""
        for p in self.points:
            if p.breaches:
                return p.shock_bp
        return None


def rate_stress_test(
    obligations: list[Obligation],
    ebit: Number,
    as_at: date,
    shocks_bp: tuple[int, ...] = (0, 100, 200, 300),
    minimum_cover: Number = 2,
    refinance_within_months: int = 24,
    include_leases: bool = True,
) -> StressResult:
    """Skill `rate-stress-test`: what a rate rise does to interest cover.

    The shock hits floating-rate debt, and fixed-rate debt maturing inside
    `refinance_within_months` — that money must be raised again at the higher rate.
    """
    if 0 not in shocks_bp:
        shocks_bp = (0, *shocks_bp)
    live = [o for o in obligations if include_leases or not o.is_lease]
    minimum = D(minimum_cover)
    points: list[StressPoint] = []

    for shock_bp in sorted(set(shocks_bp)):
        shock = bp(shock_bp)
        cost = sum(
            (o.annual_cost(shock, refinance_within_months, as_at) for o in live),
            Decimal(0),
        )
        cover = interest_cover(ebit, cost)
        points.append(
            StressPoint(shock_bp, cost, cover, cover is not None and cover < minimum)
        )

    drivers = [
        o.name for o in live
        if o.basis is RateBasis.FLOATING
        or (o.months_to_maturity(as_at) or 10**6) <= refinance_within_months
    ]
    return StressResult(as_at, minimum, refinance_within_months, points, drivers)


# ------------------------------------------------------------------ covenant headroom


@dataclass
class Covenant:
    name: str
    metric: str                 # 'interest_cover' or 'net_debt_to_ebitda'
    limit: Decimal
    direction: str              # 'min' (must stay above) or 'max' (must stay below)

    def __post_init__(self) -> None:
        self.limit = D(self.limit)
        if self.direction not in ("min", "max"):
            raise DebtError(f"{self.name}: direction must be 'min' or 'max'")

    def headroom(self, actual: Number | None) -> Decimal | None:
        """How far the actual value sits the safe side of the limit. Negative = breached."""
        if actual is None:
            return None
        value = D(actual)
        return value - self.limit if self.direction == "min" else self.limit - value


def covenant_headroom(covenants: list[Covenant],
                      actuals: dict[str, Number | None]) -> list[dict]:
    """Skill `covenant-headroom`: test each disclosed covenant and report the headroom."""
    out = []
    for c in covenants:
        actual = actuals.get(c.metric)
        room = c.headroom(actual)
        out.append({
            "covenant": c.name,
            "metric": c.metric,
            "limit": c.limit,
            "actual": None if actual is None else D(actual),
            "headroom": room,
            "status": "unknown" if room is None else ("breach" if room < 0 else "ok"),
        })
    return out


# ------------------------------------------------------------------- bank metrics


@dataclass
class BankMetrics:
    loan_to_deposit: Decimal | None
    cet1_ratio: Decimal | None
    tier1_ratio: Decimal | None
    total_capital_ratio: Decimal | None
    npf_ratio: Decimal | None
    at1_outstanding: Decimal


def bank_funding_metrics(
    gross_financing: Number,
    customer_deposits: Number,
    obligations: list[Obligation],
    cet1: Number | None = None,
    tier1: Number | None = None,
    total_capital: Number | None = None,
    risk_weighted_assets: Number | None = None,
    non_performing: Number | None = None,
) -> BankMetrics:
    """Skill `bank-funding-metrics`: for a bank, debt is the business.

    Gearing and interest cover say nothing useful about a bank, so this reports funding
    and capital instead. Ratios whose inputs are missing come back as None, never 0.
    """
    def ratio(part: Number | None) -> Decimal | None:
        if part is None or risk_weighted_assets is None:
            return None
        return safe_div(part, risk_weighted_assets)

    return BankMetrics(
        loan_to_deposit=safe_div(gross_financing, customer_deposits),
        cet1_ratio=ratio(cet1),
        tier1_ratio=ratio(tier1),
        total_capital_ratio=ratio(total_capital),
        npf_ratio=safe_div(non_performing, gross_financing) if non_performing is not None else None,
        at1_outstanding=sum((o.amount for o in obligations if o.is_at1_like), Decimal(0)),
    )


# ------------------------------------------------------------------------- reporting


def describe_wall(schedule: MaturitySchedule) -> list[str]:
    """Plain-language lines for a report. Shares are rounded only for display."""
    lines = []
    for label, _ in BUCKETS:
        amount = schedule.buckets[label]
        share = schedule.share(label)
        pct_txt = "n/a" if share is None else f"{round_to(share * 100, 1)}%"
        lines.append(f"{label}: {amount:,.0f} ({pct_txt} of borrowings)")
    if schedule.perpetual:
        lines.append(f"perpetual (not bucketed): {schedule.perpetual:,.0f}")
    return lines
