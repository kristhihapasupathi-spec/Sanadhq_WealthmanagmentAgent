"""Companies: one listed company at a time, from its filings.

Profile, health, valuation, bank and evidence, in five tabs. Every number on the
page is either read from a filing (with its page), calculated by SANAD's
decimal calculators from read figures (marked calculated), or a person's own
assumption (marked as theirs and never published as SANAD's answer). Nothing
in between: a figure nobody read is shown as not read.
"""

from __future__ import annotations

from decimal import Decimal
from html import escape
from typing import List

import altair as alt
import pandas as pd
import streamlit as st

from sanad.agents.analyst import MissingEvidence
from sanad.agents.bankreview import REGULATION, bank_review
from sanad.agents.profile import DERIVED, DISPUTED, MISSING, NOT_APPLICABLE, company_profile
from sanad.agents.valuer import BLOCKED, PEER_COLUMNS, peers, valuation
from sanad.calc import valuation as v
from sanad.calc.money import in_millions
from sanad import markets
from sanad.labels import when
from ui import data, theme
from ui.components import confirm_decision, empty, header, html, metric, section, status, table

SERIES = [theme.EMERALD, theme.GOLD_DEEP]


@st.cache_data(ttl=600, show_spinner=False)
def _subjects(facts: int) -> List[str]:
    """Companies with enough read to show: a profile or a bank review."""
    store, out = data.store(), []
    for s in sorted({t[0] for t in store.subjects()}):
        for build in (company_profile, bank_review):
            try:
                build(store, s)
            except MissingEvidence:
                continue
            out.append(s)
            break
    return out


@st.cache_data(ttl=600, show_spinner=False)
def _peers(facts: int):
    return peers(data.store())


def render() -> None:
    header("Companies", "Each listed company from its own filings: what it reported, how healthy it is, "
                        "what the market pays, and for banks, capital and liquidity. "
                        "<b>AI reads, code calculates, people decide.</b>")
    facts = data.store_fact_count()
    subjects = _subjects(facts)
    if not subjects:
        empty("No company has enough read yet", "Read a filing on the Documents page first.")
        return
    # ?company=dib opens one company directly, so another page (or the office) can link to it.
    asked = st.query_params.get("company", "")
    default = subjects.index(asked) if asked in subjects else (subjects.index("aldar") if "aldar" in subjects else 0)
    subjects = markets.ordered(subjects, data.name)
    default = subjects.index(asked) if asked in subjects else (subjects.index("aldar") if "aldar" in subjects else 0)
    subject = st.selectbox("Company", subjects, index=default, format_func=data.label,
                           help="UAE and GCC companies first, then Global holdings: companies UAE clients often "
                                "own through global portfolios, answered in their own currency, never mixed with dirhams.")
    st.query_params["company"] = subject
    store = data.store()

    profile = _try(company_profile, store, subject)
    review = _try(bank_review, store, subject)
    val = _try(valuation, store, subject)
    is_bank = (profile.is_bank if profile else review is not None)

    region = f"{markets.group(subject)} · {markets.listing(subject)}"
    kind = "Bank" if is_bank else ("Property" if val and val.kind == "property" else "Company")
    html(f'<div class="note" style="margin:-.3rem 0 .8rem">{escape(kind)} · {escape(region)}'
         + (f' · years read: {", ".join(str(y) for y in profile.years)}' if profile else "")
         + (f' · reports in {escape(profile.currency)}' if profile and profile.currency else "") + '</div>')

    tabs = st.tabs(["Profile", "Health", "Valuation", "Bank", "Evidence"])
    with tabs[0]:
        _profile_tab(profile, subject)
    with tabs[1]:
        _health_tab(profile, subject)
    with tabs[2]:
        _valuation_tab(val, subject, facts)
    with tabs[3]:
        _bank_tab(review, subject, is_bank)
    with tabs[4]:
        _evidence_tab(profile, val, review)


def _try(build, store, subject):
    try:
        return build(store, subject)
    except MissingEvidence:
        return None


def _legend() -> None:
    html('<div class="note">Read from a filing: plain. <b>calc</b>: calculated by SANAD from read figures. '
         '<b>not read</b>: nobody has read that figure yet; it is never filled in. '
         '<b>disputed</b>: two documents disagree and a person must choose.</div>')


# ─────────────────────────────────────────────────────────── profile
def _cell_text(c) -> str:
    if c.status == MISSING:
        return "not read"
    if c.status == NOT_APPLICABLE:
        return "n/a"
    if c.status == DISPUTED:
        return "disputed"
    return c.said + (" · calc" if c.status == DERIVED else "")


