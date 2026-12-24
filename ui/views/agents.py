"""Agent workspace: who the agents are, what each may touch, and what each has done."""

from __future__ import annotations

from html import escape

import streamlit as st

from sanad import org
from ui import data
from ui.components import AGENT_COLOR, header, html, metric, section, status


def render() -> None:
    header("Agents", "SANAD's fourteen agents: what each is for, which data it may touch, what it is not allowed "
                     "to do, which of its skills run today, and what it has done in recorded runs.",
           crumbs=["Workspace"])
    ags = data.agents()
    act = data.agent_activity()
    working, total = data.skill_totals()

    c = st.columns(4)
    with c[0]:
        metric("Agents", str(len(ags)), "12 specialists and 2 officers.")
    with c[1]:
        metric("Use the AI model", "1", "Only the Filings Reader. Every other agent is deterministic code.")
    with c[2]:
        metric("Skills that run", str(working), f"Of {total}. The rest are listed with the reason they cannot run.",
               sub=f"/ {total}")
    with c[3]:
        active = sum(1 for a in ags if act.get(a.name, {}).get("steps"))
        metric("Active in recorded runs", str(active), "Agents that took at least one step in the run log.")

    tab_dir, tab_org = st.tabs(["Directory", "Chain of command"])
    with tab_dir:
        f1, f2, f3 = st.columns([2, 1, 1])
        q = f1.text_input("Search agents", placeholder="Name, role or data source", key="ag-q")
        depts = sorted({a.department for a in ags})
        dept = f2.selectbox("Department", ["All"] + depts, key="ag-dept")
        state = f3.selectbox("Status", ["All", "Active in runs", "Not yet active", "Not built"], key="ag-state")

        def keep(a) -> bool:
            blob = " ".join([a.name, a.role, a.department, a.brief, *a.data]).lower()
            if q and q.lower() not in blob:
                return False
            if dept != "All" and a.department != dept:
                return False
            steps = act.get(a.name, {}).get("steps", 0)
            built = bool(a.skills_working) or a.role == "Officer"
            return {"All": True, "Active in runs": steps > 0, "Not yet active": built and steps == 0,
                    "Not built": not built}[state]

        shown = [a for a in ags if keep(a)]
        st.dataframe([{"Agent": a.name, "Role": a.role, "Department": a.department, "Reports to": a.reports_to,
                       "Skills running": f"{len(a.skills_working)} / {len(a.skills_working) + len(a.skills_blocked)}",
                       "Steps in runs": act.get(a.name, {}).get("steps", 0),
                       "Last active": data.when(act[a.name]["last"]) if act.get(a.name, {}).get("last") else "—"}
                      for a in shown], use_container_width=True, hide_index=True, height=36 * len(shown) + 40)
        if not shown:
            html('<div class="empty"><b>No agent matches</b>Clear the search or filters.</div>')
            return

        section("Agent profile")
        pick = st.selectbox("Open a profile", [a.name for a in shown], key="ag-pick", label_visibility="collapsed")
        a = next(x for x in shown if x.name == pick)
        profile(a, act.get(a.name))

    with tab_org:
        html('<div class="panel"><p>Two officers report to the Investment Committee. The one who controls the '
             'budget is not the one who controls the publish gate, so a blocked answer cannot be overruled by the '
             'side whose work it blocks. Each authority names the code that enforces it.</p></div>')
        for p in org.people():
            boss = org.person(p.reports_to).title if p.reports_to else "—"
            auth = "; ".join(x.value for x in p.authorities) or "—"
            mech = " ".join(f'<span class="code">{escape(m.split(".")[-1])}</span>' for m in p.mechanisms)
            html(f'<div class="row"><div class="t">{escape(p.level.value.title())}</div><div class="b"><b>{escape(p.title)}</b>'
                 f' <span class="note">reports to {escape(boss)}</span><small>{escape(p.remit)}</small>'
                 f'<small>Authority: {escape(auth)} {mech}</small></div></div>')


def profile(a, act) -> None:
    color = AGENT_COLOR.get(a.name, "#7C838A")
    steps = act["steps"] if act else 0
    tone = "ok" if steps else ("neutral" if a.skills_working or a.role == "Officer" else "warn")
    word = "active" if steps else ("idle" if a.skills_working or a.role == "Officer" else "not built")
    html(f'<div class="panel"><div class="top" style="display:flex;gap:10px;align-items:center">'
         f'<span style="width:10px;height:10px;border-radius:50%;background:{color};display:inline-block"></span>'
         f'<h4 style="font-size:20px;margin:0">{escape(a.name)}</h4>'
         f'<span class="st {tone}">{word}</span></div>'
         f'<p style="margin-top:6px;color:var(--ink);font-size:15px">{escape(a.brief)}</p>'
         f'<div class="kv" style="margin-top:12px"><div class="k">Role</div><div>{escape(a.role)} · {escape(a.department)}</div>'
         f'<div class="k">Reports to</div><div>{escape(a.reports_to)}</div></div></div>')
    c1, c2, c3 = st.columns(3)
    with c1:
        section("Data access")
        html("".join(f'<div class="row"><div class="b">{escape(d)}</div></div>' for d in a.data))
    with c2:
        section("Permitted")
        html("".join(f'<div class="row"><div class="b">{escape(d)}</div></div>' for d in a.can)
             or '<div class="note">Nothing: not built.</div>')
    with c3:
        section("Not permitted")
        html("".join(f'<div class="row"><div class="b">{escape(d)}</div></div>' for d in a.cannot))

    section(f"Skills · {len(a.skills_working)} run, {len(a.skills_blocked)} cannot yet")
    rows = [{"skill": s, "status": "runs", "why not": ""} for s in a.skills_working] + \
           [{"skill": s, "status": "cannot run yet", "why not": why} for s, why in a.skills_blocked]
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True, height=min(36 * len(rows) + 38, 320))
    else:
        html('<div class="note">Officers hold authorities rather than skills; see Chain of command.</div>')

    section("Recent work")
    if not act:
        html('<div class="empty"><b>No recorded steps</b>This agent has not taken part in a recorded run.</div>')
        return
    counts = " · ".join(f"{n} {k}" for k, n in act["status"].most_common())
    html(f'<div class="note" style="margin-bottom:8px">{steps} steps across {len(act["runs"])} runs: {escape(counts)}. '
         f'Last active {escape(data.when(act["last"]))}.</div>')
    rows = []
    for r in reversed(data.runs()):
        for s in r.get("steps", []):
            if s["agent"] == a.name:
                rows.append(f'<div class="row"><div class="t">{escape(data.when(r["started"]))}</div><div class="b">'
                            f'{escape(s["action"])} {status(s.get("status", "done"))}<small>{escape(s["result"][:160])}'
                            f' — in “{escape(r["goal"][:70])}”</small></div></div>')
        if len(rows) >= 6:
            break
    html("".join(rows[:6]))
