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
/* Theme: the SANAD evidence dashboard. Warm paper, white panels, one thin
   rule, serif for titles and figures, one terracotta accent. */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,400;8..60,500;8..60,600&display=swap');
:root {--bg:#fbfaf9; --panel:#ffffff; --fg:#1c1a17; --muted:#6b665f; --line:#e3dfd9; --soft:#f4f1ec;
  --accent:#c9643c; --ok:#1f7a4d; --warn:#8a5a12; --bad:#a32b22; --serif:'Source Serif 4',Georgia,serif;
  --sans:Inter,-apple-system,'Segoe UI',system-ui,sans-serif}
html, body, [class*="css"], .stMarkdown, button, input, select, textarea {font-family:var(--sans) !important}
#MainMenu, header[data-testid="stHeader"], footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {display:none !important}
.stApp {background:var(--bg); color:var(--fg)}
.block-container {padding-top:1.6rem; max-width:1120px}
h1,h2,h3 {font-family:var(--serif) !important; font-weight:500 !important; color:var(--fg); letter-spacing:-.005em}
h4 {font-weight:500; color:var(--fg)}
[data-testid="stCaptionContainer"], .stCaption {color:var(--muted) !important}

.hero {padding:4px 0 18px; border-bottom:1px solid var(--line); margin-bottom:18px}
.hero .kicker {font-size:12px; color:var(--muted); letter-spacing:.04em}
.hero h1 {font-family:var(--serif); font-size:40px; font-weight:500; margin:6px 0 6px; color:var(--fg)}
.hero .sub {font-size:16px; line-height:1.55; color:var(--muted); max-width:700px; margin-bottom:10px}
.hero .sub b {color:var(--fg)}
.hero .motto {font-family:var(--serif); font-style:italic; color:var(--accent); font-size:16px}
.stats {display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-top:18px}
.stat {background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:14px 16px}
.stat b {display:block; font-family:var(--serif); font-size:28px; font-weight:500; color:var(--fg); line-height:1.15}
.stat span {font-size:13px; color:var(--muted)}

.legend {display:flex; gap:8px; flex-wrap:wrap; margin:4px 0 14px}
.pill {display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:500;
  border:1px solid var(--line); background:var(--panel); color:var(--muted)}
