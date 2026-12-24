"""Settings: the real configuration, and the few preferences this interface has."""

from __future__ import annotations

from html import escape

import streamlit as st

from ui import data
from ui.components import header, html, section


def render() -> None:
    header("Settings", "The configuration SANAD actually runs with. Governance limits are set in code and cannot "
                       "be changed from this screen; that is deliberate.", crumbs=["System"])
    c1, c2 = st.columns(2, gap="large")
    with c1:
        section("Platform configuration · read-only")
        rows = [("AI model", f"{data.MODEL}, used only by the Filings Reader"),
                ("Model call", "One page per call, no tools, one turn"),
                ("Page budget", f"{data.PAGE_CAP} pages, hard cap; {data.pages_spent()} used"),
                ("Evidence store", "SQLite, data/evidence/sanad.db"),
                ("Run log", "data/runs/autopilot.jsonl"),
                ("Decision log", "data/runs/decisions.jsonl"),
                ("Currencies", "AED and USD; others are refused, never converted"),
                ("Analyses", "Corporate leverage; bank capital rebuild, headroom and change")]
        html('<div class="panel"><div class="kv">' + "".join(
            f'<div class="k">{escape(k)}</div><div>{escape(v)}</div>' for k, v in rows) + "</div></div>")
        section("Not implemented")
        html('<div class="panel"><p>User accounts, sign-in, roles and permissions are not implemented in this '
             'build. Anyone with the demo link has the same access, and a reviewer name on a decision is '
             'self-declared. A deployment would take identity and roles from the firm\'s identity provider.</p></div>')
    with c2:
        section("Interface preferences · this session")
        roles = ["Adviser", "Compliance reviewer", "Investment Committee member", "Operator"]
        ss = st.session_state
        # Widget keys are dropped when the page is left, so values are copied to plain keys.
        ss["pref_expand"] = st.toggle("Open every step's tool output by default", value=ss.get("pref_expand", False))
        ss["reviewer"] = st.text_input("Default reviewer name for decisions", value=ss.get("reviewer", ""),
                                       help="Pre-fills the confirmation dialog. Kept only in this browser session.")
        ss["role"] = st.selectbox("Default role for decisions", roles,
                                  index=roles.index(ss.get("role", "Compliance reviewer")))
        html('<div class="note">Preferences live only in this browser session and are cleared when it closes.</div>')
        section("About this build")
        html(f'<div class="panel"><div class="kv"><div class="k">Version</div><div>'
             f'{escape(data.last_changed("app.py"))} (last change to the app)</div>'
             f'<div class="k">Rule</div><div>AI reads, code calculates, people decide.</div></div></div>')
