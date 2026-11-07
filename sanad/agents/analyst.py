"""The join: cited evidence in, a calculated answer out, pages attached.

For most of this project the two halves did not touch. Agents verified facts
into a store; `fin.calc` did arithmetic on invented fixtures. This module is
the bridge, and it has one job beyond plumbing: an answer must carry the page
of every figure it rests on, so a reader can check it without trusting
anything -- not the model, not the store, not this code.

Three rules, each guarding a way the bridge could quietly lie.

**It may not invent an input.** A missing figure raises `MissingEvidence`,
naming what is missing. Substituting zero would turn absent evidence into a
confident answer, which is the most dangerous thing this system could do.
"Missing is not zero" is already the rule inside the calculator; it has to
hold at the boundary too, or the boundary is where it leaks.

**It does no arithmetic of its own.** Every number comes out of `fin.calc`.
This module selects figures and labels results. If it computed, there would be
two implementations of leverage and one of them would be wrong.

**It records which basis it used.** Aldar's AED 5.5bn of subordinated hybrid
notes are, on the company's own record, 100% debt for accounting and worth 50%
equity credit to the rating agencies. The leverage ratio therefore has three
defensible values, and the choice between them moves the answer by more than
the answer itself. A ratio quoted without its basis is not a number, it is a
rumour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional

from sanad.agents.evidence import Fact, normalised
from sanad.calc.debt import DebtKind, Obligation, net_debt
from sanad.calc.money import round_to, safe_div

# How a hybrid instrument may be treated, and what each choice means. Spelled
# out rather than passed as a flag, because the choice is the finding.
HYBRID_LABELS: Dict[str, str] = {
    "as_debt": "accounting basis",
    "equity_credit_50": "rating-agency basis",
    "excluded": "subordinated basis",
}

HYBRID_TREATMENTS: Dict[str, str] = {
    "as_debt": (
        "accounting basis: the hybrid notes counted in full as debt, which is "
        "how they are classified in the financial statements"
    ),
    "equity_credit_50": (
        "rating-agency basis: half the hybrid notes treated as equity, the "
        "equity credit the company states the agencies give them"
    ),
    "excluded": (
        "subordinated basis: the hybrid notes excluded from debt entirely, the "
        "treatment the company itself uses for its average-maturity figure"
    ),
}

# A perpetual instrument needs a far-future stand-in date only where the
# calculator demands a maturity; where it is treated as capital it is marked
# perpetual and the calculator keeps it out of dated debt itself.
_SENTINEL_MATURITY = None


class MissingEvidence(Exception):
    """Raised when an answer would need a figure nobody has read."""


@dataclass(frozen=True)
class Citation:
    """A figure, and where a human can go to check it."""

    key: str
    value: Decimal
    unit: str
    period: str
    doc: str
    page: int
    quote: str

    @property
    def ref(self) -> str:
        return f"{self.doc} page {self.page}"

    @classmethod
    def of(cls, fact: Fact) -> "Citation":
        return cls(
            key=fact.key, value=fact.value, unit=fact.unit, period=fact.period,
            doc=fact.doc, page=fact.page, quote=fact.quote,
        )


@dataclass
class Finding:
    """An answer, its basis, and the page of every figure beneath it."""

    question: str
    value: Optional[Decimal]
    unit: str
    basis: str
    inputs: List[Citation] = field(default_factory=list)
    derived: bool = True
    reported: Optional[Decimal] = None
    agrees: Optional[bool] = None
    note: str = ""
    label: str = ""

    @property
    def derived_values(self) -> List[Decimal]:
        """The figures this finding calculated, for the publish gate.

        A derived figure is in no filing, so the gate would block a claim that
        quotes it. Handing the gate this list is how a calculated number
        travels with its provenance instead of looking like an invention.
        """
        return [] if self.value is None else [self.value]

    def sentence(self) -> str:
        """The claim as a human would have to write it: answer, basis, pages."""
        if self.value is None:
            return f"{self.question}: cannot be answered. {self.note}"

        numbers = sorted({c.page for c in self.inputs})
        pages = ("page " if len(numbers) == 1 else "pages ") + ", ".join(
            str(n) for n in numbers
        )
        docs = sorted({c.doc for c in self.inputs})
        where = f"{docs[0]} {pages}" if len(docs) == 1 else ", ".join(
            f"{d} {pages}" for d in docs
        )
        said = (
            f"{self.question} is {self.value}x on the "
            f"{self.label or self.basis}, derived from "
            f"{len(self.inputs)} cited figures ({where})"
        )
        if self.reported is not None:
            verdict = "matching" if self.agrees else "NOT matching"
            said += f", {verdict} the {self.reported}x the company publishes"
        return said + "."


class Analyst:
    """Answers a question from the store, through the calculator, with pages."""

    def __init__(self, store, subject: str) -> None:
        self.store = store
        self.subject = subject

    # -- evidence ----------------------------------------------------------
    def cite(self, key: str, period: str) -> Fact:
        """Fetch a figure, or refuse to answer at all."""
        fact = self.store.get(key, period, subject=self.subject)
        if fact is None:
            raise MissingEvidence(
                f"cannot answer for {self.subject}: no agent has read "
                f"{key} for {period}. Read a page that states it, or ask a "
                f"question the evidence can support -- this figure will not be "
                f"assumed."
            )
        return fact

    def _aed(self, fact: Fact) -> Decimal:
        """A money figure in base units. The scaling is the store's, not a model's."""
        dimension, amount = normalised(fact)
        if dimension != "AED":
            raise MissingEvidence(
                f"{fact.key} is in {fact.unit}, which is not money, so it "
                f"cannot be used as a debt or cash figure"
            )
        return amount

    def _require(self, wanted: Dict[str, str]) -> Dict[str, Fact]:
        """Fetch every figure an answer needs, or refuse naming all the gaps.

        Refusing one at a time makes the caller discover the requirements by
        trial and error. Listing them together is the difference between a
        usable refusal and an annoying one.
        """
        found = {
            key: self.store.get(key, period, subject=self.subject)
            for key, period in wanted.items()
        }
        absent = [f"{k} ({p})" for k, p in wanted.items() if found[k] is None]
        if absent:
            raise MissingEvidence(
                f"cannot answer for {self.subject}: no agent has read "
                f"{', '.join(absent)}. Read pages that state them, or ask a "
                f"question the evidence can support -- these figures will not "
                f"be assumed. Missing is not zero."
            )
        return found

    def _position(
        self,
        hybrids: str,
        period: str,
        debt_key: str,
        hybrid_key: str,
        cash_key: str,
    ):
        """The net debt position on one hybrid basis, plus the facts used.

        One implementation. The ratio and the money answer must not be able to
        disagree, which they would if each did its own subtraction.
        """
        if hybrids not in HYBRID_TREATMENTS:
            raise ValueError(
                f"unknown hybrid treatment {hybrids!r}. Choose one of "
                f"{', '.join(sorted(HYBRID_TREATMENTS))} -- the treatment is "
                f"part of the answer and will not be guessed."
            )

        found = self._require({
            debt_key: period, hybrid_key: period, cash_key: period
        })
        debt, hybrid, cash = found[debt_key], found[hybrid_key], found[cash_key]

        gross = self._aed(debt)
        hybrid_amount = self._aed(hybrid)
        # The hybrid sits inside the reported gross debt figure, so each basis
        # is expressed as how much of it to take back out.
        removed = {
            "as_debt": Decimal(0),
            "equity_credit_50": hybrid_amount / 2,
            "excluded": hybrid_amount,
        }[hybrids]

        # The calculator does the arithmetic. Two obligations: the senior debt
        # that always counts, and the part of the hybrid this basis keeps.
        obligations = [
            Obligation(
                name="debt excluding the hybrid notes",
                amount=gross - hybrid_amount,
                kind=DebtKind.BANK_LOAN,
                perpetual=True,          # no maturity is in evidence
                maturity=_SENTINEL_MATURITY,
                page=debt.page,
            ),
            Obligation(
                name="hybrid notes counted on this basis",
                amount=hybrid_amount - removed,
                kind=DebtKind.BANK_LOAN,
                perpetual=True,
                maturity=_SENTINEL_MATURITY,
                page=hybrid.page,
            ),
        ]
        return net_debt(obligations, cash=self._aed(cash)), [debt, hybrid, cash]

    # -- the answer --------------------------------------------------------
    def net_debt_on(
        self,
        hybrids: str,
        period: str,
        cash_key: str = "free_unrestricted_cash",
        debt_key: str = "total_debt",
        hybrid_key: str = "outstanding_subordinated_hybrid_notes",
    ) -> Finding:
        """Net debt in dirhams, on a stated treatment of the hybrid notes.

        A page can state debt, hybrids and cash without stating EBITDA.
        Refusing to answer at all would be wrong: net debt on each basis is the
        figure a creditor cares about, and it stands without a ratio.
        """
        position, used = self._position(hybrids, period, debt_key, hybrid_key,
                                        cash_key)
        return Finding(
            question=f"{self.subject} net debt",
            value=position.on("without_leases"),
            unit="AED",
            basis=HYBRID_TREATMENTS[hybrids],
            label=HYBRID_LABELS[hybrids],
            inputs=[Citation.of(f) for f in used],
            derived=True,
            note=(
                "Derived from the cited figures; no filing prints net debt on "
                "every basis, and it is not presented as something one did."
            ),
        )

    def net_debt_across_bases(self, **kwargs) -> Dict[str, Finding]:
        """Net debt as a creditor, a rating agency and the company each see it."""
        kwargs.pop("hybrids", None)
        return {
            treatment: self.net_debt_on(treatment, **kwargs)
            for treatment in ("as_debt", "equity_credit_50", "excluded")
        }

    def leverage(
        self,
        debt_period: str,
        ebitda_period: str,
        hybrids: str = "as_debt",
        cash_key: str = "free_unrestricted_cash",
        debt_key: str = "total_debt",
        hybrid_key: str = "outstanding_subordinated_hybrid_notes",
        ebitda_key: str = "ebitda",
        reported_key: Optional[str] = None,
        tolerance: Decimal = Decimal("0.05"),
    ) -> Finding:
        """Net debt to EBITDA, on a stated treatment of the hybrid notes."""
        if hybrids not in HYBRID_TREATMENTS:
            raise ValueError(
                f"unknown hybrid treatment {hybrids!r}. Choose one of "
                f"{', '.join(sorted(HYBRID_TREATMENTS))} -- the treatment is "
                f"part of the answer and will not be guessed."
            )

        position, used = self._position(hybrids, debt_period, debt_key,
                                       hybrid_key, cash_key)
        ebitda = self._require({ebitda_key: ebitda_period})[ebitda_key]
        used = used + [ebitda]

        exact = safe_div(position.on("without_leases"), self._aed(ebitda))
        # A leverage multiple carried to 28 decimal places is false precision:
        # the inputs are printed to four significant figures at best. Rounding
        # for presentation stays in the calculator, where the arithmetic lives.
        ratio = None if exact is None else round_to(exact, 2)

        reported, agrees = None, None
        if reported_key:
            published = self.store.get(reported_key, ebitda_period,
                                       subject=self.subject)
            if published is not None:
                used.append(published)
                reported = published.value
                if ratio is not None:
                    agrees = abs(ratio - reported) <= tolerance

        return Finding(
            question=f"{self.subject} net debt to EBITDA",
            value=ratio,
            unit="TIMES",
            basis=HYBRID_TREATMENTS[hybrids],
            label=HYBRID_LABELS[hybrids],
            inputs=[Citation.of(f) for f in used],
            derived=True,
            reported=reported,
            agrees=agrees,
            note=(
                "No filing prints this ratio on every basis; the figure is "
                "derived from the cited inputs and is not presented as "
                "something a filing stated."
            ),
        )

    def leverage_across_bases(self, **kwargs) -> Dict[str, Finding]:
        """The same question on every defensible treatment of the hybrid.

        This is the finding worth reporting. One ratio invites the reader to
        believe it; three, each cited, show how much the accounting choice is
        doing -- which is the thing an analyst is actually paid to notice.
        """
        kwargs.pop("hybrids", None)
        return {
            treatment: self.leverage(hybrids=treatment, **kwargs)
            for treatment in ("as_debt", "equity_credit_50", "excluded")
        }