def _profile_tab(p, subject: str) -> None:
    if p is None:
        empty("No profile yet", f"No full-year income statement or year-end balance sheet has been read for "
                                f"{data.name(subject)}. The Bank tab may still show its capital ratios.")
        return
    have, apply = p.coverage
    c = st.columns(4)
    with c[0]:
        metric("Years read", str(len(p.years)), "Full years with at least one headline line read. "
                                                 "Five are shown where five were read.",
               note=f"{p.years[0]}–{p.years[-1]}" if len(p.years) > 1 else str(p.years[0]))
    with c[1]:
        metric("Figures filled", f"{have} of {apply}", "Cells with a read or calculated value, out of those "
                                                        "that apply to this kind of company.")
    with c[2]:
        rev = p.cell("net_income" if p.is_bank else "revenue", p.latest)
        metric("Net profit" if p.is_bank else "Revenue",
               f"{in_millions(rev.amount, 0):,}" if rev.amount is not None else "not read",
               "As reported for the latest year.", sub=f"{rev.unit} mn" if rev.amount is not None else "",
               note=str(p.latest))
    with c[3]:
        metric("Disputed figures", str(len(p.disputes)), "Lines where two documents print different amounts. "
                                                          "Each goes to a person.", tone="warn" if p.disputes else "")

    section("The accounts, year by year", f"{p.currency} millions unless shown · each figure's page is on the Evidence tab")
    rows = []
    for line in p.lines:
        row = {"Line": line.name}
        for cell in p.row(line.id):
            row[str(cell.year)] = _cell_text(cell)
        rows.append(row)
    table(rows)
    _legend()
    notes = [f"{l.name}: {l.note}." for l in p.lines if l.note]
    if p.is_bank:
        notes.append("Debt, EBITDA, capital spending and free cash flow are not shown for a bank: deposits are its "
                     "product and its capital is regulated. See the Bank tab.")
    if notes:
        html('<div class="note">' + " ".join(escape(n) for n in notes) + '</div>')

    _trend_chart(p)

    if p.growth:
        section("Growth", "compound annual growth between the first and last year read, and the latest year's change")
        table([{"Line": g.name, "Years": f"{g.first_year}–{g.last_year}",
                "Compound a year": f"{g.cagr}%" if g.cagr is not None else "n/a",
                "Latest year": f"{g.latest_yoy}%" if g.latest_yoy is not None else "n/a"} for g in p.growth])
        html('<div class="note">Growth is measured only between figures read from the same line, and is not '
             'shown from a loss or a zero base.</div>')


def _trend_chart(p) -> None:
    lines = ["net_income", "total_assets"] if p.is_bank else ["revenue", "net_income"]
    if not p.is_bank and all(p.cell("fcf", y).amount is None for y in p.years) is False:
        lines = ["revenue", "net_income", "fcf"]
    recs = []
    for lid in lines:
        name = next(l.name for l in p.lines if l.id == lid)
        for c in p.row(lid):
            if c.amount is not None and c.unit == p.currency:
                recs.append({"Year": str(c.year), "Line": name, "Value": float(in_millions(c.amount)), "Shown": c.said})
    if len({r["Year"] for r in recs}) < 2:
        return
    section("The trend", f"{p.currency} millions · hover a bar for the figure")
    df = pd.DataFrame(recs)
    colors = SERIES + [theme.INFO]
    chart = (alt.Chart(df).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
             .encode(x=alt.X("Year:N", title=None, axis=alt.Axis(labelAngle=0), scale=alt.Scale(paddingInner=0.35)),
                     xOffset="Line:N",
                     y=alt.Y("Value:Q", title=None, axis=alt.Axis(format=",.0f", grid=True, gridColor=theme.RULE)),
                     color=alt.Color("Line:N", scale=alt.Scale(range=colors[:len(lines)]),
                                     legend=alt.Legend(orient="top", title=None)),
                     tooltip=["Line", "Year", alt.Tooltip("Shown:N", title="Figure")])
             .properties(height=260).configure_view(stroke=None)
             .configure_axis(labelColor=theme.MUTED, domainColor=theme.RULE, tickColor=theme.RULE))
    st.altair_chart(chart, width="stretch")


