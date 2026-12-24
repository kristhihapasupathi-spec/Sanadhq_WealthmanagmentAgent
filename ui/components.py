"""The building blocks every page uses, so one page cannot drift from another."""

from __future__ import annotations

import json
from html import escape
from typing import Iterable, List, Optional

import streamlit as st

from ui import data

# Agents are coloured by function, the same everywhere: leadership in emerald,
# the readers in slate blue, analysts in green, the client and token desk in
# bronze, the writer in grey. Colour is never the only signal: the name is
# always printed beside it.
_LEAD, _READ, _ANALYST, _DESK, _WRITE = "#153E3B", "#3F6B8E", "#4E7A4A", "#8C6A3C", "#7C838A"
AGENT_COLOR = {"Coordinator — Saqr": _LEAD, "Chief Investment Officer": _LEAD, "Chief Risk & Compliance Officer": _LEAD,
               "Filings Reader": _READ, "Fact Checker": _READ, "Debt & Sukuk Detective": _ANALYST,
               "Business Health Checker": _ANALYST, "Valuer": _ANALYST, "Forecaster": _ANALYST,
               "Market, Funds & Sharia Checker": _ANALYST, "Client Interviewer": _DESK, "Token Verifier": _DESK,
               "Wrapper Analyst": _DESK, "Report Writer": _WRITE}

STATUS_TONE = {"done": "ok", "answered": "ok", "clear": "ok", "allowed": "ok",
               "refused": "warn", "waiting": "warn", "breaches": "warn",
               "blocked": "bad", "failed": "bad", "not-built": "neutral",
               "enforced": "ok", "attention": "warn", "runs": "ok"}

STATUS_MEANING = {
    "answered": "Answered from cited evidence and allowed by the publish gate.",
    "refused": "Not answered: a required figure has not been read. Nothing was guessed.",
    "blocked": "Withheld by the publish gate: a figure in it is unread or disputed.",
    "breaches": "The client's holdings break at least one limit the client signed.",
    "clear": "No signed limit is broken.",
    "done": "Step completed.",
    "waiting": "Waiting for a person.",
    "not-built": "This step's skill is not built yet; it did not run.",
}


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def status(word: str) -> str:
    w = (word or "").lower()
    return f'<span class="st {STATUS_TONE.get(w, "neutral")}" title="{escape(STATUS_MEANING.get(w, ""))}">{escape(word)}</span>'


def header(title: str, intro: str = "", crumbs: Iterable[str] = ()) -> None:
    trail = '<span>/</span>'.join(escape(c) for c in ("SANAD", *crumbs, title))
    html(f'<div class="crumbs">{trail}</div><div class="page-title">{escape(title)}</div>'
         + (f'<div class="page-intro">{intro}</div>' if intro else "") + '<hr class="rule">')


def section(title: str) -> None:
    html(f'<div class="section-h">{escape(title)}</div>')


def metric(label: str, value: str, definition: str, tone: str = "", sub: str = "") -> None:
    sub_html = f" <small>{escape(sub)}</small>" if sub else ""
    html(f'<div class="metric {tone}"><div class="l">{escape(label)}</div><div class="v">{escape(value)}{sub_html}</div>'
         f'<div class="d">{escape(definition)}</div></div>')


def empty(title: str, body: str) -> None:
    html(f'<div class="empty"><b>{escape(title)}</b>{escape(body)}</div>')


def labels_for(run_labels: Iterable[str]) -> str:
    return "".join(f'<span class="label gold">{escape(l)}</span>' for l in run_labels)


