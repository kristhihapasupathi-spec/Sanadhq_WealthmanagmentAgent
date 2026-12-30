"""The building blocks every page uses, so one page cannot drift from another."""

from __future__ import annotations

import json
from html import escape
from typing import Iterable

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
               "Market, Funds & Sharia Checker": _ANALYST, "Client Profile Specialist": _DESK, "Token Verifier": _DESK,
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
    # The rail already says where you are; the title and one line say what this page is for.
    html(f'<div class="page-title">{escape(title)}</div>'
         + (f'<div class="page-intro">{intro}</div>' if intro else ""))


def section(title: str, hint: str = "") -> None:
    html(f'<div class="section-h">{escape(title)}' + (f'<small>{escape(hint)}</small>' if hint else "") + '</div>')


def tip(text: str) -> str:
    return f'<i class="tip" title="{escape(text)}" aria-label="{escape(text)}" tabindex="0">i</i>'


def metric(label: str, value: str, definition: str = "", tone: str = "", sub: str = "", note: str = "") -> None:
    """A number, its name, and its definition one hover away."""
    sub_html = f" <small>{escape(sub)}</small>" if sub else ""
    html(f'<div class="metric {tone}"><div class="l">{escape(label)} {tip(definition) if definition else ""}</div>'
         f'<div class="v">{escape(value)}{sub_html}</div>'
         + (f'<div class="s">{escape(note)}</div>' if note else "") + '</div>')


def table(rows, height: int | None = None, **_ignored) -> None:
    """An HTML table: it scales with the page's text size, unlike the canvas data grid."""
    rows = list(rows)
    if not rows:
        return
    cols = list(rows[0])
    def cell(v):
        num = isinstance(v, (int, float)) and not isinstance(v, bool)
        return f'<td class="num">{v:,}</td>' if num else f'<td>{escape(str(v))}</td>'
    style = f' style="max-height:{height / 17:.1f}rem"' if height else ""
    # tabindex lets a keyboard user scroll a wide table sideways on a phone
    html(f'<div class="tbl-wrap" role="region" aria-label="Table" tabindex="0"{style}><table class="tbl"><thead><tr>'
         + "".join(f'<th scope="col">{escape(c)}</th>' for c in cols) + "</tr></thead><tbody>"
         + "".join("<tr>" + "".join(cell(r.get(c, "")) for c in cols) + "</tr>" for r in rows)
         + "</tbody></table></div>")


def empty(title: str, body: str) -> None:
    html(f'<div class="empty"><b>{escape(title)}</b>{escape(body)}</div>')


def labels_for(run_labels: Iterable[str]) -> str:
    return "".join(f'<span class="label gold">{escape(l)}</span>' for l in run_labels)


# ════════════════════════════════════════════════════════════════ decisions
@st.dialog("Confirm decision", width="large")
def confirm_decision(item_id: str, title: str, option: str, kind: str, impact: str) -> None:
    """Every consequential decision passes through here: named, reasoned, checked against the role, logged."""
    from sanad.access import ROLES, can_decide, who_can
    html(f'<div class="kv"><div class="k">Item</div><div>{escape(title)}</div>'
         f'<div class="k">Type</div><div>{escape(kind)}</div>'
         f'<div class="k">Your decision</div><div><b>{escape(option)}</b></div>'
         f'<div class="k">Consequence</div><div>{escape(impact)}</div>'
         f'<div class="k">Who may decide</div><div>{escape(who_can(kind))}</div></div>')
    st.write("")
    if data.DEMO:
        st.info("Public demo: this is the form a reviewer would complete. Decisions are not recorded here, "
                "so nothing on this page changes a real file.", icon=":material/lock:")
        return
    with st.form(f"confirm-{item_id}"):
        who = st.text_input("Your name", value=st.session_state.get("reviewer", ""), max_chars=80,
                            help="Recorded with the decision. There is no sign-in yet, so the name is "
                                 "self-declared; a deployment would take it from the firm's identity provider.")
        last = st.session_state.get("role", "Compliance reviewer")
        role = st.selectbox("Acting as", ROLES, index=ROLES.index(last) if last in ROLES else 1)
        why = st.text_area("Reason for the decision", max_chars=1000,
                           placeholder="What you checked and why you decided this way.")
        ok = st.checkbox("I have reviewed the supporting evidence for this item.")
        go = st.form_submit_button("Record decision", type="primary")
    if go:
        problems = []
        if not who.strip():
            problems.append("enter your name")
        if len(why.strip().split()) < 3:
            problems.append("give a reason of at least three words")
        if not ok:
            problems.append("confirm you reviewed the evidence")
        verdict = can_decide(role, kind)
        if not verdict.allowed:
            problems.append(verdict.reason.rstrip("."))
        if problems:
            st.error("Not recorded yet: " + "; ".join(problems) + ".")
            return
        st.session_state["reviewer"], st.session_state["role"] = who.strip(), role
        saved = data.record_decision({"item": item_id, "title": title, "kind": kind, "decision": option,
                                      "reviewer": who.strip(), "role": role, "note": why.strip()})
        if not saved:
            st.error("The decision log could not be written, so nothing was recorded. Try again, or tell the operator.")
            return
        st.session_state["flash"] = f"Decision recorded in the audit log: “{option}” on {title}."
        st.rerun()