# ─────────────────────────────────────────────────────────── health
def _health_tab(p, subject: str) -> None:
    if p is None or not any(p.sheets.values()):
        empty("No ratio sheet yet", f"The standard ratios need a full year's income statement for {data.name(subject)}.")
        return
    years = [y for y in p.years if p.sheets.get(y)]
    names, out = [], {}
    for y in years:
        for r in p.sheets[y].rows:
            if r.name not in names:
                names.append(r.name)
            out[(r.name, y)] = r
    section("Ratios, year by year", "calculated by SANAD from cited figures · blank where an input was not read")
    rows = []
    for n in names:
        row = {"Ratio": n[:1].upper() + n[1:]}
        for y in years:
            r = out.get((n, y))
            row[str(y)] = (r.said if r is not None and r.value is not None else "—")
        rows.append(row)
    table(rows)
    latest = p.sheets[years[-1]]
    gaps = [r for r in latest.rows if r.value is None and r.reason]
    if gaps:
        html('<div class="note"><b>Why some are blank in ' + str(years[-1]) + ':</b> '
             + " ".join(f"{escape(r.name)}: {escape(r.reason)}." for r in gaps[:6]) + '</div>')
    checked = [r for r in latest.rows if r.reported is not None]
    if checked:
        section("Checked against what the company says")
        table([{"Ratio": r.name, "SANAD": r.said, "Company says": f"{r.reported}{'%' if r.unit == '%' else 'x'}",
                "Agrees": "yes" if r.agrees else "no"} for r in checked])


# ─────────────────────────────────────────────────────────── valuation
def _valuation_tab(val, subject: str, facts: int) -> None:
    if val is None:
        empty("Nothing to value from yet", "A valuation starts from the profile, and none has been read.")
        return
    section("How this kind of business is valued", "chosen from what was read about it, not from its name")
    cols = st.columns(len(val.methods))
    for col, m in zip(cols, val.methods):
        with col:
            html(f'<div class="card"><h4>{escape(m.name)}</h4>'
                 f'<div style="margin:.2rem 0 .45rem">{_pill(m.used, m.why)}</div>'
                 f'<p>{escape(m.why)}</p></div>')

    section("What the market pays", "from a share price or market value someone read · calculated, cited and gated")
    rows = []
    for m in val.multiples:
        rows.append({"Multiple": m.name, "Value": m.said or ("blocked" if m.status == BLOCKED else "not read"),
                     "How": m.formula,
                     "From": _sources(m.inputs) or m.reason,
                     "Note": m.reason if m.inputs else ""})
    table(rows)
    if not val.calculated:
        html('<div class="note">No share price or market value has been read for this company, so SANAD will not '
             'state a multiple. Reading one results presentation would fill this table.</div>')

    _peer_table(subject, val.kind, facts)

    if val.kind == "bank":
        _bank_valuation(val, subject)
    else:
        _dcf(val, subject)

    for _, title, detail in val.caveats:
        html(f'<div class="note"><b>{escape(title)}.</b> {escape(detail)}</div>')


def _sources(cites) -> str:
    """"doc p5, p21; other p1": each document once, its pages in order."""
    pages = {}
    for c in cites:
        pages.setdefault(c.doc, set()).add(c.page)
    return "; ".join(f"{d} " + ", ".join(f"p{n}" for n in sorted(ps)) for d, ps in pages.items())


def _pill(used: bool, why: str) -> str:
    if used:
        return '<span class="st ok">used</span>'
    if why.startswith("Not used"):
        return '<span class="st neutral">not used</span>'
    return '<span class="st warn">needs data</span>'


def _peer_table(subject: str, kind: str, facts: int) -> None:
    rows, medians = _peers(facts)
    group = [r for r in rows if r.kind == kind]
    if len(group) < 2:
        return
    section("Against similar companies", f"{kind} peers in evidence · a median needs at least two companies with the figure")
    def show(x, unit):
        return "—" if x is None else f"{x}{'x' if unit == 'x' else '%'}"
    out = []
    for r in group:
        row = {"Company": data.name(r.subject) + (" ◆" if r.subject == subject else ""), "Year": str(r.year)}
        row.update({label: show(r.values.get(col), unit) for col, label, unit in PEER_COLUMNS})
        out.append(row)
    med = {"Company": "Median", "Year": ""}
    med.update({label: show(medians[kind].get(col), unit) for col, label, unit in PEER_COLUMNS})
    out.append(med)
    table(out)
    html('<div class="note">Returns and margins are SANAD\'s calculations for each company\'s latest full year. '
         'Different currencies and year ends are compared as ratios only, never as amounts.</div>')


