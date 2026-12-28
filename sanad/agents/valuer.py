"""The Valuer: what the market pays for a company, and what a person's assumptions say it is worth.

Two different questions, kept apart on purpose.

**What the market pays** is evidence. A share price, a market value, earnings
per share and book equity were printed by somebody; dividing one by another is
arithmetic. Those multiples are calculated, cited and gated like every other
SANAD answer. Where no price has been read, no multiple exists, and the page
says which figure to read.

**What it is worth** is an opinion. A discounted cash flow, or a justified price
to book for a bank, rests on growth, a discount rate and a terminal rate that
nobody printed. Those are a person's choices. SANAD applies them to the cited
base figures with exact decimal arithmetic and shows the scenarios and the
sensitivity, but it never supplies the assumptions as if they were facts, and
the result is never published as a SANAD answer. The person who chose the
assumptions records them as a decision, under their name.

**The method follows the business, found from the evidence.** A bank is valued
on book and returns, because its borrowings are its raw material and a cash
flow model of a bank is meaningless. A property company is valued on book and
on EBITDA, because its assets are revalued property. Everything else is valued
on earnings and cash flow. Which kind a company is comes from the figures read
about it, never from a list of names.

**Mixed bases are refused, not adjusted quietly.** EV/EBITDA needs lease
liabilities on the same IFRS 16 basis as EBITDA. Where the lease figure for the
date has not been read, the multiple is blocked and says why.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from sanad.agents.analyst import Citation, MissingEvidence
from sanad.agents.evidence import Fact, normalised
from sanad.agents.health import EQUITY_OWNERS, PROFIT_OWNERS, PROFIT
from sanad.agents.profile import EPS, CompanyProfile, ProfileAnalyst
from sanad.calc import valuation as v
from sanad.calc.health import return_on
from sanad.calc.money import D, add, in_millions, round_to
from sanad.labels import figure, when

PRICE = ("closing_share_price", "share_price")
MARKET_CAP = ("market_cap", "market_capitalisation", "market_capitalization")
DIVIDEND_PS = ("dividend_per_share", "dividend_per_share_recommended", "cash_dividend_per_share")
OWNERS_EQUITY = EQUITY_OWNERS + ("equity",)
WITH_SUKUK = ("equity_attributable_to_owners_and_sukuk_holders",)
TIER1_SUKUK = ("tier_1_sukuk", "tier1_sukuk_total", "tier1_sukuk_at1")
LEASES = ("lease_liabilities", "total_lease_liabilities")
ROE_REPORTED = ("return_on_equity",)
COMMON_PROFIT = ("profit_for_eps_calculation", "profit_attributable_to_ordinary_shareholders")

# Balance-sheet property and a development pipeline, not a cash-flow line such as
# "additions to investment property", which any company with one building prints.
_PROPERTY = re.compile(r"^(investment_propert|development_propert)|backlog|land_bank|off_plan")
CALCULATED, MISSING, BLOCKED = "calculated", "missing", "blocked"


@dataclass
class Multiple:
    id: str
    name: str
    formula: str
    unit: str                      # "x" or "%"
    status: str = MISSING
    value: Optional[Decimal] = None
    inputs: List[Citation] = field(default_factory=list)
    reason: str = ""

    @property
    def said(self) -> str:
        if self.value is None:
            return ""
        return f"{self.value}{'%' if self.unit == '%' else 'x'}"


@dataclass(frozen=True)
class Method:
    name: str
    used: bool
    why: str


@dataclass
class BankValue:
    """A justified price to book, and the equity value it implies."""

    roe_pct: Decimal
    cost_of_equity: Decimal
    growth: Decimal
    justified_pb: Optional[Decimal]
    book_mn: Decimal
    value_mn: Optional[Decimal]
    currency: str


@dataclass
class ValuationView:
    """What the market pays (cited) and the inputs a person's valuation starts from."""

    subject: str
    kind: str                      # "bank", "property", "company"
    currency: str
    year: int
    methods: List[Method]
    multiples: List[Multiple]
    fcf: Optional[Tuple[Decimal, List[Citation], int]] = None        # base units, inputs, year
    net_debt: Optional[Tuple[Decimal, List[Citation], str]] = None   # base units, inputs, period
    roe: Optional[Tuple[Decimal, List[Citation], str]] = None        # percent, inputs, basis
    book: Optional[Tuple[Decimal, List[Citation], str]] = None       # base units, inputs, basis
    market_value: Optional[Tuple[Decimal, Citation]] = None          # base units
    caveats: List[Tuple[str, str, str]] = field(default_factory=list)

    # -- the evidence answer -------------------------------------------------
    @property
    def calculated(self) -> List[Multiple]:
        return [m for m in self.multiples if m.status == CALCULATED]

    @property
    def inputs(self) -> List[Citation]:
        seen, out = set(), []
        for m in self.calculated:
            for c in m.inputs:
                ident = (c.key, c.period, c.doc, c.page)
                if ident not in seen:
                    seen.add(ident)
                    out.append(c)
        return out

    @property
    def derived_values(self) -> List[Decimal]:
        return [m.value for m in self.calculated]

    def multiple(self, mid: str) -> Multiple:
        return next(m for m in self.multiples if m.id == mid)

    def sentence(self) -> str:
        got = self.calculated
        if not got:
            return (f"{self.subject.upper()} has no market multiple: no share price or market "
                    f"value has been read for it.")
        parts = [f"{m.name.lower()} {m.said}" for m in got]
        blocked = [m.name for m in self.multiples if m.status == BLOCKED]
        said = (f"{self.subject.upper()} trades at " + ", ".join(parts)
                + f", from {len(self.inputs)} cited figures")
        if blocked:
            said += f"; {', '.join(blocked)} is not calculated, because its inputs are on different bases or unread"
        return said + "."

    # -- a person's valuation ----------------------------------------------------
    def dcf(self, assumptions: v.DcfAssumptions) -> v.DcfResult:
        """A DCF on the cited free cash flow, with a person's assumptions."""
        if self.kind == "bank":
            raise MissingEvidence(
                f"a DCF is not used for {self.subject}: a bank's borrowings are its raw "
                f"material, so its cash flow is not a measure of value. Use justified price to book.")
        if self.fcf is None:
            raise MissingEvidence(
                f"no DCF for {self.subject}: free cash flow needs operating cash flow and "
                f"capital expenditure for the same year, and they have not both been read.")
        nd = self.net_debt[0] if self.net_debt else Decimal(0)
        return v.dcf(self.fcf[0], assumptions, nd)

    def bank_value(self, cost_of_equity: Decimal, growth: Decimal) -> BankValue:
        """(ROE − g) / (COE − g) on the cited return and a person's cost of equity."""
        if self.roe is None or self.book is None:
            gaps = [n for n, x in (("return on equity", self.roe), ("book equity", self.book)) if x is None]
            raise MissingEvidence(f"no justified price to book for {self.subject}: "
                                  f"{' and '.join(gaps)} not read.")
        roe = self.roe[0]
        pb = v.justified_price_to_book(roe / 100, cost_of_equity, growth)
        pb = None if pb is None else round_to(pb, 2)
        book_mn = in_millions(self.book[0])
        value = None if pb is None else in_millions(v.implied_value(self.book[0], pb) or 0)
        return BankValue(roe, D(cost_of_equity), D(growth), pb, book_mn, value, self.currency)


