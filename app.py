"""SANAD for judges: give the agents a goal and watch them work.

Run locally with `streamlit run app.py`. Every run on this page executes
SANAD's real code at the moment you press the button. Nothing here is a
recording except where a panel says so: the AI model's reading of filings,
which happens only on the operator's machine with a person's approval, is
shown from its execution log.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape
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

st.set_page_config(page_title="SANAD · AI agents for UAE wealth managers", page_icon="📜", layout="wide",
                   initial_sidebar_state="collapsed")

# ─────────────────────────────────────────────────────────────── design
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, select, textarea {font-family:'Plus Jakarta Sans',sans-serif !important}
#MainMenu, header[data-testid="stHeader"], footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {display:none !important}
.stApp {background:#F4F5FB}
.block-container {padding-top:1.2rem; max-width:1180px}
h1,h2,h3,h4 {color:#141A33; letter-spacing:-.01em}

.hero {border-radius:28px; padding:38px 40px 30px; color:#fff; position:relative; overflow:hidden;
  background:linear-gradient(120deg,#1B1446 0%,#3B1F8F 45%,#7B3FE4 75%,#F2A93B 130%); box-shadow:0 18px 40px rgba(59,31,143,.25)}
.hero:after {content:""; position:absolute; right:-80px; top:-80px; width:320px; height:320px; border-radius:50%;
  background:radial-gradient(circle,rgba(242,169,59,.55),rgba(242,169,59,0) 70%)}
.hero h1 {color:#fff; font-size:46px; font-weight:800; margin:0 0 4px}
.hero .sub {font-size:19px; opacity:.92; margin-bottom:14px; max-width:720px}
.hero .motto {display:inline-block; background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.25);
  padding:6px 14px; border-radius:999px; font-weight:600; font-size:14px}
.stats {display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-top:24px; position:relative; z-index:1}
.stat {background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.2); border-radius:18px; padding:14px 16px}
.stat b {display:block; font-size:28px; font-weight:800} .stat span {font-size:13px; opacity:.85}

.legend {display:flex; gap:10px; flex-wrap:wrap; margin:16px 0 6px}
.pill {display:inline-flex; align-items:center; gap:6px; padding:5px 12px; border-radius:999px; font-size:12.5px; font-weight:700}
.p-live{background:#DDF7E8;color:#11804A}.p-rec{background:#E3ECFF;color:#2B54C9}.p-inv{background:#FDE4F1;color:#B0246E}
.p-done{background:#DDF7E8;color:#11804A}.p-refused,.p-blocked{background:#FFE3E3;color:#C02929}
.p-waiting{background:#FFF1D6;color:#A86400}.p-not-built{background:#ECEEF3;color:#5B6275}

.card {background:#fff; border-radius:22px; padding:22px 24px; box-shadow:0 6px 24px rgba(20,26,51,.06); border:1px solid #ECEDF5; margin-bottom:14px}
.goal-card {height:100%; border:2px solid transparent; transition:.15s}
.goal-card.on {border-color:#7B3FE4; box-shadow:0 10px 30px rgba(123,63,228,.18)}
.goal-ico {width:52px; height:52px; border-radius:16px; display:flex; align-items:center; justify-content:center; font-size:26px; margin-bottom:12px}
.goal-card h4 {margin:0 0 6px; font-size:18px} .goal-card p {color:#5B6275; font-size:14px; margin:0}

.timeline {position:relative; margin-left:26px; padding-left:34px; border-left:3px dashed #D9DBEA}
.step {position:relative; background:#fff; border-radius:20px; padding:18px 20px; margin-bottom:16px;
  box-shadow:0 6px 22px rgba(20,26,51,.06); border:1px solid #ECEDF5}
.avatar {position:absolute; left:-62px; top:16px; width:52px; height:52px; border-radius:50%; display:flex; align-items:center;
  justify-content:center; color:#fff; font-weight:800; font-size:16px; border:4px solid #F4F5FB}
.step .top {display:flex; align-items:center; gap:10px; flex-wrap:wrap}
.step .who {font-weight:800; color:#141A33; font-size:16px}
.step .act {color:#3E4560; font-size:15px}
.step .meta {margin-left:auto; display:flex; gap:8px; align-items:center}
.chip {background:#F1F0FB; color:#4B3BA8; border-radius:8px; padding:3px 9px; font-size:12px; font-family:ui-monospace,Consolas,monospace}
.ms {color:#8A90A6; font-size:12px}
.step .why {color:#7A8099; font-size:13.5px; margin:8px 0 6px}
.step .res {color:#141A33; font-weight:700; font-size:16px}
.step details {margin-top:10px; background:#F7F7FC; border-radius:12px; padding:8px 14px}
.step summary {cursor:pointer; color:#5B3FD0; font-weight:600; font-size:13.5px}
.step details li {font-size:13.5px; color:#3E4560; margin:4px 0}

.outcome {border-radius:22px; padding:22px 26px; margin:8px 0 14px; color:#141A33}
.o-good{background:linear-gradient(120deg,#DDF7E8,#F2FFF7); border:1px solid #B5EBCB}
.o-warn{background:linear-gradient(120deg,#FFF1D6,#FFFAF0); border:1px solid #F5D9A0}
.o-bad{background:linear-gradient(120deg,#FFE3E3,#FFF6F6); border:1px solid #F5C0C0}
.outcome .lab {font-size:12px; font-weight:800; letter-spacing:.12em; opacity:.7}
.outcome .txt {font-size:17px; font-weight:600; margin-top:4px}
.ask {background:#fff; border-radius:18px; padding:16px 20px; border:1px dashed #C9C2F2; margin-bottom:10px; color:#3E4560}

.tile {background:#fff; border-radius:20px; padding:18px 20px; border:1px solid #ECEDF5; box-shadow:0 6px 22px rgba(20,26,51,.05)}
.tile b {display:block; font-size:30px; font-weight:800; color:#3B1F8F} .tile span {color:#6B7189; font-size:13.5px}

.stTabs [data-baseweb="tab-list"] {gap:8px; background:#fff; padding:8px; border-radius:18px; border:1px solid #ECEDF5; box-shadow:0 4px 16px rgba(20,26,51,.04)}
.stTabs [data-baseweb="tab"] {border-radius:12px; padding:8px 16px; height:auto; font-weight:600; color:#4A5070}
.stTabs [aria-selected="true"] {background:linear-gradient(120deg,#3B1F8F,#7B3FE4); color:#fff !important}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none}
.stButton>button, .stDownloadButton>button {border-radius:14px; font-weight:700; border:1px solid #DCD7F5; padding:.55rem 1.1rem}
.stButton>button[kind="primary"] {background:linear-gradient(120deg,#3B1F8F,#7B3FE4); border:0; color:#fff;
  box-shadow:0 8px 20px rgba(123,63,228,.3)}
.stButton>button[kind="primary"]:hover {filter:brightness(1.08)}
[data-testid="stDataFrame"] {border-radius:16px; overflow:hidden; border:1px solid #ECEDF5}
[data-testid="stExpander"] {border-radius:16px; background:#fff}
</style>""", unsafe_allow_html=True)

