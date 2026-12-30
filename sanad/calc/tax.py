"""Which holdings are taxed, which are not, and which cannot be told yet.

This is general information about how a kind of income is usually treated,
for an adviser to take to a tax professional. It is not tax advice, it does
not know the client's full position, and it says so on every result.

**Three answers, never a fourth.** Each kind of income a holding produces
(dividends, interest or profit, capital gains) is `TAXABLE`, `EXEMPT` or
`UNCERTAIN`. A rule fires only when every fact it needs is known. If the
investor's US status, tax residence or a holding's domicile is missing, the
answer is `UNCERTAIN` with the missing fact named; nothing is filled in with a
likely value, because a plausible guess about tax is exactly the error this
module exists to prevent.

**Every rule carries its source and the date it was checked.** Tax law
changes; a rule that has not been re-checked for a year is reported as due
for review rather than silently applied.

Amounts are computed only from income figures supplied with the holding. A
withholding amount is never estimated from an assumed dividend yield.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from sanad.calc.money import D

TAXABLE, EXEMPT, UNCERTAIN = "Taxable", "Tax-exempt", "Tax-uncertain"
DIVIDENDS, INTEREST, GAINS = "Dividends", "Interest or profit", "Capital gains"
INCOME_TYPES = (DIVIDENDS, INTEREST, GAINS)

# The UAE dirham has been pegged to the US dollar at this rate since 1997 (Central Bank of the UAE).
AED_PER_USD = Decimal("3.6725")
US_ESTATE_THRESHOLD_USD = Decimal(60_000)
CHECKED = date(2026, 12, 30)
REVIEW_AFTER_DAYS = 365

NOT_ADVICE = ("General information on how this kind of income is usually treated, from the sources listed. "
              "Not tax advice: the client's full position, other countries and any treaty claim are not "
              "assessed. Confirm with a registered tax adviser before acting.")


@dataclass(frozen=True)
class Source:
    title: str
    url: str


S_UAE_CT = Source("UAE Federal Decree-Law No. 47 of 2022 on the Taxation of Corporations and Businesses, and "
                  "Cabinet Decision No. 49 of 2023 (natural persons: personal investment income is not business "
                  "income; business turnover above AED 1 million is)", "https://tax.gov.ae")
S_UAE_NO_PIT = Source("UAE Ministry of Finance: the UAE levies no personal income tax on individuals",
                      "https://mof.gov.ae")
S_IRS_NRA = Source("IRS Publication 515, Withholding of Tax on Nonresident Aliens (30% on US-source dividends; "
                   "portfolio-interest and bank-deposit exemptions)", "https://www.irs.gov/publications/p515")
S_IRS_519 = Source("IRS Publication 519, US Tax Guide for Aliens (capital gains of nonresident aliens; the "
                   "183-day rule)", "https://www.irs.gov/publications/p519")
S_IRS_TREATIES = Source("IRS, United States Income Tax Treaties A to Z (no income tax treaty with the UAE)",
                        "https://www.irs.gov/businesses/international-businesses/united-states-income-tax-treaties-a-to-z")
S_IRS_ESTATE = Source("IRS, Some nonresidents with US assets must file estate tax returns (US-situs assets "
                      "above USD 60,000; Form 706-NA)",
                      "https://www.irs.gov/individuals/international-taxpayers/some-nonresidents-with-us-assets-must-file-estate-tax-returns")
S_IRS_ABROAD = Source("IRS, US citizens and resident aliens abroad (worldwide income; FBAR and FATCA reporting)",
                      "https://www.irs.gov/individuals/international-taxpayers/us-citizens-and-resident-aliens-abroad")


@dataclass(frozen=True)
class Investor:
    """What the rules need to know about the person. None means not known, never 'probably not'."""
    tax_residence: Optional[str] = None        # ISO country code, e.g. "AE"
    us_person: Optional[bool] = None           # US citizen or green-card holder
    invests_as_business: Optional[bool] = None
    other_tax_residence: Optional[str] = None  # a second country that may tax worldwide income; "" for none
    label: str = ""


PROFILES: Dict[str, Investor] = {
    "uae-non-us": Investor("AE", False, False, "", "UAE tax resident, not a US person, investing personally"),
    "us-person-in-uae": Investor("AE", True, False, "", "US citizen or green-card holder living in the UAE"),
    "unknown": Investor(None, None, None, None, "Residence and status not yet recorded"),
}


@dataclass(frozen=True)
class TaxHolding:
    name: str
    value: Decimal                          # in AED
    kind: str                               # share | sukuk | bond | etf | fund | cash | deposit | token
    domicile: Optional[str] = None          # where the issuer or fund is legally based, ISO code
    pays: Tuple[str, ...] = ()              # the income types it produces
    annual_income: Optional[Decimal] = None # AED a year, if known from the holding's own terms
    us_treasury_or_portfolio_debt: bool = False


@dataclass(frozen=True)
class Treatment:
    income: str
    status: str
    jurisdiction: str
    rule: str
    rate: Optional[Decimal] = None
    missing: Tuple[str, ...] = ()
    sources: Tuple[Source, ...] = ()


@dataclass
class HoldingTax:
    holding: TaxHolding
    treatments: List[Treatment]
    flags: List[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        found = {t.status for t in self.treatments}
        if TAXABLE in found:
            return TAXABLE
        if UNCERTAIN in found or not self.treatments:
            return UNCERTAIN
        return EXEMPT

    @property
    def withheld(self) -> Optional[Decimal]:
        """AED withheld a year, only where an income figure was supplied and one rate applies."""
        rated = [t for t in self.treatments if t.status == TAXABLE and t.rate is not None and t.income != GAINS]
        if not rated or self.holding.annual_income is None:
            return None
        return (D(self.holding.annual_income) * rated[0].rate).quantize(Decimal("0.01"))


def _uae_side(inv: Investor, income: str) -> Treatment:
    """What the UAE does with this income for this person."""
    if inv.tax_residence is None:
        return Treatment(income, UNCERTAIN, "UAE", "Tax residence not recorded.", missing=("tax residence",))
    if inv.tax_residence != "AE":
        return Treatment(income, UNCERTAIN, inv.tax_residence,
                         f"Resident in {inv.tax_residence}: that country's rules are not covered.",
                         missing=(f"{inv.tax_residence} tax rules",))
    if inv.invests_as_business is None:
        return Treatment(income, UNCERTAIN, "UAE", "Whether the person invests as a business is not recorded; "
                         "business income of a natural person above AED 1 million a year is in scope of "
                         "UAE Corporate Tax.", missing=("investing as a business",), sources=(S_UAE_CT,))
    if inv.invests_as_business:
        return Treatment(income, TAXABLE, "UAE", "Investing as a business: UAE Corporate Tax at 9% on taxable "
                         "income above AED 375,000 may apply to business income above AED 1 million turnover.",
                         Decimal("0.09"), sources=(S_UAE_CT,))
    return Treatment(income, EXEMPT, "UAE", "No UAE personal income tax; personal investment income is "
                     "not business income.", sources=(S_UAE_NO_PIT, S_UAE_CT))


def _us_side(inv: Investor, h: TaxHolding, income: str) -> Optional[Treatment]:
    """What the US does, for a US-domiciled holding or a US person. None if the US has no claim."""
    if inv.us_person is None:
        return Treatment(income, UNCERTAIN, "US", "Whether the investor is a US person is not recorded.",
                         missing=("US citizenship or green card",), sources=(S_IRS_ABROAD,))
    if inv.us_person:
        return Treatment(income, TAXABLE, "US", "A US person is taxed by the US on worldwide income, at "
                         "their own US rates; annual filing plus FBAR and FATCA reporting.",
                         sources=(S_IRS_ABROAD,))
    if h.domicile != "US":
        return None
    if income == DIVIDENDS:
        return Treatment(income, TAXABLE, "US", "US-source dividends to a nonresident alien: 30% withheld at "
                         "source. The US has no income tax treaty with the UAE, so no reduced rate applies. "
                         "File a W-8BEN with the broker.", Decimal("0.30"), sources=(S_IRS_NRA, S_IRS_TREATIES))
    if income == INTEREST:
        if h.kind in ("deposit", "cash") or h.us_treasury_or_portfolio_debt:
            return Treatment(income, EXEMPT, "US", "Bank-deposit and portfolio interest paid to a nonresident "
                             "alien is generally exempt from US withholding.", sources=(S_IRS_NRA,))
        return Treatment(income, UNCERTAIN, "US", "US interest is exempt only if it qualifies as portfolio "
                         "interest; the instrument's terms have not been checked.",
                         missing=("whether the interest is portfolio interest",), sources=(S_IRS_NRA,))
    return Treatment(income, EXEMPT, "US", "Capital gains of a nonresident alien are generally not taxed by "
                     "the US, unless present in the US 183 days or more in the year or the gain is from a US "
                     "business.", sources=(S_IRS_519,))


def classify_holding(h: TaxHolding, inv: Investor) -> HoldingTax:
    out = HoldingTax(h, [])
    if h.kind == "token":
        out.treatments = [Treatment(i, UNCERTAIN, "—", "Tokenised and virtual assets: tax treatment depends on "
                                    "the token's legal form, which has not been established.",
                                    missing=("legal form of the token",)) for i in (h.pays or INCOME_TYPES)]
        return out
    if h.domicile is None:
        out.treatments = [Treatment(i, UNCERTAIN, "—", "Where the issuer or fund is domiciled is not recorded.",
                                    missing=("domicile",)) for i in (h.pays or INCOME_TYPES)]
        return out
    for income in (h.pays or ()):
        # Each country with a claim gets its own line; the holding's status is the worst of them.
        out.treatments.append(_uae_side(inv, income))
        us = _us_side(inv, h, income)
        if us is not None:
            out.treatments.append(us)
        if h.kind in ("etf", "fund") and h.domicile not in ("AE", "US"):
            out.treatments.append(Treatment(
                income, UNCERTAIN, h.domicile, f"A fund domiciled in {h.domicile}: tax may be withheld inside "
                "the fund on what it holds, and the fund's country has its own rules for non-resident "
                "investors. Not covered here.", missing=(f"{h.domicile} fund taxation",)))
    if inv.other_tax_residence is None:
        out.flags.append("Taxes in any other country of tax residence are not assessed: it is not recorded.")
    return out


@dataclass
class TaxSummary:
    investor: Investor
    holdings: List[HoldingTax]
    by_status: Dict[str, Decimal]
    withheld: Decimal
    withheld_unknown: List[str]
    us_situs_usd: Decimal
    estate_flag: Optional[str]
    stale_rules: bool
    notice: str = NOT_ADVICE

    @property
    def total(self) -> Decimal:
        return sum(self.by_status.values(), Decimal(0))


def summarise(holdings: Sequence[TaxHolding], inv: Investor, today: Optional[date] = None) -> TaxSummary:
    rows = [classify_holding(h, inv) for h in holdings]
    by = {TAXABLE: Decimal(0), EXEMPT: Decimal(0), UNCERTAIN: Decimal(0)}
    for r in rows:
        by[r.status] += D(r.holding.value)
    withheld, unknown = Decimal(0), []
    for r in rows:
        if any(t.status == TAXABLE and t.rate is not None and t.income != GAINS for t in r.treatments):
            if r.withheld is None:
                unknown.append(r.holding.name)
            else:
                withheld += r.withheld
    # US shares and US funds are US-situs for estate tax; portfolio debt (e.g. Treasuries) generally is not.
    us_aed = sum((D(h.value) for h in holdings if h.domicile == "US" and h.kind in ("share", "etf", "fund", "bond")
                  and not h.us_treasury_or_portfolio_debt), Decimal(0))
    us_usd = (us_aed / AED_PER_USD).quantize(Decimal("1"))
    flag = None
    if us_usd > US_ESTATE_THRESHOLD_USD:
        if inv.us_person is False:
            flag = (f"US-situs holdings of about USD {us_usd:,} are above the USD 60,000 level at which a "
                    "nonresident's estate may owe US estate tax (rates up to 40%). Holding structure is a "
                    "question for the adviser and a tax professional.")
        elif inv.us_person is None:
            flag = (f"US-situs holdings of about USD {us_usd:,}: US estate tax exposure depends on the "
                    "investor's US status, which is not recorded.")
    stale = ((today or date.today()) - CHECKED).days > REVIEW_AFTER_DAYS
    return TaxSummary(inv, rows, by, withheld, unknown, us_usd, flag, stale)


def sample_portfolios() -> Dict[str, List[TaxHolding]]:
    """Two fictional portfolios: the demo client's, and a global one that exercises every rule."""
    fatima = [
        TaxHolding("Developer A shares (UAE)", Decimal(420_000), "share", "AE", (DIVIDENDS, GAINS)),
        TaxHolding("Developer A sukuk 2028 (UAE)", Decimal(200_000), "sukuk", "AE", (INTEREST, GAINS), Decimal(11_000)),
        TaxHolding("UAE equity ETF", Decimal(500_000), "etf", "AE", (DIVIDENDS, GAINS)),
        TaxHolding("Bank B shares (UAE)", Decimal(380_000), "share", "AE", (DIVIDENDS, GAINS), Decimal(9_000)),
        TaxHolding("Cash at a UAE bank", Decimal(500_000), "deposit", "AE", (INTEREST,)),
    ]
    global_ = [
        TaxHolding("US technology shares", Decimal(735_000), "share", "US", (DIVIDENDS, GAINS), Decimal(5_500)),
        TaxHolding("US Treasury bills", Decimal(367_250), "bond", "US", (INTEREST, GAINS), Decimal(15_000), True),
        TaxHolding("UAE bank shares", Decimal(400_000), "share", "AE", (DIVIDENDS, GAINS), Decimal(20_000)),
        TaxHolding("Global equity UCITS ETF (Ireland)", Decimal(300_000), "etf", "IE", (DIVIDENDS, GAINS)),
        TaxHolding("Tokenised Dubai Marina tower (fictional)", Decimal(100_000), "token", "AE", (INTEREST, GAINS)),
        TaxHolding("Private fund, domicile not recorded", Decimal(150_000), "fund", None, (DIVIDENDS, GAINS)),
    ]
    return {"Client FATIMA (fictional)": fatima, "Sample global portfolio (fictional)": global_}
