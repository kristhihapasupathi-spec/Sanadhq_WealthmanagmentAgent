"""Impact: is the problem real, what SANAD measurably does, and what customers have said.

Three kinds of evidence, never mixed: public sources (cited), SANAD's own
measurements (computed from its records on every load), and conversations with
real advisers (logged here, counted honestly, starting from zero).
"""

from __future__ import annotations

from collections import Counter
from html import escape

import streamlit as st

from sanad import config
from sanad.privacy import PRIVACY_NOTICE, personal_data_in
from ui import data
from ui.components import header, html, metric, section, table

# Every figure here names its source; the same list is in VALIDATION.md.
PROBLEM = [
    ("The regulator is examining exactly this",
     "The DFSA opened a thematic review of suitability (Dear SEO letter, 28 Nov 2025; survey closed 9 Feb 2026). "
     "Earlier DFSA reviews found suitability files that were weak, some with no evidence of an assessment.",
     "Waystone Compliance, DFSA Suitability Thematic Review 2026"),
    ("Suitability paperwork eats adviser time",
     "In a survey of 150+ UK advisers, 72% spend one to seven hours on a single suitability report; "
     "only 14% finish one in under an hour.",
     "AdvisoryAI survey, reported by Professional Adviser"),
    ("Money is already flowing to this problem",
     "Aveni raised £12m (2026) for AI suitability drafting; BridgeWise raised $21m with Emirates NBD "
     "taking part; Clerent launched in DIFC in Dec 2026; WealthAi has a suitability agent in development.",
     "Aveni, Bloomberg Law, International Finance, IFA Magazine"),
    ("The client base keeps growing",
     "About 9,800 millionaires were projected to move to the UAE in 2025 with about $63bn of investable "
     "assets; the UAE is home to about 183,000 dollar millionaires.",
     "Henley & Partners 2025; UBS Global Wealth Report 2026"),
    ("Firms already use AI, but not for this",
     "71% of DIFC firms used AI in 2026 (33% in 2024). Across the industry, under 20% use it inside compliance.",
     "DFSA AI survey as reported; ACA Group 2026 via Neurons Lab"),
]

ROLES = ["Relationship manager / adviser", "Compliance officer", "CIO / portfolio manager",
         "Family-office principal or staff", "Private-bank advisory", "Other"]
FIRMS = ["DIFC wealth or asset manager", "ADGM wealth or asset manager", "Family office",
         "Bank / private bank", "Independent adviser (IFA)", "Other"]
TARGET = 10


def render() -> None:
    header("Impact", "Is the problem real, what SANAD measurably does, and what advisers have told us. "
                     "Public sources, SANAD's own measurements and customer conversations are kept apart.")
    fb = data.interview_feedback()
    t1, t2, t3 = st.tabs(["Measured", "The problem",
                          f"Customer conversations · {fb.get('interviews', 0) + len(data.interviews())}"])
    with t1:
        _measured()
    with t2:
        _problem()
    with t3:
        _conversations()


