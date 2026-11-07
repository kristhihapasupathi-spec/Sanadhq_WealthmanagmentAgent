"""Multi-method Sharia screening.

Implements: sharia-multi-method ⭐ · lease-sensitivity · threshold-early-warning
            purification-calc

Screening methodologies disagree with each other, in three ways that matter:

1. **The denominator.** Some compare debt with market capitalisation, others with total
   assets. The same company can pass one and fail the other.
2. **The threshold.** Sources cite both 30% and 33% for the same family of methodology.
3. **Leases.** Screeners split on whether IFRS 16 lease liabilities count as
   interest-bearing debt. For a lease-heavy company this flips the verdict.

So nothing here is hardcoded as "the" rule. Methodologies are configuration, carrying a
`source` field, and the defaults below are starting points to be replaced with each
methodology's published document. Borderline results are referred to a qualified
reviewer rather than decided by this code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

from sanad.calc.money import D, Number, round_to, safe_div


class Denominator(str, Enum):
    MARKET_CAP = "market_cap"
    TOTAL_ASSETS = "total_assets"
    AVG_MARKET_CAP_36M = "avg_market_cap_36m"


class Verdict(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    REVIEW = "review"        # borderline, or the business activity needs a human
    UNKNOWN = "unknown"      # an input was missing — never silently a pass


class ShariaError(ValueError):
    pass


@dataclass(frozen=True)
class Methodology:
    """One screening methodology, as configuration rather than as an assertion."""

    name: str
    denominator: Denominator
    debt_threshold: Decimal
    source: str
    leases_as_debt: bool = False
    receivables_threshold: Decimal | None = None
    non_compliant_income_threshold: Decimal = Decimal("0.05")

    def __post_init__(self) -> None:
        object.__setattr__(self, "debt_threshold", D(self.debt_threshold))
        object.__setattr__(
            self, "non_compliant_income_threshold", D(self.non_compliant_income_threshold)
        )
        if self.receivables_threshold is not None:
            object.__setattr__(self, "receivables_threshold", D(self.receivables_threshold))


# Starting points only. Replace each `source` and threshold with the published document
# before relying on a verdict, and have a qualified reviewer confirm the parameters.
DEFAULT_METHODOLOGIES: list[Methodology] = [
    Methodology(
        name="Market-cap basis (AAOIFI-style)",
        denominator=Denominator.MARKET_CAP,
        debt_threshold=Decimal("0.30"),
        source="UNVERIFIED — sources cite both 30% and 33%; confirm against AAOIFI text",
        leases_as_debt=False,
    ),
    Methodology(
        name="Total-assets basis (index-provider style)",
        denominator=Denominator.TOTAL_ASSETS,
        debt_threshold=Decimal("0.33"),
        source="UNVERIFIED — confirm against the index provider's published methodology",
        leases_as_debt=False,
    ),
    Methodology(
        name="Averaged market-cap basis",
        denominator=Denominator.AVG_MARKET_CAP_36M,
        debt_threshold=Decimal("0.33"),
        source="UNVERIFIED — confirm against the published methodology",
        leases_as_debt=False,
    ),
]


@dataclass
class ScreenInputs:
    """Everything a screen needs. Missing values give an UNKNOWN verdict, not a pass."""

    company: str
    interest_bearing_debt: Decimal
    lease_liabilities: Decimal = Decimal(0)
    market_cap: Decimal | None = None
    avg_market_cap_36m: Decimal | None = None
    total_assets: Decimal | None = None
    cash_and_interest_bearing_securities: Decimal | None = None
    receivables: Decimal | None = None
    revenue: Decimal | None = None
    non_compliant_income: Decimal | None = None
    business_activity_compliant: bool | None = None   # None = needs a human

    def __post_init__(self) -> None:
        for f in ("interest_bearing_debt", "lease_liabilities"):
            setattr(self, f, D(getattr(self, f)))
        for f in ("market_cap", "avg_market_cap_36m", "total_assets",
                  "cash_and_interest_bearing_securities", "receivables",
                  "revenue", "non_compliant_income"):
            v = getattr(self, f)
            if v is not None:
                setattr(self, f, D(v))

    def denominator_value(self, which: Denominator) -> Decimal | None:
        return {
            Denominator.MARKET_CAP: self.market_cap,
            Denominator.TOTAL_ASSETS: self.total_assets,
            Denominator.AVG_MARKET_CAP_36M: self.avg_market_cap_36m,
        }[which]


@dataclass
class RatioTest:
    name: str
    ratio: Decimal | None
    threshold: Decimal
    passed: bool | None          # None when the ratio could not be computed

    @property
    def distance(self) -> Decimal | None:
        """Headroom to the threshold. Negative means over the limit."""
        return None if self.ratio is None else self.threshold - self.ratio


@dataclass
class ScreenResult:
    company: str
    methodology: str
    leases_counted: bool
    verdict: Verdict
    tests: list[RatioTest]
    notes: list[str] = field(default_factory=list)

    @property
    def debt_test(self) -> RatioTest:
        return self.tests[0]

    @property
    def near_threshold(self) -> bool:
        """Within the early-warning margin of failing."""
        d = self.debt_test.distance
        return d is not None and Decimal(0) <= d <= Decimal("0.03")


def screen_one(inputs: ScreenInputs, method: Methodology,
               leases_as_debt: bool | None = None,
               warning_margin: Number = "0.03") -> ScreenResult:
    """Run one methodology once, with leases counted or not."""
    counted = method.leases_as_debt if leases_as_debt is None else leases_as_debt
    debt = inputs.interest_bearing_debt + (inputs.lease_liabilities if counted else Decimal(0))
    den = inputs.denominator_value(method.denominator)

    ratio = safe_div(debt, den) if den is not None else None
    tests = [RatioTest(
        name=f"debt / {method.denominator.value}",
        ratio=ratio,
        threshold=method.debt_threshold,
        passed=None if ratio is None else ratio <= method.debt_threshold,
    )]

    if method.receivables_threshold is not None:
        r = safe_div(inputs.receivables, den) if (den is not None and inputs.receivables is not None) else None
        tests.append(RatioTest(
            name=f"receivables / {method.denominator.value}",
            ratio=r, threshold=method.receivables_threshold,
            passed=None if r is None else r <= method.receivables_threshold,
        ))

    if inputs.non_compliant_income is not None and inputs.revenue is not None:
        n = safe_div(inputs.non_compliant_income, inputs.revenue)
        tests.append(RatioTest(
            name="non-compliant income / revenue",
            ratio=n, threshold=method.non_compliant_income_threshold,
            passed=None if n is None else n <= method.non_compliant_income_threshold,
        ))

    notes: list[str] = []
    if den is None:
        notes.append(f"{method.denominator.value} not available — verdict is unknown")
    if inputs.business_activity_compliant is None:
        notes.append("Business activity not assessed — needs a qualified reviewer")
    if counted:
        notes.append("Lease liabilities counted as debt")

    # Decide the verdict, in this order: unknown, then activity, then ratios.
    if any(t.passed is None for t in tests):
        verdict = Verdict.UNKNOWN
    elif inputs.business_activity_compliant is False:
        verdict = Verdict.FAIL
        notes.append("Fails on business activity")
    elif any(t.passed is False for t in tests):
        verdict = Verdict.FAIL
    elif inputs.business_activity_compliant is None:
        verdict = Verdict.REVIEW
    else:
        verdict = Verdict.PASS

    result = ScreenResult(inputs.company, method.name, counted, verdict, tests, notes)
    if verdict is Verdict.PASS and result.near_threshold:
        result.notes.append(
            f"Within {round_to(D(warning_margin) * 100, 1)}pp of the threshold — early warning"
        )
    return result


@dataclass
class MultiScreen:
    company: str
    results: list[ScreenResult]

    @property
    def lease_sensitive(self) -> bool:
        """Skill `lease-sensitivity`: does counting leases change any verdict?"""
        by_method: dict[str, set[Verdict]] = {}
        for r in self.results:
            by_method.setdefault(r.methodology, set()).add(r.verdict)
        return any(len(v) > 1 for v in by_method.values())

    @property
    def methods_disagree(self) -> bool:
        return len({r.verdict for r in self.results}) > 1

    @property
    def needs_review(self) -> bool:
        return any(r.verdict in (Verdict.REVIEW, Verdict.UNKNOWN) for r in self.results)

    def verdict_for(self, methodology: str, leases_counted: bool) -> Verdict | None:
        for r in self.results:
            if r.methodology == methodology and r.leases_counted == leases_counted:
                return r.verdict
        return None

    def summary(self) -> list[str]:
        lines = []
        for r in self.results:
            d = r.debt_test.distance
            room = "n/a" if d is None else f"{round_to(d * 100, 1)}pp to limit"
            leases = "with leases" if r.leases_counted else "without leases"
            lines.append(f"{r.methodology} ({leases}): {r.verdict.value.upper()} — {room}")
        if self.lease_sensitive:
            lines.append("Lease-sensitive: counting leases changes the verdict")
        if self.methods_disagree:
            lines.append("Methodologies disagree — the method chosen decides the answer")
        if self.needs_review:
            lines.append("Referred to a qualified Sharia reviewer")
        return lines


def screen_all(inputs: ScreenInputs,
               methodologies: list[Methodology] | None = None) -> MultiScreen:
    """Skill `sharia-multi-method` ⭐: every methodology, each run with and without leases.

    Zoya and Musaffa return one verdict. An advisor needs to know *which* methodology
    decided it and how close the company sits to the line — because that is what tells
    them whether the holding is safe next quarter.
    """
    methods = methodologies or DEFAULT_METHODOLOGIES
    results = [
        screen_one(inputs, m, leases_as_debt=counted)
        for m in methods
        for counted in (False, True)
    ]
    return MultiScreen(inputs.company, results)


# ---------------------------------------------------------------- purification


def purification_amount(
    non_compliant_income: Number,
    shares_outstanding: Number,
    shares_held: Number,
    months_held: Number = 12,
) -> Decimal | None:
    """Skill `purification-calc`: the client's share of non-compliant income.

    Pro-rated by the period held. Returns None when shares outstanding is unknown — an
    amount of zero would wrongly tell the client they owe nothing.
    """
    per_share = safe_div(non_compliant_income, shares_outstanding)
    if per_share is None:
        return None
    fraction = D(months_held) / Decimal(12)
    return per_share * D(shares_held) * fraction
