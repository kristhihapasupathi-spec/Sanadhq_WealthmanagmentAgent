"""Approvals: every decision SANAD will not make for itself."""

from __future__ import annotations

from html import escape

import streamlit as st

from ui import data
from ui.components import confirm_decision, header, html

FILTERS = {"All": None, "Disputes": "Evidence dispute", "Answers": "Answer sign-off",
           "Client reviews": "Client breach list", "Page spends": "Page spend"}


def render() -> None:
    header("Approvals", "SANAD never decides these for itself. Review the evidence, then choose. "
                        "Every decision is saved with your name and reason.")
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))

    pending = data.approvals()
    decided = data.decisions()
    tab_q, tab_log = st.tabs([f"To decide · {len(pending)}", f"Decided · {len(decided)}"])
    with tab_q:
        if not pending:
            html('<div class="empty"><b>You\'re all caught up</b>New requests from the agents will appear here.</div>')
        else:
            present = ["All"] + [k for k, v in FILTERS.items() if v and any(a.kind == v for a in pending)]
            pick = st.segmented_control("Show", present, default="All", key="ap-filter",
                                        label_visibility="collapsed") or "All"
            items = [a for a in pending if FILTERS[pick] in (None, a.kind)]
            for i, a in enumerate(items):
                item(a, i)
        chk = data.audit_check()
        html('<div class="note" style="margin-top:18px">'
             + ("Public demo: you can open any decision form, but nothing is recorded. " if data.DEMO else "")
             + 'Each decision type has the roles allowed to make it. There is no sign-in yet, so the name and role '
               'are self-declared and the log says so. The decision log is chained: editing any past entry '
               'breaks every entry after it. '
             + (f'Log check: {chk.chained} chained entries intact'
                + (f', {chk.unchained} older unchained' if chk.unchained else '') + '.' if chk.ok
                else f'<b>Log check failed: {escape(chk.problem)}.</b>')
             + '</div>')

    with tab_log:
        if not decided:
            html('<div class="empty"><b>No decisions yet</b>Decisions you confirm will be listed here.</div>')
        else:
            html('<div class="list">' + "".join(
                f'<div class="row"><div class="b"><b>{escape(d.get("decision", ""))}</b> — '
                f'{escape(d.get("title") or d.get("goal", ""))}<small>{escape(d.get("reviewer", "—"))}, '
                f'{escape(d.get("role", ""))} · {escape(data.when(d.get("at", "")))} · “{escape(d.get("note", ""))}”'
                f'</small></div></div>' for d in reversed(decided)) + '</div>')


def item(a, i: int) -> None:
    tone = "bad" if a.kind == "Evidence dispute" else "warn"
    with st.container(border=True, key=f"card-ap-{i}"):
        html(f'<span class="st {tone}">{escape(a.kind)}</span>'
             f'<div style="font-size:1.15rem;font-weight:600;margin:10px 0 4px">{escape(a.title)}</div>'
             f'<div class="note">{escape(a.reason)}</div>')
        with st.expander("Evidence and impact"):
            html(f'<div class="kv"><div class="k">Raised by</div><div>{escape(a.agent)}'
                 f'{" · " + escape(data.when(a.raised)) if a.raised else ""}</div>'
                 f'<div class="k">If you approve</div><div>{escape(a.impact)}</div>'
                 f'<div class="k">Context</div><div>{escape(a.context)}</div></div>')
            if a.evidence:
                html('<div style="margin-top:10px">' + "".join(
                    f'<div class="row"><div class="b" style="font-size:.93rem">{escape(e)}</div></div>'
                    for e in a.evidence) + '</div>')
        cols = st.columns([1] * min(len(a.options), 3) + [max(1, 4 - len(a.options))])
        for j, opt in enumerate(a.options[:3]):
            if cols[j].button(opt, key=f"ap-{i}-{j}", use_container_width=True,
                              type="primary" if j == 0 else "secondary"):
                confirm_decision(a.id, a.title, opt, a.kind, a.impact)
