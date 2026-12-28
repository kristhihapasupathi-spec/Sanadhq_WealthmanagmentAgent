"""The Business Health Checker: the standard ratio sheet, from cited figures.

An adviser looking at a company checks the same handful of ratios first:
growth, margins, liquidity, gearing, returns, cash. This agent answers that
sheet from the evidence store, with three rules that come from the rest of
SANAD.

**It selects and cites; it does not calculate.** Every formula lives in
`sanad.calc.health`. This module picks which read figures go in, checks they
are in one currency, and attaches the page of each.

**A ratio it cannot support is reported, not guessed.** Each line of the sheet
is either calculated, missing (naming the figures nobody has read), or not
applicable. A missing figure is never zero, and a partial sheet says which
lines it could not fill.

**A ratio that does not fit the business is not applied.** Current ratio,
gearing, EBITDA and free cash flow describe a company that borrows to operate.
For a bank, deposits are the product and capital is regulated, so those lines
would print numbers with no meaning. Whether a subject is a bank is decided by
the evidence -- regulatory capital figures have been read about it -- never by
a list of names.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from sanad.agents.analyst import DEBT_KEYS, DEBT_PARTS, Citation, MissingEvidence
from sanad.agents.evidence import SCALES, Fact, normalised
from sanad.calc import health as calc
from sanad.calc.money import round_to
from sanad.labels import figure, when

# The same line, as different filings name it. Order is preference.
REVENUE = ("revenue", "revenues", "total_revenue", "total_net_sales")
PROFIT = ("net_income", "profit_for_the_year", "net_profit_after_tax",
          "net_profit_total", "net_profit")
PROFIT_OWNERS = ("net_profit_attributable_to_equity_holders",
                 "net_profit_attributable_to_owners", "profit_attributable_to_owners",
                 "profit_attributable_to_owners_of_bank",
                 "net_income_attributable_to_shareholders")
EQUITY_OWNERS = ("equity_attributable_to_owners", "equity_attributable_to_shareholders",
                 "equity_attributable_to_equity_holders", "total_shareholders_equity")
EQUITY_TOTAL = ("total_equity",)
EBITDA = ("ebitda", "adjusted_ebitda")
CURRENT_ASSETS = ("total_current_assets",)
CURRENT_LIABILITIES = ("total_current_liabilities",)
TOTAL_ASSETS = ("total_assets",)
OPERATING_CASH = ("net_cash_from_operating_activities",
                  "net_cash_provided_by_operating_activities",
                  "net_cash_from_operations", "net_cash_flows_from_operating_activities",
                  "cash_generated_by_operating_activities", "cash_from_operations")
CAPEX = ("capital_expenditure", "purchases_of_property_and_equipment",
         "purchase_of_property_plant_and_equipment",
         "purchases_of_property_equipment_and_intangible_assets",
         "additions_to_property_and_equipment", "payments_for_property_plant_and_equipment",
         "acquisition_of_property_and_equipment")

# A margin the company prints itself, keyed by the EBITDA line it rests on.
REPORTED_EBITDA_MARGIN = {"ebitda": "ebitda_margin",
                          "adjusted_ebitda": "adjusted_ebitda_margin"}
REPORTED_NET_MARGIN = "net_profit_margin"
# Our margin and the company's may differ by rounding and by which profit line
# each uses; a gap wider than this is worth a person's attention.
AGREEMENT_POINTS = Decimal("0.5")

# Regulatory capital lines. Their presence is what makes a subject a bank here.
_BANK_FIGURE = re.compile(r"cet1|^rwa_|risk_weighted|capital_adequacy")

BANK_SAYS = ("does not apply to a bank: deposits are a bank's product, not its "
             "borrowings, so this ratio has no meaning there")

CALCULATED, MISSING, NOT_APPLICABLE, UNKNOWN = (
    "calculated", "missing", "not applicable", "unknown")


@dataclass
class Ratio:
    """One line of the sheet: its value, or why there is none."""

    id: str
    name: str
    formula: str
    unit: str                      # "%", "x", or a money label such as "USD mn"
    status: str = MISSING
    value: Optional[Decimal] = None
    inputs: List[Citation] = field(default_factory=list)
    missing: List[Tuple[str, str]] = field(default_factory=list)
    reason: str = ""
    basis: str = ""
    reported: Optional[Decimal] = None
    agrees: Optional[bool] = None

    @property
    def said(self) -> str:
        """The value as a reader sees it, exactly as the gate is told it."""
        if self.value is None:
            return ""
        if self.unit == "%":
            return f"{self.value}%"
        if self.unit == "x":
            return f"{self.value}x"
        return f"{self.unit.split()[0]} {self.value:,} {self.unit.split()[1]}"


@dataclass
class HealthSheet:
    """The ratio sheet for one company and one financial year."""

    subject: str
    year: str
    is_bank: bool
    rows: List[Ratio]

    @property
    def calculated(self) -> List[Ratio]:
        return [r for r in self.rows if r.status == CALCULATED]

    @property
    def inputs(self) -> List[Citation]:
        seen, out = set(), []
        for r in self.calculated:
            for c in r.inputs:
                ident = (c.key, c.period, c.doc, c.page)
                if ident not in seen:
                    seen.add(ident)
                    out.append(c)
        return out

    @property
    def derived_values(self) -> List[Decimal]:
        return [r.value for r in self.calculated]

    @property
    def caveats(self) -> List[Tuple[str, str, str]]:
        """Weak points the Fact Checker should raise, as (kind, title, detail)."""
        out = []
        gaps = [r for r in self.rows if r.status in (MISSING, UNKNOWN)]
        if gaps:
            out.append(("incomplete", "Some ratios could not be calculated",
                        f"{len(gaps)} of {len(self.rows)} lines have no value: "
                        + "; ".join(f"{r.name} ({r.reason})" for r in gaps)
                        + ". They are left blank, not estimated."))
        for r in self.calculated:
            if r.agrees is False:
                out.append(("disagrees", f"Its {r.name} differs from the company's own",
                            f"SANAD calculates {r.said}; the company prints "
                            f"{r.reported}%. The two may use different profit lines, "
                            f"so a person should check which applies."))
        return out

    def sentence(self) -> str:
        parts = []
        for r in self.calculated:
            said = f"{r.name} {r.said}"
            if r.basis:
                said += f" ({r.basis})"
            parts.append(said)
        text = (f"{self.subject.upper()} business health for {self.year}, from "
                f"{len(self.inputs)} cited figures: " + "; ".join(parts) + ".")
        blank = [r.name for r in self.rows if r.status in (MISSING, UNKNOWN)]
        if blank:
            text += (" Not calculated, because figures are not read or not reported: "
                     + ", ".join(blank) + ".")
        if self.is_bank:
            text += " Ratios that do not apply to a bank are left out."
        return text


class HealthAnalyst:
    """Builds the sheet from one subject's evidence."""

    def __init__(self, store, subject: str) -> None:
        self.subject = subject
        self._by: Dict[Tuple[str, str], List[Fact]] = {}
        for f in store.all():
            if f.subject == subject:
                self._by.setdefault((f.key, f.period), []).append(f)
        self.is_bank = any(_BANK_FIGURE.search(k) for k, _ in self._by)

    # -- evidence ----------------------------------------------------------
    def _pick(self, keys: Sequence[str], period: str, money: bool = True) -> Optional[Fact]:
        """The first key that was read for this period, at its most precise.

        A figure read twice, once as 25,187 AED mn and once as 25.2 AED bn, is
        the same figure; the finer print is used so rounding does not move a
        ratio.
        """
        for key in keys:
            found = self._by.get((key, period), [])
            if money:
                found = [f for f in found if normalised(f)[0] in ("AED", "USD")]
            if found:
                return min(found, key=lambda f: SCALES.get(f.unit.strip().upper(), Decimal(1)))
        return None

    def _year(self) -> Optional[int]:
        years = [int(p[2:]) for k, p in self._by
                 if re.fullmatch(r"FY\d{4}", p) and k in REVENUE + PROFIT + PROFIT_OWNERS]
        return max(years) if years else None

    def _latest_year(self) -> Optional[int]:
        """The latest completed year in evidence, to name what is missing.

        Only a fiscal-year label or a 31 December balance sheet marks a year as
        finished. A nine-month report for this year does not, and asking for a
        full year that has not ended would send the reader to a page that
        cannot answer.
        """
        years = [int(m.group(1) or m.group(2)) for _, p in self._by
                 for m in [re.fullmatch(r"FY(\d{4})|AT-(\d{4})-12-31", p)] if m]
        return max(years) if years else None

    def _year_ends(self, year: int) -> List[str]:
        """Labels a balance sheet at the end of this financial year may carry.

        Readers record a year-end balance sheet by its date (`AT-2025-12-31`,
        or `AT-2026-01-25` for a January year end) or by its fiscal year
        (`FY2025`). An `AT-YYYY-01-01` opening balance is the previous year's
        close and is never used as this year's.
        """
        dated = sorted({p for _, p in self._by
                        if p.startswith(f"AT-{year}-") and not p.endswith("-01-01")},
                       reverse=True)
        return dated + [f"FY{year}"]

    def _balance(self, keys, year) -> Optional[Fact]:
        for period in self._year_ends(year):
            fact = self._pick(keys, period)
            if fact is not None:
                return fact
        return None

    def _balance_pair(self, a_keys, b_keys, year) -> Tuple[Optional[Fact], Optional[Fact]]:
        """Two balance-sheet lines at the same date, or the first date with either."""
        first = (None, None)
        for period in self._year_ends(year):
            a, b = self._pick(a_keys, period), self._pick(b_keys, period)
            if a is not None and b is not None:
                return a, b
            if first == (None, None) and (a or b):
                first = (a, b)
        return first

    def _end_label(self, year: int) -> str:
        return self._year_ends(year)[0]

    # -- one line ------------------------------------------------------------
    def _settle(self, row: Ratio, facts: Sequence[Fact], value, basis: str = "") -> Ratio:
        currencies = {normalised(f)[0] for f in facts}
        if len(currencies) > 1:
            row.status, row.reason = UNKNOWN, (
                f"its figures are in different currencies ({', '.join(sorted(currencies))}) "
                f"and none will be converted")
            return row
        if value is None:
            row.status, row.reason = UNKNOWN, "the result would have no meaning (zero or negative base)"
            return row
        row.status, row.value, row.basis = CALCULATED, value, basis
        row.inputs = [Citation.of(f) for f in facts]
        return row

    def _lack(self, row: Ratio, wanted: Sequence[Tuple[Sequence[str], str, Optional[Fact]]]) -> Ratio:
        row.status = MISSING
        row.missing = [(keys[0], period) for keys, period, fact in wanted if fact is None]
        dates: Dict[str, List[str]] = {}
        for key, period in row.missing:
            dates.setdefault(key, []).append(when(period))
        row.reason = "not read: " + ", ".join(
            f"{figure(k)} ({', '.join(d)})" for k, d in dates.items())
        return row

    @staticmethod
    def _base(fact: Fact) -> Decimal:
        return normalised(fact)[1]

    # -- the sheet -----------------------------------------------------------
    def sheet(self, year: Optional[int] = None) -> HealthSheet:
        """The sheet for `year`, or for the latest full year in evidence."""
        year = year or self._year()
        if year is None:
            wanted = ["net_income"] if self.is_bank else ["total_revenue", "net_income"]
            latest = self._latest_year()
            if latest is None:
                raise MissingEvidence(
                    f"cannot answer for {self.subject}: no revenue or net profit for a "
                    f"full financial year has been read, and every ratio on the sheet "
                    f"starts from one. Read the annual income statement first -- "
                    f"nothing will be assumed.")
            listed = ", ".join(f"{k} (FY{latest})" for k in wanted)
            raise MissingEvidence(
                f"cannot answer for {self.subject}: no agent has read {listed}. Every "
                f"ratio on the sheet starts from a full year's results; a part-year "
                f"figure will not be scaled up to one. Missing is not zero.")
        fy, prior, end = f"FY{year}", f"FY{year - 1}", self._end_label(year)
        prior_end = self._end_label(year - 1)

        rows = [
            self._growth(fy, prior),
            self._net_margin(fy),
            self._ebitda_margin(fy),
            self._current(year, end),
            self._gearing(year, end),
            self._roe(year, fy, end, prior_end),
            self._roa(year, fy, end, prior_end),
            self._fcf(fy),
        ]
        if self.is_bank:
            for r in rows:
                if r.id not in ("return-on-equity", "return-on-assets"):
                    r.status, r.value, r.inputs, r.missing = NOT_APPLICABLE, None, [], []
                    r.reason = BANK_SAYS
        sheet = HealthSheet(subject=self.subject, year=fy, is_bank=self.is_bank, rows=rows)
        if not sheet.calculated:
            needed = [m for r in rows for m in r.missing]
            listed = ", ".join(f"{k} ({p})" for k, p in dict.fromkeys(needed)) or "the figures these ratios need"
            raise MissingEvidence(
                f"cannot answer for {self.subject}: no agent has read {listed}. Read "
                f"pages that state them, or ask a question the evidence can support -- "
                f"these figures will not be assumed. Missing is not zero.")
        return sheet

    def _growth(self, fy, prior) -> Ratio:
        row = Ratio("revenue-growth", "revenue growth",
                    "(current revenue − previous revenue) / previous revenue", "%")
        now, before = self._pick(REVENUE, fy), self._pick(REVENUE, prior)
        if now is None or before is None:
            return self._lack(row, [(REVENUE, fy, now), (REVENUE, prior, before)])
        return self._settle(row, [now, before],
                            calc.revenue_growth(self._base(now), self._base(before)))

    def _net_margin(self, fy) -> Ratio:
        row = Ratio("net-profit-margin", "net profit margin", "net profit / revenue × 100", "%")
        profit = self._pick(PROFIT, fy) or self._pick(PROFIT_OWNERS, fy)
        revenue = self._pick(REVENUE, fy)
        if profit is None or revenue is None:
            return self._lack(row, [(PROFIT, fy, profit), (REVENUE, fy, revenue)])
        self._settle(row, [profit, revenue],
                     calc.margin(self._base(profit), self._base(revenue)))
        return self._check_reported(row, REPORTED_NET_MARGIN, fy)

    def _ebitda_margin(self, fy) -> Ratio:
        row = Ratio("ebitda-margin", "EBITDA margin", "EBITDA / revenue × 100", "%")
        ebitda, revenue = self._pick(EBITDA, fy), self._pick(REVENUE, fy)
        if ebitda is None or revenue is None:
            self._lack(row, [(EBITDA, fy, ebitda), (REVENUE, fy, revenue)])
            if ebitda is None:
                row.reason = ("the company reports no EBITDA, and SANAD does not build "
                              "one: each company defines it differently")
            return row
        basis = "adjusted EBITDA, as the company defines it" if ebitda.key == "adjusted_ebitda" else ""
        self._settle(row, [ebitda, revenue],
                     calc.margin(self._base(ebitda), self._base(revenue)), basis)
        return self._check_reported(row, REPORTED_EBITDA_MARGIN.get(ebitda.key, ""), fy)

    def _current(self, year, end) -> Ratio:
        row = Ratio("current-ratio", "current ratio", "current assets / current liabilities", "x")
        assets, liabilities = self._balance_pair(CURRENT_ASSETS, CURRENT_LIABILITIES, year)
        if assets is None or liabilities is None:
            return self._lack(row, [(CURRENT_ASSETS, end, assets),
                                    (CURRENT_LIABILITIES, end, liabilities)])
        return self._settle(row, [assets, liabilities],
                            calc.current_ratio(self._base(assets), self._base(liabilities)))

    def _gearing(self, year, end) -> Ratio:
        row = Ratio("debt-to-equity", "debt to equity", "total debt / total equity", "x")
        for period in self._year_ends(year):
            debt = self._pick(DEBT_KEYS, period)
            parts = [] if debt else [p for p in (self._pick(g, period) for g in DEBT_PARTS) if p]
            whole = debt is not None or any(p.key in DEBT_PARTS[2] for p in parts)
            equity = self._pick(EQUITY_TOTAL + EQUITY_OWNERS, period)
            if whole and equity is not None:
                debt_facts = [debt] if debt else parts
                total = sum((self._base(f) for f in debt_facts), Decimal(0))
                basis = "total debt as reported" if debt else "debt added up from its parts"
                return self._settle(row, debt_facts + [equity],
                                    calc.debt_to_equity(total, self._base(equity)), basis)
        debt = self._balance(DEBT_KEYS, year)
        equity = self._balance(EQUITY_TOTAL + EQUITY_OWNERS, year)
        return self._lack(row, [(DEBT_KEYS, end, debt), (EQUITY_TOTAL, end, equity)])

    def _returns(self, row, profit, opening, closing, basis, wanted) -> Ratio:
        if profit is None or opening is None or closing is None:
            return self._lack(row, wanted)
        return self._settle(row, [profit, opening, closing],
                            calc.return_on(self._base(profit), self._base(opening),
                                           self._base(closing)), basis)

    def _roe(self, year, fy, end, prior_end) -> Ratio:
        row = Ratio("return-on-equity", "return on equity",
                    "profit for shareholders / average shareholders' equity", "%")
        # Owners' profit over owners' equity; failing that, the whole group's
        # profit over the whole group's equity. Never one of each: that would
        # divide one set of owners' money by another's.
        owners = (self._pick(PROFIT_OWNERS + ("net_income",), fy),
                  self._balance(EQUITY_OWNERS, year - 1), self._balance(EQUITY_OWNERS, year))
        if None not in owners:
            return self._returns(row, *owners, "", [])
        group = (self._pick(PROFIT, fy),
                 self._balance(EQUITY_TOTAL, year - 1), self._balance(EQUITY_TOTAL, year))
        wanted = [(PROFIT_OWNERS, fy, owners[0]), (EQUITY_OWNERS, prior_end, owners[1]),
                  (EQUITY_OWNERS, end, owners[2])]
        if None not in group:
            return self._returns(row, *group,
                                 "whole group's profit and equity, including holders other than ordinary shareholders", wanted)
        return self._lack(row, wanted)

    def _roa(self, year, fy, end, prior_end) -> Ratio:
        row = Ratio("return-on-assets", "return on assets",
                    "net profit / average total assets", "%")
        profit = self._pick(PROFIT, fy) or self._pick(PROFIT_OWNERS, fy)
        opening, closing = self._balance(TOTAL_ASSETS, year - 1), self._balance(TOTAL_ASSETS, year)
        return self._returns(row, profit, opening, closing, "",
                             [(PROFIT, fy, profit), (TOTAL_ASSETS, prior_end, opening),
                              (TOTAL_ASSETS, end, closing)])

    def _fcf(self, fy) -> Ratio:
        cash, capex = self._pick(OPERATING_CASH, fy), self._pick(CAPEX, fy)
        currency = normalised(cash)[0] if cash is not None else "AED"
        row = Ratio("free-cash-flow", "free cash flow",
                    "operating cash flow − capital expenditure", f"{currency} mn")
        if cash is None or capex is None:
            return self._lack(row, [(OPERATING_CASH, fy, cash), (CAPEX, fy, capex)])
        flow = calc.free_cash_flow(self._base(cash), self._base(capex))
        return self._settle(row, [cash, capex], round_to(flow / Decimal(10) ** 6, 0))

    def _check_reported(self, row: Ratio, key: str, fy: str) -> Ratio:
        """Compare with the margin the company prints, if it prints one."""
        if row.status != CALCULATED or not key:
            return row
        printed = self._pick((key,), fy, money=False)
        if printed is not None and printed.unit.strip().upper() == "PERCENT":
            row.reported = printed.value
            row.agrees = abs(row.value - printed.value) <= AGREEMENT_POINTS
        return row


def business_health(store, subject: str) -> HealthSheet:
    """The sheet for this subject, or `MissingEvidence` naming what to read."""
    return HealthAnalyst(store, subject).sheet()