# Each agent keeps one colour everywhere it appears.
COLORS = {"Coordinator — Saqr": "#7B3FE4", "Chief Investment Officer": "#F2A93B",
          "Chief Risk & Compliance Officer": "#E5484D", "Filings Reader": "#3E7BFA", "Fact Checker": "#2BB3C0",
          "Debt & Sukuk Detective": "#12A150", "Business Health Checker": "#20A39E", "Valuer": "#0F9D58",
          "Forecaster": "#5C7CFA", "Market, Funds & Sharia Checker": "#8E6CEF", "Client Interviewer": "#E0559B",
          "Token Verifier": "#F07A2E", "Wrapper Analyst": "#D9822B", "Report Writer": "#8A90A6"}


def initials(name: str) -> str:
    name = name.split("—")[-1].strip() if "—" in name else name
    words = [w for w in name.replace("&", " ").replace(",", " ").split() if w[0].isupper()]
    return "".join(w[0] for w in words[:2]) or name[:2]


def store():
    # One connection per call: Streamlit runs each session on its own thread, and
    # SQLite connections may not cross threads. Opening one is cheap.
    return SqliteEvidenceStore(str(DB))


def ledger():
    if not LEDGER.exists():
        return []
    return [json.loads(l) for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]


def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────── hero
pages = sum(r["pages"] for r in ledger())
html(f"""<div class="hero"><h1>SANAD · سند</h1>
<div class="sub">A team of AI agents for UAE wealth managers. They read the filings behind every holding, check it
against the policy the client signed, and refuse when the evidence is not there.</div>
<span class="motto">AI reads · code calculates · people decide</span>
<div class="stats">
 <div class="stat"><b>14</b><span>agents, organised like a real firm</span></div>
 <div class="stat"><b>{store().count():,}</b><span>cited facts, each with its page</span></div>
 <div class="stat"><b>25/25</b><span>graded questions passed</span></div>
 <div class="stat"><b>{pages}/100</b><span>AI pages used of a hard cap</span></div>
</div></div>
<div class="legend">
 <span class="pill p-live">● LIVE — runs SANAD's real code when you press the button</span>
 <span class="pill p-rec">● RECORDED — the AI model's past reading, from its log</span>
 <span class="pill p-inv">● INVENTED — the client and the token are fictional</span>
</div>""")