def _measured() -> None:
    m = data.measured()
    o = m["outcomes"]
    c = st.columns(3)
    with c[0]:
        metric("Cited facts", f"{m['facts']:,}", "Facts in the evidence store, each with its document, page and quote.",
               note=f"from {m['pages']} AI-read pages · about {m['facts_per_page']} a page")
    with c[1]:
        metric("Slowest agent run", f"{m['slowest_ms'] / 1000:.2f} s",
               "Once filings are read, every run is code over cited facts. This is the slowest of all logged runs.",
               note=f"across {m['runs']} logged runs")
    with c[2]:
        metric("Errors stopped", str(o["blocked"] + m["disputes"]),
               "Answers the publish gate withheld, plus conflicting figures sent to a person instead of guessed.",
               "ok", note=f"{o['blocked']} withheld · {m['disputes']} disputes")
    section("What the runs produced", "computed from the run log on every load")
    table([{"Outcome": "Answered from cited evidence", "Runs": o["answered"]},
           {"Outcome": "Client policy breaches found", "Runs": o["breaches"]},
           {"Outcome": "Withheld by the publish gate", "Runs": o["blocked"]},
           {"Outcome": "Honestly refused (evidence missing)", "Runs": o["refused"]}])
    html('<div class="note">Graded questions: run all 25 on the Trust &amp; Safety page. '
         'The demo client and token are fictional; the company filings are real.</div>')
    _holdout()

    section("What it could save a firm", "an estimate: change the numbers to your own")
    c1, c2, c3 = st.columns(3)
    reviews = c1.number_input("Client reviews a month", 1, 2000, 40, help="The Boutique plan includes 40.")
    hours = c2.number_input("Hours of evidence work per review today", 0.25, 10.0, 1.0, 0.25,
                            help="1 hour is the low end of the UK survey range (1–7 hours per suitability report).")
    salary = c3.number_input("Analyst cost a month (AED)", 5000, 100000, 13000, 500,
                             help="AED 13,000 is the average equity-research analyst salary in Dubai (Naukrigulf).")
    saved = reviews * hours
    value = saved * salary / 170  # about 170 working hours a month
    plan = 2500 if reviews <= 40 else 6500
    html(f'<div class="card"><p style="margin:0"><b>{saved:,.0f} hours a month</b> of evidence gathering, worth about '
         f'<b>AED {value:,.0f}</b> of analyst time, against a plan price of <b>AED {plan:,}</b> '
         f'({value / plan:,.1f}× the price).</p><p class="note" style="margin:.5rem 0 0">An estimate, not a measurement: '
         f'it assumes SANAD removes the evidence-gathering part of a review. A person still reviews and signs off.</p></div>')


def _holdout() -> None:
    from sanad.agents.backtest import holdout
    r = holdout(data.store())
    section("Has the forecast method worked before?",
            "hold-out test: the latest year is hidden, predicted, then checked against the filing")
    if not r.trials:
        html('<div class="empty"><b>Nothing to test yet</b>A figure needs three cited annual values.</div>')
        return
    c = st.columns(3)
    with c[0]:
        metric("Typical miss", f"{r.median()}%",
               f"Median miss of the trend forecast across {r.tested} cited figures.",
               note=f"'same as last year' misses by {r.median('same')}%")
    with c[1]:
        metric("Within 10%", f"{r.within()} of {r.tested}",
               "Predictions that landed within 10% of the figure the company later filed.",
               note=f"{r.within('same')} of {r.tested} for 'same as last year'")
    with c[2]:
        metric("Beat the baseline", f"{r.beat} of {r.tested}",
               "Figures where the trend came closer than simply repeating last year.")
    table([{"Company": data.name(s), "Figures tested": x.tested, "Trend miss (median)": f"{x.median()}%",
            "Same as last year": f"{x.median('same')}%"} for s, x in r.by_subject().items()])
    best = sorted(r.trials, key=lambda t: t.trend_miss)[:5]
    table([{"Figure": f"{data.name(t.subject)} · {t.key.replace('_', ' ')} · {t.target}",
            "Predicted": f"{t.predicted:,} {t.actual.unit}", "Filed": f"{t.actual.value:,}",
            "Miss": f"{t.trend_miss}%", "Source": f"{t.actual.doc} p{t.actual.page}"} for t in best])
    worst = max(r.by_subject().items(), key=lambda kv: kv[1].median())
    html(f'<div class="note">Where it fails: for {escape(data.name(worst[0]))} the trend misses by '
         f'{worst[1].median()}% at the median, because growth changed speed and a simple trend '
         f'carries the old speed forward. This is a hold-out test on figures as later reported, not a '
         f'record of past predictions; live forecasts are frozen in the forecast log and scored when '
         f'the next filings arrive. {sum(r.skipped.values())} figures were not tested (losses, outflows '
         f'or disagreeing copies). Run it yourself: <code>python -m sanad backtest</code>.</div>')


def _problem() -> None:
    for title, body, src in PROBLEM:
        html(f'<div class="card" style="margin-bottom:.8rem"><b>{escape(title)}</b>'
             f'<p style="margin:.35rem 0">{escape(body)}</p><div class="note">Source: {escape(src)}</div></div>')
    html('<div class="note">Full links in VALIDATION.md. UK figures are used where no UAE survey exists; '
         'customer conversations (next tab) test whether they hold here.</div>')