def notices() -> None:
    """The banner every page opens with on the public demo."""
    from sanad import config
    if config.DEMO:
        html(f'<div class="demo-bar" role="note"><b>Public demo</b> {escape(config.DEMO_NOTICE)}</div>')


def footer() -> None:
    """The line every page ends with: what this is not, and what leaves the machine."""
    from sanad import config
    html(f'<div class="legal-foot" role="contentinfo"><b>Not investment, tax or legal advice.</b> '
         f'{escape(config.DISCLAIMER.split(". ", 1)[0])}. {escape(config.DISCLAIMER.split(". ", 2)[-1])}'
         f'<br>{escape(config.AI_DISCLOSURE)}</div>')


# ════════════════════════════════════════════════════════════════ a run
def run_timeline(run, key: str) -> None:
    """A goal's run: the result first, the decision it needs, then how the agents got there."""
    r = run.to_dict() if hasattr(run, "to_dict") else run
    steps = r.get("steps", [])
    outcome = r.get("outcome", "")
    tone = STATUS_TONE.get(outcome, "bad")
    agents_n = len({s["agent"] for s in steps})
    html(f'<div class="outcome {tone}"><div class="k">{escape(outcome or "result")}</div>'
         f'<div class="v">{escape(r.get("result", ""))}</div>'
         f'<div class="note" style="margin-top:8px">{labels_for(r.get("labels", []))}'
         f'{escape(STATUS_MEANING.get(outcome, ""))} {len(steps)} steps by {agents_n} agents.</div></div>')
    a = r.get("approval")
    if a and a.get("options") and a["options"] != ["Leave it unanswered"]:
        html(f'<div class="note" style="margin:4px 0 8px"><b style="color:var(--ink)">Your decision.</b> '
             f'{escape(a["ask"])}</div>')
        cols = st.columns([1] * len(a["options"]) + [2])
        for i, opt in enumerate(a["options"]):
            if cols[i].button(opt, key=f"{key}-opt-{i}", type="primary" if i == 0 else "secondary",
                              use_container_width=True):
                confirm_decision(f"run:{r['goal']}", r["goal"], opt, "Run decision",
                                 "Recorded in the decision log with your name, role and reason. "
                                 "SANAD does not act on it by itself.")

    expand = st.session_state.get("pref_expand", False)
    with st.expander(f"How SANAD got there · {len(steps)} steps", expanded=True):
        rows = []
        for s in steps:
            color = AGENT_COLOR.get(s["agent"], "#7C838A")
            det = ""
            if s.get("detail"):
                items = "".join(f"<li>{escape(str(d))}</li>" for d in s["detail"])
                det = (f'<details{" open" if expand else ""}><summary>Show details ({len(s["detail"])})</summary>'
                       f'<ul>{items}</ul></details>')
            rows.append(f'<div class="step"><span class="dot" style="background:{color}"></span><div class="top">'
                        f'<span class="who" style="color:{color}">{escape(s["agent"])}</span>'
                        f'<span class="act">· {escape(s["action"])}</span><span class="meta">'
                        f'{status(s.get("status", "done"))}</span></div>'
                        f'<div class="res">{escape(s["result"])}</div>'
                        f'<div class="why">{escape(s["why"])} <span class="code" title="Tool used">{escape(s["tool"])}</span></div>'
                        f'{det}</div>')
        html('<div class="timeline">' + "".join(rows) + "</div>")
    st.download_button("Download this run", json.dumps(r, indent=1, default=str),
                       file_name=f"sanad-run-{key}.json", key=f"dl-{key}")