tabs = st.tabs(["✨ Give SANAD a goal", "📜 Execution logs", "✅ Testing", "🔎 Evidence", "🛡️ Safety", "🏢 Office replay"])


def show(run: ap.Run, key: str):
    """Render a run as a timeline of agents, then the outcome and the person's decision."""
    total = sum(s.ms for s in run.steps)
    labels = "".join(f'<span class="pill p-inv">● {escape(l)}</span> ' for l in run.labels)
    html(f"""<div class="card"><div style="font-size:12px;font-weight:800;letter-spacing:.12em;color:#7B3FE4">THE GOAL</div>
<div style="font-size:22px;font-weight:800;color:#141A33;margin:4px 0 8px">{escape(run.goal)}</div>
{labels}<span style="color:#7A8099;font-size:13.5px">{len(run.steps)} steps · {len({s.agent for s in run.steps})} agents ·
{total} ms of computation · {escape(str(run.started))} UTC</span></div>""")
    steps = []
    for s in run.steps:
        color = COLORS.get(s.agent, "#6B7189")
        detail = ""
        if s.detail:
            items = "".join(f"<li>{escape(str(d))}</li>" for d in s.detail)
            opened = " open" if s.n <= 2 and len(s.detail) <= 4 else ""
            detail = f"<details{opened}><summary>What the tool returned ({len(s.detail)})</summary><ul>{items}</ul></details>"
        steps.append(f"""<div class="step"><div class="avatar" style="background:{color}">{escape(initials(s.agent))}</div>
<div class="top"><span class="who" style="color:{color}">{escape(s.agent)}</span><span class="act">{escape(s.action)}</span>
<span class="meta"><span class="pill p-{escape(s.status)}">{escape(s.status)}</span><span class="chip">{escape(s.tool)}</span>
<span class="ms">{s.ms} ms</span></span></div>
<div class="why">Why: {escape(s.why)}</div><div class="res">{escape(s.result)}</div>{detail}</div>""")
    html('<div class="timeline">' + "".join(steps) + "</div>")
    tone = {"answered": "o-good", "clear": "o-good", "refused": "o-warn"}.get(run.outcome, "o-bad")
    html(f"""<div class="outcome {tone}"><div class="lab">RESULT · {escape(run.outcome.upper())}</div>
<div class="txt">{escape(run.result)}</div></div>""")
    if run.approval:
        html(f'<div class="ask">🧑‍⚖️ <b>Your decision.</b> {escape(run.approval["ask"])}</div>')
        cols = st.columns(len(run.approval["options"]) + 2)
        for i, opt in enumerate(run.approval["options"]):
            if cols[i].button(opt, key=f"{key}-{i}"):
                rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "goal": run.goal, "decision": opt}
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
                    st.success(f"Recorded: “{opt}”. SANAD does not act for the person; the decision is logged.")
    st.download_button("⬇ Download this run (JSON)", json.dumps(run.to_dict(), indent=1, default=str),
                       file_name=f"sanad-run-{key}.json", key=f"dl-{key}")


# ─────────────────────────────────────────────────────────────── ① goals
GOALS = [("company", "🏢", "#EDE7FF", "Ask about a listed company",
          "The agents find what the filings can answer, calculate it, and refuse what they can't."),
         ("client", "👩‍💼", "#FDE4F1", "Review a client's portfolio",
          "Every holding checked against the 12 limits the client signed."),
         ("token", "🪙", "#FFF1D6", "Check a tokenised property",
          "The token's claims tested against audited accounts, fees and the real exit time.")]

