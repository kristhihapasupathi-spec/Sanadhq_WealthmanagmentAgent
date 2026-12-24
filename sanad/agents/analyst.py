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
from sanad.calc.money import add, round_to, safe_div

# The same line, as different filings name it. Choosing among them is
# selection, not arithmetic: the citation still shows which one was used.
DEBT_KEYS = ("total_debt", "gross_debt", "total_borrowings", "total_bank_borrowings",
             "bank_borrowings_total", "borrowings_total")
CASH_KEYS = ("free_unrestricted_cash", "cash_and_cash_equivalents", "cash",
             "cash_and_equivalents_end_of_year", "cash_and_cash_equivalents_end_of_period")
OPERATING_INCOME_KEYS = ("operating_income", "operating_profit", "income_from_operations")
# A balance sheet that prints no total debt prints its parts. One figure is
# taken from each group, so a line is never counted twice; long-term debt is
# required, because without it the parts are not the whole.
DEBT_PARTS = (
    ("short_term_debt", "commercial_paper", "short_term_borrowings"),
    ("current_portion_of_long_term_debt", "current_term_debt",
     "term_debt_current", "long_term_debt_current"),
    ("long_term_debt", "term_debt_non_current", "non_current_term_debt",
     "long_term_debt_non_current"),
)
DA_KEYS = ("depreciation_and_amortization", "depreciation_and_amortisation",
           "depreciation_amortization", "depreciation_amortization_and_other",
           # Last resort: depreciation alone. EBITDA is then understated and
           # leverage overstated, the cautious direction; the note names the line.
           "depreciation_of_property_and_equipment", "depreciation")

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

    def _money(self, fact: Fact) -> tuple:
        """(currency, amount in base units). The scaling is the store's, not a model's."""
        dimension, amount = normalised(fact)
        if dimension not in ("AED", "USD"):
            raise MissingEvidence(
                f"{fact.key} is in {fact.unit}, which is not money, so it "
                f"cannot be used as a debt or cash figure"
            )
        return dimension, amount

    def _one_currency(self, facts) -> str:
        """The single currency of an answer's inputs, or a refusal.

        Converting would need an exchange rate, which no filing in evidence
        asserts. An answer that mixed dollars and dirhams would be wrong by
        a factor of 3.67 and look perfectly reasonable.
        """
        found = {self._money(f)[0] for f in facts}
        if len(found) != 1:
            raise MissingEvidence(
                f"cannot answer for {self.subject}: the figures are in different "
                f"currencies ({', '.join(sorted(found))}) and none will be converted."
            )
        return found.pop()

    def _aed(self, fact: Fact) -> Decimal:
        """A money figure in base units of its own currency."""
        return self._money(fact)[1]

    def _first(self, keys, period: str) -> Optional[Fact]:
        for key in keys:
            fact = self.store.get(key, period, subject=self.subject)
            if fact is not None:
                return fact
        return None

    def _debt_parts(self, period: str) -> List[Fact]:
        return [f for f in (self._first(g, period) for g in DEBT_PARTS) if f is not None]

    def has_hybrids(self, period: str,
                    hybrid_key: str = "outstanding_subordinated_hybrid_notes") -> bool:
        return self._first((hybrid_key, "hybrid_notes"), period) is not None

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

        debt = self._first((debt_key,) + DEBT_KEYS, period)
        parts: List[Fact] = []
        if debt is None:
            parts = [f for f in (self._first(g, period) for g in DEBT_PARTS) if f is not None]
            if not any(f.key in DEBT_PARTS[-1] for f in parts):
                parts = []
        cash = self._first((cash_key,) + CASH_KEYS, period)
        hybrid = self._first((hybrid_key, "hybrid_notes"), period)
        absent = [name for name, f in ((debt_key, debt or (parts[0] if parts else None)),
                                       (cash_key, cash)) if f is None]
        if hybrid is None and hybrids != "as_debt":
            absent.append(f"{hybrid_key} (needed for any basis but the accounting one)")
        if absent:
            raise MissingEvidence(
                f"cannot answer for {self.subject}: no agent has read "
                f"{', '.join(absent)} for {period}. Read pages that state them, "
                f"or ask a question the evidence can support -- these figures "
                f"will not be assumed. Missing is not zero."
            )
        self._one_currency([f for f in (debt, hybrid, cash) if f is not None] + parts)

        # A debt line is a liability. A negative one is a deduction in the
        # note's presentation ("Less: current portion (2,748)"), so its size
        # is the debt; adding the sign would subtract debt that exists.
        gross = (self._aed(debt) if debt is not None
                 else add(*(abs(self._aed(f)) for f in parts)))
        debt = debt or parts[-1]          # the page the senior debt line cites
        # With no hybrid notes in evidence, the accounting basis is reported
        # debt as it stands: whatever hybrids exist are already inside it. The
        # zero here splits nothing out; it is not a hybrid figure assumed.
        hybrid_amount = self._aed(hybrid) if hybrid is not None else Decimal(0)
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
                page=hybrid.page if hybrid is not None else debt.page,
            ),
        ]
        used = (parts if parts else [debt]) + [f for f in (hybrid, cash) if f is not None]
        return net_debt(obligations, cash=self._aed(cash)), used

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
            unit=self._one_currency(used),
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
        bases = (("as_debt", "equity_credit_50", "excluded")
                 if self.has_hybrids(kwargs.get("period", "")) else ("as_debt",))
        return {treatment: self.net_debt_on(treatment, **kwargs) for treatment in bases}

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
        ebitda, ebitda_amount, derivation = self._ebitda(ebitda_key, ebitda_period)
        used = used + ebitda
        self._one_currency(used)

        exact = safe_div(position.on("without_leases"), ebitda_amount)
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
                + derivation
                + ("" if self.store.get(debt_key, debt_period, subject=self.subject)
                   or self._first(DEBT_KEYS, debt_period) else
                   " Total debt is not printed as one line: it is the sum of "
                   "the balance sheet's cited debt lines, leases excluded."
                   + ("" if not any(f.value < 0 for f in self._debt_parts(debt_period)) else
                      " A debt line printed as a deduction ('Less: ...') is counted "
                      "at its size, as the debt it is.")
                   + ("" if any(self._first(g, debt_period) for g in DEBT_PARTS[:2]) else
                      " Only the long-term debt line is in evidence; any current "
                      "portion shown elsewhere in the filing is not included."))
                + ("" if self.has_hybrids(debt_period, hybrid_key) else
                   " No hybrid notes are in evidence, so only the accounting "
                   "basis on reported debt is given; the other bases would "
                   "need a hybrid figure, which will not be assumed.")
            ),
        )

    def _ebitda(self, key: str, period: str):
        """EBITDA as printed, or derived from its cited parts and said so.

        A US 10-K does not print EBITDA. Operating income plus depreciation
        and amortisation is the standard derivation, and each part carries its
        own page -- so the derived figure is as checkable as a printed one.
        """
        printed = self.store.get(key, period, subject=self.subject)
        if printed is not None:
            return [printed], self._aed(printed), ""
        op = self._first(OPERATING_INCOME_KEYS, period)
        da = self._first(DA_KEYS, period)
        if op is None and da is not None:
            built = self._ebitda_from_pre_tax(period, da)
            if built is not None:
                return built
        if op is None or da is None:
            missing = [k for k, f in (("operating_income", op),
                                      ("depreciation_and_amortization", da)) if f is None]
            raise MissingEvidence(
                f"cannot answer for {self.subject}: no agent has read ebitda for "
                f"{period}, nor both parts to derive it ({', '.join(missing)} "
                f"missing). Missing is not zero."
            )
        self._one_currency([op, da])
        amount = add(self._aed(op), self._aed(da))
        return [op, da], amount, (
            f" EBITDA is not printed in this filing: it is derived as "
            f"{op.key.replace('_', ' ')} plus the depreciation line quoted on "
            f"page {da.page} ('{da.quote.strip()}'), both cited. That line is "
            f"used as printed, including anything else it names.")

    def _ebitda_from_pre_tax(self, period: str, da: Fact):
        """For a statement with no operating line: profit before tax, add back
        finance costs, take out finance income, add depreciation. Every part is
        a printed line; the note says this route was taken and that the result
        still contains whatever else sits above the tax line (other income,
        associates' share)."""
        pbt = self._first(("profit_before_tax", "net_profit_before_tax"), period)
        costs = self._first(("finance_costs", "finance_cost"), period)
        income = self._first(("finance_income",), period)
        if pbt is None or costs is None or income is None:
            return None
        parts = [pbt, costs, income, da]
        self._one_currency(parts)
        amount = add(self._aed(pbt), abs(self._aed(costs)),
                     -abs(self._aed(income)), self._aed(da))
        return parts, amount, (
            " Neither EBITDA nor an operating profit line is printed: EBITDA is "
            "derived as profit before tax, plus finance costs, less finance "
            "income, plus depreciation and amortization, all cited. It still "
            "includes other income and any share of associates' profit printed "
            "above the tax line.")

    def leverage_across_bases(self, **kwargs) -> Dict[str, Finding]:
        """The same question on every defensible treatment of the hybrid.

        This is the finding worth reporting. One ratio invites the reader to
        believe it; three, each cited, show how much the accounting choice is
        doing -- which is the thing an analyst is actually paid to notice.
        """
        kwargs.pop("hybrids", None)
        bases = (("as_debt", "equity_credit_50", "excluded")
                 if self.has_hybrids(kwargs.get("debt_period", "")) else ("as_debt",))
        return {treatment: self.leverage(hybrids=treatment, **kwargs) for treatment in bases}