class Valuer(ProfileAnalyst):
    """Selects and cites the figures a valuation needs; `sanad.calc.valuation` does the rest."""

    def kind(self) -> str:
        if self.is_bank:
            return "bank"
        if len({k for k, _ in self._by if _PROPERTY.search(k)}) >= 2:
            return "property"
        return "company"

    def _at(self, keys: Sequence[str], periods: Sequence[str], money: bool = True) -> Optional[Fact]:
        for p in periods:
            f = self._pick(keys, p, money=money)
            if f is not None:
                return f
        return None

    def _latest_dated(self, keys: Sequence[str], money: bool = True) -> Optional[Fact]:
        dated = sorted({p for k, p in self._by if k in keys and p.startswith("AT-")}, reverse=True)
        return self._at(keys, dated, money=money)

    def _owners_equity(self, periods: Sequence[str]):
        """Shareholders' equity at the first of `periods` that has it.

        Date by date, not name by name: the dated balance sheet comes before a
        fiscal-year label, so an audited statement is preferred to a slide. That
        order matters. DIB's results slide labels a line "equity attributable to
        owners" that is, to the dirham, the statement's owners *and sukuk
        holders* figure; read name-first, it would be taken as common equity.
        """
        for period in periods:
            f = self._pick(OWNERS_EQUITY, period)
            if f is not None:
                return normalised(f)[1], [Citation.of(f)], f"{figure(f.key)}"
            both = self._pick(WITH_SUKUK, period)
            sukuk = self._pick(TIER1_SUKUK, period) if both else None
            if both and sukuk and normalised(both)[0] == normalised(sukuk)[0]:
                return (add(normalised(both)[1], -normalised(sukuk)[1]), [Citation.of(both), Citation.of(sukuk)],
                        "owners' equity less the Tier 1 sukuk, which is capital but not common equity")
        return None

    def _common_roe(self, year: int):
        """A bank's return on common equity: profit to ordinary shareholders over average
        owners' equity, both excluding Tier 1 sukuk. The bank prints the profit figure
        (the one its earnings per share uses); SANAD only averages and divides."""
        profit = self._pick(COMMON_PROFIT, f"FY{year}")
        opening = self._owners_equity(self._year_end_periods(year - 1))
        closing = self._owners_equity(self._year_end_periods(year))
        if not (profit and opening and closing):
            return None
        value = return_on(normalised(profit)[1], opening[0], closing[0])
        if value is None:
            return None
        return (value, [Citation.of(profit)] + opening[1] + closing[1],
                f"calculated by SANAD for {year}: profit to ordinary shareholders ÷ average {closing[2]}")

    def view(self) -> ValuationView:
        profile: CompanyProfile = self.profile()
        year, cur = profile.latest, profile.currency
        kind = self.kind()
        ends = self._year_end_periods(year)
        fy = f"FY{year}"
        multiples: List[Multiple] = []

        price = self._latest_dated(PRICE, money=False)
        mcap = self._latest_dated(MARKET_CAP)
        price_year = int(price.period[3:7]) if price else None
        eps = self._pick(EPS, f"FY{price_year}", money=False) if price else None

        # P/E from the share price
        m = Multiple("pe", "Price to earnings", "share price ÷ earnings per share", "x")
        if price and eps:
            m.value = v.price_to_earnings(price.value, eps.value)
            m.inputs = [Citation.of(price), Citation.of(eps)]
            m.status = CALCULATED if m.value is not None else MISSING
            m.reason = "" if m.value is not None else "earnings per share is not positive"
        else:
            m.reason = "not read: " + ", ".join(n for n, f in (("share price", price), ("earnings per share", eps)) if f is None)
        multiples.append(m)

        # P/E cross-check from market value
        mv_year = int(mcap.period[3:7]) if mcap else None
        profit = self._pick(PROFIT_OWNERS, f"FY{mv_year}") if mcap else None
        m = Multiple("pe_mv", "Market value to profit", "market value ÷ profit to shareholders", "x",
                     reason="a check on price to earnings from two different pages")
        if mcap and profit and normalised(mcap)[0] == normalised(profit)[0]:
            m.value = v.price_to_earnings(normalised(mcap)[1], normalised(profit)[1])
            m.inputs = [Citation.of(mcap), Citation.of(profit)]
            m.status = CALCULATED if m.value is not None else MISSING
        else:
            m.reason = "not read: " + ", ".join(n for n, f in (("market value", mcap), ("profit to shareholders", profit)) if f is None)
        multiples.append(m)

        # P/B
        m = Multiple("pb", "Price to book", "market value ÷ shareholders' equity", "x")
        book = self._owners_equity([mcap.period] + self._year_end_periods(mv_year)) if mcap else None
        if mcap and book:
            m.value = v.price_to_book(normalised(mcap)[1], book[0])
            m.inputs = [Citation.of(mcap)] + book[1]
            m.status = CALCULATED if m.value is not None else MISSING
            m.reason = f"book is {book[2]}" if "less" in book[2] else f"book is shareholders' equity, the line printed as “{book[2]}”"
        else:
            m.reason = "not read: " + ", ".join(n for n, f in (("market value", mcap), ("shareholders' equity", book)) if f is None)
        multiples.append(m)

        # Dividend yield
        dps = self._pick(DIVIDEND_PS, f"FY{price_year}", money=False) if price else None
        m = Multiple("dy", "Dividend yield", "dividend per share ÷ share price", "%")
        if price and dps:
            m.value = v.dividend_yield(dps.value, price.value)
            m.inputs = [Citation.of(price), Citation.of(dps)]
            m.status = CALCULATED if m.value is not None else MISSING
        else:
            m.reason = "not read: " + ", ".join(n for n, f in (("share price", price), ("dividend per share", dps)) if f is None)
        multiples.append(m)

        # EV/EBITDA, with the lease basis checked
        m = Multiple("ev_ebitda", "EV to EBITDA", "(market value + debt − cash + lease liabilities) ÷ EBITDA", "x")
        if kind == "bank":
            m.reason = "not used for a bank: its debt is its business"
        elif not mcap:
            m.reason = "not read: market value"
        else:
            period = mcap.period
            debt, cash = profile.cell("total_debt", mv_year), profile.cell("cash", mv_year)
            ebitda = profile.cell("ebitda", mv_year)
            leases = self._at(LEASES, [period] + self._year_end_periods(mv_year))
            gaps = [n for n, c in (("total debt", debt), ("cash", cash), ("EBITDA", ebitda)) if c.amount is None]
            if gaps:
                m.reason = "not read: " + ", ".join(gaps)
            elif leases is None:
                m.status = BLOCKED
                m.reason = (f"blocked: lease liabilities at {when(period)} have not been read, so enterprise "
                            f"value cannot be put on the same IFRS 16 basis as EBITDA. A mixed-basis "
                            f"multiple would be wrong in a way nobody could see.")
            else:
                ev = v.EnterpriseValue(normalised(mcap)[1], add(debt.amount, -cash.amount), normalised(leases)[1])
                res = v.ev_ebitda(ev, v.EbitdaFigure(ebitda.amount, v.LeaseBasis.POST_IFRS16))
                m.value = v.ev_to_ebitda(res.enterprise_value, res.ebitda)
                m.inputs = [Citation.of(mcap), Citation.of(leases)] + debt.inputs + cash.inputs + ebitda.inputs
                m.status = CALCULATED if m.value is not None else MISSING
        multiples.append(m)

        # The starting points of a person's valuation
        fcf_cell = profile.cell("fcf", year)
        fcf = (fcf_cell.amount, fcf_cell.inputs, year) if fcf_cell.amount is not None else None
        debt, cash = profile.cell("total_debt", year), profile.cell("cash", year)
        net_debt = None
        if kind != "bank" and debt.amount is not None and cash.amount is not None and debt.unit == cash.unit:
            net_debt = (add(debt.amount, -cash.amount), debt.inputs + cash.inputs, debt.period)

        roe = None
        sheet = next((profile.sheets[y] for y in reversed(profile.years) if profile.sheets.get(y)), None)
        r = next((x for x in (sheet.rows if sheet else []) if x.id == "return-on-equity" and x.value is not None), None)
        common = self._common_roe(year) if kind == "bank" else None
        if common is not None:
            # A bank's book is valued on its return to ordinary shareholders; the health
            # sheet's return on total equity includes minorities and Tier 1 sukuk.
            roe = common
        elif r is not None:
            roe = (r.value, r.inputs, f"calculated by SANAD for {sheet.year}: {r.formula}".replace("FYFY", "FY"))
        else:
            f = self._at(ROE_REPORTED, [fy], money=False)
            if f is not None:
                roe = (D(f.value), [Citation.of(f)], f"as reported for {year}")
        bk = self._owners_equity(ends)
        book = (bk[0], bk[1], bk[2]) if bk else None

        ev_done = next(x for x in multiples if x.id == "ev_ebitda").status == CALCULATED
        methods = _methods(kind, fcf is not None, any(x.status == CALCULATED for x in multiples), ev_done)
        caveats = []
        if not any(x.status == CALCULATED for x in multiples):
            caveats.append(("no-price", "No market price has been read",
                            "Without a share price or market value, SANAD can say what the cash flows are "
                            "worth on your assumptions, but not whether the market agrees."))
        caveats.append(("per-share", "No per-share value",
                        "The number of shares has not been read, so a valuation is shown for the whole "
                        "company's equity, not per share."))
        return ValuationView(subject=self.subject, kind=kind, currency=cur, year=year, methods=methods,
                             multiples=multiples, fcf=fcf, net_debt=net_debt, roe=roe, book=book,
                             market_value=(normalised(mcap)[1], Citation.of(mcap)) if mcap else None,
                             caveats=caveats)


