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
    """The office as its own page: edge to edge and one screen tall, so it reads as part of the app."""
    page = data.ROOT / "office/SANAD-HQ.html"
    if not page.exists():
        html('<div class="empty"><b>The office view is not in this build</b>Regenerate it with '
             '<span class="code">python -m sanad office</span>.</div>')
        return
    # Scoped to this page by the marker: drop the page padding and let the office fill the window.
    html('<span class="office-full"></span><style>'
         '.block-container:has(.office-full){padding:0 !important; max-width:none !important}'
         '.block-container:has(.office-full) [data-testid="stVerticalBlock"]{gap:0}'
         '.block-container:has(.office-full) [data-testid="stElementContainer"]:has(.office-full){display:none}'
         '.block-container:has(.office-full) [data-testid="stIFrame"]{height:100vh !important; display:block; border:0}'
         '@media (max-width:760px){.block-container:has(.office-full){padding-top:3.4rem !important}'
         '.block-container:has(.office-full) [data-testid="stIFrame"]{height:calc(100vh - 3.4rem) !important}}'
         '</style>')
    st.iframe(page, height=900)