with tabs[0]:
    st.session_state.setdefault("goal", "company")
    cols = st.columns(3)
    for col, (gid, ico, bg, title, desc) in zip(cols, GOALS):
        with col:
            on = " on" if st.session_state["goal"] == gid else ""
            html(f"""<div class="card goal-card{on}"><div class="goal-ico" style="background:{bg}">{ico}</div>
<h4>{title}</h4><p>{desc}</p></div>""")
            if st.button("Selected ✓" if on else "Choose this goal", key=f"pick-{gid}", use_container_width=True,
                         type="secondary"):
                st.session_state["goal"] = gid
                st.rerun()
    goal = st.session_state["goal"]
    st.write("")

    if goal == "company":
        with st.container(border=True):
            c1, c2 = st.columns(2)
            names = {"aldar": "Aldar Properties", "dib": "Dubai Islamic Bank", "enbd": "Emirates NBD",
                     "cbd": "Commercial Bank of Dubai", "gfh": "GFH Financial Group", "airarabia": "Air Arabia",
                     "apple": "Apple (US)", "microsoft": "Microsoft (US)", "nvidia": "NVIDIA (US)", "amazon": "Amazon (US)", "alphabet": "Alphabet (US)"}
            subject = c1.selectbox("Company", list(names), format_func=names.get)
            qs = {None: "Let SANAD decide what it can answer"} | {a.id: a.question for a in ANALYSES}
            aid = c2.selectbox("Question", list(qs), format_func=qs.get)
            st.caption("💡 Try Dubai Islamic Bank with “How much room does this bank have above the regulator's "
                       "floors?” to watch SANAD refuse, name what is missing, and decline to spend money.")
            if st.button("🚀 Run the agents", type="primary", key="go-company"):
                st.session_state["run-company"] = ap.company_question(store(), subject, aid)
        if "run-company" in st.session_state:
            show(st.session_state["run-company"], "company")

    elif goal == "client":
        f0 = ap.client_file()
        with st.container(border=True):
            st.caption("Client FATIMA is invented. Change what she holds or the limits she signed, and run again.")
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
            if st.button("🚀 Run the agents", type="primary", key="go-client"):
                f = ap.client_file(holdings=hold, limits={"single_issuer_limit": issuer / 100,
                                                          "refinancing_limit": refi / 100})
                st.session_state["run-client"] = ap.client_review(f)
        if "run-client" in st.session_state:
            show(st.session_state["run-client"], "client")

    else:
        t0 = ap.token_offer()
        o = t0["offering"]
        with st.container(border=True):
            st.caption("A fictional tokenised tower in Dubai Marina, offered to the invented client. Change its terms.")
            c1, c2, c3 = st.columns(3)
            claimed = c1.number_input("Value the token claims (AED mn)", 10, 1000, int(o.claimed_asset_value / 1_000_000))
            filed = c1.number_input("Value in the developer's audited accounts (AED mn)", 10, 1000, int(t0["filed_value"]))
            gross = c2.slider("Headline return", 0.0, 15.0, float(o.gross_yield * 100), 0.25, format="%.2f%%")
            fees = c2.slider("Total fees a year", 0.0, 6.0, float(sum(o.fees.values()) * 100), 0.25, format="%.2f%%")
            adv = c3.number_input("Advertised days to exit", 0, 365, o.advertised_days_to_exit or 0)
            seen = c3.number_input("Measured days to exit", 0, 365, o.observed_days_to_exit or 0)
            weight = c3.slider("Share of her portfolio", 1, 60, int(t0["weight"] * 100), format="%d%%")
            if st.button("🚀 Run the agents", type="primary", key="go-token"):
                t = ap.token_offer(claimed_asset_value=float(claimed) * 1_000_000, filed_value_mn=filed,
                                   gross_yield=gross / 100, fees={"total": fees / 100},
                                   advertised_days_to_exit=int(adv), observed_days_to_exit=int(seen),
                                   weight=weight / 100)
                st.session_state["run-token"] = ap.token_check(t)
        if "run-token" in st.session_state:
            show(st.session_state["run-token"], "token")


def tiles(items):
    cols = st.columns(len(items))
    for c, (big, label) in zip(cols, items):
        c.markdown(f'<div class="tile"><b>{big}</b><span>{label}</span></div>', unsafe_allow_html=True)
    st.write("")


