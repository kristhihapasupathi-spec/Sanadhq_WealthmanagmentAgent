"""Trust & safety: the controls, written as policies, each naming the code that enforces it."""

from __future__ import annotations

from html import escape

import streamlit as st

from ui import data
from ui.components import header, html, metric, section

# Every policy here is enforced in code and named by its test. Nothing is listed
# that the application does not do; "last updated" is the last commit to the
# enforcing file, read from git.
POLICIES = [
    ("Publish gate", "A claim may leave SANAD only if every figure in it was read from a filing, or derived from "
     "read figures and declared.", "Blocks the claim", "Every answer", "Chief Risk & Compliance Officer",
     "sanad/agents/coordinator.py", "tests/test_analyst.py, tests/test_banker.py"),
    ("AI page budget", "The language model may read at most 100 pages in total. Each page is charged to the ledger "
     "before the call is made.", "Refuses the call", "Filings Reader", "Chief Investment Officer",
     "sanad/agents/budget.py", "tests/test_budget.py, tests/test_reader_budget.py"),
    ("Quote verification", "A figure is stored only if its quote appears on the page it cites. The model is "
     "challenged once; then the figure is dropped.", "Rejects the figure", "Evidence intake", "Fact Checker",
     "sanad/agents/ingest.py", "tests/test_ingest.py"),
    ("Client data boundary", "No module that can call the AI model can import the client store.",
     "Fails the build", "Client data", "Chief Risk & Compliance Officer", "sanad/agents/clients.py",
     "tests/test_data_boundary.py"),
    ("Fictional clients only", "The client store refuses any client not marked fictional, until UAE PDPL "
     "obligations are met.", "Refuses the record", "Client data", "Chief Risk & Compliance Officer",
     "sanad/agents/clients.py", "tests/test_clients.py"),
    ("Missing is not zero", "A rule with no data reports unknown, never kept; a Sharia screen with no market value "
     "reports unknown, never pass.", "Reports unknown", "Every calculation", "Fact Checker",
     "sanad/calc/rules.py", "tests/test_portfolio.py, tests/test_sharia.py"),
    ("One company at a time", "Evidence, disputes and the publish gate are scoped to one company; another "
     "company's figures are never borrowed.", "Refuses the input", "Every analysis", "Coordinator — Saqr",
     "sanad/agents/router.py", "tests/test_orchestration_audit.py"),
    ("No currency mixing", "Figures in different currencies are never added; SANAD does not convert.",
     "Refuses the answer", "Every analysis", "Debt & Sukuk Detective", "sanad/agents/analyst.py",
     "tests/test_global_holdings.py"),
    ("Source ranking", "An audited report outranks a presentation, which outranks a press release. Two sources "
     "of equal standing that disagree go to a person.", "Escalates", "Evidence disputes",
     "Investment Committee", "sanad/agents/coordinator.py", "tests/test_coordinator.py"),
]


