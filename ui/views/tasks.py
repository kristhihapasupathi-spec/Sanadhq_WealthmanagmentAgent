"""Run a task: give the agents a goal and watch every step."""

from __future__ import annotations

import streamlit as st

from sanad import autopilot as ap
from sanad.agents.router import ANALYSES
from ui import data
from html import escape

from ui.components import header, html, run_timeline, section

TASKS = {
    "company": ("Analyse a company", "What its filings can answer, calculated and cited."),
    "client": ("Review a client", "Holdings checked against the limits the client signed."),
    "token": ("Check a token", "A tokenised property's claims tested against audited accounts."),
}


def render() -> None:
    header("Run a task", "Pick what you want the agents to do. Every step is recorded, and the result waits "
                         "for your decision.")
    st.session_state.setdefault("task", "company")
    cols = st.columns(3)
    for col, (k, (title, desc)) in zip(cols, TASKS.items()):
        on = st.session_state["task"] == k
        with col:
            html(f'<div class="agent-card" style="min-height:128px;{"box-shadow:0 0 0 2px var(--emerald);" if on else ""}">'
                 f'<div class="n">{escape(title)}</div><div class="d">{escape(desc)}</div></div>')
            if st.button("Selected" if on else "Choose", key=f"pick-{k}", use_container_width=True,
                         type="primary" if on else "secondary"):
                st.session_state["task"] = k
                st.rerun()
    choice = st.session_state["task"]
    st.write("")

    if choice == "company":
        with st.container(border=True, key="card-task-1"):
            subjects = sorted({d["subject"] for d in data.documents()}, key=data.name)
            c1, c2 = st.columns(2)
            subject = c1.selectbox("Company", subjects, format_func=lambda s: data.name(s) + (
                f" · {data.REGION[s]}" if s in data.REGION else ""))
            qs = {None: "Let SANAD decide what it can answer"} | {a.id: a.question for a in ANALYSES}
            aid = c2.selectbox("Question", list(qs), format_func=qs.get)
            st.caption("To see a refusal: Dubai Islamic Bank with the question about room above the regulator's "
                       "floors. SANAD names the missing figures and declines to spend pages.")
            if st.button("Run the agents", type="primary", key="go-company"):
                with st.spinner("The agents are working…"):
                    st.session_state["run-company"] = ap.company_question(data.store(), subject, aid)
        if "run-company" in st.session_state:
            section("Result")
            run_timeline(st.session_state["run-company"], "company")

    elif choice == "client":
        f0 = ap.client_file()
        with st.container(border=True, key="card-task-2"):
            html('<span class="label gold">Fictional client</span> <span class="note">FATIMA is invented. '
                 'Change what she holds or the limits she signed, then run.</span>')
            c1, c2 = st.columns(2)
            hold = {}
            with c1:
                st.markdown("**Holdings (AED)**")
                for h in f0["portfolio"].holdings:
                    hold[h.instrument] = st.number_input(h.instrument, 0, 5_000_000, int(h.value), 10_000)
                hold["Cash"] = st.number_input("Cash", 0, 5_000_000, int(f0["portfolio"].cash), 10_000)
            with c2:
                st.markdown("**Limits she signed**")
                issuer = st.slider("Single-issuer limit", 5, 60, int(f0["profile"].single_issuer_limit * 100),
                                   format="%d%%")
                refi = st.slider("Refinancing due within 24 months", 5, 50,
                                 int(f0["profile"].refinancing_limit * 100), format="%d%%")
            if st.button("Run the agents", type="primary", key="go-client"):
                with st.spinner("The agents are working…"):
                    f = ap.client_file(holdings=hold, limits={"single_issuer_limit": issuer / 100,
                                                              "refinancing_limit": refi / 100})
                    st.session_state["run-client"] = ap.client_review(f)
        if "run-client" in st.session_state:
            section("Result")
            run_timeline(st.session_state["run-client"], "client")

    else:
        t0 = ap.token_offer()
        o = t0["offering"]
        with st.container(border=True, key="card-task-3"):
            html('<span class="label gold">Fictional token</span> <span class="note">A tokenised tower in Dubai '
                 'Marina, offered to the fictional client. Change its terms, then run.</span>')
            c1, c2, c3 = st.columns(3)
            claimed = c1.number_input("Value the token claims (AED mn)", 10, 1000, int(o.claimed_asset_value / 1_000_000))
            filed = c1.number_input("Value in the developer's audited accounts (AED mn)", 10, 1000, int(t0["filed_value"]))
            gross = c2.slider("Headline return", 0.0, 15.0, float(o.gross_yield * 100), 0.25, format="%.2f%%")
            fees = c2.slider("Total fees a year", 0.0, 6.0, float(sum(o.fees.values()) * 100), 0.25, format="%.2f%%")
            adv = c3.number_input("Advertised days to exit", 0, 365, o.advertised_days_to_exit or 0)
            seen = c3.number_input("Measured days to exit", 0, 365, o.observed_days_to_exit or 0)
            weight = c3.slider("Share of her portfolio", 1, 60, int(t0["weight"] * 100), format="%d%%")
            if st.button("Run the agents", type="primary", key="go-token"):
                with st.spinner("The agents are working…"):
                    t = ap.token_offer(claimed_asset_value=float(claimed) * 1_000_000, filed_value_mn=filed,
                                       gross_yield=gross / 100, fees={"total": fees / 100},
                                       advertised_days_to_exit=int(adv), observed_days_to_exit=int(seen),
                                       weight=weight / 100)
                    st.session_state["run-token"] = ap.token_check(t)
        if "run-token" in st.session_state:
            section("Result")
            run_timeline(st.session_state["run-token"], "token")