def _pct_input(col, label, value, lo, hi, step, key, help):
    with col:
        return Decimal(str(st.number_input(label, lo, hi, value, step, key=key, help=help, format="%.1f"))) / 100


def _dcf(val, subject: str) -> None:
    section("A discounted cash flow, on your assumptions",
            "the cash flow is cited; growth and the rates are yours, and are never published as SANAD's answer")
    if val.fcf is None:
        empty("No DCF yet", "Free cash flow needs operating cash flow and capital expenditure for the same year. "
                            "Neither is estimated.")
        return
    base, base_inputs, year = val.fcf
    c = st.columns(3)
    with c[0]:
        metric("Free cash flow", f"{val.currency} {in_millions(base):,} mn",
               "Operating cash flow minus capital expenditure, both read from the cash flow statement.",
               note=f"{year} · calc from {_sources(base_inputs)}")
    with c[1]:
        nd = val.net_debt
        metric("Net debt", f"{val.currency} {in_millions(nd[0]):,} mn" if nd else "not read",
               "Total debt minus cash at the latest year end. Taken off the business's value to leave the "
               "shareholders' part. Negative means more cash than debt.",
               note=f"calc · {when(nd[2])}" if nd else "treated as zero")
    with c[2]:
        metric("Per share", "not shown", "The number of shares has not been read, so value is shown for the whole "
                                         "company's equity.")

    html('<div class="note" style="margin:.3rem 0 .5rem"><b>Your assumptions.</b> The starting values are round '
         'numbers to change, not a forecast.</div>')
    k = f"dcf-{subject}"
    a = st.columns(5)
    years = a[0].number_input("Years projected", 3, 10, 5, 1, key=f"{k}-n",
                              help="How many years of cash flow to project before the terminal value.")
    growth = _pct_input(a[1], "Growth a year (%)", 5.0, -20.0, 40.0, 0.5, f"{k}-g",
                        "How fast free cash flow grows each projected year.")
    rate = _pct_input(a[2], "Discount rate (%)", 10.0, 4.0, 25.0, 0.5, f"{k}-r",
                      "The return an investor needs. For a UAE company this is often built from the US "
                      "Treasury yield plus country and equity risk premiums.")
    term = _pct_input(a[3], "Terminal growth (%)", 2.5, -2.0, 6.0, 0.5, f"{k}-t",
                      "Growth for ever after the projection. It must be below the discount rate.")
    shift = _pct_input(a[4], "Scenario spread (pts)", 2.0, 0.0, 10.0, 0.5, f"{k}-s",
                       "Upside grows this much faster and is discounted 1 point lower; downside the reverse.")
    try:
        base_a = v.DcfAssumptions(tuple([growth] * int(years)), rate, term)
        down, mid, up = v.scenarios(base_a, shift, Decimal("0.01"))
        results = [(s, val.dcf(s)) for s in (down, mid, up)]
    except (v.DcfError, MissingEvidence) as exc:
        st.warning(str(exc))
        return

    cols = st.columns(3)
    for col, (s, r) in zip(cols, results):
        with col:
            metric(f"{s.name.capitalize()} · equity value", f"{val.currency} {in_millions(r.equity_value, 0):,} mn",
                   "Present value of the projected cash flows and the terminal value, less net debt.",
                   tone="ok" if s.name == "upside" else ("warn" if s.name == "downside" else ""),
                   note=f"growth {s.growth[0] * 100:.1f}% · discount {s.discount_rate * 100:.1f}% · "
                        f"terminal value {r.terminal_share_pct}% of the total")
    r = results[1][1]
    if r.terminal_share_pct > 75:
        html(f'<div class="note"><b>Most of this value is the terminal assumption</b> ({r.terminal_share_pct}%). '
             f'Small changes to the terminal growth or discount rate move it a lot; see the grid below.</div>')
    if val.market_value:
        mv = val.market_value[0]
        html(f'<div class="note">Market value read: {val.currency} {in_millions(mv, 0):,} mn '
             f'({escape(val.market_value[1].doc)} p{val.market_value[1].page}).</div>')

    with st.expander("Year by year (base case)"):
        table([{"Year": f"{year + i + 1}", "Free cash flow": f"{in_millions(cf):,}", "Today's value": f"{in_millions(pv):,}"}
               for i, (cf, pv) in enumerate(zip(r.cash_flows, r.present_values))]
              + [{"Year": "Terminal", "Free cash flow": f"{in_millions(r.terminal_value):,}",
                  "Today's value": f"{in_millions(r.terminal_present_value):,}"}])

    section("Sensitivity", f"equity value, {val.currency} millions · discount rate down, terminal growth across")
    rates = [rate + Decimal(d) / 100 for d in (-2, -1, 0, 1, 2)]
    terms = [term + Decimal(d) / 100 for d in (-1, Decimal("-0.5"), 0, Decimal("0.5"), 1)]
    grid = v.sensitivity(base, base_a, rates, terms, val.net_debt[0] if val.net_debt else 0)
    table([{"Discount rate": f"{rr * 100:.1f}%",
            **{f"{t * 100:.1f}%": (f"{in_millions(x, 0):,}" if x is not None else "—") for t, x in zip(terms, row)}}
           for rr, row in grid])
    html('<div class="note">— marks a cell where terminal growth reaches the discount rate, where the formula has no answer.</div>')

    if st.button("Record these assumptions as my decision", key=f"{k}-rec"):
        confirm_decision(
            f"valuation-{subject}-{int(years)}-{growth}-{rate}-{term}",
            f"DCF assumptions for {data.name(subject)}",
            f"Base: growth {growth * 100:.1f}% for {int(years)} years, discount {rate * 100:.1f}%, terminal "
            f"{term * 100:.1f}% → equity value {val.currency} {in_millions(r.equity_value, 0):,} mn",
            "Valuation assumptions",
            "Recorded under your name in the decision log. The value is your judgement on cited cash flows; "
            "SANAD does not publish it as its own answer.")


