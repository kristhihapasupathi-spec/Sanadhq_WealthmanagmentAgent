"""SANAD · سند — the operator console.

    streamlit run app.py

Each page reads SANAD's own records (the evidence store, the run log, the page
ledger, the decision log, the skill registry). Runs execute the real agents.
Nothing on any page is typed in by hand. See ui/ for the pages.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

st.set_page_config(page_title="SANAD · سند", page_icon=str(ROOT / "ui" / "assets" / "favicon.png"), layout="wide",
                   initial_sidebar_state="auto")

from ui import data, nav, theme  # noqa: E402
from ui.components import footer, notices  # noqa: E402
from ui.views import activity, agents, approvals, companies, documents, impact, office, overview, safety, settings, tasks, tax  # noqa: E402

theme.inject()

pending = len(data.approvals())
P = nav.PAGES
P["overview"] = st.Page(overview.render, title="Overview", icon=":material/home:", default=True)
P["companies"] = st.Page(companies.render, title="Companies", icon=":material/apartment:", url_path="companies")
P["tax"] = st.Page(tax.render, title="Tax view", icon=":material/receipt_long:", url_path="tax")
P["tasks"] = st.Page(tasks.render, title="Run a task", icon=":material/play_circle:", url_path="run")
P["office"] = st.Page(office.render, title="Office", icon=":material/domain:", url_path="office")
P["agents"] = st.Page(agents.render, title="Agents", icon=":material/groups:", url_path="agents")
P["documents"] = st.Page(documents.render, title="Documents", icon=":material/description:", url_path="documents")
P["approvals"] = st.Page(approvals.render, title=f"Approvals · {pending}" if pending else "Approvals", icon=":material/task_alt:",
                         url_path="approvals")
P["safety"] = st.Page(safety.render, title="Trust & Safety", icon=":material/verified_user:", url_path="trust")
P["impact"] = st.Page(impact.render, title="Impact", icon=":material/insights:", url_path="impact")
P["activity"] = st.Page(activity.render, title="Activity", icon=":material/history:", url_path="activity")
P["settings"] = st.Page(settings.render, title="Settings", icon=":material/settings:", url_path="settings")

with st.sidebar:
    # The gold rosette, the same mark as the office top bar and the deck.
    _petal = ('<path d="M0-46 14-24 0-10-14-24zM0-46 40-23M0-32 28-16 0-10M0-10 9-5"/><circle cy="-40" r="1.2"/>')
    _mark = ('<svg class="mark" viewBox="-52 -52 104 104" fill="none" stroke="currentColor" stroke-width="2.6" '
             'stroke-linejoin="round" aria-hidden="true">'
             + "".join(f'<g transform="rotate({a})">{_petal}</g>' for a in range(0, 360, 60)) + '<circle r="4"/></svg>')
    st.markdown('<div class="brand">' + _mark + '<span class="word">SANAD</span><span class="ar">سند</span>'
                '<div class="tag">AI agents for UAE wealth managers</div></div>',
                unsafe_allow_html=True)

# One flat, short menu: the most-used places first.
page = st.navigation([P["overview"], P["approvals"], P["companies"], P["tax"], P["tasks"], P["office"], P["agents"], P["documents"], P["impact"],
                      P["activity"], P["safety"], P["settings"]])

with st.sidebar:
    st.markdown(f'<div class="rail-foot rail-end"><b>AI reads, code calculates, people decide.</b><br>'
                f'{"Public demo: sample data, decisions not recorded. " if data.DEMO else ""}'
                f'The client and the token are fictional. Not investment advice.</div>', unsafe_allow_html=True)

# The office page is one screen of its own and carries its own notice; every other page opens and closes the same way.
full_bleed = getattr(page, "url_path", "") == "office"
if not full_bleed:
    notices()
page.run()
if not full_bleed:
    footer()