def _methods(kind: str, has_fcf: bool, has_price: bool, has_ev: bool = False) -> List[Method]:
    if kind == "bank":
        return [Method("Justified price to book", True,
                       "A bank earns a return on its equity; (ROE − growth) ÷ (cost of equity − growth) "
                       "says what that book is worth."),
                Method("Price to book and earnings", has_price, "Needs a share price or market value."),
                Method("Discounted cash flow", False,
                       "Not used: a bank's borrowings are its raw material, so cash flow is not value.")]
    out = [Method("Earnings multiples", has_price, "Price to earnings and dividend yield. Needs a share price."),
           Method("EV to EBITDA", has_ev,
                  "Needs market value, debt, cash and lease liabilities on one IFRS 16 basis.")]
    if kind == "property":
        out.insert(0, Method("Price to book", has_price,
                             "Property companies carry revalued assets, so book value is a fair anchor."))
    out.append(Method("Discounted cash flow", has_fcf,
                      "On cited free cash flow, with growth and discount rates you choose."
                      if has_fcf else "Needs operating cash flow and capital expenditure for the same year."))
    return out


def valuation(store, subject: str) -> ValuationView:
    return Valuer(store, subject).view()


def market_multiples(store, subject: str) -> ValuationView:
    """The router's answer: refuses unless the market has been read for this subject."""
    try:
        view = valuation(store, subject)
    except MissingEvidence:
        view = None
    if view is None or not view.calculated:
        raise MissingEvidence(
            f"cannot say what the market pays for {subject}: no share price or market value "
            f"has been read. Read the price from a results presentation or exchange page.")
    return view