def render() -> None:
    header("Trust & Safety", "AI reads, code calculates, people decide. Each control below is enforced in code and "
                             "named by the test that enforces it, so none of it rests on our word.",
           crumbs=["Governance"])
    spent = data.pages_spent()
    c = st.columns(4)
    with c[0]:
        metric("Policies enforced", str(len(POLICIES)), "Each with enforcing code and a named test.")
    with c[1]:
        metric("Answers withheld", str(data.blocked_runs()), "Runs the publish gate stopped, in the run log.",
               "bad" if data.blocked_runs() else "ok")
    with c[2]:
        metric("Disputes with a person", str(data.escalated_conflicts()),
               "Equal-standing disagreements the rules cannot settle.", "warn" if data.escalated_conflicts() else "ok")
    with c[3]:
        metric("AI pages used", str(spent), f"Hard cap {data.PAGE_CAP}. Cannot be raised from this interface.",
               sub=f"/ {data.PAGE_CAP}")

    t1, t2, t3, t4, t5 = st.tabs(["Policies", "Data access", "Human checkpoints", "Uncertainty & failure",
                                  "Boundaries & testing"])
    with t1:
        st.dataframe([{"Policy": n, "What it requires": d, "Enforcement": e, "Scope": s, "Authority": a,
                       "Enforced in": f, "Tested by": t, "Last updated": data.last_changed(f)}
                      for n, d, e, s, a, f, t in POLICIES], use_container_width=True, hide_index=True,
                     column_config={"What it requires": st.column_config.TextColumn(width="large")})
        html('<div class="note">Last updated is the date of the latest commit to the enforcing file. Audit: every '
             'run, page read and decision is in Activity.</div>')

    with t2:
        rows = [("Public filings", "Filings Reader", "Yes: one page per call, no tools, one turn",
                 "Kept on the operator's machine; never committed"),
                ("Cited facts (figure, document, page, quote)", "All agents", "No", "Evidence store"),
                ("Client policies and holdings", "Client Interviewer, Risk & Compliance", "Never (import-graph test)",
                 "Fictional clients only; excluded from the repository"),
                ("Real personal data", "Nobody", "None is held", "Refused at intake")]
        st.dataframe([{"Data": a, "Who may see it": b, "Reaches the AI model": c, "Where it lives": d}
                      for a, b, c, d in rows], use_container_width=True, hide_index=True)

    with t3:
        for moment, what in (
                ("Spending AI pages", "The CIO's plan states the pages and their cost, then waits. Nothing is read "
                                      "until the operator runs the fill command."),
                ("Publishing an answer", "The Risk & Compliance officer's gate must allow it. It does not report to "
                                         "the CIO, so the side whose work is blocked cannot overrule the block."),
                ("Using an answer with a client", "Every run ends with a decision for a person. SANAD never sends "
                                                  "anything to a client."),
                ("Two sources disagree", "Equal-standing disputes go to Approvals for a named decision."),
                ("Recommending a trade or a token", "Never. SANAD lists breaches of the client's own policy; advice "
                                                    "is licensed activity and stays with the adviser.")):
            html(f'<div class="row"><div class="t" style="min-width:220px"><b>{escape(moment)}</b></div>'
                 f'<div class="b">{escape(what)}</div></div>')

    with t4:
        for line in ("A figure nobody read is blocked by the publish gate.",
                     "A quote not found on its page is rejected at intake.",
                     "A question the evidence cannot answer is refused, naming the exact missing figures. Of the 25 "
                     "graded questions, 14 should be refused.",
                     "A failed step stops the run and says so: a model error, a timeout, an unparseable reply, an "
                     "exhausted budget or a failed load is reported, never hidden.",
                     "Unknown companies and unsupported questions are refused with the list of what SANAD can do."):
            html(f'<div class="row"><div class="b">{escape(line)}</div></div>')

    with t5:
        c1, c2 = st.columns(2, gap="large")
        with c1:
            section("What is real, simulated, or not built")
            for tag, txt in (("Real", "Filings, cited figures, calculations, the publish gate, the page ledger, "
                                      "the run and decision logs."),
                             ("Simulated", "Client FATIMA and the tokenised tower are fictional test cases, labelled "
                                           "wherever they appear."),
                             ("Recorded", "On the public demo the AI reading is shown from its log; filings and "
                                          "model access stay on the operator's machine."),
                             ("Not built", "The Arabic/English report writer, offering-document reading, insurance "
                                           "solvency, currencies beyond AED and USD, licensed prices, and sign-in "
                                           "with roles.")):
                html(f'<div class="row"><div class="t"><span class="label gold">{tag}</span></div>'
                     f'<div class="b">{escape(txt)}</div></div>')
            section("Security of the public demo")
            html('<div class="panel"><p>Read-only on SANAD\'s evidence. It makes no AI calls, holds no API keys, '
                 'accepts no uploads and stores no personal data. Changes to the fictional client or token live '
                 'only in the browser session. Decisions are appended to a local log file.</p></div>')
        with c2:
            section("Graded questions, run now")
            html('<div class="note">25 questions with known right answers. A correct refusal scores: a system that '
                 'answered everything would be inventing 14 answers it has no evidence for.</div>')
            if st.button("Run the graded questions", type="primary", key="run-evals"):
                from sanad.evals import load_cases, run_case, score
                with st.spinner("Running 25 questions against the evidence…"):
                    results = [run_case(data.store(), c) for c in load_cases(data.ROOT / "evals/golden.json")]
                st.session_state["eval-results"] = (results, score(results))
            if "eval-results" in st.session_state:
                results, s = st.session_state["eval-results"]
                cc = st.columns(3)
                with cc[0]:
                    metric("Overall", f"{s['passed']}/{s['total']}", "Cases passed.",
                           "ok" if s["passed"] == s["total"] else "bad")
                with cc[1]:
                    metric("Answers", f"{s['answers']['passed']}/{s['answers']['total']}", "Correct value.")
                with cc[2]:
                    metric("Refusals", f"{s['refusals']['passed']}/{s['refusals']['total']}", "Correctly refused.")
                st.dataframe([{"Case": r.case.id, "Company": data.name(r.case.subject), "Expected": r.case.outcome,
                               "Got": r.outcome, "Passed": "Yes" if r.passed else "No", "Detail": r.detail[:140]}
                              for r in results], use_container_width=True, hide_index=True)
            html('<div class="note">Hard cases, the failures found on real filings, their fixes and retests are in '
                 'TESTING.md.</div>')
