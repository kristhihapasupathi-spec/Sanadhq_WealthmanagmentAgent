"""Approvals: every decision SANAD will not make for itself."""

from __future__ import annotations

from html import escape

import streamlit as st

from ui import data
from ui.components import confirm_decision, header, html, metric, section


def render() -> None:
    header("Approvals", "Decisions SANAD will not make for itself. Each item shows what is being asked, which "
                        "agent raised it, why, the evidence, and what happens on each choice. Every decision is "
                        "recorded with your name, role, reason and the time.", crumbs=["Governance"])
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))

    pending = data.approvals()
    decided = data.decisions()
    kinds = sorted({a.kind for a in pending})
    c = st.columns(4)
    with c[0]:
        metric("Waiting", str(len(pending)), "Items that need a named person's decision.", "warn" if pending else "ok")
    with c[1]:
        disputes = sum(1 for a in pending if a.kind == "Evidence dispute")
        metric("Evidence disputes", str(disputes), "Equal-standing sources that disagree. They block only the "
               "answers that use the disputed figure.", "bad" if disputes else "ok")
    with c[2]:
        metric("Decisions recorded", str(len(decided)), "In the decision log, with reviewer and reason.")
    with c[3]:
        metric("Acted on automatically", "0", "SANAD never acts on a decision by itself: it records it. "
               "No answer is sent and no page is read from this screen.")

    tab_q, tab_log = st.tabs([f"Queue ({len(pending)})", f"Decision log ({len(decided)})"])
    with tab_q:
        if not pending:
            html('<div class="empty"><b>Nothing is waiting for a decision</b>When an agent run ends with a request, '
                 'or two equal sources disagree, the item appears here.</div>')
        else:
            f1, f2 = st.columns([1, 2])
            kind = f1.selectbox("Type", ["All"] + kinds, key="ap-kind")
            q = f2.text_input("Search", placeholder="Company, figure or goal", key="ap-q")
            items = [a for a in pending if kind in ("All", a.kind) and (not q or q.lower() in (a.title + a.context).lower())]
            if not items:
                html('<div class="empty"><b>No item matches</b>Clear the search or filter.</div>')
            for i, a in enumerate(items):
                item(a, i)
        html('<div class="note" style="margin-top:14px"><b>Prototype boundary.</b> On this demo a decision is '
             'recorded in the decision log only. In SANAD itself, approving a page spend is carried out by the '
             'operator with <span class="code">sanad fill … --go</span>, and resolving a dispute means correcting '
             'the evidence file and re-ingesting it; neither is triggered from this screen. The demo has no '
             'sign-in, so the reviewer name is self-declared.</div>')

    with tab_log:
        if not decided:
            html('<div class="empty"><b>No decisions recorded yet</b>Decisions you confirm appear here.</div>')
        else:
            st.dataframe([{"When": data.when(d.get("at", "")), "Item": d.get("title") or d.get("goal", ""),
                           "Type": d.get("kind", "Run decision"), "Decision": d.get("decision", ""),
                           "Reviewer": d.get("reviewer", "—"), "Role": d.get("role", "—"),
                           "Reason": d.get("note", "")} for d in reversed(decided)],
                         use_container_width=True, hide_index=True)


def item(a, i: int) -> None:
    tone = "bad" if a.kind == "Evidence dispute" else "warn"
    with st.container(border=True):
        html(f'<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">'
             f'<span class="st {tone}">{escape(a.kind)}</span>'
             f'<span class="note">Raised by <b>{escape(a.agent)}</b>'
             f'{" · " + escape(data.when(a.raised)) if a.raised else ""} · {escape(a.deadline)}</span></div>'
             f'<h4 style="font-size:18px;margin:8px 0 4px">{escape(a.title)}</h4>'
             f'<div class="kv" style="margin-top:8px"><div class="k">What is asked</div><div>{escape(a.reason)}</div>'
             f'<div class="k">Impact</div><div>{escape(a.impact)}</div>'
             f'<div class="k">Context</div><div>{escape(a.context)}</div></div>')
        if a.evidence:
            with st.expander(f"Supporting evidence ({len(a.evidence)})", expanded=a.kind == "Evidence dispute"):
                html("".join(f'<div class="row"><div class="b">{escape(e)}</div></div>' for e in a.evidence))
        cols = st.columns(min(len(a.options), 3) + 1)
        for j, opt in enumerate(a.options):
            if cols[j % (len(cols) - 1)].button(opt, key=f"ap-{i}-{j}", use_container_width=True,
                                                 type="primary" if j == 0 else "secondary"):
                confirm_decision(a.id, a.title, opt, a.kind, a.impact)
