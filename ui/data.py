"""Everything the interface shows, read from SANAD's own records.

No figure on any page is typed into the interface. Agents and skills come from
the skill registry and the org chart; activity from the run log, the page
ledger and the decision log; documents and facts from the evidence store. If a
record does not exist, the page says so -- an empty state is not filled in.
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import sanad.skills.catalogue  # noqa: F401  (registers the skills)
from sanad import audit, config
from sanad import autopilot as ap
from sanad import org
from sanad.agents.budget import Budget  # noqa: F401  (documented mechanism)
from sanad.agents.coordinator import authority, route_challenge
from sanad.agents.store import SqliteEvidenceStore
from sanad.skills import registry

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/evidence/sanad.db"
LEDGER = ROOT / "data/evidence/page-budget.jsonl"
RUN_LOG = ROOT / ap.RUN_LOG
DECISIONS = ROOT / "data/runs/decisions.jsonl"
PAGE_CAP = config.PAGE_CAP
MODEL = config.MODEL
DEMO = config.DEMO

NAMES = dict(ap.NAMES, aldar="Aldar Properties", gfh="GFH Financial Group")
from sanad import markets  # noqa: E402
REGION = markets.LISTING


def label(subject: str) -> str:
    """'Apple · Global holdings', or just the name for the home market."""
    return name(subject) + (f" · {markets.GLOBAL}" if markets.group(subject) == markets.GLOBAL else "")


def name(subject: str) -> str:
    return NAMES.get(subject, subject.upper())


def store() -> SqliteEvidenceStore:
    # One connection per call: Streamlit serves each session on its own thread,
    # and a SQLite connection may not cross threads.
    return SqliteEvidenceStore(str(DB))


def _jsonl(path: Path) -> List[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def ledger() -> List[dict]:
    return _jsonl(LEDGER)


def pages_spent() -> int:
    return sum(int(r.get("pages", 0)) for r in ledger())


def runs() -> List[dict]:
    return _jsonl(RUN_LOG)


def decisions() -> List[dict]:
    return _jsonl(DECISIONS)


def record_decision(rec: dict) -> bool:
    """Append a decision to the chained audit log. Returns False if it was refused or not written."""
    from sanad.access import can_decide
    if not can_decide(rec.get("role", ""), rec.get("kind", "")).allowed:
        return False
    try:
        audit.append(DECISIONS, rec)
        return True
    except OSError:
        return False


def audit_check() -> "audit.Check":
    return audit.verify(DECISIONS)


def when(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %Y, %H:%M UTC")
    except (TypeError, ValueError):
        return iso or "—"


# ════════════════════════════════════════════════════════════════ agents
@dataclass
class Agent:
    name: str
    role: str
    department: str
    reports_to: str
    brief: str
    data: List[str]
    can: List[str]
    cannot: List[str]
    skills_working: List[str] = field(default_factory=list)
    skills_blocked: List[tuple] = field(default_factory=list)


_BRIEF = {
    "Coordinator — Saqr": ("Routes every goal: checks what has been read, tries each analysis against the "
                           "evidence, and plans the reading that would close a gap.",
                           ["Evidence store (read)", "Fill plans (write)"],
                           ["Decide which analyst takes a question", "Plan reading at no model cost"],
                           ["Spend pages", "Publish anything", "Call the AI model"]),
    "Chief Investment Officer": ("Owns the 100-page AI budget and the running order: what is read, for whom, "
                                 "and when to stop spending on a question.",
                                 ["Page-budget ledger (allocate)", "Fill plans (read)"],
                                 ["Propose a page spend", "Stop a run that is not worth paying for"],
                                 ["Spend pages without a person's approval", "Overrule the publish gate"]),
    "Chief Risk & Compliance Officer": ("Holds the veto. Nothing leaves SANAD that the evidence does not support. "
                                        "Reports to the Investment Committee, not to the CIO.",
                                        ["Evidence store (read)", "Client policies (read, fictional only)",
                                         "Publish gate (decide)"],
                                        ["Block any claim with an unread figure", "Block a claim resting on a dispute"],
                                        ["Recommend a trade", "Change a figure"]),
    "Filings Reader": ("The only agent that uses the AI model. Reads one filing page at a time and returns each "
                       "figure with a verbatim quote, document and page.",
                       ["Public filings (read, one page per call)", "AI model (sole user, no tools, one turn)",
                        "Evidence store (propose facts)"],
                       ["Read a page charged to the budget", "Propose cited facts"],
                       ["Calculate", "Convert units or currencies", "See client data"]),
    "Fact Checker": ("Checks every quote against its page before a fact is stored, names exactly what is missing "
                     "when a question cannot be answered, and finds an answer's weakest point.",
                     ["Evidence store (read)", "Filing page text (read, no model)"],
                     ["Reject a fact whose quote is not on its page", "Name missing figures"],
                     ["Fill a gap with an estimate"]),
    "Debt & Sukuk Detective": ("Calculates leverage, bank capital, debt maturities and stress tests in exact "
                               "decimal code from cited figures.",
                               ["Evidence store (read)"],
                               ["Calculate a ratio from cited inputs", "Refuse when an input is missing"],
                               ["Assume a missing figure is zero", "Mix currencies"]),
    "Business Health Checker": ("Checks operating health ratios from cited figures.",
                                ["Evidence store (read)"], ["Calculate health ratios"],
                                ["Use a sector template that is not built"]),
    "Valuer": ("Values instruments from cited figures and stated assumptions.",
               ["Evidence store (read)"], ["Calculate valuations"], ["Use market prices (not licensed)"]),
    "Forecaster": ("Commits to a number before the outcome is known, then scores itself when it arrives.",
                   ["Forecast store (write)"], ["Freeze a forecast", "Score a forecast"], ["Revise a frozen forecast"]),
    "Market, Funds & Sharia Checker": ("Screens liquidity, ownership limits and Sharia compliance.",
                                       ["Evidence store (read)"], ["Screen against stated rules"],
                                       ["Pass a screen with missing data (it reports unknown)"]),
    "Client Profile Specialist": ("Holds the client's signed investment policy and checks every holding against it. "
                           "Only fictional clients are accepted.",
                           ["Client policies and holdings (read, fictional only)"],
                           ["List policy breaches"], ["Recommend a trade", "Send anything to a client",
                                                      "Reach the AI model"]),
    "Token Verifier": ("Tests a tokenised asset's claims against the sponsor's audited accounts.",
                       ["Evidence store (read)", "Token terms (read, fictional)"],
                       ["Compare claimed and filed values"], ["Read offering documents (not built)"]),
    "Wrapper Analyst": ("Works out what a token or fund wrapper costs and how long an exit really takes.",
                        ["Token terms (read, fictional)"], ["Calculate net yield and exit time"],
                        ["Use live market data (not licensed)"]),
    "Report Writer": ("Would write the client report in Arabic and English. Not built: it needs a connected "
                      "language model, which the public demo does not have.",
                      ["None (not built)"], [], ["Run: not built yet"]),
}

_DEPT = {d.id: d for d in org.departments()}


def agents() -> List[Agent]:
    skills = registry.all_skills()
    by_agent: Dict[str, list] = defaultdict(list)
    for s in skills:
        by_agent[s.agent].append(s)
    out = []
    for nm, (brief, data, can, cannot) in _BRIEF.items():
        mine = by_agent.get(nm, [])
        teams = Counter(s.team for s in mine)
        if nm in ("Chief Investment Officer", "Chief Risk & Compliance Officer"):
            pid = "cio" if nm.startswith("Chief Investment") else "crco"
            p = org.person(pid)
            role, dept, boss = "Officer", "Leadership", org.person(p.reports_to).title
        elif teams and teams.most_common(1)[0][0] == "command":
            role, dept, boss = "Agent", "Command", "Chief Investment Officer"
        elif teams:
            d = _DEPT.get(teams.most_common(1)[0][0])
            role = "Agent"
            dept = d.name if d else teams.most_common(1)[0][0]
            boss = org.person(d.manager).title if d else "—"
        else:
            role, dept, boss = "Agent", "—", "—"
        out.append(Agent(nm, role, dept, boss, brief, data, can, cannot,
                         [s.id for s in mine if s.run is not None],
                         [(s.id, s.blocker.value if s.blocker else "not implemented") for s in mine if s.run is None]))
    return out


def skill_totals() -> tuple:
    s = registry.all_skills()
    return sum(1 for x in s if x.run is not None), len(s)


def agent_activity() -> Dict[str, dict]:
    """Per agent: steps taken, outcomes, last seen, from the run log."""
    act: Dict[str, dict] = defaultdict(lambda: {"steps": 0, "status": Counter(), "last": "", "runs": set()})
    for i, r in enumerate(runs()):
        for s in r.get("steps", []):
            a = act[s["agent"]]
            a["steps"] += 1
            a["status"][s.get("status", "done")] += 1
            a["runs"].add(i)
            a["last"] = max(a["last"], r.get("started", ""))
    return act


# ════════════════════════════════════════════════════════════════ documents
STANDING = {5: "Audited annual report", 4: "Interim statements", 3: "Management presentation",
            2: "Press release", 1: "Earnings-call transcript", 0: "Unclassified filing"}


def documents() -> List[dict]:
    facts = list(store().all())
    per: Dict[str, dict] = {}
    for f in facts:
        d = per.setdefault(f.doc, {"doc": f.doc, "subject": f.subject, "facts": 0, "pages": set(), "periods": set()})
        d["facts"] += 1
        d["pages"].add(f.page)
        d["periods"].add(f.period)
    reads = Counter()
    for r in ledger():
        note = r.get("note", "")
        for doc in per:
            if note.startswith(doc):
                reads[doc] += int(r.get("pages", 0))
    out = []
    for doc, d in per.items():
        rank = int(authority(doc))
        out.append({"doc": doc, "subject": d["subject"], "company": name(d["subject"]),
                    "standing": STANDING.get(rank, "Unclassified filing"), "rank": rank,
                    "pages_cited": len(d["pages"]), "pages_read": reads.get(doc, 0), "facts": d["facts"],
                    "periods": sorted(d["periods"])})
    return sorted(out, key=lambda x: (-x["rank"], x["company"], x["doc"]))


def page_index() -> dict:
    """Headings, statements and printed page numbers of cited pages (built by `python -m sanad pages`)."""
    from sanad.filings_view import load
    return load(ROOT / "data/evidence/page-index.json")


def fact_rows(facts, index: Optional[dict] = None, where: str = "") -> List[dict]:
    """A figure as a reader checks it: words, the amount, its period and statement, both page numbers, the quote."""
    from sanad.filings_view import describe
    index = page_index() if index is None else index
    rows = []
    for f in facts:
        d = describe(f, index)
        row = {"Figure": d.figure[:1].upper() + d.figure[1:], "Value": d.value, "As printed": d.printed,
               "Period": d.period, "Statement": d.statement, "Document": d.document, "PDF page": d.pdf_page,
               "Printed page": d.printed_page if d.printed_page else "—", "Words on the page": d.quote[:140]}
        rows.append({"Used on": where, **row} if where else row)
    return rows


def runs_using(doc: str) -> List[dict]:
    hits = []
    for r in runs():
        blob = json.dumps(r.get("steps", []), ensure_ascii=False)
        if doc in blob:
            hits.append(r)
    return hits


# ════════════════════════════════════════════════════════════════ approvals
@dataclass
class Approval:
    id: str
    kind: str
    title: str
    agent: str
    reason: str
    impact: str
    context: str
    evidence: List[str]
    options: List[str]
    raised: str = ""
    deadline: str = "No deadline set"
    consequential: bool = True


# Steps whose output is the evidence a reviewer needs to see.
EVIDENCE_TOOLS = ("cite-page", "corporate-leverage", "bank-capital-headroom", "bank-capital-rebuild",
                  "business-health",
                  "weakest-link", "ips-monitor", "fund-look-through", "token-disclosure-check",
                  "token-fee-stack", "token-suitability-check", "publish-gate")


def _decided() -> set:
    return {d.get("item") for d in decisions() if d.get("item")}


def approvals(include_decided: bool = False) -> List[Approval]:
    out: List[Approval] = []
    # 1. Evidence disputes the rules cannot settle.
    for c in store().conflicts():
        r = route_challenge(c)
        if not r.escalated:
            continue
        ev = [f"{f.value} {f.unit} — {f.doc}, page {f.page}: “{' '.join(f.quote.split())[:90]}”" for f in c.facts]
        out.append(Approval(
            id=f"conflict:{c.subject}:{c.key}:{c.period}", kind="Evidence dispute",
            title=f"{name(c.subject)}: two readings of {c.key.replace('_', ' ')} ({c.period})",
            agent="Chief Risk & Compliance Officer",
            reason="Two documents of equal standing give different figures under the same name. "
                   "The rules rank documents but cannot rank equals, so a person must choose.",
            impact="Until settled, any claim that uses this figure is withheld by the publish gate. "
                   "Answers that do not use it are unaffected.",
            context=f"Company: {name(c.subject)}. Figure: {c.key}. Period: {c.period}.",
            evidence=ev,
            options=[f"Use page {f.page}: {f.value}" for f in c.facts] + ["Different items: relabel both"],
        ))
    # 2. Decisions the agent runs asked for, newest run per goal.
    latest: Dict[str, dict] = {}
    for r in runs():
        if r.get("approval"):
            latest[r["goal"]] = r
    for goal, r in latest.items():
        a = r["approval"]
        opts = a.get("options", [])
        if not opts or opts == ["Leave it unanswered"]:
            continue   # a refusal that asks nothing of a person
        kind = {"answered": "Answer sign-off", "breaches": "Client breach list", "clear": "Client review",
                "refused": "Page spend"}.get(r.get("outcome", ""), "Decision")
        agent = {"Answer sign-off": "Chief Risk & Compliance Officer", "Page spend": "Chief Investment Officer"
                 }.get(kind, "Client Profile Specialist")
        cites = []
        for s in r.get("steps", []):
            if s.get("tool") in EVIDENCE_TOOLS and s.get("detail"):
                cites += [str(x) for x in s["detail"]][:8]
        impact = {"Answer sign-off": "Approving allows this answer to be used in client conversations. "
                                     "SANAD itself never sends it.",
                  "Page spend": "Approving authorises AI pages to be read on the operator's machine; each is "
                                "charged to the 100-page cap.",
                  "Client breach list": "Sending passes the breach list to the client's adviser. SANAD does not "
                                        "recommend any trade."}.get(kind, "The decision is recorded.")
        out.append(Approval(
            id=f"run:{goal}", kind=kind, title=goal, agent=agent, reason=a.get("ask", ""),
            impact=impact, context=f"Outcome of the run: {r.get('outcome', '—')}. {r.get('result', '')}",
            evidence=cites, options=opts, raised=r.get("started", ""),
        ))
    if include_decided:
        return out
    done = _decided()
    return [x for x in out if x.id not in done]


# ════════════════════════════════════════════════════════════════ activity
def events() -> List[dict]:
    ev = []
    for r in runs():
        agents_in = sorted({s["agent"] for s in r.get("steps", [])})
        kind = "Policy event" if r.get("outcome") == "blocked" else "Agent run"
        ev.append({"at": r.get("started", ""), "type": kind, "actor": "Coordinator — Saqr",
                   "agents": agents_in, "summary": r.get("goal", ""), "outcome": r.get("outcome", ""),
                   "detail": r.get("result", ""), "steps": r.get("steps", [])})
    for l in ledger():
        ev.append({"at": l.get("at", ""), "type": "AI page read", "actor": "Filings Reader",
                   "agents": ["Filings Reader", "Chief Investment Officer"], "summary": l.get("note", ""),
                   "outcome": f"{l.get('pages', 0)} page charged", "detail": "Charged to the ledger before the call.",
                   "steps": []})
    for d in decisions():
        who = d.get("reviewer") or "unnamed reviewer"
        ev.append({"at": d.get("at", ""), "type": "Human decision", "actor": who, "agents": [],
                   "summary": d.get("title") or d.get("goal", ""), "outcome": d.get("decision", ""),
                   "detail": d.get("note", ""), "steps": []})
    return sorted(ev, key=lambda e: e["at"], reverse=True)


# ════════════════════════════════════════════════════════════════ governance
def last_changed(path: str) -> str:
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", path], cwd=ROOT,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or "—"
    except (OSError, subprocess.SubprocessError):
        return "—"


def escalated_conflicts() -> int:
    return sum(1 for c in store().conflicts() if route_challenge(c).escalated)


def blocked_runs() -> int:
    return sum(1 for r in runs() if r.get("outcome") == "blocked")


# ════════════════════════════════════════════════════════════════ validation
# Conversations with real advisers and compliance staff, logged by the founder.
# No names are stored: role and firm type only, and a quote only with consent.
INTERVIEWS = ROOT / "data/validation/interviews.jsonl"


FEEDBACK = ROOT / "docs/validation/interview-feedback.json"


def interview_feedback() -> dict:
    """The interviews held so far, summarised, and what changed because of them."""
    try:
        return json.loads(FEEDBACK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def interviews() -> List[dict]:
    return _jsonl(INTERVIEWS)


def record_interview(rec: dict) -> bool:
    """Append one conversation. Returns False if it was refused (demo, personal data) or not written."""
    from sanad.privacy import personal_data_in
    if DEMO or any(personal_data_in(str(v)) for v in rec.values()):
        return False
    rec = dict(rec, logged=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    try:
        INTERVIEWS.parent.mkdir(parents=True, exist_ok=True)
        with INTERVIEWS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def measured() -> dict:
    """SANAD's own numbers, computed from its records each time the page loads."""
    rs = runs()
    times = [sum(int(s.get("ms", 0)) for s in r.get("steps", [])) for r in rs]
    facts = store_fact_count()
    pages = pages_spent()
    return {"runs": len(rs), "slowest_ms": max(times) if times else 0,
            "facts": facts, "pages": pages, "facts_per_page": round(facts / pages) if pages else 0,
            "disputes": escalated_conflicts(),
            "outcomes": {k: sum(1 for r in rs if r.get("outcome") == k)
                         for k in ("answered", "breaches", "blocked", "refused")}}


def store_fact_count() -> int:
    import sqlite3
    from contextlib import closing
    try:
        with closing(sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)) as c:
            return int(c.execute("select count(*) from facts").fetchone()[0])
    except sqlite3.Error:
        return 0
