"""Tax view: which holdings are taxed, which are not, and which cannot be told yet."""

from __future__ import annotations

from decimal import Decimal
from html import escape

import streamlit as st

from sanad.calc import tax
from ui.components import header, html, metric, section, table

TONE = {tax.TAXABLE: "warn", tax.EXEMPT: "ok", tax.UNCERTAIN: "neutral"}


def _aed(v: Decimal) -> str:
    return f"AED {v:,.0f}"


def render() -> None:
    header("Tax view", "How each holding's income is usually taxed for this kind of investor, the rule and its "
                       "source. Where a fact is missing, the holding is marked uncertain and the missing fact is named.")
    html(f'<div class="demo-bar" role="note"><b>Not tax advice.</b> {escape(tax.NOT_ADVICE)}</div>')

    portfolios = tax.sample_portfolios()
    a, b = st.columns(2)
    which = a.selectbox("Portfolio", list(portfolios), key="tax-pf",
                        help="Both portfolios are fictional. SANAD holds no real client data.")
    prof = b.selectbox("Investor", list(tax.PROFILES), format_func=lambda k: tax.PROFILES[k].label, key="tax-inv",
                       help="Only these three are covered. Anything else is reported as uncertain.")
    s = tax.summarise(portfolios[which], tax.PROFILES[prof])
    if s.stale_rules:
        st.warning(f"These rules were last checked on {tax.CHECKED:%d %b %Y}, more than a year ago. "
                   "Re-check them before relying on this view.")

    total = s.total or Decimal(1)
    c = st.columns(4)
    for col, status, what in ((c[0], tax.TAXABLE, "At least one kind of income from these holdings is taxed."),
                              (c[1], tax.EXEMPT, "Every kind of income these holdings produce is untaxed for this investor."),
                              (c[2], tax.UNCERTAIN, "A fact the rules need is missing, or the case is not covered.")):
        with col:
            metric(status, _aed(s.by_status[status]), what, TONE[status],
                   note=f"{s.by_status[status] / total:.0%} of the portfolio")
    with c[3]:
        metric("Withheld a year", _aed(s.withheld),
               "Tax taken at source on income figures supplied with the holdings. Never estimated from an assumed yield.",
               note=(f"not computed for {len(s.withheld_unknown)} holding(s): no income figure"
                     if s.withheld_unknown else "from the holdings' stated income"))
    if s.estate_flag:
        st.warning(s.estate_flag, icon=":material/account_balance:")

    section("Holdings", "status is the strictest of the countries with a claim")
    table([{"Holding": r.holding.name, "Value": _aed(r.holding.value), "Status": r.status,
            "Income": " · ".join(sorted({t.income for t in r.treatments})) or "—",
            "Countries with a claim": ", ".join(sorted({t.jurisdiction for t in r.treatments})) or "—",
            "Withheld a year": _aed(r.withheld) if r.withheld is not None else "—"} for r in s.holdings])

    section("The rules applied", "open a holding to see each rule, what is missing and the source")
    for r in s.holdings:
        with st.expander(f"{r.holding.name} · {r.status}"):
            for t in r.treatments:
                rate = f" at {t.rate:.0%}" if t.rate is not None else ""
                missing = (f'<div class="note"><b>Missing:</b> {escape(", ".join(t.missing))}</div>' if t.missing else "")
                srcs = "".join(f'<li><a href="{escape(x.url)}" target="_blank" rel="noopener">{escape(x.title)}</a></li>'
                               for x in t.sources)
                html(f'<div class="row"><div class="b"><span class="st {TONE[t.status]}">{escape(t.status)}</span> '
                     f'<b>{escape(t.income)}</b> · {escape(t.jurisdiction)}{escape(rate)}'
                     f'<div class="note">{escape(t.rule)}</div>{missing}'
                     + (f'<ul class="note" style="margin:.2rem 0 0 1.1rem">{srcs}</ul>' if srcs else "")
                     + '</div></div>')
            for f in r.flags:
                html(f'<div class="note">{escape(f)}</div>')

    section("Assumptions")
    inv = s.investor
    html('<ul class="note" style="margin-left:1.1rem">'
         f'<li>Investor: {escape(inv.label)}.</li>'
         f'<li>Values are in AED. US dollar amounts use the Central Bank of the UAE peg, AED {tax.AED_PER_USD} per USD.</li>'
         f'<li>Rules last checked on {tax.CHECKED:%d %b %Y} against the sources listed with each rule.</li>'
         '<li>Not covered: any other country\'s tax, treaty claims, inheritance outside the US, VAT, '
         'Zakat, and tax on the client\'s other income.</li></ul>')
