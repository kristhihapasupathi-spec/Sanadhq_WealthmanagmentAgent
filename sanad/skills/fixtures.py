"""Test inputs for the skill runner.

Every figure here is INVENTED. These exist so each skill can be executed and proved to
work before a single real filing has been read. When the Filings Reader is built, these
inputs are replaced by extracted facts carrying page numbers — the skills themselves do
not change.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sanad.calc.debt import Covenant, DebtKind, Obligation, RateBasis
from sanad.calc.liquidity import Curve
from sanad.calc.portfolio import FundHoldings, Holding, Portfolio
from sanad.calc.rules import Profile
from sanad.calc.sharia import ScreenInputs
from sanad.calc.valuation import CostOfCapital, EbitdaFigure, EnterpriseValue, LeaseBasis

AS_AT = date(2026, 9, 30)


def developer() -> dict:
    """A property developer with sukuk, bank debt and material leases."""
    obligations = [
        Obligation("Sukuk 2028", 1_200_000, kind=DebtKind.SUKUK, rate=Decimal("0.055"),
                   basis=RateBasis.FIXED, maturity=date(2027, 12, 31), page=48),
        Obligation("Term loan — syndicate", 800_000, rate=Decimal("0.0625"),
                   basis=RateBasis.FLOATING, maturity=date(2029, 6, 30), page=47),
        Obligation("Revolving facility", 300_000, rate=Decimal("0.06"),
                   basis=RateBasis.FLOATING, maturity=date(2027, 3, 31), page=47),
        Obligation("Lease liabilities", 450_000, kind=DebtKind.LEASE, rate=Decimal("0.05"),
                   basis=RateBasis.FIXED, maturity=date(2033, 12, 31), page=52),
    ]
    return {
        "as_at": AS_AT, "obligations": obligations, "cash": 600_000, "ebit": 420_000,
        "covenants": [Covenant("Minimum interest cover", "interest_cover", Decimal(2), "min")],
        "sharia_inputs": ScreenInputs(
            company="Developer A",
            interest_bearing_debt=Decimal(2_300_000), lease_liabilities=Decimal(450_000),
            market_cap=Decimal(7_800_000), avg_market_cap_36m=Decimal(7_200_000),
            total_assets=Decimal(9_400_000), business_activity_compliant=True),
        "ev": EnterpriseValue(equity_value=Decimal(6_000_000),
                              net_debt_excluding_leases=Decimal(1_700_000),
                              lease_liabilities=Decimal(450_000)),
        "ebitda": EbitdaFigure(Decimal(760_000), LeaseBasis.POST_IFRS16,
                               lease_expense_addback=Decimal(60_000)),
        "wacc": CostOfCapital(
            risk_free_rate=Decimal("0.045"),      # US Treasury — the dirham is pegged
            country_risk_premium=Decimal("0.01"), equity_risk_premium=Decimal("0.055"),
            beta=Decimal("1.05"), cost_of_debt=Decimal("0.058"),
            equity_weight=Decimal("0.62")),
        "non_compliant_income": 2_400_000, "shares_outstanding": 7_800_000_000,
        "shares_held": 500_000,
    }


def bank() -> dict:
    """An Islamic bank with an AT1 perpetual sukuk."""
    return {
        "as_at": AS_AT,
        "obligations": [
            Obligation("AT1 perpetual sukuk", 1_100_000, kind=DebtKind.SUKUK,
                       rate=Decimal("0.065"), perpetual=True, payments_cancellable=True,
                       first_call=date(2030, 6, 30), page=61),
            Obligation("Senior notes 2031", 2_000_000, kind=DebtKind.BOND,
                       rate=Decimal("0.045"), maturity=date(2031, 6, 30), page=60),
        ],
        "gross_financing": 23_300_000, "deposits": 27_500_000,
        "cet1": 4_000_000, "tier1": 5_100_000, "total_capital": 6_200_000,
        "rwa": 30_000_000, "npf": 1_235_000,
        "roe": "0.148", "coe": "0.112", "growth": "0.03",
    }


def sukuk() -> dict:
    """One listed sukuk, measured against the dirham government curve."""
    return {
        "face": 1_000_000, "rate": "0.055", "years": "4.0",
        "instrument_yield": "0.059",
        # Points from the 2026 Ministry of Finance auctions (yields as reported).
        "curve": Curve(points=[("1.0", "0.0366"), ("2.0", "0.0449"), ("5.0", "0.0448")],
                       as_at=date(2026, 7, 31)),
    }


def client() -> dict:
    """A fictional client: Sharia mandate, cash needed in two years."""
    pf = Portfolio("Fatima", [
        Holding("Developer A shares", 420_000, issuer="DEV_A", kind="share"),
        Holding("Developer A sukuk 2028", 200_000, issuer="DEV_A", kind="sukuk"),
        Holding("UAE equity ETF", 500_000, kind="etf", fund_id="UAE_ETF"),
        Holding("Bank B shares", 380_000, issuer="BANK_B", kind="share"),
    ], cash=500_000)

    funds = {"UAE_ETF": FundHoldings("UAE_ETF", date(2026, 8, 31), {
        "DEV_A": Decimal("0.18"), "BANK_B": Decimal("0.22"), "BANK_C": Decimal("0.15"),
    }, unmatched_weight=Decimal("0.45"))}

    profile = Profile(
        client_ref="FATIMA", classification="ordinary",
        max_stress_loss=Decimal("0.15"), single_issuer_limit=Decimal("0.30"),
        sector_limit=Decimal("0.45"), refinancing_limit=Decimal("0.15"),
        required_return=Decimal("0.06"), horizon_years=10,
        planned_outflows=[(date(2028, 9, 1), Decimal(200_000))],
        emergency_reserve=Decimal(100_000), max_days_to_exit=30,
        purification_required=True,
        permitted_instruments={"share", "sukuk", "etf", "cash"},
        foreign_limits_apply=False,
        sharia_method="Total-assets basis (index-provider style)",
        signed_off_on=date(2025, 10, 1), review_months=12)

    dev = developer()
    return {
        "as_at": AS_AT, "portfolio": pf, "funds": funds, "profile": profile,
        "issuer_obligations": {"DEV_A": dev["obligations"], "BANK_B": bank()["obligations"]},
        "issuer_ebit": {"DEV_A": dev["ebit"], "BANK_B": 1_400_000},
        "liquidity_rows": [("Developer A shares", 420_000, 2_100_000),
                           ("Bank B shares", 380_000, 9_400_000),
                           ("Developer A sukuk 2028", 200_000, None)],
        "opening_cash": 500_000,
        "inflows": [(date(2027, 3, 31), Decimal(11_000), "Sukuk profit payment"),
                    (date(2027, 12, 31), Decimal(200_000), "Sukuk 2028 maturity"),
                    (date(2028, 3, 31), Decimal(9_000), "Dividends")],
        "outflows": [(date(2028, 9, 1), Decimal(200_000), "University fees")],
        "fund_value": 500_000, "ter": "0.0075",
        "fund_returns": ["0.082", "0.061", "0.094"],
        "bench_returns": ["0.090", "0.067", "0.101"],
    }


def evidence_for(f: dict) -> dict:
    """Assemble what the rule engine needs, from the calculators that can run."""
    from sanad.calc import portfolio as pf_mod
    from sanad.calc import liquidity as lq
    from sanad.calc import sharia as sh

    lt = pf_mod.look_through(f["portfolio"], f["funds"], f["as_at"])
    wall = pf_mod.portfolio_debt_wall(f["portfolio"], f["issuer_obligations"],
                                      f["issuer_ebit"], f["as_at"], funds=f["funds"])
    breaches = pf_mod.hidden_concentration(f["portfolio"], f["funds"],
                                           f["profile"].single_issuer_limit, f["as_at"])
    ladder = lq.income_ladder(f["opening_cash"], f["inflows"], f["outflows"])
    liquid = lq.liquid_value(f["liquidity_rows"], within_days=30) + f["portfolio"].cash

    screens = {"DEV_A": sh.screen_all(developer()["sharia_inputs"])}
    kinds = {h.kind for h in f["portfolio"].holdings} | {"cash"}

    # Anything that genuinely needs data we do not have is left as None, so its rule
    # reports UNKNOWN. Putting a plausible placeholder here would make the rule look
    # tested when it is not — the exact failure the rule engine exists to prevent.
    return {
        "as_at": f["as_at"],
        "sharia_by_issuer": screens,
        "liquid_value": liquid,
        "concentration_breaches": breaches,
        "refinancing_24m": wall.exposure_24m,
        "stable_value": f["portfolio"].cash + Decimal(200_000),
        "instrument_kinds": kinds,
        "income_ladder": ladder,
        "stress_loss_share": None,     # needs licensed prices to value the stressed portfolio
        "expected_return": None,       # needs the valuation engine across every holding
        "portfolio_duration": None,    # needs market prices for the fixed-income holdings
        "foreign_headroom": None,      # needs the exchanges' foreign-ownership data
    }


# ───────────────────────────────────────────────── recorded real filing data
# Everything above this line is invented. Everything below is real: the verbatim
# text pypdf extracted from page 13 of Aldar's FY2025 results presentation, and
# facts recorded from an actual Filings Reader run against it on 1 Nov 2026.
#
# It is embedded rather than read from data/filings/ so the skill runner stays
# portable and offline. The live path is `python -m sanad read <pdf>`.

ALDAR_DOC = "aldar-fy2025-results-presentation.pdf"

ALDAR_PAGE_13 = (
    '1 Includes AED 5.5bn of Subordinated Hybrid notes issued in 2025 by Aldar Properties PJSC\n'
    '2 Calculated based on financial disclosures excluding IFRS 16 liabilities \n'
    '3 Unrestricted cash includes escrow balances for all projects with over 20% progress and projects with less than 20% progress when approval is obtained from relevant authority \n'
    'Total escrow balance is AED 18.0bn\n'
    'ROBUST GROUP BALANCE SHEET SUPPORTING GROWTH \n'
    'Robust Group liquidity of AED 30.6bn\n'
    '(AED mn) 31 Dec 25 31 Dec 24\n'
    'Debt1 25,187 16,386\n'
    'Cash 21,335 15,136\n'
    'Total Equity 48,752 42,796\n'
    'Gross Debt to Total Assets 23% 19%\n'
    'Net Debt to Adj. EBITDA 2 1.0x 0.8x\n'
    'Adj. EBITDA to Interest expense 2 7.6x 7.9x\n'
    'Secured Debt to Total Assets 0.7% 0.3%\n'
    '1\n'
    'Free & \n'
    'unrestricted \n'
    'cash 3\n'
    '14.2\n'
    'Committed \n'
    'undrawn bank \n'
    'facilities \n'
    ' 16.4 \n'
    'Available liquidity (AED bn)\n'
    'FY 25\n'
    'Bank debt\n'
    '11.1\n'
    'Senior Public Debt\n'
    '8.4\n'
    'Subordinated \n'
    'Hybrid Notes\n'
    '5.5\n'
    'Outstanding Debt (AED bn)\n'
    'FY 25\n'
    'FY 2025 Results Presentation      I        13\n'
    '1.1\n'
    '0.6 2.1\n'
    '5.2\n'
    '2.1\n'
    '1.8\n'
    '6.6\n'
    '5.5\n'
    '2026 2027 2028 2029 2030 >2031\n'
    'Debt Maturity Profile (AED bn)\n'
    'Bank Debt Drawn Senior Public Debt Subordinated Hybrid Notes'
)

ALDAR_PAGES = {13: ALDAR_PAGE_13}


def aldar_facts() -> list:
    """Six facts recorded from the real run, each with its verbatim quote."""
    from sanad.agents.evidence import Fact

    def f(key, value, unit, period, quote, note=""):
        return Fact(key=key, value=Decimal(value), unit=unit, period=period,
                    doc=ALDAR_DOC, page=13, quote=quote,
                    agent="filings-reader", note=note)

    return [
        f("total_debt", "25187", "AED_MN", "FY2025", "Debt1 25,187 16,386",
          "includes AED 5.5bn subordinated hybrid notes"),
        f("cash", "21335", "AED_MN", "FY2025", "Cash 21,335 15,136"),
        f("total_equity", "48752", "AED_MN", "FY2025", "Total Equity 48,752 42,796"),
        f("gross_debt_to_total_assets", "23", "PERCENT", "FY2025",
          "Gross Debt to Total Assets 23% 19%"),
        f("net_debt_to_ebitda", "1.0", "TIMES", "FY2025",
          "Net Debt to Adj. EBITDA 2 1.0x 0.8x", "excludes IFRS 16 liabilities"),
        f("ebitda_to_interest", "7.6", "TIMES", "FY2025",
          "Adj. EBITDA to Interest expense 2 7.6x 7.9x",
          "excludes IFRS 16 liabilities"),
    ]


def aldar_recorded_reply() -> str:
    """A reply recorded from the real run, abridged to four facts.

    The last entry is the failure mode this guard exists for: a true statement
    about Aldar whose quote is nowhere on page 13. The reader refuses it.
    """
    return """[
      {"key": "total_debt", "value": "25187", "unit": "AED_MN", "period": "FY2025",
       "quote": "Debt1 25,187 16,386",
       "note": "includes AED 5.5bn subordinated hybrid notes"},
      {"key": "cash", "value": "21335", "unit": "AED_MN", "period": "FY2025",
       "quote": "Cash 21,335 15,136"},
      {"key": "net_debt_to_ebitda", "value": "1.0", "unit": "TIMES",
       "period": "FY2025", "quote": "Net Debt to Adj. EBITDA 2 1.0x 0.8x",
       "note": "excludes IFRS 16 liabilities"},
      {"key": "net_profit", "value": "8800", "unit": "AED_MN", "period": "FY2025",
       "quote": "Net profit after tax rose 36% to AED 8.8 billion"}
    ]"""


def aldar_leverage_facts():
    """The page-13 figures a hybrid-basis answer needs.

    Every quote below is verified against ALDAR_PAGE_13 above, so these skills
    run offline with no model call and no database. The live equivalents come
    from `sanad ingest`, which holds the same figures plus the rest of the run.
    """
    from decimal import Decimal as _D

    from sanad.agents.evidence import Fact

    def f(key, value, unit, quote):
        return Fact(key=key, value=_D(value), unit=unit, period="AT-2025-12-31",
                    subject="aldar", doc=ALDAR_DOC, page=13, quote=quote,
                    agent="filings-reader")

    return [
        f("total_debt", "25187", "AED_MN", "25,187"),
        f("outstanding_subordinated_hybrid_notes", "5.5", "AED_BN",
          "Subordinated"),
        f("free_unrestricted_cash", "14.2", "AED_BN", "14.2"),
    ]


def token_offering() -> dict:
    """A fictional tokenized tower, with the fee stack a real one carries.

    The figures are shaped like the Dubai programme: a high-single-digit
    gross rental yield, a platform fee, a management fee, custody, and an
    advertised same-day exit that the observed market does not support.
    Nothing here is taken from a real offering -- it is a fixture, so that
    the check can be demonstrated without naming anyone's product.
    """
    from sanad.calc.tokenized import TokenOffering

    return {
        "offering": TokenOffering(
            token_id="TOK-PROP-001",
            asset="A residential tower, Dubai Marina (fictional)",
            sponsor="DEV_A",
            claimed_asset_value=Decimal("130000000"),
            tokens_issued=Decimal("130000"),
            gross_yield=Decimal("0.08"),
            fees={"platform": Decimal("0.015"),
                  "management": Decimal("0.0125"),
                  "custody": Decimal("0.005")},
            advertised_days_to_exit=1,
            observed_days_to_exit=95,
            instrument_kind="token",
        ),
        # What the sponsor's own audited balance sheet carries the asset at,
        # printed to the nearest million.
        "filed_value": Decimal("100"),
        "filed_scale": Decimal("1000000"),
        "filed_decimals": 0,
        "weight": Decimal("0.40"),
    }


def bank_capital() -> dict:
    """An Islamic bank's regulatory capital at two year-ends.

    Invented figures, in the shape a Basel III pillar 3 disclosure prints them:
    the three capital layers and the three risk-weighted asset components, at a
    closing and an opening date so a ratio's move can be attributed.

    The minimums are the one exception to this file's invent-everything rule.
    They are the Central Bank of the UAE's published floors, because a floor is
    regulation rather than a figure about any particular bank, and a headroom
    skill measured against an invented floor would be testing nothing.
    """
    return {
        "cet1": 36_900_000, "at1": 7_350_000, "tier2": 2_100_000,
        "rwa_credit": 272_800_000, "rwa_market": 3_200_000,
        "rwa_operational": 22_900_000,
        "opening": {
            "cet1": 34_000_000, "at1": 10_100_000, "tier2": 2_900_000,
            "rwa_credit": 234_000_000, "rwa_market": 2_100_000,
            "rwa_operational": 21_100_000,
        },
        "minimums": {"cet1": "11.07", "tier1": "12.57", "car": "14.57"},
    }


def routed_store():
    """An evidence store with one subject's capital components in it.

    The router decides what can be answered by attempting each analysis against
    a store, so its fixture has to be a store rather than a bag of numbers. The
    subject name is deliberately not a real issuer: the router must not be able
    to recognise a company, only the figures read about it.
    """
    from sanad.agents.evidence import Fact
    from sanad.agents.store import SqliteEvidenceStore

    page = (
        "Total CET 1 Capital 36,900,000 Additional Tier 1 Capital 7,350,000 "
        "Tier 2 Capital 2,100,000 Credit risk 272,800,000 "
        "Market risk 3,200,000 Operational risk 22,900,000 "
        "Capital adequacy ratio 15.5"
    )
    f = bank_capital()
    rows = [
        ("total_cet1_capital", f["cet1"], "Total CET 1 Capital 36,900,000"),
        ("total_additional_tier1_capital", f["at1"],
         "Additional Tier 1 Capital 7,350,000"),
        ("total_tier2_capital", f["tier2"], "Tier 2 Capital 2,100,000"),
        ("rwa_credit_risk", f["rwa_credit"], "Credit risk 272,800,000"),
        ("rwa_market_risk", f["rwa_market"], "Market risk 3,200,000"),
        ("rwa_operational_risk", f["rwa_operational"], "Operational risk 22,900,000"),
    ]
    store = SqliteEvidenceStore(":memory:")
    for key, value, quote in rows:
        store.add(Fact(key=key, value=Decimal(value), unit="AED_000",
                       period="AT-2025-12-31", subject="a-listed-bank",
                       doc="pillar-3-disclosure.pdf", page=204, quote=quote,
                       agent="filings-reader"), {204: page})
    return store


def client_file():
    """A client file with two signed policy versions and one suitability run.

    The persona is invented, as every client in this project is: the store
    refuses a record that is not marked fictional, because SANAD has not met
    the obligations that UAE Federal Decree-Law No. 45 of 2021 places on anyone
    holding real personal data. See LEGAL.md.

    Two versions rather than one, so the skills that read history have history
    to read -- a single-version fixture would let a version-aware skill pass
    while being version-blind.
    """
    from dataclasses import replace

    from sanad.agents.clients import Client, SqliteClientStore
    from sanad.calc.rules import run_rules

    f = client()
    store = SqliteClientStore(":memory:")
    store.add_client(Client(ref=f["profile"].client_ref,
                            classification=f["profile"].classification,
                            fictional=True))
    store.save_ips(f["profile"], signed_off_on=date(2025, 10, 1))
    store.record_suitability(f["profile"].client_ref,
                             run_rules(f["profile"], evidence_for(f)),
                             as_at=f["as_at"])
    # The client tightened the stress-loss limit, which supersedes the policy
    # the run above was judged against.
    store.save_ips(replace(f["profile"], max_stress_loss=Decimal("0.10")),
                   signed_off_on=date(2026, 11, 1))
    return store


def forecast_desk() -> dict:
    """An invented issuer's revenue for three years, the third read late.

    Two years are in evidence when the forecast is frozen; the third arrives
    afterwards, which is the order a real forecast desk lives in. Everything is
    in memory, so running the skill registry writes nothing to disk.
    """
    from sanad.agents.evidence import Fact
    from sanad.agents.forecasts import ForecastStore
    from sanad.agents.store import SqliteEvidenceStore

    pages = {10: "Revenue 1,000 for 2023. Revenue 1,100 for 2024.",
             11: "Revenue 1,155 for 2025."}

    def rev(period, value, page, quote):
        return Fact(key="revenue", value=Decimal(value), unit="AED_MN",
                    period=period, doc="acme-annual-report.pdf", page=page,
                    quote=quote, agent="filings-reader", subject="acme")

    evidence = SqliteEvidenceStore(":memory:")
    evidence.add(rev("FY2023", "1000", 10, "Revenue 1,000"), pages)
    evidence.add(rev("FY2024", "1100", 10, "Revenue 1,100"), pages)
    return {"evidence": evidence, "log": ForecastStore(":memory:"),
            "pages": pages, "late_actual": rev("FY2025", "1155", 11, "Revenue 1,155"),
            "made_at": "2025-03-01", "revised_at": "2025-09-01",
            "backtest_at": "2025-06-30"}
