"""The flagship demo, run through the real calculator.

Every number below is INVENTED for the demo. No real company data is used — real figures
arrive only once the Filings Reader has extracted them from actual filings with page
citations. The point of this script is to prove the maths works end to end.

Run:  .venv/Scripts/python.exe demo_refinancing_wall.py
"""

import sys
from datetime import date
from decimal import Decimal

# The Windows console defaults to a legacy code page, which cannot print box characters.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from sanad.calc.debt import (
    DebtKind, Obligation, RateBasis, describe_wall, interest_cover,
    maturity_wall, net_debt, rate_stress_test,
)
from sanad.calc.money import round_to
from sanad.calc.portfolio import (
    FundHoldings, Holding, Portfolio, describe_portfolio_wall,
    hidden_concentration, look_through, portfolio_debt_wall,
)
from sanad.calc.sharia import ScreenInputs, screen_all
from sanad.calc.valuation import EbitdaFigure, EnterpriseValue, LeaseBasis, ev_ebitda

AS_AT = date(2026, 9, 30)
AED = "AED '000"


def rule(title: str) -> None:
    print(f"\n{'─' * 72}\n {title}\n{'─' * 72}")


# ═══════════════════════════════════════════════ 1. the developer's debt
rule("1. DEBT DETECTIVE — Developer A, Q3 2026 (invented figures)")

obligations = [
    Obligation("Sukuk 2028", 1_200_000, kind=DebtKind.SUKUK, rate=Decimal("0.055"),
               basis=RateBasis.FIXED, maturity=date(2027, 12, 31), page=48),
    Obligation("Term loan — bank syndicate", 800_000, rate=Decimal("0.0625"),
               basis=RateBasis.FLOATING, maturity=date(2029, 6, 30), page=47),
    Obligation("Revolving facility", 300_000, rate=Decimal("0.06"),
               basis=RateBasis.FLOATING, maturity=date(2027, 3, 31), page=47),
    Obligation("Lease liabilities", 450_000, kind=DebtKind.LEASE, rate=Decimal("0.05"),
               basis=RateBasis.FIXED, maturity=date(2033, 12, 31), page=52),
]
CASH = 600_000
EBIT = 420_000

wall = maturity_wall(obligations, AS_AT)
for line in describe_wall(wall):
    print(f"  {line}")

nd = net_debt(obligations, CASH)
print(f"\n  Net debt without leases : {nd.excluding_leases:>12,.0f}  {AED}")
print(f"  Net debt with leases    : {nd.including_leases:>12,.0f}  {AED}")
print(f"  Due within 24 months    : {wall.due_within(24):>12,.0f}  "
      f"({round_to(wall.due_within(24) / wall.total * 100, 1)}% of borrowings)")


# ═══════════════════════════════════════════════ 2. the stress test
rule("2. RATE STRESS TEST — what a rate rise does to interest cover")

stress = rate_stress_test(obligations, EBIT, AS_AT, shocks_bp=(0, 100, 200, 300),
                          minimum_cover=2, refinance_within_months=24)
print(f"  {'Shock':>8} {'Finance cost':>14} {'Interest cover':>16}   Status")
for p in stress.points:
    cover = "n/a" if p.interest_cover is None else f"{round_to(p.interest_cover, 2)}x"
    status = "BREACH" if p.breaches else "ok"
    print(f"  {'+' + str(p.shock_bp) + 'bp':>8} {p.finance_cost:>14,.0f} {cover:>16}   {status}")

print(f"\n  Minimum cover required  : {stress.minimum_cover}x")
if stress.breaks_at is not None:
    print(f"  ⚠ Cover breaks at       : +{stress.breaks_at}bp")
print(f"  Repricing drives it     : {', '.join(stress.drivers)}")


# ═══════════════════════════════════════════ 3. the valuation challenge
rule("3. CHALLENGE — the valuation disputes the debt finding")

ev = EnterpriseValue(equity_value=Decimal(6_000_000),
                     net_debt_excluding_leases=Decimal(nd.excluding_leases),
                     lease_liabilities=Decimal(450_000))
ebitda = EbitdaFigure(Decimal(760_000), LeaseBasis.POST_IFRS16,
                      lease_expense_addback=Decimal(60_000))

right = ev_ebitda(ev, ebitda)
print(f"  Correct multiple (both sides post-IFRS 16) : {round_to(right.multiple, 2)}x")
print(f"    EV {right.enterprise_value:,.0f} / EBITDA {right.ebitda:,.0f}")