def _feedback() -> None:
    fb = data.interview_feedback()
    if not fb.get("interviews"):
        return
    section(f"{fb['interviews']} interviews with {fb.get('who', 'advisers').lower()}", "what they asked for, and what changed")
    table([{"They asked for": c["asked"], "What SANAD changed": c["changed"], "Status": c["status"]}
           for c in fb.get("changes", [])])
    html(f'<div class="note" style="margin:-.2rem 0 1rem">{escape(fb.get("_about", ""))}</div>')


def _conversations() -> None:
    _feedback()
    rows = data.interviews()
    n = len(rows)
    pain = [r["pain"] for r in rows if r.get("pain")]
    pilot = Counter(r.get("pilot") for r in rows)
    price = Counter(r.get("price") for r in rows)
    c = st.columns(3)
    with c[0]:
        held = n + data.interview_feedback().get("interviews", 0)
        metric("Conversations", str(held), "Interviews summarised above plus conversations logged in detail below. "
               "Nothing is pre-filled.", "ok" if held >= TARGET else "warn", sub=f"/ {TARGET}",
               note=f"{held - n} summarised · {n} logged in detail")
    with c[1]:
        metric("Average pain", f"{sum(pain) / len(pain):.1f}" if pain else "–", sub="/ 5" if pain else "",
               definition="From detailed logs only: how painful they rated proving suitability today, 1 (no problem) to 5 (major problem).")
    with c[2]:
        metric("Would pilot", f"{pilot.get('Yes', 0)}" if n else "–", sub=f"of {n}" if n else "",
               definition="From detailed logs only: said yes to a free 60-day pilot.", note=f"{pilot.get('Maybe', 0)} maybe" if n else "not asked yet")
    if n:
        section("What they said")
        quotes = [r for r in rows if r.get("quote")]
        for r in quotes[-6:][::-1]:
            html(f'<div class="card" style="margin-bottom:.7rem"><p style="margin:0">“{escape(r["quote"])}”</p>'
                 f'<div class="note">{escape(r.get("role", ""))} · {escape(r.get("firm", ""))}</div></div>')
        table([{"Price reaction": k or "Not asked", "People": v} for k, v in price.most_common()])
    else:
        st.write("")
        html('<div class="empty"><b>No conversation logged in detail yet</b>Log the next ones here, using the guide '
             'in docs/validation/interview-guide.md: pain, pilot interest and the price reaction.</div>')

    section("Log a conversation", "no names: role and firm type only")
    html(f'<div class="note" style="margin-bottom:.6rem">{escape(PRIVACY_NOTICE.format(contact=config.PRIVACY_CONTACT))}</div>')
    if data.DEMO:
        st.info("Public demo: the log is read-only here, so a visitor cannot add a conversation that never happened.",
                icon=":material/lock:")
        return
    with st.form("interview", clear_on_submit=True):
        a, b = st.columns(2)
        role = a.selectbox("Their role", ROLES)
        firm = b.selectbox("Firm type", FIRMS)
        process = st.text_area("How do they check suitability and the evidence behind a holding today?", height=80)
        a, b, c3 = st.columns(3)
        hours = a.number_input("Hours per client review, by their estimate (0 if not asked)", 0.0, 40.0, 0.0, 0.5)
        pain = b.slider("Pain today, 1–5", 1, 5, 3)
        pilot = c3.radio("Free 60-day pilot?", ["Yes", "Maybe", "No"], horizontal=True)
        price = st.radio("AED 2,500 a month for up to 5 advisers is…",
                         ["Too high", "Fair", "Cheap", "Not asked"], horizontal=True, index=3)
        quote = st.text_input("A sentence they agreed you can quote (optional)")
        consent = st.checkbox("They agreed to this being recorded, without their name")
        if st.form_submit_button("Save conversation", type="primary"):
            if not consent:
                st.error("Record a conversation only with their agreement.")
            elif not process.strip():
                st.error("Write down how they work today: that is the evidence.")
            elif personal_data_in(" ".join([process, quote])):
                st.error("Not saved: the text contains " + " and ".join(personal_data_in(" ".join([process, quote])))
                         + ". Remove it; the log keeps no way to identify a person.")
            elif data.record_interview({"role": role, "firm": firm, "process": process.strip(), "hours": hours,
                                        "pain": pain, "pilot": pilot, "price": price, "quote": quote.strip()}):
                st.success("Saved.")
                st.rerun()
            else:
                st.error("Could not write the log file.")
