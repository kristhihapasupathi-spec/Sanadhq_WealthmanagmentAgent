"""The company profile: the headline lines of the accounts, year by year, each with its page.

An adviser opening a company wants one table first: revenue, profit, debt,
cash, equity and cash flow, for as many years as there are. This agent builds
that table from the evidence store under the same rules as every other agent.

**It selects and cites; it does not calculate.** Picking which read figure fills
a cell is selection. Every derived cell (free cash flow, total debt added up
from its parts, growth) comes out of `sanad.calc`, and is marked derived.

**A cell nobody has read is empty, and says so.** Missing is never zero. A
year with no figure for a line shows what was not read, so the gap can be
closed by reading a page rather than by guessing.

**Copies that disagree are not settled here.** When two documents print
different amounts for the same line and year, the cell shows both and goes to
a person, exactly as the store's conflict check does for every other answer.

**What does not fit the business is not shown as a number.** For a bank,
deposits are the product and capital is regulated, so debt, EBITDA, capital
spending and free cash flow are marked not applicable. Whether a subject is a
bank is decided by the evidence (regulatory capital figures read about it),
never by a list of names.

Years come from the filings. Five are shown where five were read; most
companies in evidence have two to four, and the table says which.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from sanad.agents.analyst import CASH_KEYS, DEBT_KEYS, DEBT_PARTS, OPERATING_INCOME_KEYS, Citation, MissingEvidence
from sanad.agents.evidence import SCALES, Fact, currency_of, disagreeing, normalised
from sanad.agents.health import (CAPEX, EBITDA, EQUITY_OWNERS, EQUITY_TOTAL, OPERATING_CASH, PROFIT,
                                 PROFIT_OWNERS, REVENUE, TOTAL_ASSETS, HealthAnalyst, HealthSheet)
from sanad.calc import health as calc
from sanad.calc.money import add, in_millions
from sanad.labels import figure, when

YEARS_SHOWN = 5

EPS = ("diluted_eps", "eps_diluted", "diluted_net_income_per_share", "basic_and_diluted_eps",
       "basic_eps", "eps_basic", "basic_net_income_per_share", "eps")
TOTAL_LIABILITIES = ("total_liabilities",)
EQUITY = EQUITY_OWNERS + ("total_stockholders_equity", "total_shareholders_equity") + EQUITY_TOTAL + ("equity",)
CASH = CASH_KEYS[1:] + ("cash_and_cash_equivalents_end_of_year", "cash_and_balances_with_central_banks")
DEPOSITS = ("customer_deposits",)
LENDING = ("gross_loans", "loans_and_advances", "loans_and_receivables",
           "islamic_financing_and_investing_assets_net", "net_financing_assets")

REPORTED, DERIVED, MISSING, NOT_APPLICABLE, DISPUTED = (
    "reported", "derived", "missing", "not applicable", "disputed")

_BANK_FIGURE = re.compile(r"cet1|^rwa_|risk_weighted|capital_adequacy")
BANK_SAYS = "not applicable to a bank: deposits are its product and its capital is regulated"


@dataclass(frozen=True)
class Line:
    id: str
    name: str
    kind: str                      # "flow" (a year's total), "balance" (at year end), "per_share"
    keys: Tuple[str, ...]
    bank: Optional[bool] = None    # True: banks only; False: not for banks; None: both
    note: str = ""


LINES: List[Line] = [
    Line("revenue", "Revenue", "flow", REVENUE, bank=False),
    Line("ebitda", "EBITDA", "flow", EBITDA, bank=False,
         note="as the company reports it; SANAD does not build an EBITDA"),
    Line("operating_income", "Operating income", "flow", OPERATING_INCOME_KEYS, bank=False),
    Line("net_income", "Net income", "flow", PROFIT + PROFIT_OWNERS),
    Line("eps", "Earnings per share", "per_share", EPS),
    Line("total_debt", "Total debt", "balance", DEBT_KEYS, bank=False),
    Line("short_term_debt", "Short-term borrowings", "balance", DEBT_PARTS[0], bank=False),
    Line("current_lt_debt", "Long-term debt due within a year", "balance", DEBT_PARTS[1], bank=False),
    Line("long_term_debt", "Long-term debt", "balance", DEBT_PARTS[2], bank=False),
    Line("cash", "Cash and cash equivalents", "balance", CASH),
    Line("total_assets", "Total assets", "balance", TOTAL_ASSETS),
    Line("total_liabilities", "Total liabilities", "balance", TOTAL_LIABILITIES),
    Line("equity", "Equity", "balance", EQUITY,
         note="shareholders' equity where read, otherwise total equity; the source names the line"),
    Line("deposits", "Customer deposits", "balance", DEPOSITS, bank=True),
    Line("lending", "Loans and financing", "balance", LENDING, bank=True),
    Line("operating_cash", "Operating cash flow", "flow", OPERATING_CASH),
    Line("capex", "Capital expenditure", "flow", CAPEX, bank=False,
         note="as printed: an outflow, usually shown negative"),
    Line("fcf", "Free cash flow", "flow", (), bank=False,
         note="operating cash flow − capital expenditure, calculated by SANAD"),
]
_BY_ID = {l.id: l for l in LINES}


@dataclass
class Cell:
    """One line in one year: its value, or why there is none."""

    line: str
    year: int
    status: str
    period: str = ""
    amount: Optional[Decimal] = None      # base units of its currency, or the per-share value
    unit: str = ""                         # "AED", "USD" for money; the fact's unit otherwise
    inputs: List[Citation] = field(default_factory=list)
    reason: str = ""

    @property
    def said(self) -> str:
        """The value as a reader sees it: money in millions, per-share as printed."""
        if self.amount is None:
            return ""
        if self.unit in ("AED", "USD") and _BY_ID[self.line].kind != "per_share":
            return f"{self.unit} {in_millions(self.amount):,} mn"
        return f"{self.unit} {self.amount}"

    @property
    def shown(self) -> Optional[Decimal]:
        """The number a reader sees, for the publish gate and for charts."""
        if self.amount is None:
            return None
        if self.unit in ("AED", "USD") and _BY_ID[self.line].kind != "per_share":
            return in_millions(self.amount)
        return self.amount


@dataclass
class Growth:
    line: str
    name: str
    first_year: int
    last_year: int
    cagr: Optional[Decimal]
    latest_yoy: Optional[Decimal]


@dataclass
class CompanyProfile:
    subject: str
    is_bank: bool
    currency: str
    years: List[int]
    lines: List[Line]
    cells: Dict[Tuple[str, int], Cell]
    sheets: Dict[int, Optional[HealthSheet]]
    growth: List[Growth]
    year_end: str

    def cell(self, line: str, year: int) -> Cell:
        return self.cells[(line, year)]

    def row(self, line: str) -> List[Cell]:
        return [self.cells[(line, y)] for y in self.years]

    @property
    def latest(self) -> int:
        return self.years[-1]

    @property
    def inputs(self) -> List[Citation]:
        seen, out = set(), []
        for c in self.cells.values():
            for i in c.inputs:
                ident = (i.key, i.period, i.doc, i.page)
                if ident not in seen:
                    seen.add(ident)
                    out.append(i)
        return out

    @property
    def disputes(self) -> List[Cell]:
        return [c for c in self.cells.values() if c.status == DISPUTED]

    @property
    def coverage(self) -> Tuple[int, int]:
        """(cells with a value, cells that apply)."""
        apply = [c for c in self.cells.values() if c.status != NOT_APPLICABLE]
        return sum(c.amount is not None for c in apply), len(apply)

    @property
    def derived_values(self) -> List[Decimal]:
        out = [c.shown for c in self.cells.values() if c.status == DERIVED and c.shown is not None]
        out += [g.cagr for g in self.growth if g.cagr is not None]
        out += [g.latest_yoy for g in self.growth if g.latest_yoy is not None]
        return out


class ProfileAnalyst(HealthAnalyst):
    """Builds the profile. Inherits the health checker's evidence selection, so
    the two can never pick different figures for the same line."""

    def __init__(self, store, subject: str) -> None:
        super().__init__(store, subject)
        self.store = store
        self.is_bank = any(_BANK_FIGURE.search(k) for k, _ in self._by)
        self.year_end_month = self._year_end_month()

    # -- which periods count as a year ------------------------------------
    def _year_end_month(self) -> Optional[str]:
        """The month this company's balance sheets are drawn up at, from the evidence.

        A half-year balance sheet is not a year end. The most common month among
        dated balance sheets is the year end; December wins a tie, because most
        filers here close in December.
        """
        months = Counter(p[8:10] for _, p in self._by if re.fullmatch(r"AT-\d{4}-\d{2}-\d{2}", p)
                         and not p.endswith("-01-01"))
        if not months:
            return None
        top = max(months.values())
        tied = [m for m, n in months.items() if n == top]
        return "12" if "12" in tied else sorted(tied)[0]

    def _year_end_periods(self, year: int) -> List[str]:
        dated = [p for p in self._year_ends(year)
                 if p.startswith("AT-") and (self.year_end_month is None or p[8:10] == self.year_end_month)]
        return dated + [f"FY{year}"]

    def _line_periods(self, line: Line, year: int) -> List[str]:
        return [f"FY{year}"] if line.kind in ("flow", "per_share") else self._year_end_periods(year)

    def years(self) -> List[int]:
        """Years with at least one headline line read, latest last."""
        keys = {k for l in LINES for k in l.keys}
        found = set()
        for k, p in self._by:
            if k not in keys:
                continue
            m = re.fullmatch(r"FY(\d{4})", p)
            if m:
                found.add(int(m.group(1)))
            m = re.fullmatch(r"AT-(\d{4})-(\d{2})-\d{2}", p)
            if m and not p.endswith("-01-01") and m.group(2) == self.year_end_month:
                found.add(int(m.group(1)))
        return sorted(found)[-YEARS_SHOWN:]

    # -- one cell ------------------------------------------------------------
    def _row_keys(self, line: Line, years: Sequence[int]) -> Tuple[str, ...]:
        """The line's names, with the one read for the most years first.

        Filings name a line differently from year to year (owners' equity one
        year, total equity the next). Preferring the name that covers most years
        keeps a row on one basis wherever the evidence allows; a cell that still
        had to use another name says so, and growth is never measured across two.
        """
        money = line.kind != "per_share"
        def covered(key):
            return sum(any(self._pick((key,), p, money=money) for p in self._line_periods(line, y))
                       for y in years)
        return tuple(sorted(line.keys, key=lambda k: -covered(k)))  # stable: keeps preference on ties

    def _line_fact(self, line: Line, year: int, keys: Sequence[str]) -> Tuple[Optional[Fact], List[Fact], str]:
        """The fact for this cell, every copy of it, and the period it was read for."""
        money = line.kind != "per_share"
        for period in self._line_periods(line, year):
            fact = self._pick(keys, period, money=money)
            if fact is not None:
                return fact, self._by.get((fact.key, period), []), period
        return None, [], self._line_periods(line, year)[0]

    def _line_cell(self, line: Line, year: int, keys: Sequence[str] = ()) -> Cell:
        if line.bank is False and self.is_bank:
            return Cell(line.id, year, NOT_APPLICABLE, reason=BANK_SAYS)
        if line.bank is True and not self.is_bank:
            return Cell(line.id, year, NOT_APPLICABLE, reason="shown for banks only")
        if line.id == "fcf":
            return self._free_cash_flow(year)
        fact, copies, period = self._line_fact(line, year, keys or line.keys)
        if fact is None:
            if line.id == "total_debt":
                return self._debt_total_from_parts(year)
            return Cell(line.id, year, MISSING, period=period,
                        reason=f"not read: {figure(line.keys[0])} ({when(period)})")
        if disagreeing(copies):
            values = "; ".join(f"{f.value:,} {f.unit} ({f.doc} p{f.page})" for f in copies)
            return Cell(line.id, year, DISPUTED, period=period,
                        inputs=[Citation.of(f) for f in copies],
                        reason=f"documents disagree ({values}); a person must decide which applies")
        unit, amount = self._cell_value(fact, line)
        main = (keys or line.keys)[0]
        return Cell(line.id, year, REPORTED, period=period, amount=amount, unit=unit,
                    inputs=[Citation.of(fact)],
                    reason="" if fact.key == main else f"a different line: {figure(fact.key)}")

    @staticmethod
    def _cell_value(fact: Fact, line: Line) -> Tuple[str, Decimal]:
        if line.kind == "per_share":
            return currency_of(fact.unit) or fact.unit, fact.value
        return normalised(fact)

    def _debt_total_from_parts(self, year: int) -> Cell:
        """Total debt added up from the parts a balance sheet prints instead of a total.

        Long-term debt is required: without it the parts are not the whole.
        """
        for period in self._year_end_periods(year):
            parts = [p for p in (self._pick(g, period) for g in DEBT_PARTS) if p]
            if any(p.key in DEBT_PARTS[2] for p in parts):
                if any(p.value < 0 for p in parts):
                    # "Less: current portion (5,017)" is a deduction inside a note,
                    # not a separate borrowing. Adding it would understate the debt.
                    return Cell("total_debt", year, MISSING, period=period,
                                inputs=[Citation.of(p) for p in parts],
                                reason="a part is printed as a deduction (negative), so the parts "
                                       "cannot safely be added; a person should check the debt note")
                currencies = {normalised(p)[0] for p in parts}
                if len(currencies) != 1:
                    break
                total = add(*(normalised(p)[1] for p in parts))
                return Cell("total_debt", year, DERIVED, period=period, amount=total,
                            unit=currencies.pop(), inputs=[Citation.of(p) for p in parts],
                            reason="added up from " + ", ".join(figure(p.key) for p in parts))
        period = self._year_end_periods(year)[0]
        return Cell("total_debt", year, MISSING, period=period,
                    reason=f"not read: total debt, or long-term debt and its parts ({when(period)})")

    def _free_cash_flow(self, year: int) -> Cell:
        fy = f"FY{year}"
        cash, capex = self._pick(OPERATING_CASH, fy), self._pick(CAPEX, fy)
        if cash is None or capex is None:
            gaps = [figure(k[0]) for k, f in ((OPERATING_CASH, cash), (CAPEX, capex)) if f is None]
            return Cell("fcf", year, MISSING, period=fy, reason=f"not read: {', '.join(gaps)} ({when(fy)})")
        (cur_a, a), (cur_b, b) = normalised(cash), normalised(capex)
        if cur_a != cur_b:
            return Cell("fcf", year, MISSING, period=fy,
                        reason=f"its figures are in different currencies ({cur_a}, {cur_b}); none is converted")
        return Cell("fcf", year, DERIVED, period=fy, amount=calc.free_cash_flow(a, b), unit=cur_a,
                    inputs=[Citation.of(cash), Citation.of(capex)],
                    reason="operating cash flow − capital expenditure")

    # -- growth ----------------------------------------------------------------
    def _growth_rates(self, cells: Dict[Tuple[str, int], Cell], years: List[int]) -> List[Growth]:
        out = []
        for lid in ("revenue", "net_income", "eps", "total_assets", "equity", "deposits"):
            row = [(y, cells[(lid, y)]) for y in years if cells[(lid, y)].amount is not None]
            if row:  # growth is measured only between cells read from the same line
                last_key = row[-1][1].inputs[0].key if row[-1][1].inputs else ""
                row = [(y, c) for y, c in row
                       if c.status == DERIVED or (c.inputs and c.inputs[0].key == last_key)]
            if len(row) < 2:
                continue
            (y0, c0), (y1, c1) = row[0], row[-1]
            (yp, cp) = row[-2]
            yoy = calc.growth(c1.amount, cp.amount) if y1 - yp == 1 else None
            out.append(Growth(lid, _BY_ID[lid].name, y0, y1,
                              calc.cagr(c0.amount, c1.amount, y1 - y0), yoy))
        return out

    # -- the profile -----------------------------------------------------------
    def profile(self) -> CompanyProfile:
        years = self.years()
        if not years:
            raise MissingEvidence(
                f"cannot build a profile for {self.subject}: no full-year income statement "
                f"or year-end balance sheet line has been read.")
        lines = [l for l in LINES if l.bank is None or l.bank == self.is_bank]
        cells = {}
        for l in LINES:
            keys = self._row_keys(l, years) if l.keys else ()
            for y in years:
                cells[(l.id, y)] = self._line_cell(l, y, keys)
        sheets: Dict[int, Optional[HealthSheet]] = {}
        for y in years:
            try:
                sheets[y] = self.sheet(y)
            except MissingEvidence:
                sheets[y] = None
        currencies = Counter(c.unit for c in cells.values() if c.unit in ("AED", "USD"))
        currency = currencies.most_common(1)[0][0] if currencies else ""
        month = self.year_end_month
        year_end = {None: "", "12": "31 December"}.get(month, f"month {month}")
        return CompanyProfile(subject=self.subject, is_bank=self.is_bank, currency=currency,
                              years=years, lines=lines, cells=cells, sheets=sheets,
                              growth=self._growth_rates(cells, years), year_end=year_end)


def company_profile(store, subject: str) -> CompanyProfile:
    """The profile for this subject, or `MissingEvidence` naming what to read."""
    return ProfileAnalyst(store, subject).profile()
