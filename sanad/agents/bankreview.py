"""The Bank Review: a bank's profitability, capital, asset quality, liquidity and Islamic funding, on one page.

A bank is not read like other companies. Its deposits are its product, its
capital is set by the regulator, and the questions that matter are whether it
earns a return, whether it can absorb losses, whether its loans are being repaid
and whether it can meet withdrawals. This agent answers each from cited figures.

**A ratio the bank prints is used as printed**, with its page. **A ratio it does
not print is calculated** in `sanad.calc.bank` from figures it does print, and
marked derived. **A ratio neither printed nor calculable is shown as not read**,
naming the figure that would answer it. Missing is never zero, and never filled
with a sector average.

**Limits are cited or labelled.** A capital minimum is taken from the bank's own
filing, which states the floor that applies to it, buffers included. The
liquidity floors of 100% for LCR and NSFR are the Basel III minimums the Central
Bank applies; they are labelled as regulation, not presented as anything the
bank printed. A flag is raised only against one of those two kinds of limit, so
no warning is this system's opinion dressed as a rule.

**A bank is a bank because of what was read about it** (regulatory capital
figures), never because its name is on a list.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from sanad.agents.analyst import Citation, MissingEvidence
from sanad.agents.banker import CAR_KEYS, MINIMUM_KEYS
from sanad.agents.evidence import Fact, normalised
from sanad.agents.profile import LENDING
from sanad.agents.valuer import Valuer
from sanad.calc import bank as calc
from sanad.calc.money import D
from sanad.labels import figure, when

REPORTED, DERIVED, MISSING = "reported", "derived", "missing"
REGULATION = "Basel III minimum applied by the CBUAE"

# id, name, keys (first is the preferred name), unit, what it tells you
CAPITAL = [("cet1", "CET1 ratio", ("cet1_ratio",), "%", "loss-absorbing common capital ÷ risk-weighted assets"),
           ("tier1", "Tier 1 ratio", ("tier1_capital_ratio", "tier_1_ratio"), "%", "CET1 plus AT1 ÷ risk-weighted assets"),
           ("car", "Capital adequacy ratio", CAR_KEYS, "%", "all regulatory capital ÷ risk-weighted assets")]
QUALITY = [("npl", "Non-performing ratio", ("npf_ratio", "npl_ratio", "non_performing_loans_ratio",
                                              "non_performing_financing_ratio"), "%",
            "share of the book not being repaid; lower is better"),
           ("coverage", "Coverage ratio", ("provision_coverage_ratio", "npl_coverage_ratio", "coverage_ratio"), "%",
            "provisions ÷ non-performing loans; higher is safer")]
LIQUIDITY = [("lcr", "Liquidity coverage ratio", ("liquidity_coverage_ratio",), "%",
              "liquid assets ÷ 30 days of stressed outflows"),
             ("nsfr", "Net stable funding ratio", ("net_stable_funding_ratio",), "%",
              "stable funding ÷ the funding its assets need over a year"),
             ("ldr", "Loans to deposits", ("advances_to_deposits_ratio", "loan_to_deposit_ratio",
                                           "financing_to_deposits_ratio"), "%",
              "how much of the deposit base is lent out")]
ISLAMIC = [("tier1_sukuk", "Tier 1 sukuk outstanding", ("tier_1_sukuk", "tier1_sukuk_total", "tier1_sukuk_at1")),
           ("sukuk_issued", "Sukuk issued (funding)", ("sukuk_issued", "sukuk_issued_total", "sukuks_payable", "sukuk_payable")),
           ("sukuk_held", "Investments in sukuk", ("investment_in_sukuk", "investments_in_sukuk_total")),
           ("islamic_financing", "Islamic financing (net)", ("islamic_financing_and_investing_assets_net",)),
           ("casa", "Current and savings accounts share", ("casa_ratio", "rbwm_casa_ratio"))]
IMPAIRMENT = ("impairment_charges_financial_assets_net", "impairment_charge_net", "total_impairment_charges_net",
              "net_impairment_loss_on_financial_assets", "impairment_allowance_charge")
LIQUIDITY_FLOOR = {"lcr": Decimal(100), "nsfr": Decimal(100)}
# Islamic by what it does: financing, not lending; profit-sharing contracts; Tier 1
# capital raised as sukuk. Issuing a sukuk alone does not make a bank Islamic --
# conventional banks issue them too.
_ISLAMIC = re.compile(r"^npf|islamic_financing|mudaraba|murabaha|ijara|wakala|^tier_?1_sukuk")
_DATED = re.compile(r"AT-\d{4}-\d{2}-\d{2}")


@dataclass
class Metric:
    id: str
    name: str
    unit: str
    status: str = MISSING
    value: Optional[Decimal] = None       # percent, or base units of money
    currency: str = ""
    period: str = ""
    inputs: List[Citation] = field(default_factory=list)
    meaning: str = ""
    reason: str = ""
    floor: Optional[Decimal] = None
    floor_source: str = ""                # "the bank's filing" or REGULATION
    floor_inputs: List[Citation] = field(default_factory=list)
    room: Optional[Decimal] = None        # points above (+) or below (−) the floor

    @property
    def said(self) -> str:
        if self.value is None:
            return ""
        if self.unit == "%":
            return f"{self.value}%"
        from sanad.calc.money import in_millions
        return f"{self.currency} {in_millions(self.value):,} mn"


@dataclass(frozen=True)
class Flag:
    level: str      # "watch" or "breach"
    title: str
    detail: str


@dataclass
class BankReview:
    subject: str
    islamic: bool
    profitability: List[Metric]
    capital: List[Metric]
    quality: List[Metric]
    liquidity: List[Metric]
    islamic_lines: List[Metric]
    flags: List[Flag]
    caveats: List[Tuple[str, str, str]] = field(default_factory=list)

    @property
    def sections(self) -> List[Tuple[str, List[Metric]]]:
        out = [("Profitability", self.profitability), ("Capital", self.capital),
               ("Asset quality", self.quality), ("Liquidity and funding", self.liquidity)]
        if self.islamic:
            out.append(("Islamic banking and sukuk", self.islamic_lines))
        elif any(m.value is not None for m in self.islamic_lines):
            out.append(("Sukuk", [m for m in self.islamic_lines if m.value is not None]))
        return out

    @property
    def metrics(self) -> List[Metric]:
        return [m for _, ms in self.sections for m in ms]

    @property
    def known(self) -> List[Metric]:
        return [m for m in self.metrics if m.value is not None]

    @property
    def inputs(self) -> List[Citation]:
        seen, out = set(), []
        for m in self.known:
            for c in m.inputs + m.floor_inputs:
                ident = (c.key, c.period, c.doc, c.page)
                if ident not in seen:
                    seen.add(ident)
                    out.append(c)
        return out

    @property
    def derived_values(self) -> List[Decimal]:
        out = [m.value for m in self.known if m.status == DERIVED and m.unit == "%"]
        out += [m.room for m in self.known if m.room is not None]
        out += [m.floor for m in self.known if m.floor is not None and m.floor_source == REGULATION]
        return out

    def metric(self, mid: str) -> Metric:
        return next(m for m in self.metrics if m.id == mid)

    def sentence(self) -> str:
        got = [m for m in (self.capital + self.quality + self.liquidity) if m.value is not None and m.unit == "%"]
        lead = ", ".join(f"{m.name.lower()} {m.said} ({when(m.period)})" for m in got[:4])
        said = f"{self.subject.upper()}: {lead}" if lead else f"{self.subject.upper()} has no bank ratios read"
        breaches = [f for f in self.flags if f.level == "breach"]
        said += f"; {len(breaches)} limit breached" if breaches else "; no cited limit is breached"
        return said + f", from {len(self.inputs)} cited figures."


class BankReviewer(Valuer):
    """Selects and cites; `sanad.calc.bank` and `sanad.calc.health` do the arithmetic."""

    def _latest(self, keys: Sequence[str], money: bool = False, dated_only: bool = False) -> Optional[Fact]:
        """The most recent reading of the first name that has one."""
        periods = {p for k, p in self._by if k in keys and not p.endswith("-01-01")}
        def order(p: str) -> str:
            m = re.search(r"(\d{4})(?:-(\d{2})-(\d{2}))?", p)
            if not m:
                return ""
            if p.startswith("FY"):
                return f"{m.group(1)}-12-31"
            if p.startswith("H1-"):
                return f"{m.group(1)}-06-30"
            if p.startswith("9M-"):
                return f"{m.group(1)}-09-30"
            return f"{m.group(1)}-{m.group(2) or '12'}-{m.group(3) or '31'}"
        for p in sorted(periods, key=order, reverse=True):
            if dated_only and not _DATED.fullmatch(p):
                continue
            f = self._pick(keys, p, money=money)
            if f is not None:
                return f
        return None

    def _metric(self, mid, name, keys, unit, meaning) -> Metric:
        f = self._latest(keys, money=(unit != "%"))
        m = Metric(mid, name, unit, meaning=meaning)
        if f is None:
            m.reason = f"not read: {figure(keys[0])}"
            return m
        m.status, m.period, m.inputs = REPORTED, f.period, [Citation.of(f)]
        if unit == "%":
            m.value = D(f.value)
        else:
            m.currency, m.value = normalised(f)
        return m

    # -- sections --------------------------------------------------------------
    def _profitability(self) -> List[Metric]:
        out = []
        try:
            prof = self.profile()
        except MissingEvidence:
            prof = None
        net = prof.cell("net_income", prof.latest) if prof else None
        m = Metric("net_profit", "Net profit", "money", meaning="the year's profit")
        if net and net.amount is not None:
            m.status, m.value, m.currency, m.period, m.inputs = REPORTED, net.amount, net.unit, net.period, net.inputs
        else:
            m.reason = "not read: net profit for a full year"
        out.append(m)
        sheet = None
        if prof:
            sheet = next((prof.sheets[y] for y in reversed(prof.years) if prof.sheets.get(y)), None)
        common = self._common_roe(prof.latest) if prof else None
        if common is not None:
            # The return to ordinary shareholders, the same figure the valuation uses,
            # so the two tabs can never show this bank two different returns.
            m = Metric("return-on-equity", "Return on common equity", "%",
                       meaning="profit to ordinary shareholders ÷ average common equity")
            m.status, m.value, m.period, m.inputs = DERIVED, common[0], f"FY{prof.latest}", common[1]
            out.append(m)
        for rid, name, meaning in (("return-on-equity", "Return on equity", "profit ÷ average equity"),
                                   ("return-on-assets", "Return on assets", "profit ÷ average total assets")):
            if rid == "return-on-equity" and common is not None:
                continue
            r = next((x for x in (sheet.rows if sheet else []) if x.id == rid), None)
            m = Metric(rid, name, "%", meaning=meaning)
            if r is not None and r.value is not None:
                m.status, m.value, m.period, m.inputs = DERIVED, r.value, _fy(sheet.year), r.inputs
            else:
                m.reason = (r.reason if r is not None and r.reason else
                            "not calculable: needs a full year's profit and equity at both year ends")
            out.append(m)
        out.append(self._cost_of_risk())
        return out

    def _cost_of_risk(self) -> Metric:
        m = Metric("cost_of_risk", "Cost of risk", "%",
                   meaning="the year's impairment charge ÷ average loans; lower is better")
        charge = self._latest(IMPAIRMENT, money=True)
        if charge is None or not charge.period.startswith("FY"):
            m.reason = "not read: a full year's impairment charge on financial assets"
            return m
        year = int(charge.period[2:])
        def book(y):
            for p in self._year_end_periods(y):
                f = self._pick(LENDING, p)
                if f is not None:
                    return f
            return None
        opening, closing = book(year - 1), book(year)
        if not (opening and closing):
            m.reason = f"not calculable: loans at both the {year - 1} and {year} year ends are needed"
            return m
        if len({normalised(x)[0] for x in (charge, opening, closing)}) != 1:
            m.reason = "its figures are in different currencies; none is converted"
            return m
        m.value = calc.cost_of_risk(normalised(charge)[1], normalised(opening)[1], normalised(closing)[1])
        m.status, m.period = DERIVED, charge.period
        m.inputs = [Citation.of(charge), Citation.of(opening), Citation.of(closing)]
        return m

    def _capital(self) -> List[Metric]:
        out = []
        for mid, name, keys, unit, meaning in CAPITAL:
            m = self._metric(mid, name, keys, unit, meaning)
            if m.value is not None:
                floor = self._pick((MINIMUM_KEYS[mid],), m.period, money=False)
                if floor is not None:
                    m.floor, m.floor_source, m.floor_inputs = D(floor.value), "the bank's filing", [Citation.of(floor)]
                    m.room = calc.points_over(m.value, m.floor)
                else:
                    m.reason = (f"its minimum for {when(m.period)} was not read; the floor varies by bank "
                                f"(buffers included), so none is assumed")
            out.append(m)
        return out

    def _quality(self) -> List[Metric]:
        return [self._metric(*row) for row in QUALITY]

    def _liquidity(self) -> List[Metric]:
        out = []
        for mid, name, keys, unit, meaning in LIQUIDITY:
            m = self._metric(mid, name, keys, unit, meaning)
            if mid == "ldr" and m.value is None:
                m = self._ldr(m)
            if mid in LIQUIDITY_FLOOR and m.value is not None:
                m.floor, m.floor_source = LIQUIDITY_FLOOR[mid], REGULATION
                m.room = calc.points_over(m.value, m.floor)
            out.append(m)
        return out

    def _ldr(self, m: Metric) -> Metric:
        """Loans to deposits from the balance sheet, at the latest date both were read."""
        dates = sorted({p for k, p in self._by if k == "customer_deposits" and not p.endswith("-01-01")}, reverse=True)
        for p in dates:
            dep = self._pick(("customer_deposits",), p)
            loans = self._pick(LENDING, p)
            if dep and loans and normalised(dep)[0] == normalised(loans)[0]:
                m.value = calc.loan_to_deposit(normalised(loans)[1], normalised(dep)[1])
                m.status, m.period = DERIVED, p
                m.inputs = [Citation.of(loans), Citation.of(dep)]
                m.reason = f"calculated: {figure(loans.key)} ÷ customer deposits"
                return m
        m.reason = "not read: a loans-to-deposits ratio, or loans and deposits for the same date"
        return m

    def _islamic(self) -> List[Metric]:
        return [self._metric(mid, name, keys, "%" if mid == "casa" else "money", "")
                for mid, name, keys in ISLAMIC]

    def review(self) -> BankReview:
        if not self.is_bank:
            raise MissingEvidence(
                f"no bank review for {self.subject}: no regulatory capital figure has been read, "
                f"so nothing in evidence says it is a bank.")
        capital, quality, liquidity = self._capital(), self._quality(), self._liquidity()
        review = BankReview(subject=self.subject,
                            islamic=len({k for k, _ in self._by if _ISLAMIC.search(k)}) >= 2,
                            profitability=self._profitability(), capital=capital, quality=quality,
                            liquidity=liquidity, islamic_lines=self._islamic(), flags=[])
        review.flags = _flags(review)
        if not any(m.value is not None for m in capital + liquidity):
            raise MissingEvidence(
                f"no bank review for {self.subject}: neither a capital ratio nor a liquidity ratio "
                f"has been read. Read the capital adequacy note or the investor presentation.")
        unread = [m.name for m in review.metrics if m.value is None]
        if unread:
            plural = "s" if len(unread) != 1 else ""
            review.caveats.append(("unread", f"{len(unread)} measure{plural} not read",
                                   "Not read for this bank: " + ", ".join(unread) + ". They are left "
                                   "blank rather than estimated."))
        return review


def _fy(year) -> str:
    text = str(year)
    return text if text.startswith("FY") else f"FY{text}"


def _flags(r: BankReview) -> List[Flag]:
    """Only against a cited floor or a labelled regulatory one; never a house threshold."""
    out = []
    for m in r.capital + r.liquidity:
        if m.room is None:
            continue
        source = "its own filing" if m.floor_source == "the bank's filing" else REGULATION
        if m.room < 0:
            out.append(Flag("breach", f"{m.name} below its minimum",
                            f"{m.said} against a {m.floor}% floor ({source}), {abs(m.room)} points short."))
    unknown = [m.name for m in r.capital if m.value is not None and m.floor is None]
    if unknown:
        out.append(Flag("watch", "Capital minimum not read",
                        f"{', '.join(unknown)}: the bank's own minimum (with buffers) was not read, so "
                        f"room above the floor cannot be stated."))
    q = next((m for m in r.quality if m.id == "npl"), None)
    if q is not None and q.value is None:
        out.append(Flag("watch", "Asset quality not read",
                        "No non-performing ratio has been read, so how much of the book is not being "
                        "repaid is unknown."))
    return out


def bank_review(store, subject: str) -> BankReview:
    return BankReviewer(store, subject).review()
