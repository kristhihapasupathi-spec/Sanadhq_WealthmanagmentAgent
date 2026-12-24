"""Activity: one searchable audit log of every run, AI page read and human decision."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime

import streamlit as st

from ui import data
from ui.components import header, html, metric, run_timeline, section, table


def render() -> None:
    header("Activity", "Everything that happened: agent runs, AI page reads and people's decisions.")
    ev = data.events()
    if not ev:
        html('<div class="empty"><b>No activity recorded</b>Run a task, and it will appear here.</div>')
        return
    n = Counter(e["type"] for e in ev)
    f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
    q = f1.text_input("Search the log", placeholder="Company, document, agent or outcome", key="act-q")
    types = f2.multiselect("Type", sorted(n), key="act-t", placeholder="All types")
    agents = sorted({a for e in ev for a in e["agents"]})
    who = f3.selectbox("Agent", ["All"] + agents, key="act-a")
    days = sorted({e["at"][:10] for e in ev if e["at"]})
    lo, hi = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    span = f4.date_input("Dates", (lo, hi), min_value=lo, max_value=hi, key="act-d")

    def keep(e) -> bool:
        if types and e["type"] not in types:
            return False
        if who != "All" and who not in e["agents"]:
            return False
        if q and q.lower() not in " ".join([e["summary"], e["outcome"], e["detail"], e["actor"], *e["agents"]]).lower():
            return False
        if isinstance(span, tuple) and len(span) == 2 and e["at"]:
            d = date.fromisoformat(e["at"][:10])
            return span[0] <= d <= span[1]
        return True

    shown = [e for e in ev if keep(e)]
    html(f'<div class="note">{len(shown)} of {len(ev)} entries, newest first.</div>')
    if not shown:
        html('<div class="empty"><b>No entry matches</b>Clear the search or filters.</div>')
        return
    table([{"When": data.when(e["at"]), "What": e["summary"], "Type": e["type"],
                   "Outcome": e["outcome"]} for e in shown],
                 use_container_width=True, hide_index=True, height=380)
    st.download_button("Export as CSV", _csv(shown), file_name="sanad-activity.csv", key="act-csv")

    runs = [e for e in shown if e["steps"]]
    if runs:
        section("Open a run")
        labels = [f'{data.when(e["at"])} · {e["summary"][:80]} · {e["outcome"]}' for e in runs]
        i = st.selectbox("Run", range(len(runs)), format_func=lambda k: labels[k], key="act-run",
                         label_visibility="collapsed")
        r = runs[i]
        run_timeline({"goal": r["summary"], "started": r["at"], "steps": r["steps"], "outcome": r["outcome"],
                      "result": r["detail"], "labels": []}, f"act-{i}")


def _csv(rows) -> str:
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["at_utc", "type", "actor", "what", "outcome", "detail"])
    for e in rows:
        w.writerow([e["at"], e["type"], e["actor"], e["summary"], e["outcome"], e["detail"]])
    return buf.getvalue()
