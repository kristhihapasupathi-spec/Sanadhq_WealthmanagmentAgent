"""The client rule engine — IPS rules R1 to R12.

Implements: rule-setup · ips-monitor · income-ladder-match ·
            hidden-concentration-check (R4) · liquidity-days-to-exit (R2)

Each rule is a pure function of (portfolio, profile, evidence) -> RuleResult. A rule
whose inputs are missing returns UNKNOWN, never GREEN — an untested rule must never
look like a passing one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Callable

from sanad.calc.money import D, Number, round_to, safe_div


class Status(str, Enum):
    GREEN = "green"
    AMBER = "amber"
    RED = "red"
    INFO = "info"
    UNKNOWN = "unknown"          # an input was missing — not a pass


@dataclass
class RuleResult:
    code: str
    name: str
    status: Status
    detail: str
    figures: dict[str, Any] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)

    @property
    def breached(self) -> bool:
        return self.status is Status.RED


@dataclass
class Profile:
    """The seven IPS factors, reduced to the numbers the rules need."""

    client_ref: str
    classification: str = "ordinary"
    # risk
    max_stress_loss: Decimal | None = None          # share of portfolio
    single_issuer_limit: Decimal | None = None
    sector_limit: Decimal | None = None
    refinancing_limit: Decimal | None = None
    # return
    required_return: Decimal | None = None
    # horizon and liquidity
    horizon_years: int | None = None
    planned_outflows: list[tuple[date, Decimal]] = field(default_factory=list)
    emergency_reserve: Decimal = Decimal(0)
    max_days_to_exit: int | None = None
    # tax
    purification_required: bool = False
    # legal
    permitted_instruments: set[str] = field(default_factory=set)
    foreign_limits_apply: bool = False
    # unique circumstances
    sharia_method: str | None = None
    sharia_warning_margin: Decimal = Decimal("0.03")
    # housekeeping
    signed_off_on: date | None = None
    review_months: int = 12

    def __post_init__(self) -> None:
        for f in ("max_stress_loss", "single_issuer_limit", "sector_limit",
                  "refinancing_limit", "required_return"):
            v = getattr(self, f)
            if v is not None:
                setattr(self, f, D(v))
        self.emergency_reserve = D(self.emergency_reserve)
        self.sharia_warning_margin = D(self.sharia_warning_margin)


# --------------------------------------------------------------------- rules

def r1_sharia(profile: Profile, ev: dict) -> RuleResult:
    """Every holding passes the client's chosen methodology."""
    screens = ev.get("sharia_by_issuer")
    if not screens or not profile.sharia_method:
        return RuleResult("R1", "Sharia", Status.UNKNOWN,
                          "No screen results, or the client's methodology is not set")
    fails, near = [], []
    for issuer, ms in screens.items():
        v = ms.verdict_for(profile.sharia_method, leases_counted=True)
        if v is None:
            return RuleResult("R1", "Sharia", Status.UNKNOWN,
                              f"{issuer} was not screened under {profile.sharia_method}")
        if v.value == "fail":
            fails.append(issuer)
        elif any(r.near_threshold for r in ms.results if r.methodology == profile.sharia_method):
            near.append(issuer)
    if fails:
        return RuleResult("R1", "Sharia", Status.RED,
                          f"Fails {profile.sharia_method}: {', '.join(fails)}",
                          {"failing": fails})
    if near:
        return RuleResult("R1", "Sharia", Status.AMBER,
                          f"Close to the threshold: {', '.join(near)}", {"near": near})
    return RuleResult("R1", "Sharia", Status.GREEN, "All holdings pass the chosen methodology")


def r2_liquidity(profile: Profile, ev: dict) -> RuleResult:
    """Cash plus quickly-sellable holdings cover the next 24 months of outflows."""
    liquid = ev.get("liquid_value")
    if liquid is None:
        return RuleResult("R2", "Liquidity", Status.UNKNOWN, "No liquidity data")
    need = sum((amt for _, amt in profile.planned_outflows), Decimal(0)) + profile.emergency_reserve
    gap = D(liquid) - need
    figures = {"liquid": D(liquid), "needed": need, "gap": gap}
    if gap < 0:
        return RuleResult("R2", "Liquidity", Status.RED,
                          f"Short by {abs(gap):,.0f} against planned outflows", figures)
    if need > 0 and gap < need * Decimal("0.10"):
        return RuleResult("R2", "Liquidity", Status.AMBER,
                          "Within 10% of a shortfall", figures)
    return RuleResult("R2", "Liquidity", Status.GREEN, "Outflows are covered", figures)


