"""SANAD for judges: give the agents a goal and watch them work.

Run locally with `streamlit run app.py`. Every run on this page executes
SANAD's real code at the moment you press the button. Nothing here is a
recording except where a panel says so: the AI model's reading of filings,
which happens only on the operator's machine with a person's approval, is
shown from its execution log.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import sanad.skills.catalogue  # noqa: F401  (registers the skills)
from sanad import autopilot as ap
from sanad.agents.store import SqliteEvidenceStore
from sanad.agents.router import ANALYSES

ROOT = Path(__file__).parent
DB = ROOT / "data/evidence/sanad.db"
LEDGER = ROOT / "data/evidence/page-budget.jsonl"
DECISIONS = ROOT / "data/runs/decisions.jsonl"

st.set_page_config(page_title="SANAD · AI agents for UAE wealth managers", page_icon="📜", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.6rem;max-width:1200px}
.badge{display:inline-block;padding:1px 9px;border-radius:999px;font-size:12px;font-weight:600;margin-right:6px}
.done{background:#173d22;color:#8fe3a2}.refused{background:#4a1d1d;color:#ffb1b1}.blocked{background:#4a1d1d;color:#ffb1b1}
.waiting{background:#4a3a12;color:#ffd98a}.not-built{background:#2b2f36;color:#b9c0cc}
.agent{font-weight:700}.why{color:#9aa3ae;font-size:13px}.live{background:#173d22;color:#8fe3a2}
.rec{background:#1d2f4a;color:#9cc8f7}.inv{background:#4a1d38;color:#f6a9c9}
</style>""", unsafe_allow_html=True)


def store():
    # One connection per call: Streamlit runs each session on its own thread, and
    # SQLite connections may not cross threads. Opening one is cheap.
    return SqliteEvidenceStore(str(DB))


def ledger():
    if not LEDGER.exists():
        return []
    return [json.loads(l) for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]


# ─────────────────────────────────────────────────────────────── header
st.title("SANAD · سند")
st.caption("A team of AI agents for UAE wealth managers. They read the filings behind what clients hold, "
           "check every holding against the policy the client signed, and refuse when the evidence is not there. "
           "Not investment advice.")
st.markdown(
    '<span class="badge live">LIVE</span> Every run below executes SANAD\'s real code when you press the button. '
    '<span class="badge rec">RECORDED</span> The AI model\'s reading of filings is shown from its execution log: '
    'it runs only on the operator\'s machine, against a hard page budget, after a person approves. '
    '<span class="badge inv">INVENTED</span> The client and the token are fictional: no real person\'s data is held.',
    unsafe_allow_html=True)

tabs = st.tabs(["① Give SANAD a goal", "② Execution logs", "③ Testing evidence",
                "④ Evidence store", "⑤ Safety & limits", "⑥ Office view (replay)"])


def show(run: ap.Run, key: str):
    """Render a run: the five agent steps as they happened, then the decision."""
    st.markdown(f"#### Goal: {run.goal}")
    for label in run.labels:
        st.markdown(f'<span class="badge inv">INVENTED</span> {label}', unsafe_allow_html=True)
    total = sum(s.ms for s in run.steps)
    st.caption(f"{len(run.steps)} steps by {len({s.agent for s in run.steps})} agents · {total} ms of computation · "
               f"run at {run.started} UTC")
    for s in run.steps:
        with st.container(border=True):
            st.markdown(f'<span class="badge {s.status}">{s.status}</span>'
                        f'<span class="agent">{s.n}. {s.agent}</span> — {s.action} '
                        f'<span class="why">· tool <code>{s.tool}</code> · {s.ms} ms</span>',
                        unsafe_allow_html=True)
            st.markdown(f'<div class="why">Why: {s.why}</div>', unsafe_allow_html=True)
            st.markdown(f"**{s.result}**")
            if s.detail:
                with st.expander(f"What the tool returned ({len(s.detail)})", expanded=s.n <= 2 and len(s.detail) <= 4):
                    for d in s.detail:
                        st.markdown(f"- {d}")
    tone = {"answered": st.success, "clear": st.success, "refused": st.warning,
            "breaches": st.error, "blocked": st.error}.get(run.outcome, st.info)
    tone(f"**Result — {run.outcome.upper()}.** {run.result}")
    if run.approval:
        st.markdown(f"**Your decision.** {run.approval['ask']}")
        cols = st.columns(len(run.approval["options"]) + 2)
        for i, opt in enumerate(run.approval["options"]):
            if cols[i].button(opt, key=f"{key}-{i}"):
                rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       "goal": run.goal, "decision": opt}
                st.session_state.setdefault("decisions", []).append(rec)
                try:
                    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
                    with DECISIONS.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                except OSError:
                    pass
                if "reading" in opt.lower():
                    st.info("Approval recorded. On this public demo the AI reader is not connected, so no page is "
                            "read and nothing is spent: reading runs on the operator's machine with "
                            "`sanad fill <company> --analysis <id> --go`. Its past reads are in Execution logs.")
                else:
                    st.info(f"Recorded: “{opt}”. SANAD does not act for the person; the decision is logged.")
    st.download_button("Download this run as JSON", json.dumps(run.to_dict(), indent=1, default=str),
                       file_name=f"sanad-run-{key}.json", key=f"dl-{key}")


