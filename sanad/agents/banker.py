"""The bank bridge: cited components in, a recomputed capital ratio out.

`Analyst` answers the corporate question -- what is this company's leverage --
and for a bank there is no such number. Deposits are a bank's product, not its
borrowings; there is no EBITDA to divide by. Pointing the corporate bridge at a
bank produced a refusal that was technically correct and completely useless:
`analyse dib` went hunting for `total_debt` and `free_unrestricted_cash` in a
set of bank accounts while 553 cited facts about that bank sat in the store
unused.

This module asks the question a bank's own filings answer, and asks it under
the same three rules the corporate bridge obeys.

**It may not invent an input.** A capital layer nobody has read is not zero.
Emirates NBD's Tier 2 capital has not been read, so its total capital ratio is
not rebuilt here -- the answer is a refusal naming the figure, not a ratio
built on a hole.

**It does no arithmetic of its own.** Every number comes out of
`sanad.calc.bank`. This module selects cited figures and labels results.

**It records what it compared against.** A recomputed ratio is worth little on
its own; a recomputed ratio set beside the one the bank printed, to the
precision the bank printed it, is a check. The printed figure is treated as a
claim, never as an input.

Three answers, offered only where the evidence reaches:

- `capital_from_components` rebuilds the three published ratios from the three
  capital layers and the three risk-weighted asset components.
- `capital_headroom` measures each ratio against the floor the central bank
  sets, and names which floor actually binds.
- `capital_change` splits a ratio's move between two year-ends into the capital
  effect and the balance-sheet effect.

Which of the three a given bank supports is a property of what has been read,
not of this code. `sanad.agents.router` is what reports that to a caller.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional

from sanad.agents.analyst import Analyst, Citation, MissingEvidence
from sanad.agents.evidence import Fact, implied_range, normalised
from sanad.calc.bank import (
    CapitalRatios,
    CapitalStack,
    Headroom,
    RatioChange,
    RiskWeightedAssets,
    binding_constraint,
    capital_ratios,
    decompose_ratio_change,
    headroom,
)

# The three capital layers and the three risk types, by the key each is stored
# under. Named here rather than inline so a refusal can list them and a reader
# can see at a glance what a capital answer costs in evidence.
STACK_KEYS = {
    "cet1": "total_cet1_capital",
    "at1": "total_additional_tier1_capital",
    "tier2": "total_tier2_capital",
}
STACK_ALIASES = {
    "total_cet1_capital": ("cet1_capital", "cet1_capital_after_regulatory_adjustments"),
    "total_additional_tier1_capital": ("additional_tier1_capital", "at1_capital"),
    "total_tier2_capital": ("tier2_capital", "tier_2_capital"),
}
RWA_KEYS = {
    "credit": "rwa_credit_risk",
    "market": "rwa_market_risk",
    "operational": "rwa_operational_risk",
}

# Banks print the same ratio under different names. Accepting either is not
# laxness: `capital_adequacy_ratio` and `total_capital_adequacy_ratio` are the
# same regulatory figure, and refusing one because the other was expected would
# be this code imposing a house style on a filing.
CAR_KEYS = ("total_capital_adequacy_ratio", "capital_adequacy_ratio")
MINIMUM_KEYS = {
    "cet1": "cbuae_minimum_cet1_ratio",
    "tier1": "cbuae_minimum_t1_ratio",
    "car": "cbuae_minimum_car",
}


def _pages(citations: List[Citation]) -> str:
    """"doc page n" or "doc pages n, m", for a claim a reader can follow."""
    numbers = sorted({c.page for c in citations})
    label = "page " if len(numbers) == 1 else "pages "
    where = label + ", ".join(str(n) for n in numbers)
    docs = sorted({c.doc for c in citations})
    return f"{docs[0]} {where}" if len(docs) == 1 else ", ".join(
        f"{d} {where}" for d in docs
    )


from sanad.labels import when


# ------------------------------------------------------------------ the views
def _not_current(period: str, passed_over: List[str]) -> str:
    """The clause that stops an older answer passing for a current one."""
    if not passed_over:
        return ""
    later = ", ".join(when(p) for p in passed_over)
    return (
        f"; {when(period)} is the most recent date with complete disclosure, "
        f"because no filing for the later dates in evidence ({later}) "
        f"states every figure this needs"
    )


@dataclass
class CapitalView:
    """Published ratios rebuilt from components, with the printed ones beside them."""

    subject: str
    period: str
    stack: CapitalStack
    rwa: RiskWeightedAssets
    ratios: CapitalRatios
    inputs: List[Citation] = field(default_factory=list)
    reported_car: Optional[Decimal] = None
    agrees: Optional[bool] = None
    passed_over: List[str] = field(default_factory=list)

    @property
    def derived_values(self) -> List[Decimal]:
        """The figures this view calculated, for the publish gate.

        A recomputed ratio appears in no filing, so a claim quoting it would be
        blocked unless it travels marked as derived. That is the correct
        default and this is how a calculated number earns its way past it.
        """
        return [self.ratios.cet1_ratio, self.ratios.tier1_ratio, self.ratios.car,
                self.rwa.total]

    def sentence(self) -> str:
        said = (
            f"{self.subject.upper()} capital adequacy ratio is "
            f"{self.ratios.car}% at {when(self.period)}, rebuilt from "
            f"{len(self.inputs)} cited figures ({_pages(self.inputs)})"
        )
        if self.reported_car is not None:
            verdict = "agreeing with" if self.agrees else "NOT agreeing with"
            said += f", {verdict} the {self.reported_car}% the bank publishes"
        return said + _not_current(self.period, self.passed_over) + "."


@dataclass
class HeadroomView:
    """Each ratio against its floor, and which floor binds."""

    subject: str
    period: str
    ratios: Dict[str, Decimal]
    room: Dict[str, Headroom]
    binds: str
    binding_room: Decimal
    inputs: List[Citation] = field(default_factory=list)
    tier1_derived: bool = False
    passed_over: List[str] = field(default_factory=list)

    @property
    def derived_values(self) -> List[Decimal]:
        out = [h.points for h in self.room.values()]
        out += [h.amount for h in self.room.values()]
        if self.tier1_derived:
            out.append(self.ratios["tier1"])
        return out

    def sentence(self) -> str:
        label = {"cet1": "common equity tier 1", "tier1": "tier 1",
                 "car": "total capital"}[self.binds]
        h = self.room[self.binds]
        state = "below" if h.breached else "above"
        return (
            f"{self.subject.upper()} is constrained by its {label} ratio at "
            f"{when(self.period)}: {h.ratio}% against a {h.minimum}% CBUAE minimum, "
            f"{abs(h.points)} points {state} the floor, from "
            f"{len(self.inputs)} cited figures ({_pages(self.inputs)})"
            f"{_not_current(self.period, self.passed_over)}."
        )


@dataclass
class ChangeView:
    """Why a capital ratio moved between two year-ends."""

    subject: str
    opening_period: str
    closing_period: str
    change: RatioChange
    inputs: List[Citation] = field(default_factory=list)

    @property
    def derived_values(self) -> List[Decimal]:
        """Every figure in the claim, in the form the gate will read it.

        The gate extracts unsigned numbers from a sentence, so a decomposition
        that declares -2.51 while printing "-2.51 points" offers the gate a
        figure it cannot match -- and the gate duly blocked a true claim as an
        invention. Both forms are declared, because the magnitude is as much
        this system's own working as the signed value is.
        """
        signed = [self.change.opening_ratio, self.change.closing_ratio,
                  self.change.capital_effect, self.change.rwa_effect,
                  self.change.total_change]
        return signed + [abs(v) for v in signed]

    def sentence(self) -> str:
        return (
            f"{self.subject.upper()} total capital ratio moved from "
            f"{self.change.opening_ratio}% to {self.change.closing_ratio}% "
            f"between {when(self.opening_period)} and {when(self.closing_period)}, "
            f"{self.change.capital_effect} points from capital and "
            f"{self.change.rwa_effect} points from risk-weighted assets, so "
            f"the driver is {self.change.driver}, from "
            f"{len(self.inputs)} cited figures ({_pages(self.inputs)})."
        )


# --------------------------------------------------------------- the analyst
class BankAnalyst(Analyst):
    """Answers a bank's capital question from the store, through the calculator.

    Inherits the evidence discipline from `Analyst` -- `cite`, `_require` and
    the refusal wording -- because that discipline is the valuable part and
    having two copies of it would mean one of them eventually relaxes.
    """

    # -- evidence helpers --------------------------------------------------
    def _percent(self, fact: Fact) -> Decimal:
        """A ratio, confirmed to be expressed as a percentage."""
        dimension, amount = normalised(fact)
        if dimension != "PERCENT":
            raise MissingEvidence(
                f"{fact.key} is in {fact.unit}, not a percentage, so it cannot "
                f"be used as a capital ratio"
            )
        return amount

    def _first_of(self, keys, period: str):
        """The first of several interchangeable keys that has been read."""
        for key in keys:
            fact = self.store.get(key, period, subject=self.subject)
            if fact is not None:
                return fact
        return None

    def _stack_and_rwa(self, period: str):
        """The six components, or a refusal naming every one that is absent."""
        # Banks name the same line differently ("Tier 2 capital" vs "Total
        # tier 2 capital"). An alias is taken only when the canonical name is
        # absent; the citation still shows the line actually used.
        aliased = {}
        for canonical, alternatives in STACK_ALIASES.items():
            if self.store.get(canonical, period, subject=self.subject) is None:
                alt = self._first_of(alternatives, period)
                if alt is not None:
                    aliased[canonical] = alt
        wanted = {k: period for k in list(STACK_KEYS.values()) + list(RWA_KEYS.values())
                  if k not in aliased}
        found = dict(self._require(wanted))
        found.update(aliased)
        wanted = {k: period for k in list(STACK_KEYS.values()) + list(RWA_KEYS.values())}
        # Ratios are currency-free, but only if every part is in one currency.
        self._one_currency(list(found.values()))
        stack = CapitalStack(**{
            layer: self._aed(found[key]) for layer, key in STACK_KEYS.items()
        })
        rwa = RiskWeightedAssets(**{
            risk: self._aed(found[key]) for risk, key in RWA_KEYS.items()
        })
        citations = [Citation.of(found[key]) for key in wanted]
        return stack, rwa, citations

    # -- answers -----------------------------------------------------------
    def capital_from_components(self, period: str) -> CapitalView:
        """Rebuild the three published ratios from the six components."""
        stack, rwa, citations = self._stack_and_rwa(period)
        ratios = capital_ratios(stack, rwa)

        # The printed ratio is a claim to check, not an input, so its absence
        # costs the comparison and not the answer.
        printed = self._first_of(CAR_KEYS, period)
        reported = agrees = None
        if printed is not None:
            reported = self._percent(printed)
            # Compared against the band the printed figure actually asserts:
            # 15.5 claims anything that rounds to 15.5, so a recomputed 15.51
            # agrees with it. Comparing as points would invent a disagreement
            # out of the bank's own rounding.
            low, high = implied_range(printed)
            agrees = low <= ratios.car <= high

        return CapitalView(subject=self.subject, period=period, stack=stack,
                           rwa=rwa, ratios=ratios, inputs=citations,
                           reported_car=reported, agrees=agrees)

    def capital_headroom(self, period: str) -> HeadroomView:
        """Each ratio against its CBUAE floor, and the one that binds."""
        floors = self._require({k: period for k in MINIMUM_KEYS.values()})
        minimums = {
            name: self._percent(floors[key]) for name, key in MINIMUM_KEYS.items()
        }
        citations = [Citation.of(floors[key]) for key in MINIMUM_KEYS.values()]

        cet1 = self.cite("cet1_ratio", period)
        citations.append(Citation.of(cet1))
        ratios = {"cet1": self._percent(cet1)}

        car_fact = self._first_of(CAR_KEYS, period)
        if car_fact is None:
            raise MissingEvidence(
                f"cannot state headroom for {self.subject}: no agent has read "
                f"{' or '.join(CAR_KEYS)} for {period}. A ratio nobody has read "
                f"will not be assumed."
            )
        citations.append(Citation.of(car_fact))
        ratios["car"] = self._percent(car_fact)

        # Tier 1 is CET1 plus AT1 by construction. Where a bank prints the line
        # it is used; where it prints only the two parts -- as Emirates NBD
        # does -- the sum is the ratio, and it travels marked derived.
        tier1_fact = self.store.get("tier1_capital_ratio", period, subject=self.subject)
        tier1_derived = False
        if tier1_fact is not None:
            citations.append(Citation.of(tier1_fact))
            ratios["tier1"] = self._percent(tier1_fact)
        else:
            at1 = self.cite("at1_ratio", period)
            citations.append(Citation.of(at1))
            ratios["tier1"] = ratios["cet1"] + self._percent(at1)
            tier1_derived = True

        # Risk-weighted assets turn points of headroom into dirhams. A bank
        # that prints the total is taken at its word; otherwise the three
        # components are added by the calculator.
        total_fact = self.store.get("rwa_total", period, subject=self.subject)
        if total_fact is not None:
            citations.append(Citation.of(total_fact))
            rwa_total = self._aed(total_fact)
        else:
            found = self._require({key: period for key in RWA_KEYS.values()})
            citations += [Citation.of(found[key]) for key in RWA_KEYS.values()]
            rwa_total = RiskWeightedAssets(**{
                risk: self._aed(found[key]) for risk, key in RWA_KEYS.items()
            }).total

        room = {
            name: headroom(ratios[name], minimums[name], rwa_total)
            for name in ratios
        }
        binds, binding_room = binding_constraint(ratios, minimums)
        return HeadroomView(subject=self.subject, period=period, ratios=ratios,
                            room=room, binds=binds, binding_room=binding_room,
                            inputs=citations, tier1_derived=tier1_derived)

    def capital_change(self, opening_period: str, closing_period: str) -> ChangeView:
        """Split a ratio's move into the capital effect and the balance-sheet effect."""
        open_stack, open_rwa, open_cites = self._stack_and_rwa(opening_period)
        close_stack, close_rwa, close_cites = self._stack_and_rwa(closing_period)
        change = decompose_ratio_change(
            opening_capital=open_stack.total, opening_rwa=open_rwa.total,
            closing_capital=close_stack.total, closing_rwa=close_rwa.total,
        )
        return ChangeView(subject=self.subject, opening_period=opening_period,
                          closing_period=closing_period, change=change,
                          inputs=open_cites + close_cites)
