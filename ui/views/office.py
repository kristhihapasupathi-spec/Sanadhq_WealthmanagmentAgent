"""Office replay: SANAD's saved results shown as a building of agents."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from ui import data
from ui.components import header, html


def render() -> None:
    header("Office replay", "A visual replay of SANAD's saved real results as a building of agents. Open “How it "
                            "works” inside it for four scenarios; every step is labelled real, invented, test case "
                            "or not built yet.", crumbs=["Workspace"])
    html('<div class="note" style="margin-bottom:10px"><span class="label gold">Replay</span> This view replays '
         'recorded results; it runs nothing. Live runs are in Run a task.</div>')
    page = data.ROOT / "office/SANAD-HQ.html"
    if not page.exists():
        html('<div class="empty"><b>The office view is not in this build</b>Regenerate it with '
             '<span class="code">python -m sanad office</span>.</div>')
        return
    if st.toggle("Load the office view", key="office", help="It is a large page; it loads only when asked."):
        components.html(page.read_text(encoding="utf-8"), height=860, scrolling=False)