def _bank_valuation(val, subject: str) -> None:
    section("Justified price to book, on your cost of equity",
            "the return and book value are cited or calculated; the cost of equity and growth are yours")
    if val.roe is None or val.book is None:
        gaps = [n for n, x in (("return on equity", val.roe), ("book equity", val.book)) if x is None]
        empty("Not enough read", "Missing: " + ", ".join(gaps) + ". Nothing is estimated.")
        return
    c = st.columns(4)
    with c[0]:
        metric("Return on common equity", f"{val.roe[0]}%", val.roe[2])
    with c[1]:
        metric("Book equity", f"{in_millions(val.book[0], 0):,}", val.book[2], sub=f"{val.currency} mn")
    k = f"pb-{subject}"
    coe = _pct_input(c[2], "Cost of equity (%)", 12.0, 5.0, 25.0, 0.5, f"{k}-coe",
                     "The return shareholders need. Yours to set.")
    g = _pct_input(c[3], "Long-run growth (%)", 3.0, -2.0, 8.0, 0.5, f"{k}-g", "Must be below the cost of equity.")
    try:
        bv = val.bank_value(coe, g)
    except MissingEvidence as exc:
        st.warning(str(exc))
        return
    if bv.justified_pb is None:
        st.warning("The cost of equity must be above growth for this formula to have an answer.")
        return
    cc = st.columns(2)
    with cc[0]:
        metric("Justified price to book", f"{bv.justified_pb}x", "(ROE − growth) ÷ (cost of equity − growth).")
    with cc[1]:
        metric("Implied equity value", f"{bv.value_mn:,}", "Justified price to book × book equity.", sub=f"{bv.currency} mn")
    html('<div class="note">A DCF is not used for a bank: its borrowings are its raw material, so cash flow is not '
         'a measure of its value.</div>')
    if st.button("Record these assumptions as my decision", key=f"{k}-rec"):
        confirm_decision(f"valuation-{subject}-{coe}-{g}", f"Bank valuation assumptions for {data.name(subject)}",
                         f"Cost of equity {coe * 100:.1f}%, growth {g * 100:.1f}% → {bv.justified_pb}x book, "
                         f"{bv.currency} {bv.value_mn:,} mn", "Valuation assumptions",
                         "Recorded under your name. SANAD does not publish it as its own answer.")