.pill:before {content:""; width:6px; height:6px; border-radius:50%; background:currentColor}
.p-live,.p-done{color:var(--ok)} .p-rec{color:#4a7ba7} .p-inv{color:#b05a72}
.p-refused,.p-blocked{color:var(--bad)} .p-waiting{color:var(--warn)} .p-not-built{color:var(--muted)}

.card {background:var(--panel); border-radius:8px; padding:18px 20px; border:1px solid var(--line); margin-bottom:12px}
.card .lab {font-size:12px; color:var(--muted)}
.card .goal {font-family:var(--serif); font-size:22px; font-weight:500; color:var(--fg); margin:2px 0 8px}
.card .meta {color:var(--muted); font-size:13px}
.goal-card {height:100%; transition:border-color .12s}
.goal-card.on {border-color:var(--accent); box-shadow:inset 0 0 0 1px var(--accent)}
.goal-ico {width:40px; height:40px; border-radius:8px; display:flex; align-items:center; justify-content:center;
  font-size:20px; margin-bottom:10px; background:var(--soft)}
.goal-card h4 {margin:0 0 4px; font-size:16px; font-weight:600} .goal-card p {color:var(--muted); font-size:14px; margin:0}

.timeline {position:relative; margin-left:20px; padding-left:30px; border-left:1px solid var(--line)}
.step {position:relative; background:var(--panel); border-radius:8px; padding:14px 18px; margin-bottom:10px; border:1px solid var(--line)}
.avatar {position:absolute; left:-51px; top:14px; width:40px; height:40px; border-radius:50%; display:flex; align-items:center;
  justify-content:center; color:#fff; font-weight:600; font-size:13px; border:3px solid var(--bg)}
.step .top {display:flex; align-items:center; gap:10px; flex-wrap:wrap}
.step .who {font-weight:600; font-size:15px}
.step .act {color:var(--fg); font-size:14.5px}
.step .meta {margin-left:auto; display:flex; gap:8px; align-items:center}
.chip {background:var(--soft); color:var(--muted); border-radius:4px; padding:2px 7px; font-size:12px; font-family:ui-monospace,Consolas,monospace}
.ms {color:var(--muted); font-size:12px}
.step .why {color:var(--muted); font-size:13.5px; margin:6px 0 4px}
.step .res {color:var(--fg); font-weight:500; font-size:15px}
.step details {margin-top:8px; border-top:1px solid var(--line); padding-top:6px}
.step summary {cursor:pointer; color:var(--accent); font-weight:500; font-size:13px}
.step details ul {padding-left:20px; margin:6px 0 2px}
.step details li {font-size:13px; color:var(--fg); margin:3px 0}

.outcome {border-radius:8px; padding:16px 20px; margin:6px 0 12px; color:var(--fg); border:1px solid var(--line)}
.o-good{background:#f1f7f3; border-color:#cfe3d7} .o-warn{background:#faf5ec; border-color:#ecdcc0} .o-bad{background:#fbf1ef; border-color:#efd2cd}
.outcome .lab {font-size:12px; font-weight:600; letter-spacing:.06em}
.o-good .lab{color:var(--ok)} .o-warn .lab{color:var(--warn)} .o-bad .lab{color:var(--bad)}
.outcome .txt {font-family:var(--serif); font-size:19px; font-weight:500; margin-top:4px; line-height:1.4}
.ask {background:var(--panel); border-radius:8px; padding:14px 18px; border:1px dashed var(--line); margin-bottom:10px; color:var(--fg)}

.tile {background:var(--panel); border-radius:8px; padding:14px 16px; border:1px solid var(--line)}
.tile b {display:block; font-family:var(--serif); font-size:28px; font-weight:500; color:var(--fg)} .tile span {color:var(--muted); font-size:13px}

.stTabs [data-baseweb="tab-list"] {gap:22px; background:transparent; border-bottom:1px solid var(--line); padding:0}
.stTabs [data-baseweb="tab"] {padding:8px 2px; height:auto; font-weight:500; color:var(--muted); background:transparent}
.stTabs [aria-selected="true"] {color:var(--fg) !important; box-shadow:inset 0 -2px 0 var(--accent)}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none}
.stButton>button, .stDownloadButton>button {border-radius:6px; font-weight:500; border:1px solid var(--line); background:var(--panel);
  color:var(--fg); padding:.45rem 1rem}
.stButton>button:hover, .stDownloadButton>button:hover {border-color:var(--accent); color:var(--accent)}
.stButton>button[kind="primary"] {background:var(--accent); border:1px solid var(--accent); color:#fff}
.stButton>button[kind="primary"]:hover {background:#b4552f; color:#fff}
[data-testid="stDataFrame"] {border-radius:8px; overflow:hidden; border:1px solid var(--line)}
[data-testid="stExpander"] {border-radius:8px; background:var(--panel); border:1px solid var(--line)}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:var(--line) !important; border-radius:8px !important; background:var(--panel)}
</style>""", unsafe_allow_html=True)

# Each agent keeps one colour everywhere it appears.
# Agents are coloured by what they do, from the dashboard's palette: firm
# leadership in terracotta, readers in blue, analysts in green, the client and
# token desk in ochre, the writer in grey.
_LEAD, _READ, _ANALYST, _DESK, _WRITE = "#c9643c", "#4a7ba7", "#7a9a52", "#a3763c", "#6b7280"
COLORS = {"Coordinator — Saqr": _LEAD, "Chief Investment Officer": _LEAD, "Chief Risk & Compliance Officer": _LEAD,
          "Filings Reader": _READ, "Fact Checker": _READ,
          "Debt & Sukuk Detective": _ANALYST, "Business Health Checker": _ANALYST, "Valuer": _ANALYST,
          "Forecaster": _ANALYST, "Market, Funds & Sharia Checker": _ANALYST,
          "Client Interviewer": _DESK, "Token Verifier": _DESK, "Wrapper Analyst": _DESK, "Report Writer": _WRITE}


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
html(f"""<div class="hero"><div class="kicker">AI agents for UAE wealth managers · AI Agents Championship entry</div>
<h1>SANAD · سند</h1>
<div class="sub">A team of AI agents that reads the filings behind every holding, checks it against the policy the
client signed, and <b>refuses when the evidence is not there</b>. Every figure carries the document and page it came from.</div>
<span class="motto">AI reads · code calculates · people decide</span>
<div class="stats">
 <div class="stat"><b>14</b><span>agents, organised like a real firm</span></div>
 <div class="stat"><b>{store().count():,}</b><span>cited facts, each with its page</span></div>
 <div class="stat"><b>25 / 25</b><span>graded questions passed</span></div>
 <div class="stat"><b>{pages} / 100</b><span>AI pages used of a hard cap</span></div>
</div></div>
<div class="legend">
 <span class="pill p-live">Live: runs SANAD's real code when you press the button</span>
 <span class="pill p-rec">Recorded: the AI model's past reading, from its log</span>
 <span class="pill p-inv">Invented: the client and the token are fictional</span>
</div>""")

tabs = st.tabs(["① Give SANAD a goal", "② Execution logs", "③ Testing", "④ Evidence", "⑤ Safety", "⑥ Office replay"])


def show(run: ap.Run, key: str):
    """Render a run as a timeline of agents, then the outcome and the person's decision."""
    total = sum(s.ms for s in run.steps)
    labels = "".join(f'<span class="pill p-inv">● {escape(l)}</span> ' for l in run.labels)
    html(f"""<div class="card"><div class="lab">The goal</div>
<div class="goal">{escape(run.goal)}</div>
{labels}<span class="meta">{len(run.steps)} steps · {len({s.agent for s in run.steps})} agents ·
{total} ms of computation · {escape(str(run.started))} UTC</span></div>""")
    steps = []
    for s in run.steps:
        color = COLORS.get(s.agent, "#6b7280")
        detail = ""
        if s.detail:
            items = "".join(f"<li>{escape(str(d))}</li>" for d in s.detail)
            opened = " open" if s.n <= 2 and len(s.detail) <= 4 else ""
            detail = f"<details{opened}><summary>What the tool returned ({len(s.detail)})</summary><ul>{items}</ul></details>"
        steps.append(f"""<div class="step"><div class="avatar" style="background:{color}">{escape(initials(s.agent))}</div>
<div class="top"><span class="who">{escape(s.agent)}</span><span class="act">{escape(s.action)}</span>
<span class="meta"><span class="pill p-{escape(s.status)}">{escape(s.status)}</span><span class="chip">{escape(s.tool)}</span>
<span class="ms">{s.ms} ms</span></span></div>
<div class="why">Why: {escape(s.why)}</div><div class="res">{escape(s.result)}</div>{detail}</div>""")
    html('<div class="timeline">' + "".join(steps) + "</div>")
    tone = {"answered": "o-good", "clear": "o-good", "refused": "o-warn"}.get(run.outcome, "o-bad")
    html(f"""<div class="outcome {tone}"><div class="lab">RESULT · {escape(run.outcome.upper())}</div>
<div class="txt">{escape(run.result)}</div></div>""")
    if run.approval:
        html(f'<div class="ask"><b>Your decision.</b> {escape(run.approval["ask"])}</div>')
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
    st.download_button("Download this run (JSON)", json.dumps(run.to_dict(), indent=1, default=str),
                       file_name=f"sanad-run-{key}.json", key=f"dl-{key}")


# ─────────────────────────────────────────────────────────────── ① goals
GOALS = [("company", "🏢", "#f4f1ec", "Ask about a listed company",
          "The agents find what the filings can answer, calculate it, and refuse what they can't."),
         ("client", "👩‍💼", "#f4f1ec", "Review a client's portfolio",
          "Every holding checked against the 12 limits the client signed."),
         ("token", "🪙", "#f4f1ec", "Check a tokenised property",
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
            st.caption("Try Dubai Islamic Bank with “How much room does this bank have above the regulator's "
                       "floors?” to watch SANAD refuse, name what is missing, and decline to spend money.")
            if st.button("Run the agents", type="primary", key="go-company"):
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
            if st.button("Run the agents", type="primary", key="go-client"):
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
            if st.button("Run the agents", type="primary", key="go-token"):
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
    if st.button("Run the graded questions", type="primary"):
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