# ─────────────────────────────────────────────────────────────── ① goals
with tabs[0]:
    goal = st.radio("What should SANAD do?", [
        "Answer a question about a listed company",
        "Review a client's portfolio against her signed policy",
        "Check a tokenised property offered to the client"], horizontal=False)

    if goal.startswith("Answer"):
        c1, c2 = st.columns(2)
        names = {"aldar": "Aldar Properties", "dib": "Dubai Islamic Bank", "enbd": "Emirates NBD"}
        subject = c1.selectbox("Company", list(names), format_func=names.get)
        qs = {None: "Let SANAD decide what it can answer"} | {a.id: a.question for a in ANALYSES}
        aid = c2.selectbox("Question", list(qs), format_func=qs.get)
        st.caption("Try Dubai Islamic Bank with “How much room does this bank have above the regulator's floors?” "
                   "to see SANAD refuse, name what is missing, and decline to spend on a reading that cannot finish.")
        if st.button("Run the agents", type="primary", key="go-company"):
            st.session_state["run-company"] = ap.company_question(store(), subject, aid)
        if "run-company" in st.session_state:
            show(st.session_state["run-company"], "company")

    elif goal.startswith("Review"):
        st.caption("Client FATIMA is invented. Change what she holds or the limits she signed, and run again: "
                   "the agents recompute everything.")
        f0 = ap.client_file()
        c1, c2 = st.columns(2)
        hold = {}
        with c1:
            st.markdown("**Holdings (AED)**")
            for h in f0["portfolio"].holdings:
                hold[h.instrument] = st.number_input(h.instrument, 0, 5_000_000, int(h.value), 10_000)
            hold["Cash"] = st.number_input("Cash", 0, 5_000_000, int(f0["portfolio"].cash), 10_000)
        with c2:
            st.markdown("**Limits she signed**")
            issuer = st.slider("Single-issuer limit", 5, 60, int(f0["profile"].single_issuer_limit * 100), format="%d%%")
            refi = st.slider("Refinancing within 24 months", 5, 50, int(f0["profile"].refinancing_limit * 100), format="%d%%")
        if st.button("Run the agents", type="primary", key="go-client"):
            f = ap.client_file(holdings=hold, limits={"single_issuer_limit": issuer / 100,
                                                      "refinancing_limit": refi / 100})
            st.session_state["run-client"] = ap.client_review(f)
        if "run-client" in st.session_state:
            show(st.session_state["run-client"], "client")

    else:
        st.caption("A fictional tokenised tower in Dubai Marina, offered to the invented client. "
                   "Change its terms and run again.")
        t0 = ap.token_offer()
        o = t0["offering"]
        c1, c2, c3 = st.columns(3)
        claimed = c1.number_input("Value the token claims (AED mn)", 10, 1000, int(o.claimed_asset_value / 1_000_000))
        filed = c1.number_input("Value in the developer's audited accounts (AED mn)", 10, 1000, int(t0["filed_value"]))
        gross = c2.slider("Headline return", 0.0, 15.0, float(o.gross_yield * 100), 0.25, format="%.2f%%")
        fees = c2.slider("Total fees a year", 0.0, 6.0, float(sum(o.fees.values()) * 100), 0.25, format="%.2f%%")
        adv = c3.number_input("Advertised days to exit", 0, 365, o.advertised_days_to_exit or 0)
        seen = c3.number_input("Measured days to exit", 0, 365, o.observed_days_to_exit or 0)
        weight = c3.slider("Share of her portfolio", 1, 60, int(t0["weight"] * 100), format="%d%%")
        if st.button("Run the agents", type="primary", key="go-token"):
            t = ap.token_offer(claimed_asset_value=float(claimed) * 1_000_000, filed_value_mn=filed,
                               gross_yield=gross / 100, fees={"total": fees / 100},
                               advertised_days_to_exit=int(adv), observed_days_to_exit=int(seen),
                               weight=weight / 100)
            st.session_state["run-token"] = ap.token_check(t)
        if "run-token" in st.session_state:
            show(st.session_state["run-token"], "token")

