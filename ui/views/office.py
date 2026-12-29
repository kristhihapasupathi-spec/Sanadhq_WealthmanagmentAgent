"""Office replay: SANAD's saved results shown as a building of agents (shown inside Agents)."""

from __future__ import annotations

import streamlit as st

from ui import data
from ui.components import html


def body() -> None:
    html('<div class="note" style="margin:6px 0 12px"><span class="label gold">Replay</span> A visual replay of '
         'saved real results as a building of agents. It runs nothing; live runs are in Run a task.</div>')
    page = data.ROOT / "office/SANAD-HQ.html"
    if not page.exists():
        html('<div class="empty"><b>The office view is not in this build</b>Regenerate it with '
             '<span class="code">python -m sanad office</span>.</div>')
        return
    if st.toggle("Load the office view", key="office", help="A large page; it loads only when asked."):
        st.iframe(page, height=860)


def render() -> None:
    """The office as its own page: the same file, loaded at once and full height."""
    from ui.components import header
    header("Office", "SANAD's saved real results as a building of agents. Each company links to its "
                "full profile, valuation and bank review on the Companies page.")
    page = data.ROOT / "office/SANAD-HQ.html"
    if not page.exists():
        html('<div class="empty"><b>The office view is not in this build</b>Regenerate it with '
             '<span class="code">python -m sanad office</span>.</div>')
        return
    st.iframe(page, height=900)