@dataclass
class PeerRow:
    subject: str
    kind: str
    currency: str
    year: int
    values: Dict[str, Optional[Decimal]]


PEER_COLUMNS = [("pe", "P/E", "x"), ("pb", "P/B", "x"), ("dy", "Dividend yield", "%"),
                ("net_margin", "Net margin", "%"), ("roe", "Return on equity", "%"),
                ("revenue_growth", "Revenue growth", "%")]


def peers(store, subjects: Optional[Sequence[str]] = None) -> Tuple[List[PeerRow], Dict[str, Dict[str, Optional[Decimal]]]]:
    """Each company's multiples and returns side by side, and the median per kind.

    A median is shown only where at least two companies of the same kind have
    the figure: a median of one is that company, not a benchmark.
    """
    rows: List[PeerRow] = []
    if subjects is None:
        subjects = sorted({t[0] for t in store.subjects()})
    for s in subjects:
        try:
            view = Valuer(store, s)
            vv = view.view()
        except MissingEvidence:
            continue
        prof = view.profile()
        sheet = next((prof.sheets[y] for y in reversed(prof.years) if prof.sheets.get(y)), None)
        ratios = {r.id: r.value for r in (sheet.rows if sheet else [])}
        vals = {mid: vv.multiple(mid).value for mid in ("pe", "pb", "dy")}
        vals.update({"net_margin": ratios.get("net-profit-margin"),
                     "revenue_growth": ratios.get("revenue-growth"),
                     "roe": vv.roe[0] if vv.roe else None})
        rows.append(PeerRow(s, vv.kind, vv.currency, vv.year, vals))
    medians: Dict[str, Dict[str, Optional[Decimal]]] = {}
    for kind in sorted({r.kind for r in rows}):
        group = [r for r in rows if r.kind == kind]
        medians[kind] = {}
        for col, _, _ in PEER_COLUMNS:
            got = [r.values[col] for r in group if r.values.get(col) is not None]
            medians[kind][col] = round_to(v.median(got), 1) if len(got) >= 2 else None
    return rows, medians