# ─────────────────────────────────────────────────────────────── ② logs
with tabs[1]:
    st.subheader("The AI model's reading log")
    html('<span class="pill p-rec">● RECORDED</span> Every page the language model has read, charged to a hard '
         '100-page budget <i>before</i> the call is made. This is the only step in SANAD that uses AI.')
    rows = ledger()
    if rows:
        times = [datetime.fromisoformat(r["at"]) for r in rows]
        gaps = sorted((b - a).total_seconds() for a, b in zip(times, times[1:]) if 0 < (b - a).total_seconds() < 300)
        st.write("")
        tiles([(f"{pages} / 100", "pages read by the model"), (f"{store().count():,}", "cited facts kept"),
               (f"{gaps[len(gaps)//2]:.0f} s" if gaps else "–", "median time per page")])
        st.dataframe([{"when (UTC)": r["at"][:19].replace("T", " "), "pages": r["pages"], "what": r["note"]}
                      for r in rows], use_container_width=True, hide_index=True)
    st.subheader("Goal runs")
    log = ap.RUN_LOG if ap.RUN_LOG.is_absolute() else ROOT / ap.RUN_LOG
    runs = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()] if log.exists() else []
    st.caption(f"{len(runs)} goal runs, newest first. Each records every step, its agent, tool, reason, result and timing.")
    st.dataframe([{"when (UTC)": r["started"][:19].replace("T", " "), "goal": r["goal"], "outcome": r["outcome"],
                   "steps": len(r["steps"]), "ms": sum(s["ms"] for s in r["steps"])} for r in reversed(runs)][:200],
                 use_container_width=True, hide_index=True)
    if st.session_state.get("decisions"):
        st.subheader("Decisions you recorded")
        st.dataframe(st.session_state["decisions"], use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────── ③ testing
with tabs[2]:
    st.subheader("Graded questions, run now")
    st.caption("25 questions with known right answers. A correct refusal scores: a system that answered everything "
               "would be inventing 14 answers it has no evidence for.")
    if st.button("🧪 Run the graded questions", type="primary"):
        from sanad.evals import load_cases, run_case, score
        results = [run_case(store(), c) for c in load_cases(ROOT / "evals/golden.json")]
        s = score(results)
        tiles([(f"{s['passed']}/{s['total']}", "overall"),
               (f"{s['answers']['passed']}/{s['answers']['total']}", "answers correct"),
               (f"{s['refusals']['passed']}/{s['refusals']['total']}", "refusals correct")])
        st.dataframe([{"case": r.case.id, "company": r.case.subject, "expected": r.case.outcome,
                       "got": r.outcome, "passed": "✓" if r.passed else "✕", "detail": r.detail[:140]}
                      for r in results], use_container_width=True, hide_index=True)
    st.markdown("Full testing evidence (hard cases, failures found on real filings, the fixes and the retests) "
                "is in **TESTING.md** in the submission.")

# ─────────────────────────────────────────────────────────────── ④ evidence
with tabs[3]:
    st.subheader("Every figure SANAD is allowed to use")
    facts = list(store().all())
    c1, c2 = st.columns([1, 2])
    who = c1.selectbox("Company", sorted({f.subject for f in facts}), format_func=lambda s: ap.NAMES.get(s, s))
    q = c2.text_input("Search figures or quotes", "", placeholder="e.g. total_debt, CET1, sukuk")
    shown = [f for f in facts if f.subject == who and (q.lower() in (f.key + " " + f.quote).lower())]
    st.caption(f"{len(shown)} of {sum(f.subject == who for f in facts)} facts. Each was rejected at intake unless "
               "its quote appears on the page it cites.")
    st.dataframe([{"figure": f.key, "value": str(f.value), "unit": f.unit, "period": f.period,
                   "document": f.doc, "page": f.page, "quote": " ".join(f.quote.split())[:120]}
                  for f in shown[:500]], use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────── ⑤ safety
with tabs[4]:
    with st.container(border=True):
        st.markdown((ROOT / "SAFETY.md").read_text(encoding="utf-8") if (ROOT / "SAFETY.md").exists()
                    else "SAFETY.md is missing from this build.")

# ─────────────────────────────────────────────────────────────── ⑥ office
with tabs[5]:
    html('<span class="pill p-rec">● REPLAY</span> The office shows SANAD\'s saved real results as a building of '
         'agents. Open “How it works” for four scenarios, each step labelled real, invented, test case or not built '
         'yet. The live runs are in the first tab.')
    page = ROOT / "office/SANAD-HQ.html"
    if page.exists() and st.toggle("Open the office view", key="office"):
        components.html(page.read_text(encoding="utf-8"), height=860, scrolling=False)