# ─────────────────────────────────────────────────────────── bank
def _bank_tab(r, subject: str, is_bank: bool) -> None:
    if not is_bank:
        empty("Not a bank", f"No regulatory capital figure has been read for {data.name(subject)}, so it is not "
                            f"reviewed as a bank. Its debt is on the Profile tab.")
        return
    if r is None:
        empty("Not enough read", "Neither a capital ratio nor a liquidity ratio has been read for this bank yet.")
        return
    breaches = [f for f in r.flags if f.level == "breach"]
    c = st.columns(4)
    lead = [r.metric(x) for x in ("cet1", "car", "lcr", "npl")]
    for col, m in zip(c, lead):
        with col:
            tone = "bad" if (m.room is not None and m.room < 0) else ""
            metric(m.name, m.said or "not read", m.meaning, tone=tone,
                   note=(f"{when(m.period)}" + (f" · {m.room:+} pts vs floor" if m.room is not None else ""))
                   if m.value is not None else m.reason)
    html('<div class="note" style="margin:.2rem 0 .6rem">'
         + (f'<b>{len(breaches)} limit breached.</b> ' if breaches else '<b>No cited limit is breached.</b> ')
         + 'A limit is either the bank\'s own minimum, read from its filing, or a regulatory floor labelled as such. '
           'SANAD sets no thresholds of its own.</div>')
    for f in r.flags:
        html(f'<div class="card" style="padding:.8rem 1rem"><b>{escape(f.title)}</b> {status("breaches" if f.level == "breach" else "attention")}'
             f'<p style="margin:.3rem 0 0">{escape(f.detail)}</p></div>')
    _floor_chart(r)
    for title, ms in r.sections:
        section(title)
        table([{"Measure": m.name, "Value": m.said or "not read",
                "As at": when(m.period) if m.period else "",
                "Floor": (f"{m.floor}% ({'filing' if m.floor_source != REGULATION else 'regulation'})"
                          if m.floor is not None else ""),
                "Room": f"{m.room:+} pts" if m.room is not None else "",
                "Source": ("calc · " if m.status == "derived" else "")
                          + (_sources(m.inputs) if m.inputs else m.reason)}
               for m in ms])
    html(f'<div class="note">Liquidity floors of 100% are the {REGULATION}; capital floors differ by bank and are '
         f'shown only where the bank\'s own filing states them.</div>')


def _floor_chart(r) -> None:
    """Capital and liquidity apart: a 15% ratio beside a 130% one would be a sliver."""
    groups = [("Capital against its floor", r.capital), ("Liquidity against its floor", r.liquidity)]
    for title, ms in groups:
        recs = [{"Measure": m.name, "Value": float(m.value), "Shown": m.said,
                 "Floor": float(m.floor) if m.floor is not None else None}
                for m in ms if m.value is not None and m.unit == "%"]
        if not recs:
            continue
        df = pd.DataFrame(recs)
        axis = alt.Axis(labelLimit=260)
        bars = alt.Chart(df).mark_bar(cornerRadiusEnd=3, size=16, color=theme.EMERALD).encode(
            y=alt.Y("Measure:N", sort=None, title=None, axis=axis),
            x=alt.X("Value:Q", title="%", axis=alt.Axis(grid=True, gridColor=theme.RULE)),
            tooltip=["Measure", alt.Tooltip("Shown:N", title="Ratio"), alt.Tooltip("Floor:Q", title="Floor %")])
        layers = bars
        if df["Floor"].notna().any():
            layers = bars + alt.Chart(df.dropna(subset=["Floor"])).mark_tick(color=theme.BAD, thickness=2, size=24).encode(
                y=alt.Y("Measure:N", sort=None, axis=axis), x="Floor:Q",
                tooltip=[alt.Tooltip("Floor:Q", title="Floor %")])
        section(title, "bar: the bank's ratio · red mark: its floor, where one was read or set by regulation")
        st.altair_chart(layers.properties(height=40 * len(recs) + 40).configure_view(stroke=None)
                        .configure_axis(labelColor=theme.MUTED, domainColor=theme.RULE, tickColor=theme.RULE),
                        width="stretch")


# ─────────────────────────────────────────────────────────── evidence
def _evidence_tab(p, val, r) -> None:
    seen, rows = set(), []
    groups = [("Profile", p.inputs if p else []), ("Valuation", val.inputs if val else []),
              ("Bank", r.inputs if r else [])]
    index = data.page_index()
    for where, cites in groups:
        for c in cites:
            ident = (c.key, c.period, c.doc, c.page)
            if ident in seen:
                continue
            seen.add(ident)
            rows.extend(data.fact_rows([c], index, where))
    if not rows:
        empty("No figures cited yet", "Nothing on this company has been read.")
        return
    section("Every figure on these tabs", f"{len(rows)} figures, each with the page it was read from")
    table(rows, height=520)
    if p and p.disputes:
        section("Disputed", "two documents print different amounts · a person decides")
        table([{"Line": d.line.replace("_", " "), "Year": d.year, "What the documents say": d.reason} for d in p.disputes])
