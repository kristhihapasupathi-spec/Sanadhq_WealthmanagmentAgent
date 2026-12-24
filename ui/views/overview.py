"""Overview: what needs you now, and whether the safety checks are holding."""

from __future__ import annotations

from collections import Counter
from html import escape

import streamlit as st

from ui import data
from ui.components import html, metric, section, status
from ui.nav import go


def render() -> None:
    pending = data.approvals()
    rs = data.runs()
    outcomes = Counter(r.get("outcome", "") for r in rs)
    blocked = outcomes.get("blocked", 0)
    disputes = data.escalated_conflicts()
    spent = data.pages_spent()

    html('<div class="page-title">Overview</div>'
         '<div class="page-intro">What needs you today, and whether SANAD\'s safety checks are holding.</div>')

    # ── the one thing to do
    with st.container(border=True, key="card-hero"):
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        if pending:
            c1.markdown(f'<div class="hero-in"><div class="big">{len(pending)} item{"s" if len(pending) != 1 else ""} need your decision</div>'
                        f'<div class="sub">{disputes} evidence dispute{"s" if disputes != 1 else ""}, the rest are '
                        f'answers and client reviews waiting for sign-off.</div></div>', unsafe_allow_html=True)
            if c2.button("Review now", type="primary", use_container_width=True, key="ov-review"):
                go("approvals")
        else:
            c1.markdown('<div class="hero-in"><div class="big">'
                        'Nothing needs you right now</div><div class="sub">New requests from the agents will '
                        'appear here.</div></div>', unsafe_allow_html=True)
            if c2.button("Run a task", type="primary", use_container_width=True, key="ov-run"):
                go("tasks")

    st.write("")
    c = st.columns(3)
    with c[0]:
        metric("Questions answered", str(outcomes.get("answered", 0)),
               "Agent runs that produced an answer from cited evidence and passed the publish gate.",
               note=f"of {len(rs)} runs · {outcomes.get('refused', 0)} honestly refused")
    with c[1]:
        metric("Exceptions", str(blocked + disputes),
               "Answers the publish gate withheld, plus evidence disputes the rules cannot settle. "
               "A refusal is not an exception.", "bad" if blocked + disputes else "ok",
               note=f"{blocked} withheld · {disputes} disputes")
    with c[2]:
        metric("AI pages used", str(spent),
               "Pages the AI model has read, each charged before the call against a hard cap.",
               "warn" if data.PAGE_CAP - spent < 25 else "", sub=f"/ {data.PAGE_CAP}",
               note=f"{data.PAGE_CAP - spent} left in the budget")

    left, right = st.columns([1, 1], gap="large")
    with left:
        html(f'<div class="sec-row"><div class="section-h">Waiting for you</div>'
             f'<a href="approvals" target="_self">See all {len(pending)} →</a></div>')
        if not pending:
            html('<div class="empty"><b>All clear</b>Nothing is waiting.</div>')
        else:
            html('<div class="list">' + "".join(
                f'<div class="row"><div class="b">{escape(a.title)}<small>{escape(a.kind)}</small></div></div>'
                for a in pending[:4]) + '</div>')
    with right:
        html('<div class="sec-row"><div class="section-h">Recent activity</div>'
             '<a href="activity" target="_self">Open activity →</a></div>')
        ev = data.events()[:4]
        if not ev:
            html('<div class="empty"><b>No activity yet</b>Run a task to see the agents work.</div>')
        else:
            html('<div class="list">' + "".join(
                f'<div class="row"><div class="b">{escape(e["summary"][:70])}<small>{escape(e["type"])} · '
                f'{escape(data.when(e["at"]))}</small></div>'
                f'<div>{status(e["outcome"]) if e["type"] != "AI page read" else ""}</div></div>'
                for e in ev) + '</div>')

    html('<div class="sec-row"><div class="section-h">Safety checks</div>'
         '<a href="trust" target="_self">How each check works →</a></div>')
    checks = [("Publish gate", "Blocks any figure nobody read"),
              ("AI budget", f"{spent} of {data.PAGE_CAP} pages"),
              ("Client data", "Never reaches the AI model"),
              ("Disputes", f"{disputes} with a person" if disputes else "None open")]
    cols = st.columns(4)
    for col, (name, desc) in zip(cols, checks):
        col.markdown(f'<div class="metric" style="padding:16px 18px"><div class="l">{escape(name)}</div>'
                     f'<div style="margin:8px 0 4px">{status("enforced")}</div><div class="s">{escape(desc)}</div></div>',
                     unsafe_allow_html=True)
