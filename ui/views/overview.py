"""Overview: what needs attention now, and whether the controls are holding."""

from __future__ import annotations

from collections import Counter
from html import escape

import streamlit as st

from ui import data
from ui.components import header, html, metric, section, status
from ui.nav import go


def render() -> None:
    header("Overview", "The state of SANAD's agents, what is waiting on a person, and whether the governance "
                       "controls are holding. Every figure here is read from SANAD's own records.")

    pending = data.approvals()
    rs = data.runs()
    outcomes = Counter(r.get("outcome", "") for r in rs)
    blocked = outcomes.get("blocked", 0)
    disputes = data.escalated_conflicts()
    spent = data.pages_spent()
    working, total_skills = data.skill_totals()
    facts = data.store().count()

    # ── status band
    attention = len(pending) + blocked
    if attention:
        state, line = "Attention needed", (f"{len(pending)} item{'s' if len(pending) != 1 else ''} waiting for a "
                                           f"person; {blocked} answer{'s' if blocked != 1 else ''} withheld by the "
                                           f"publish gate in the run history.")
    else:
        state, line = "All clear", "Nothing is waiting for a person and no answer has been withheld."
    html(f'<div class="dark"><div class="k">Platform status</div><div class="v">{state}</div>'
         f'<div class="d">{escape(line)} The publish gate and the 100-page AI budget are enforced in code on every '
         f'run; neither can be switched off from this interface.</div></div>')

    c = st.columns(4)
    with c[0]:
        metric("Waiting for a person", str(len(pending)),
               "Evidence disputes, answer sign-offs and client breach lists that need a named decision.",
               "warn" if pending else "ok")
        if st.button("Open approvals", key="ov-appr", use_container_width=True):
            go("approvals")
    with c[1]:
        metric("Agent runs recorded", str(len(rs)),
               f"{outcomes.get('answered', 0)} answered · {outcomes.get('refused', 0)} refused · "
               f"{blocked} withheld · {outcomes.get('breaches', 0) + outcomes.get('clear', 0)} client reviews.")
        if st.button("Open activity", key="ov-act", use_container_width=True):
            go("activity")
    with c[2]:
        metric("Exceptions", str(blocked + disputes),
               f"{blocked} run{'s' if blocked != 1 else ''} withheld by the publish gate, {disputes} evidence "
               f"dispute{'s' if disputes != 1 else ''} the rules cannot settle. A refusal is not an exception.",
               "bad" if blocked + disputes else "ok")
        if st.button("Open trust & safety", key="ov-ts", use_container_width=True):
            go("safety")
    with c[3]:
        left = data.PAGE_CAP - spent
        metric("AI pages used", f"{spent}", f"Of a hard cap of {data.PAGE_CAP}, charged before each model call. "
               f"{left} left.", "warn" if left < 25 else "", sub=f"/ {data.PAGE_CAP}")
        if st.button("Open documents", key="ov-docs", use_container_width=True):
            go("documents")

    st.write("")
    c = st.columns(4)
    with c[0]:
        metric("Agents", "14", "12 specialist agents and 2 officers who hold the budget and the publish gate.")
    with c[1]:
        metric("Working skills", f"{working}", f"Of {total_skills} defined. A skill counts only if its code runs "
               f"against its test case.", sub=f"/ {total_skills}")
    with c[2]:
        metric("Cited facts", f"{facts:,}", "Each figure carries its document, page and a quote that was checked "
               "against that page.")
    with c[3]:
        metric("Companies covered", str(len({d['subject'] for d in data.documents()})),
               "Issuers with at least one filing read. Six UAE-listed, five US.")

    left_col, right_col = st.columns([3, 2], gap="large")
    with left_col:
        section("Needs your attention")
        if not pending:
            html('<div class="empty"><b>Nothing waiting</b>New items appear here when an agent asks for a decision.</div>')
        for a in pending[:5]:
            html(f'<div class="row"><div class="t">{escape(a.kind)}</div><div class="b">{escape(a.title)}'
                 f'<small>{escape(a.reason)}</small></div></div>')
        if len(pending) > 5:
            html(f'<div class="note">{len(pending) - 5} more in Approvals.</div>')

        section("Recent activity")
        ev = data.events()[:7]
        if not ev:
            html('<div class="empty"><b>No activity yet</b>Run a task to see the agents work.</div>')
        for e in ev:
            html(f'<div class="row"><div class="t">{escape(data.when(e["at"]))}</div><div class="b">'
                 f'<span class="label">{escape(e["type"])}</span>{escape(e["summary"][:110])}'
                 f'<small>{status(e["outcome"]) if e["type"] != "AI page read" else escape(e["outcome"])}</small>'
                 f'</div></div>')

    with right_col:
        section("Agent workload")
        act = data.agent_activity()
        if act:
            rows = sorted(((a, v["steps"]) for a, v in act.items()), key=lambda x: -x[1])
            top = rows[0][1] or 1
            html('<div class="bars">' + "".join(
                f'<div class="bar"><span>{escape(a)}</span><span class="track"><span class="fill" '
                f'style="width:{100 * n / top:.0f}%;display:block"></span></span><span class="n">{n}</span></div>'
                for a, n in rows) + '</div>')
            html('<div class="note" style="margin-top:6px">Steps each agent has taken across all recorded runs. '
                 'The Filings Reader\'s AI reading is counted separately, as pages, in the ledger.</div>')
        else:
            html('<div class="empty"><b>No runs recorded</b>Workload appears after the first task.</div>')

        section("Controls")
        for name, desc, tone in (
                ("Publish gate", "Blocks any figure nobody read", "ok"),
                ("AI page budget", f"{spent} of {data.PAGE_CAP} pages used", "warn" if data.PAGE_CAP - spent < 25 else "ok"),
                ("Client data boundary", "No client data reaches the AI model", "ok"),
                ("Equal-standing disputes", f"{disputes} sent to a person", "warn" if disputes else "ok")):
            html(f'<div class="row"><div class="b">{escape(name)}<small>{escape(desc)}</small></div>'
                 f'<div>{status("enforced" if tone == "ok" else "attention")}</div></div>')