wrong = Decimal(ev.on(LeaseBasis.PRE_IFRS16)) / ebitda.value
print(f"\n  If leases were left out of EV by mistake    : {round_to(wrong, 2)}x")
print(f"    → the company would look {round_to((1 - wrong / right.multiple) * 100, 1)}% "
      "cheaper than it is")
print("  The consistency check blocks that pairing, so it cannot be published.")


# ═══════════════════════════════════════════════ 4. the Sharia screen
rule("4. SHARIA SCREEN — every method, with and without leases")

screen = screen_all(ScreenInputs(
    company="Developer A",
    interest_bearing_debt=Decimal(2_300_000),       # excludes leases
    lease_liabilities=Decimal(450_000),
    market_cap=Decimal(7_800_000),
    avg_market_cap_36m=Decimal(7_200_000),
    total_assets=Decimal(9_400_000),
    business_activity_compliant=True,
))
for line in screen.summary():
    print(f"  {line}")


# ═══════════════════════════════════════ 5. the client's portfolio
rule("5. PORTFOLIO LENS — Fatima (fictional client)")

portfolio = Portfolio("Fatima", [
    Holding("Developer A shares", 420_000, issuer="DEV_A", kind="share"),
    Holding("UAE equity ETF", 500_000, kind="etf", fund_id="UAE_ETF"),
    Holding("Bank B shares", 380_000, issuer="BANK_B", kind="share"),
    Holding("Developer A sukuk 2028", 200_000, issuer="DEV_A", kind="sukuk"),
], cash=500_000)

funds = {"UAE_ETF": FundHoldings("UAE_ETF", date(2026, 8, 31), {
    "DEV_A": Decimal("0.18"), "BANK_B": Decimal("0.22"), "BANK_C": Decimal("0.15"),
}, unmatched_weight=Decimal("0.45"))}

lt = look_through(portfolio, funds, AS_AT)
print(f"  Portfolio value: {lt.total_value:,.0f} {AED}\n")
print(f"  {'Issuer':<10} {'Direct':>12} {'Via funds':>12} {'Total':>12} {'Share':>8}  Hidden")
for e in lt.ranked():
    share = lt.share_of(e.issuer)
    print(f"  {e.issuer:<10} {e.direct:>12,.0f} {e.via_funds:>12,.0f} "
          f"{e.total:>12,.0f} {round_to(share * 100, 1):>7}%  "
          f"{'yes' if e.is_hidden else '-'}")
print(f"  {'unmatched':<10} {lt.unmatched_value:>12,.0f}"
      "   (ETF holdings not matched to the registry)")

breaches = hidden_concentration(portfolio, funds, single_issuer_limit="0.30", as_at=AS_AT)
print(f"\n  Rule R4 — single issuer limit 30%:")
if breaches:
    for b in breaches:
        print(f"    RED  {b.issuer}: {round_to(b.share * 100, 1)}% "
              f"({'hidden — ' if b.hidden else ''}{', '.join(b.sources)})")
else:
    print("    GREEN — no issuer above the limit")


# ═══════════════════════════════════════ 6. the signature capability
rule("6. PORTFOLIO DEBT WALL ⭐ — the whole portfolio's maturities")

issuer_obligations = {
    "DEV_A": obligations,
    "BANK_B": [Obligation("Senior notes 2031", 2_000_000, kind=DebtKind.BOND,
                          rate=Decimal("0.045"), basis=RateBasis.FIXED,
                          maturity=date(2031, 6, 30))],
}
pw = portfolio_debt_wall(
    portfolio, issuer_obligations,
    {"DEV_A": EBIT, "BANK_B": 1_400_000},
    AS_AT, funds=funds, shock_bp=200, minimum_cover=2,
)
for line in describe_portfolio_wall(pw):
    print(f"  {line}")

if pw.breaking_holdings:
    print()
    for b in pw.breaking_holdings:
        print(f"  ⚠ {b['issuer']} — cover falls "
              f"{round_to(b['cover_base'], 2)}x → {round_to(b['cover_stressed'], 2)}x "
              f"(minimum {b['minimum']}x), {round_to(b['share'] * 100, 1)}% of portfolio")

rule("WHAT THIS PROVES")
print("""  The arithmetic behind six signature skills runs end to end:
    maturity-wall · rate-stress-test · ifrs16-consistency-check
    sharia-multi-method · hidden-concentration-check · portfolio-debt-wall

  102 tests cover the edge cases. What is NOT done: no real filing has been read,
  so every figure above is invented. The Filings Reader is the next build step —
  it replaces these hand-written inputs with extracted facts carrying page numbers.""")
print()