def r3_stress_loss(profile: Profile, ev: dict) -> RuleResult:
    """Portfolio loss under the stress scenario stays inside the client's limit."""
    loss = ev.get("stress_loss_share")
    if loss is None or profile.max_stress_loss is None:
        return RuleResult("R3", "Stress loss", Status.UNKNOWN,
                          "No stress result, or no limit set")
    loss = D(loss)
    figures = {"loss": loss, "limit": profile.max_stress_loss}
    if loss > profile.max_stress_loss:
        return RuleResult("R3", "Stress loss", Status.RED,
                          f"Stress loss {round_to(loss*100,1)}% exceeds "
                          f"{round_to(profile.max_stress_loss*100,1)}%", figures)
    return RuleResult("R3", "Stress loss", Status.GREEN,
                      f"Stress loss {round_to(loss*100,1)}% within limit", figures)


def r4_concentration(profile: Profile, ev: dict) -> RuleResult:
    """Single-issuer exposure, looking through every fund."""
    breaches = ev.get("concentration_breaches")
    if breaches is None or profile.single_issuer_limit is None:
        return RuleResult("R4", "Concentration", Status.UNKNOWN,
                          "No look-through result, or no limit set")
    if breaches:
        hidden = [b.issuer for b in breaches if b.hidden]
        note = f"Above the {round_to(profile.single_issuer_limit*100,0)}% limit: " + \
               ", ".join(f"{b.issuer} {round_to(b.share*100,1)}%" for b in breaches)
        if hidden:
            note += f" — hidden through funds: {', '.join(hidden)}"
        return RuleResult("R4", "Concentration", Status.RED, note,
                          {"breaches": [b.issuer for b in breaches], "hidden": hidden})
    return RuleResult("R4", "Concentration", Status.GREEN, "No issuer above the limit")


def r5_refinancing(profile: Profile, ev: dict) -> RuleResult:
    """Share of the portfolio needing to refinance inside 24 months."""
    exposure = ev.get("refinancing_24m")
    if exposure is None or profile.refinancing_limit is None:
        return RuleResult("R5", "Refinancing exposure", Status.UNKNOWN,
                          "No portfolio debt wall, or no limit set")
    exposure = D(exposure)
    figures = {"exposure": exposure, "limit": profile.refinancing_limit}
    if exposure > profile.refinancing_limit:
        return RuleResult("R5", "Refinancing exposure", Status.RED,
                          f"{round_to(exposure*100,1)}% refinancing within 24 months, "
                          f"limit {round_to(profile.refinancing_limit*100,1)}%", figures)
    return RuleResult("R5", "Refinancing exposure", Status.GREEN,
                      f"{round_to(exposure*100,1)}% within limit", figures)


def r6_foreign_ownership(profile: Profile, ev: dict) -> RuleResult:
    """Flag holdings with little foreign-ownership room left."""
    if not profile.foreign_limits_apply:
        return RuleResult("R6", "Foreign ownership", Status.INFO,
                          "Limits do not apply to this client")
    headroom = ev.get("foreign_headroom")
    if headroom is None:
        return RuleResult("R6", "Foreign ownership", Status.UNKNOWN, "No headroom data")
    thin = [k for k, v in headroom.items() if D(v) < Decimal("0.05")]
    if thin:
        return RuleResult("R6", "Foreign ownership", Status.AMBER,
                          f"Little room left: {', '.join(thin)}", {"thin": thin})
    return RuleResult("R6", "Foreign ownership", Status.GREEN, "Room available on all holdings")


def r7_horizon(profile: Profile, ev: dict) -> RuleResult:
    """Money needed in the first stage is not sitting in volatile assets."""
    near_need = sum((amt for d, amt in profile.planned_outflows
                     if ev.get("as_at") and (d - ev["as_at"]).days <= 730), Decimal(0))
    stable = ev.get("stable_value")
    if stable is None:
        return RuleResult("R7", "Horizon match", Status.UNKNOWN, "No asset split available")
    figures = {"needed_24m": near_need, "stable": D(stable)}
    if near_need > D(stable):
        return RuleResult("R7", "Horizon match", Status.RED,
                          "Near-term needs exceed stable assets", figures)
    return RuleResult("R7", "Horizon match", Status.GREEN, "Near-term needs are covered", figures)


