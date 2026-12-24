"""Agents: who they are, what each may touch, and what each has done."""

from __future__ import annotations

from html import escape

import streamlit as st

from sanad import org
from ui import data
from ui.components import AGENT_COLOR, header, html, section, status, table
from ui.views import office


def _state(a, act) -> tuple:
    steps = act.get(a.name, {}).get("steps", 0)
    if steps:
        return "active", "ok"
    if a.skills_working or a.role == "Officer":
        return "ready", "neutral"
    return "not built", "warn"


def render() -> None:
    header("Agents", "Fourteen agents, each with one job. Only the Filings Reader uses AI; the rest is "
                     "checked code.")
    ags = data.agents()
    act = data.agent_activity()

    tab_team, tab_org, tab_office = st.tabs(["Team", "Who reports to whom", "Office replay"])
    with tab_team:
        f1, f2 = st.columns([2, 1])
        q = f1.text_input("Search", placeholder="Search agents", key="ag-q", label_visibility="collapsed")
        show = f2.selectbox("Show", ["All agents", "Active", "Ready", "Not built"], key="ag-state",
                            label_visibility="collapsed")
        shown = [a for a in ags
                 if (not q or q.lower() in " ".join([a.name, a.department, a.brief, *a.data]).lower())
                 and (show == "All agents" or _state(a, act)[0] == show.lower())]
        if not shown:
            html('<div class="empty"><b>No agent matches</b>Clear the search or filter.</div>')
        for i in range(0, len(shown), 3):
            cols = st.columns(3)
            for j, (col, a) in enumerate(zip(cols, shown[i:i + 3])):
                word, tone = _state(a, act)
                brief = a.brief.split(". ")[0].rstrip(".") + "."
                with col, st.container(border=True, key=f"card-ag-{i + j}"):
                    html(f'<div class="agent-card"><div class="n"><span class="swatch" '
                         f'style="background:{AGENT_COLOR.get(a.name, "#7C838A")}"></span>{escape(a.name)}</div>'
                         f'<div class="d">{escape(brief)}</div><span class="st {tone}">{word}</span> '
                         f'<span class="note">{escape(a.department)}</span></div>')
                    if st.button("View profile", key=f"ag-open-{a.name}", use_container_width=True):
                        profile(a.name)

    with tab_org:
        html('<div class="note" style="margin:6px 0 14px">The officer who controls the budget is not the one who '
             'controls the publish gate, so a blocked answer cannot be overruled by the side it blocks.</div>')
        html('<div class="list">' + "".join(
            f'<div class="row"><div class="b"><b>{escape(p.title)}</b><small>Reports to '
            f'{escape(org.person(p.reports_to).title) if p.reports_to else "no one"}'
            f'{" · " + escape("; ".join(x.value for x in p.authorities)) if p.authorities else ""}</small></div></div>'
            for p in org.people()) + '</div>')

    with tab_office:
        office.body()


@st.dialog("Agent profile", width="large")
def profile(name: str) -> None:
    a = next(x for x in data.agents() if x.name == name)
    act = data.agent_activity().get(a.name)
    word, tone = _state(a, data.agent_activity())
    html(f'<div style="display:flex;gap:10px;align-items:center"><span class="swatch" '
         f'style="background:{AGENT_COLOR.get(a.name, "#7C838A")}"></span><b style="font-size:1.3rem">'
         f'{escape(a.name)}</b><span class="st {tone}">{word}</span></div>'
         f'<p style="margin:10px 0 4px">{escape(a.brief)}</p>'
         f'<div class="note">{escape(a.role)} · {escape(a.department)} · reports to {escape(a.reports_to)}</div>')
    t1, t2, t3 = st.tabs(["Access & limits", "Skills", "Recent work"])
    with t1:
        c1, c2 = st.columns(2)
        with c1:
            section("Can see")
            html("".join(f'<div class="row"><div class="b">{escape(d)}</div></div>' for d in a.data))
            section("Can do")
            html("".join(f'<div class="row"><div class="b">{escape(d)}</div></div>' for d in a.can)
                 or '<div class="note">Nothing yet: not built.</div>')
        with c2:
            section("Never does")
            html("".join(f'<div class="row"><div class="b">{escape(d)}</div></div>' for d in a.cannot))
    with t2:
        n_ok, n_no = len(a.skills_working), len(a.skills_blocked)
        if not n_ok + n_no:
            html('<div class="note">Officers hold authorities rather than skills.</div>')
        else:
            html(f'<div class="note" style="margin:6px 0 10px">{n_ok} of {n_ok + n_no} skills run today.</div>')
            table([{"Skill": s, "Status": "Runs", "Why not": ""} for s in a.skills_working]
                         + [{"Skill": s, "Status": "Not yet", "Why not": why} for s, why in a.skills_blocked],
                         use_container_width=True, hide_index=True)
    with t3:
        if not act:
            html('<div class="empty"><b>No recorded work yet</b>This agent has not taken part in a recorded run.</div>')
            return
        rows = []
        for r in reversed(data.runs()):
            for s in r.get("steps", []):
                if s["agent"] == a.name:
                    rows.append(f'<div class="row"><div class="b">{escape(s["result"][:120])}<small>'
                                f'{escape(r["goal"][:70])} · {escape(data.when(r["started"]))}</small></div>'
                                f'<div>{status(s.get("status", "done"))}</div></div>')
            if len(rows) >= 6:
                break
        html(f'<div class="note" style="margin:6px 0 8px">{act["steps"]} steps in {len(act["runs"])} runs.</div>'
             + '<div class="list">' + "".join(rows[:6]) + '</div>')