# ─────────────────────────────────────────────────────────────── ② logs
with tabs[1]:
    st.subheader("The AI model's reading log")
    st.markdown('<span class="badge rec">RECORDED</span> Every page the language model has read, charged to a '
                'hard 100-page budget before the call is made. This is the only step in SANAD that uses AI.',
                unsafe_allow_html=True)
    rows = ledger()
    if rows:
        times = [datetime.fromisoformat(r["at"]) for r in rows]
        gaps = sorted((b - a).total_seconds() for a, b in zip(times, times[1:]) if 0 < (b - a).total_seconds() < 300)
        c1, c2, c3 = st.columns(3)
        c1.metric("Pages read by the model", sum(r["pages"] for r in rows), "of a 100-page cap")
        c2.metric("Cited facts kept", store().count(), "each with document, page and quote")
        c3.metric("Median time per page", f"{gaps[len(gaps)//2]:.0f} s" if gaps else "–")
        st.dataframe([{"when (UTC)": r["at"][:19].replace("T", " "), "pages": r["pages"], "what": r["note"]}
                      for r in rows], use_container_width=True, hide_index=True)
    st.subheader("Runs on this page")
    log = ap.RUN_LOG if ap.RUN_LOG.is_absolute() else ROOT / ap.RUN_LOG
    runs = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()] if log.exists() else []
    st.caption(f"{len(runs)} goal runs in the execution log, newest first. Each records every step, its agent, "
               "its tool, its reason, its result and its timing.")
    st.dataframe([{"when (UTC)": r["started"][:19].replace("T", " "), "goal": r["goal"], "outcome": r["outcome"],
                   "steps": len(r["steps"]), "ms": sum(s["ms"] for s in r["steps"])} for r in reversed(runs)][:200],
                 use_container_width=True, hide_index=True)
    if st.session_state.get("decisions"):
        st.subheader("Decisions you recorded")
        st.dataframe(st.session_state["decisions"], use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────── ③ testing
with tabs[2]:
    st.subheader("Graded questions, run now")
    st.caption("16 questions with known right answers. A correct refusal scores: a system that answered "
               "everything would be inventing 12 answers it has no evidence for.")
    if st.button("Run the graded questions", type="primary"):
        from sanad.evals import load_cases, run_case, score
        results = [run_case(store(), c) for c in load_cases(ROOT / "evals/golden.json")]
        s = score(results)
        c1, c2, c3 = st.columns(3)
        c1.metric("Overall", f"{s['passed']}/{s['total']}")
        c2.metric("Answers correct", f"{s['answers']['passed']}/{s['answers']['total']}")
        c3.metric("Refusals correct", f"{s['refusals']['passed']}/{s['refusals']['total']}")
        st.dataframe([{"case": r.case.id, "company": r.case.subject, "expected": r.case.outcome,
                       "got": r.outcome, "passed": "✓" if r.passed else "✕", "detail": r.detail[:140]}
                      for r in results], use_container_width=True, hide_index=True)
    st.markdown("Full testing evidence — standard and hard cases, failures found on real filings, the fixes and "
                "the retests — is in **TESTING.md** in the submission.")

# ─────────────────────────────────────────────────────────────── ④ evidence
with tabs[3]:
    st.subheader("Every figure SANAD is allowed to use")
    facts = list(store().all())
    c1, c2 = st.columns([1, 2])
    who = c1.selectbox("Company", sorted({f.subject for f in facts}),
                       format_func=lambda s: ap.NAMES.get(s, s))
    q = c2.text_input("Search figures or quotes", "")
    shown = [f for f in facts if f.subject == who and (q.lower() in (f.key + " " + f.quote).lower())]
    st.caption(f"{len(shown)} of {sum(f.subject == who for f in facts)} facts. Each was rejected at intake unless "
               "its quote appears on the page it cites.")
    st.dataframe([{"figure": f.key, "value": str(f.value), "unit": f.unit, "period": f.period,
                   "document": f.doc, "page": f.page, "quote": " ".join(f.quote.split())[:120]}
                  for f in shown[:500]], use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────── ⑤ safety
with tabs[4]:
    st.markdown((ROOT / "SAFETY.md").read_text(encoding="utf-8") if (ROOT / "SAFETY.md").exists()
                else "SAFETY.md is missing from this build.")

# ─────────────────────────────────────────────────────────────── ⑥ office
with tabs[5]:
    st.markdown('<span class="badge rec">REPLAY</span> The office shows SANAD\'s saved real results as a building '
                'of agents. Open “How it works” for four scenarios, each step labelled real, invented, test case '
                'or not built yet. The live runs are in tab ①.', unsafe_allow_html=True)
    page = ROOT / "office/SANAD-HQ.html"
    if page.exists() and st.toggle("Open the office view", key="office"):
        components.html(page.read_text(encoding="utf-8"), height=860, scrolling=False)