# ════════════════════════════════════════════════════════════════ decisions
@st.dialog("Confirm decision", width="large")
def confirm_decision(item_id: str, title: str, option: str, kind: str, impact: str) -> None:
    """Every consequential decision passes through here: named, reasoned, logged."""
    html(f'<div class="kv"><div class="k">Item</div><div>{escape(title)}</div>'
         f'<div class="k">Type</div><div>{escape(kind)}</div>'
         f'<div class="k">Your decision</div><div><b>{escape(option)}</b></div>'
         f'<div class="k">Consequence</div><div>{escape(impact)}</div></div>')
    st.write("")
    with st.form(f"confirm-{item_id}"):
        who = st.text_input("Your name", value=st.session_state.get("reviewer", ""),
                            help="Recorded with the decision. The demo has no sign-in, so the name is "
                                 "self-declared; a deployment would take it from the firm's identity provider.")
        role = st.selectbox("Acting as", ["Adviser", "Compliance reviewer", "Investment Committee member", "Operator"],
                            index=["Adviser", "Compliance reviewer", "Investment Committee member", "Operator"].index(
                                st.session_state.get("role", "Compliance reviewer")))
        why = st.text_area("Reason for the decision", placeholder="What you checked and why you decided this way.")
        ok = st.checkbox("I have reviewed the supporting evidence for this item.")
        go = st.form_submit_button("Record decision", type="primary")
    if go:
        problems = []
        if not who.strip():
            problems.append("enter your name")
        if len(why.strip()) < 8:
            problems.append("give a reason of at least a few words")
        if not ok:
            problems.append("confirm you reviewed the evidence")
        if problems:
            st.error("Not recorded yet: " + "; ".join(problems) + ".")
            return
        st.session_state["reviewer"], st.session_state["role"] = who.strip(), role
        saved = data.record_decision({"item": item_id, "title": title, "kind": kind, "decision": option,
                                      "reviewer": who.strip(), "role": role, "note": why.strip()})
        st.session_state["flash"] = (("Decision recorded in the decision log: " if saved else
                                      "Decision accepted for this session, but the log file could not be written: ")
                                     + f"“{option}” on {title}.")
        st.rerun()


# ════════════════════════════════════════════════════════════════ a run
def run_timeline(run, key: str) -> None:
    """A goal's run: what each agent did, with what tool, why, and what came back."""
    r = run.to_dict() if hasattr(run, "to_dict") else run
    steps = r.get("steps", [])
    total = sum(s.get("ms", 0) for s in steps)
    html(f'<div class="panel"><div class="note">Goal</div><h4 style="font-size:19px">{escape(r["goal"])}</h4>'
         f'<div style="margin-top:6px">{labels_for(r.get("labels", []))}<span class="note">{len(steps)} steps · '
         f'{len({s["agent"] for s in steps})} agents · {total} ms of computation · started '
         f'{escape(data.when(r.get("started", "")))}</span></div></div>')
    expand = st.session_state.get("pref_expand", False)
    rows = []
    for s in steps:
        color = AGENT_COLOR.get(s["agent"], "#7C838A")
        det = ""
        if s.get("detail"):
            items = "".join(f"<li>{escape(str(d))}</li>" for d in s["detail"])
            det = (f'<details{" open" if expand else ""}><summary>Tool output ({len(s["detail"])})</summary>'
                   f'<ul>{items}</ul></details>')
        rows.append(f'<div class="step"><span class="dot" style="background:{color}"></span><div class="top">'
                    f'<span class="who" style="color:{color}">{escape(s["agent"])}</span>'
                    f'<span class="act">{escape(s["action"])}</span><span class="meta">{status(s.get("status", "done"))}'
                    f'<span class="code">{escape(s["tool"])}</span><span class="ms">{s.get("ms", 0)} ms</span></span></div>'
                    f'<div class="why">{escape(s["why"])}</div><div class="res">{escape(s["result"])}</div>{det}</div>')
    html('<div class="timeline">' + "".join(rows) + "</div>")
    outcome = r.get("outcome", "")
    tone = STATUS_TONE.get(outcome, "bad")
    html(f'<div class="outcome {tone}"><div class="k">Result · {escape(outcome)}</div>'
         f'<div class="v">{escape(r.get("result", ""))}</div>'
         f'<div class="note" style="margin-top:6px">{escape(STATUS_MEANING.get(outcome, ""))}</div></div>')
    a = r.get("approval")
    if a and a.get("options") and a["options"] != ["Leave it unanswered"]:
        html(f'<div class="panel"><h4>Awaiting your decision</h4><p>{escape(a["ask"])} '
             f'This item is also in <b>Approvals</b>, with its evidence.</p></div>')
        cols = st.columns(len(a["options"]) + 2)
        for i, opt in enumerate(a["options"]):
            if cols[i].button(opt, key=f"{key}-opt-{i}", type="primary" if i == 0 else "secondary"):
                confirm_decision(f"run:{r['goal']}", r["goal"], opt, "Run decision",
                                 "Recorded in the decision log with your name, role and reason. "
                                 "SANAD does not act on it by itself.")
    st.download_button("Download this run as JSON", json.dumps(r, indent=1, default=str),
                       file_name=f"sanad-run-{key}.json", key=f"dl-{key}")