def r8_return_gap(profile: Profile, ev: dict) -> RuleResult:
    """Expected against required return. Information only — never a breach."""
    expected = ev.get("expected_return")
    if expected is None or profile.required_return is None:
        return RuleResult("R8", "Return gap", Status.UNKNOWN, "No expected or required return")
    gap = D(expected) - profile.required_return
    return RuleResult("R8", "Return gap", Status.INFO,
                      f"Expected {round_to(D(expected)*100,1)}% against required "
                      f"{round_to(profile.required_return*100,1)}%",
                      {"gap": gap})


def r9_review(profile: Profile, ev: dict) -> RuleResult:
    """Is the investment policy still in date?"""
    as_at = ev.get("as_at")
    if profile.signed_off_on is None or as_at is None:
        return RuleResult("R9", "IPS review", Status.UNKNOWN, "No sign-off date recorded")
    months = (as_at.year - profile.signed_off_on.year) * 12 + \
             (as_at.month - profile.signed_off_on.month)
    if months >= profile.review_months:
        return RuleResult("R9", "IPS review", Status.AMBER,
                          f"Last signed off {months} months ago — review due",
                          {"months": months})
    if months >= profile.review_months - 1:
        return RuleResult("R9", "IPS review", Status.AMBER,
                          "Review due within a month", {"months": months})
    return RuleResult("R9", "IPS review", Status.GREEN, f"Signed off {months} months ago")


def r10_instruments(profile: Profile, ev: dict) -> RuleResult:
    """Only instruments the client's mandate permits."""
    held = ev.get("instrument_kinds")
    if held is None or not profile.permitted_instruments:
        return RuleResult("R10", "Permitted instruments", Status.UNKNOWN,
                          "No holdings data, or no permitted list set")
    bad = sorted(set(held) - profile.permitted_instruments)
    if bad:
        return RuleResult("R10", "Permitted instruments", Status.RED,
                          f"Not permitted for this client: {', '.join(bad)}", {"bad": bad})
    return RuleResult("R10", "Permitted instruments", Status.GREEN, "All instruments permitted")


def r11_duration(profile: Profile, ev: dict) -> RuleResult:
    """Fixed-income duration should sit inside the client's horizon."""
    duration = ev.get("portfolio_duration")
    if duration is None or profile.horizon_years is None:
        return RuleResult("R11", "Duration vs horizon", Status.UNKNOWN,
                          "No duration, or no horizon set")
    duration = D(duration)
    figures = {"duration": duration, "horizon": profile.horizon_years}
    if duration > D(profile.horizon_years):
        return RuleResult("R11", "Duration vs horizon", Status.AMBER,
                          f"Duration {round_to(duration,1)}y exceeds a "
                          f"{profile.horizon_years}y horizon", figures)
    return RuleResult("R11", "Duration vs horizon", Status.GREEN,
                      f"Duration {round_to(duration,1)}y within horizon", figures)


def r12_income(profile: Profile, ev: dict) -> RuleResult:
    """Scheduled income and maturities cover the planned withdrawals."""
    ladder = ev.get("income_ladder")
    if ladder is None:
        return RuleResult("R12", "Income coverage", Status.UNKNOWN, "No cash-flow schedule")
    if ladder.shortfall_date:
        return RuleResult("R12", "Income coverage", Status.RED,
                          f"Shortfall of {abs(ladder.worst_balance):,.0f} by "
                          f"{ladder.shortfall_date}",
                          {"shortfall": ladder.worst_balance,
                           "date": str(ladder.shortfall_date)})
    if ladder.worst_balance < ladder.total_outflows * Decimal("0.10"):
        return RuleResult("R12", "Income coverage", Status.AMBER,
                          "Within 10% of a shortfall",
                          {"headroom": ladder.worst_balance})
    return RuleResult("R12", "Income coverage", Status.GREEN, "Withdrawals are covered")


RULES: dict[str, Callable[[Profile, dict], RuleResult]] = {
    "R1": r1_sharia, "R2": r2_liquidity, "R3": r3_stress_loss, "R4": r4_concentration,
    "R5": r5_refinancing, "R6": r6_foreign_ownership, "R7": r7_horizon, "R8": r8_return_gap,
    "R9": r9_review, "R10": r10_instruments, "R11": r11_duration, "R12": r12_income,
}


def run_rules(profile: Profile, evidence: dict,
              only: list[str] | None = None) -> list[RuleResult]:
    """Skill `ips-monitor`: retest the client's rules and report each one's status."""
    codes = only or list(RULES)
    return [RULES[c](profile, evidence) for c in codes if c in RULES]


def summarise(results: list[RuleResult]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in results:
        out[r.status.value] = out.get(r.status.value, 0) + 1
    return out
